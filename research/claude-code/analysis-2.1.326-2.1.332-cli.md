# Claude Code 2.1.326 → 2.1.332: CLI binary and settings analysis

**Summary**

1. Nothing a host sends or reads was removed. The two "breaking" diff entries are false alarms. `elicitation` dropped out of `controlRequestsSent` only because 2.1.332 builds the request in a helper function the extractor's regex can't see. The CLI still sends the same `elicitation` request with the same fields. `/loops` was removed, but in 2.1.326 it was hard-disabled (`isEnabled:()=>!1`), so no one could run it.
2. Only 3 of the 5 public flag changes are real wording changes: `--autocompact` (the 1M cap is gone, now "at least 100k"), `--name` (also names a new cloud session) and `--restricted` (no plugin language servers). `--effort` and `--with` changed only in minified identifiers inside template literals. Their rendered text is identical.
3. 5 hidden flags were added. The one a host would care about is `--initialize-fields <names>`. With `--await-initialize`, it reads `settings` and `disallowedTools` from the `initialize` request instead of from argv, and reports back with `settings_applied` / `disallowed_tools_applied`. The other 4 are for desktop spares, self-hosted runners and `claude auth login/logout`.
4. There are 10 new wire subtypes. Most are `@internal` host→CLI requests (cloud-session, voice-dictation, telemetry, peer-message and connector features). Two are new CLI→host `system` messages: `shell_cwd` (sent only when the host opts in) and `task_list_statuses` (could reach any host). The earlier Desktop finding is confirmed: `system/shell_cwd`, `initialize.offersBypassSwitchBack`, `initialize.keepsBypassHeld` and `--initialize-fields` are absent from 2.1.326 and present in 2.1.332.
5. Settings: 4 keys added. The host-relevant one is `permissions.workingDirectoriesExclude`, which only the program that starts Claude Code can set. The settings manifest diff missed 8 nested schema changes, which the second signal (a full recursive schema diff) found. They include the new hook event `PreSkillShellCommand`, `mcp_tool` hook `onFailure`, and `autoCompactWindow` losing its 1,000,000 maximum. `initialize.mcpServers` / `mcp_servers_applied` are unchanged. Env-var names: 62 added, 12 removed.

Checked 2026-12-08. Reference folders: binaries at `reference/cli-bins/<ver>/x/package/claude`; settings schemas at `reference/vsix-<ver>/x/extension/claude-code-settings.schema.json`. Binaries were never executed: all reads were byte searches (`/usr/bin/grep -a -c -F`, and `python3 -I` mmap scripts in the scratchpad `c332/a-cli/` folder). Counts are byte-occurrence counts from `count.py`, given as 326 / 332, unless marked "lines".

## Recomputed counts

| Surface | 2.1.326 | 2.1.332 | Diff |
| --- | --- | --- | --- |
| `cliFlags` (manifest) | 141 | 141 | 0 added, 0 removed, 5 descHash changes (3 real) |
| `cliHiddenFlags` | 68 | 73 | +5 |
| `slashCommands` | 102 | 102 | +1, −1, 8 descHash changes (5 real) |
| `observedWire.subtypeLiterals` | 208 | 218 | +10, −0 |
| `observedWire.controlRequestsSent` | 68 | 68 | +1, −1 (the −1 is an extractor artifact) |
| `observedWire.typeLiterals` | 20 | 20 | no change |
| `binaryStrings.envVars` | 1007 | 1057 | +62, −12 |
| Settings manifest keys | 280 | 284 | +4, 9 description changes |
| Settings schema, full recursive diff | | | 22 differing paths (plus `$comment`); 8 of them aren't in the manifest diff |

## 1. Public flags

Second signal: `diff verification/runs/v2.1.326/help.txt verification/runs/v2.1.332/help.txt` shows only `--autocompact`, `--name` and `--restricted`. Here is where the other two went:

- **`--effort`**: the option text is a template literal. 326 has `` `Effort level for the current session (${Hi.join(", ")})` `` and 332 has `` `…(${ba.join(", ")})` ``. Only the minified identifier differs. Both `help.txt` files render `(low, medium, high, xhigh, max)`.
- **`--with`**: this is the `claude plugin init` option, which isn't in top-level help. 326 has `` `Also scaffold: ${eMn.join(", ")}` `` and 332 has `` `…${Qno.join(", ")}` ``. Both arrays are the same literal: `["skills","agents","hooks","mcp","lsp","output-style","channel"]`.

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `--autocompact <auto\|tokens>` | Old: "Auto-compact window size (auto, or 100k–1M tokens)". New: "Auto-compact window size (auto, or at least 100k tokens)". The parser error changes from "It must be 'auto', or between 100k and 1M" to "It must be 'auto', or at least 100k". The settings schema matches: `autoCompactWindow` maximum goes from 1000000 to 9007199254740991 (section 5b) | help.txt diff; binary option literal and `argParser` text | Verified | I · Stable. A host that validates the range against 1M should drop the cap |
| `--effort <level>` | No change to rendered text; the descHash changed only through a minified identifier | Both help.txt files, line 85–86, identical; template literal above | Verified | I (diff false positive) |
| `-n, --name <name>` | Old: "Set a display name for this session (shown in the prompt box, /resume picker, and terminal title)". New: the same, plus "Also names a new cloud session." | help.txt diff; option literal | Verified | I · Stable |
| `--restricted` | Old: "…Also confines the file tools to the working directories…". New: "…Also starts no plugin language servers, confines the file tools to the working directories…". The `claude agents` `--restricted` ("Start dispatched sessions in restricted mode") is unchanged (descHash `32e61046d9` in both) | help.txt diff; option literal | Verified. The changelog has no bullet for the language-server part | I · Stable |
| `--with <components...>` | No change to the component list; the descHash changed only through a minified identifier | Array literal above, identical in both | Verified | I (diff false positive) |

## 2. Hidden flags (all absent from 2.1.326)

| Item | What it does | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `--initialize-fields <names>` (main command) | "Read these fields of the initialize control request in place of their flags, by comma: settings for --settings, disallowedTools for --disallowedTools. Exit if one cannot be used (SDK use only; requires --await-initialize)". Schema text: `initialize.settings` "Read only by a CLI launched with --await-initialize and --initialize-fields=settings. It applies them as it applies --settings… exits with code 1 when it cannot". `initialize.disallowedTools` is handled the same way, "joined by commas". The response reports `settings_applied` / `disallowed_tools_applied`. It can't be combined with `--bg`, `--background`, `--routine` or `--worktree --tmux`. Stated reason: "the launch command line, which has a length limit, does not grow with them… This hides no credential" | Option literal; `"--initialize-fields"` 0 / 35; `disallowed_tools_applied` 0 / 12; `settings:"lost",disallowedTools:"lost"` 0 / 1 | Verified | A · Observed (same pattern as `initialize.mcpServers`; adopt once the minimum CLI is 2.1.332) |
| `--hold-repository-while-parked` | "Sent by a host on a spare that names a --project-config-root." The CLI holds that checkout's MCP servers, plugins, stdio servers, hooks and credential helpers until the session is claimed. "An older build that would not exits on this unknown option instead of starting… (SDK-internal; requires --await-claim)" | Option literal; `hold-repository-while-parked` 0 / 7 (lines) | Verified | I · Internal (pre-warmed spare processes) |
| `--metadata <key=value>` | "Label the session for the script that starts its machine (repeatable; requires --environment with a self-hosted environment's ID)." | Option literal; CHANGELOG 2.1.328: "Self-hosted runner: Added `--metadata key=value` to `claude --environment`" | Verified | I |
| `--organization-gateway` (`claude auth login`) | "Sign in to your organization's gateway through its identity provider" | Option literal next to `auth login` `--gateway-json`; related CHANGELOG 2.1.330 bullet: "Added sign-in to organizations managed in Anthropic's Enterprise Admin Console" | Verified (flag text); link to that changelog bullet Inferred | I |
| `--json` (`claude auth logout`) | "Write the result as one JSON line" | Option literal under `lo.command("logout")`. The manifest keys hidden flags by name, so the many visible `--json` options on other subcommands are unrelated | Verified | I |

## 3. Slash commands

The command list a host shows comes from `initialize.commands`, so none of these needs host code.

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `/access` (added) | "View the verification programs your account is in". Only for claude.ai accounts (`availability:["claude-ai"]`) and behind feature flag `tengu_gentle_sky`. The changelog announces it only in 2.1.335 ("Added `/access` to view the verification programs your claude.ai account is in, such as the Cyber Verification Program"). In 2.1.332 it ships but is gated off | Command object; `tengu_gentle_sky` 0 / 2; CHANGELOG 2.1.335 | Verified | I · Stable |
| `/loops` (removed) | In 2.1.326: `{type:"local-jsx",name:"loops",description:"List, create, and delete loops",immediate:!0,isEnabled:()=>!1}`, so it was always disabled and never listed. Nothing replaced it: `name:"loops"` 1 / 0, and the description string 1 / 0. Loop management is now under `/tasks` (CHANGELOG 2.1.329: "Added this session's scheduled tasks, `/loop` wakeups… to `/tasks`"), and `/clear` now says loops carry over. No changelog bullet mentions `/loops` | Command objects; counts | Verified (removal and disabled state); "moved to `/tasks`" Inferred | I (public removal of a command that was never enabled) |
| `/clear` | Old: "Start a new session with empty context; previous session stays on disk (resumable with /resume)". New: "Start a new session with empty context; loops carry over, and the old one stays in /resume" (running `/loop`s survive a clear) | Command objects | Verified | I |
| `/fast` | Text unchanged: `` `Toggle fast mode (${…})` ``, a getter with renamed identifiers | Command objects | Verified | I (false positive) |
| `/status` | Only a serial comma added: "…model, MCP servers, and setup warnings" | Command objects | Verified | I |
| `/stickers` | Same text ("Check Claude Code sticker availability"), now read from a shared object `T6e.description`, so the extractor recorded an empty description (`e3b0c44298…` is the hash of the empty string). New gate `isEnabled:()=>$mo("stickers")`; the same object holds the note "All claimed for now. Thanks for the love." | Command objects; `T6e={description:…}` | Verified | I (mostly a false positive) |
| `/tasks` | Old: "View and manage everything running in the background". New: "View and manage this session's background work" | Command objects; CHANGELOG 2.1.329 `/tasks` bullets | Verified | I |
| `/teleport` | Old: "Send this session to the cloud, or resume one from claude.ai". New: "Resume a cloud session here". "Send this session to the cloud" 3 / 0 | Command objects; CHANGELOG 2.1.329 `/teleport` fix | Verified (text); whether "send to cloud" moved elsewhere: Not determined | I |
| `/tui` | Old: "Set the terminal UI renderer (default \| fullscreen)", hint `[default\|fullscreen]`. New: "(classic \| fullscreen)", hint `[classic\|fullscreen]` | Command objects; CHANGELOG 2.1.327: "Added `/tui classic`…; `/tui default` still works" | Verified | I |
| `/ultraplan` | Text unchanged: a getter template with renamed identifiers | Command objects | Verified | I (false positive) |

## 4. Wire literals

### 4a. New subtype literals (all 0 in 2.1.326)

| Item | Direction and purpose | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `system/shell_cwd` | CLI → host. "@internal The folder that a main-thread Bash or PowerShell call that did not fail left its shell in… Sent only to a host that marked a hook matcher `replacedByFrame: 'shell_cwd'`, before the call's result and before its PostToolUse hooks." Fields: `cwd`, `uuid`, `session_id`. The CLI then skips those callbacks (`replacedByFrame`: "the CLI never calls them and sends system/shell_cwd instead") | zod schema `type:O("system"),subtype:O("shell_cwd")`; `replacedByFrame` 0 / 7 | Verified | I · Internal (sent only on opt-in); A if the host tracks the shell's folder through a PostToolUse hook |
| `system/task_list_statuses` | CLI → host. "@internal The statuses of tasks on the task list, in a session where Claude Code sets them itself and no TaskUpdate call shows the change." Fields: `statuses[{id, status: pending\|in_progress\|completed}]`, `uuid`, `session_id`. A later TaskUpdate result wins | zod schema | Verified | R · Internal (a tolerant reader logs it); A if the host draws a task list from TaskUpdate |
| `system/tunnel_dial_failed` | Seen only on the consuming side: the runner session reader drops it when `D.kind==="tool-server"`. The producer wasn't found | `"tunnel_dial_failed"` 0 / 1; runner code | Inferred | I · Internal |
| `update_queued_message` | Host → CLI control request. It reprioritizes or reorders a queued user message: `message_uuid`, `priority` (`now\|next\|later`), `before_message_uuid`. It replies with `outcome` (`applied`, `already`, `too_late`, `unsupported`). Gated by `tengu_patient_drawbridge` and advertised as capability `update_queued_message_v1`. Refused in cloud-hosted sessions. There's no zod schema in the binary | Handler `rro()`/`el()`; capability list `nBa`; `update_queued_message_v1` 0 / 3 | Verified (shape from handler code); capability placement in `system/init.capabilities` Inferred from the neighbouring `mcp_read_resource_v1` text | A · Internal (watchlist; feature-detect via capability) |
| `decide_held_peer_message` | Host → CLI. "@internal A person's answer to a held message from another session." Fields: `hold_id` (from the `peer_message_hold` frame), `decision: deliver\|drop`, `always`. Reply `outcome`: `delivered`, `waiting`, `denied`, `refused`, `dropped`, `not-decidable`, `gone`. "Accepted on stdin from the host that started this process, and refused over a remote transport" | zod schema and handler; CHANGELOG 2.1.332 "Added 'Always deliver' to the prompt for held messages from other sessions" | Verified | I · Internal (watchlist: A for a host that shows held peer messages) |
| `set_peer_delivery` | Host → CLI. "@internal What the host knows about delivering messages from other sessions": `shows_held_messages`, `session` (always deliver in one conversation), `account` (always deliver from the person's own sessions). Stdin only | zod schema; shares a handler with `decide_held_peer_message` | Verified | I · Internal (watchlist, as above) |
| `dictate` | Host → CLI. "@internal Turns speech that the host recorded into text, with the service and the sign-in of /voice." `op: start\|audio\|stop\|cancel`, `pcm` (base64 16 kHz mono 16-bit), `language`, `max_seconds`. "in a public build only for the VS Code extension, behind a flag" | zod schema and handler (`HostDictation`); CHANGELOG 2.1.332 VS Code dictation bullets | Verified | I · Internal |
| `log_host_events` | Host → CLI. "@internal Sent by the VS Code extension's host: its own telemetry events, for the CLI to send to Anthropic with the CLI's own sign-in." 1–32 events | zod schema | Verified | I · Internal (telemetry) |
| `update_cloud_session` | Host → CLI. "@internal Changes one cloud session at the service, with the CLI's own sign-in." `action`: rename, archive, unarchive, delete, mark_read, pin, unpin, detach, mark_completed, mark_opened, ping. Belongs with the existing `list_cloud_sessions` / `get_cloud_session` (7 / 7, 6 / 6) | zod schema and handler | Verified | I · Internal (A only for a host with a cloud-session list) |
| `reload_connectors` | Host → CLI. "@internal Reads the account's claude.ai connectors again… Read mcp_status after the reply. Only for the program that started this process, after something a person did." | zod schema | Verified | I · Internal (watchlist) |

### 4b. `controlRequestsSent`: −`elicitation`, +`prompt_draft_activity`

The extractor regex is `(request|sendControlRequest|sendRequest|controlRequest)\(\{subtype:"…"`, which only sees an object literal written inline in the call.

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `elicitation` (CLI → host) | **Still sent; no wire change.** 2.1.326 had `this.sendRequest({subtype:"elicitation",mcp_server_name:e,message:n,mode:a,url:h,elicitation_id:k,requested_schema:r,property_order:…,title:…,display_name:…,description:…},…)` inline in `handleElicitation`. 2.1.332 has `this.sendRequest(UXo({serverName:e,message:n,requestedSchema:r,mode:h,url:g,elicitationId:k,permissionDisplay:b}),…)`, where the exported builder `UXo` returns `{subtype:"elicitation",mcp_server_name:e,message:t,mode:i,url:u,elicitation_id:c,requested_schema:n,property_order:…,title:r?.title,display_name:r?.displayName,description:r?.description}`. The fields are identical. The gate is unchanged: `if(!this.hostAnswersElicitations…)return{action:"cancel"}`. The zod request schema `subtype:…("elicitation"),mcp_server_name,message,mode:["form","url"],url,elicitation_id,requested_schema,property_order,title,display_name` is the same text in both | `async handleElicitation(` 1 / 1; `subtype:"elicitation"` 1 / 1; `hostAnswersElicitations` 4 / 4; `pending_elicitation_requests` 11 / 11; `property_order` 3 / 3; `anthropic/permissionDisplay` 8 / 8 | Verified | None. The extractor misses calls that use a builder. A host that answers elicitation needs no change |
| `prompt_draft_activity` | Host → CLI, unchanged. The 2.1.326 schema and handler already existed ("@internal The person is typing a prompt… Send it at the first key and about every 10 seconds"), and the text is identical in 2.1.332. New: the bundled SDK client class (next to `buildInitializeRequest`, `setPromptSuggestionsPaused`) gained `async notePromptDraftActivity(){await this.request({subtype:"prompt_draft_activity"})}`, which is what the regex now catches. The CLI handler now also calls `noteTyping()` | Schema text identical; client method literal; `prompt_draft_activity` 8 / 9 | Verified | I · Internal (A watchlist, unchanged from the 2.1.326 report) |

## 5. Settings

### 5a. Manifest diff (13 entries)

| Item | Change in plain words | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `permissions.workingDirectoriesExclude` (added, `string[]`) | "For the program that starts Claude Code": read only from `--settings` and from settings the host sends while the session runs. It lists absolute paths that the `block*OutsideWorkingDirectories` settings treat as outside every working directory, which lets a host carve folders out of an `--add-dir` tree. It allows nothing by itself, links aren't followed, and it doesn't affect the sandbox | Schema | Verified | A · Stable |
| `allowNestedModelAccessUnderForceLogin` (added, boolean) | Self-hosted runner hosts only: lets a nested `claude` use the runner's model access when managed settings pin `forceLoginOrgUUID` / `forceLoginMethod`. Admin sources only | Schema | Verified | I |
| `desktopMcpServersListScope` (added, string) | Claude desktop app only: where the managed MCP allow and deny lists apply in the desktop app (`code` default, `all`, `off`). "The Claude Code CLI reads nothing from this key", but on its own in a higher managed source it makes that source win | Schema | Verified | I |
| `downloadsMirrorUrl` (added, string) | Managed-only mirror for native installs and updates. It must be exactly `https://claude.fedstart.com/claude-downloads` (Claude for Government); any other value stops installs and updates | Schema | Verified | I |
| `allowManagedMcpServersOnly` | Adds that users can deny a server the organization provides, in user settings | Schema | Verified | I |
| `allowedMcpServers` | An entry only in a project's `.claude/settings*.json` can admit an organization-provided server but can't keep one out | Schema | Verified | I |
| `deniedMcpServers` | A project-only entry doesn't apply to organization-provided servers. The nested `serverUrl` also adds query and trailing-slash matching (not in the manifest; see 5b) | Schema | Verified | I |
| `attributionProject` | Behind a Claude apps gateway that reports usage by group, it names a group (for example "payments") | Schema | Verified | I |
| `attributionProjectPolicy.default` | Same group-name note | Schema | Verified | I |
| `availableModels` | A gateway-route entry (`route/claude-opus-5`) doesn't allow the plain ID; list both | Schema | Verified | I |
| `fileCheckpointingEnabled` | Adds: "In a session an SDK starts, only an administrator's false applies" (a user or project `false` is ignored under SDK hosts) | Schema | Verified | I (note for SDK hosts that try to turn checkpointing off through user settings) |
| `managedSourcesBehavior` | Adds `allowNestedModelAccessUnderForceLogin` to the keys taken from the highest source only | Schema | Verified | I |
| `prependPlugins` | Managed plugins from a remote marketplace now sort with local managed plugins, after the listed ones | Schema | Verified | I |

### 5b. Second signal: schema changes missing from the manifest diff

The settings manifest records only each key's type and the hash of its top-level description. A full recursive JSON diff of the two schemas found these other differences:

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `hooks` event names | `PreSkillShellCommand` added (33 → 34 events) | `hooks.propertyNames.enum`; CHANGELOG 2.1.332 "Added a `PreSkillShellCommand` hook event…" | Verified | R · Stable for a host that renders hook event names or validates the hook settings it writes; I otherwise |
| `mcp_tool` hook `onFailure` | New `continue\|block`, as command and HTTP hooks already have | `hooks…anyOf[4].properties.onFailure`; CHANGELOG 2.1.328 | Verified | I (A for a host with a hook editor) |
| `autoCompactWindow` maximum | 1000000 → 9007199254740991; `modelSettings.*.autoCompactWindow` "(100000 to 1000000)" → "(at least 100000)" | Schema | Verified | I (matches `--autocompact`) |
| `deniedMcpServers[].serverUrl` | "A pattern with no query also blocks the URL with any query, or with a trailing slash added or… removed" | Schema | Verified | I |
| `additionalMarketplaces` / `extraKnownMarketplaces` `pluginDigests` | The deprecated-field note no longer needs `prependPlugins` / `appendPlugins` for the organization tier | Schema | Verified | I |
| `sandbox.credentials.envVars[].injectHosts` | "A masked AWS secret key that signs requests is the exception: with no list it is never injected" | Schema | Verified | I |

## 6. Environment variables

The manifest has 1007 names in 2.1.326 and 1057 in 2.1.332: 62 added and 12 removed. One addition, `CLAUDE_CODE_EXTRA_`, is a string fragment.

- **Removed (12):** all test fixtures or internal. They are `CLAUDE_CODE_TEST_*` (5), `*_FIXTURE` (2), `CLAUDE_CODE_MOCK_TRIAL`, `CLAUDE_CODE_CCR_SKIP_NEEDLESS_STARTUP_READS`, `CLAUDE_CODE_CONSENT_POINTERLESS`, `CLAUDE_CODE_MCP_SERVE_MEMORY_WALKS_DEADLINE_MS` and `CLAUDE_CODE_SPARE_KEEPS_BOOT_SESSION_ID`. No `HOST_`, `_SDK_` or `DISABLE_` name was removed.
- **Added, host-relevant (18 of the 62):** 8 `CLAUDE_CODE_HOST_*` and 10 `CLAUDE_CODE_DISABLE_*`. No `*_SDK_*` names were added. Nothing was found on the remaining 44, so they are skipped here.

| Item | What the strings show | Verified or Inferred | Class |
| --- | --- | --- | --- |
| `CLAUDE_CODE_HOST_ALLOW_RESETS_DENIAL_STREAK` | In the launch environment, it makes the auto-mode "three or more blocks in a row" prompt a `denial_limit_host_reset` request whose Allow resets the count. That prompt sets `requires_user_interaction: true` | Verified (schema text) | I · Internal (A watchlist for auto-mode hosts) |
| `CLAUDE_CODE_HOST_AUTH_ASK_AT_START` | Part of the host-auth group (`CLAUDE_CODE_HOST_AUTH_ENV_VAR`, `CLAUDE_CODE_SDK_HAS_HOST_AUTH_REFRESH`); it counts like an SDK OAuth-refresh capability | Inferred | I |
| `CLAUDE_CODE_HOST_CHECKED_FOLDER` | Read and deleted at startup for `--cloud` launches; it carries `dev:ino:path` of a folder the host checked | Inferred | I |
| `CLAUDE_CODE_HOST_HYBRID_ORGANIZATION_UUID` | Used only when `CLAUDE_CODE_ENTRYPOINT==="claude-desktop-3p"` | Verified | I |
| `CLAUDE_CODE_HOST_READS_NO_BASH_EDIT_DIFF` | A Desktop-family flag, unset after reading | Inferred | I |
| `CLAUDE_CODE_HOST_SHORT_SCRATCHPAD` | Turns on short scratchpad paths for the `claude-desktop` entrypoint | Verified | I |
| `CLAUDE_CODE_HOST_SHOWS_CONNECTION_NOTICE` | A host-capability flag next to `CLAUDE_CODE_NOTIFICATIONS_HOST` | Inferred | I |
| `CLAUDE_CODE_HOST_STARTED_AHEAD` | A spawn-environment flag next to the bridge-child and spare variables | Inferred | I |
| `CLAUDE_CODE_DISABLE_RESPONSE_COMPRESSION` | Sets `accept-encoding: identity` on API requests. It relates to the CHANGELOG 2.1.332 bullet about gateways that damage compressed responses | Verified (code); changelog link Inferred | I (useful to a host behind a proxy) |
| `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME`, `…_DESKTOP_SHIP`, `…_LAYOUT_CHECK`, `…_POWERSHELL_LIBRARY_LOAD_GUARD`, `…_PROXY_SCHEME_REPAIR`, `…_REDIRECT_CHECK`, `…_REDIRECT_DENY_RECHECK`, `…_SHELL_HEAD_START`, `…_SHIP` | Internal opt-outs; contexts not read | Not read | I |

## 7. Earlier finding (claude-desktop-spec section 9) confirmed

| Item | 2.1.326 | 2.1.332 | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- | --- |
| `system/shell_cwd` | absent (`shell_cwd` 0) | present (`subtype:"shell_cwd"` 0 / 1, `"shell_cwd"` 0 / 7) | zod schema, section 4a | Verified | I (opt-in) |
| `initialize.offersBypassSwitchBack` | absent | present (0 / 10). "Set by a consumer that can show the way back to bypassPermissions… Honored only on the session's first initialize… in the VS Code extension. ABSENCE fails closed" | Schema text | Verified | I · Internal |
| `initialize.keepsBypassHeld` | absent | present (0 / 12). For a launch in another mode, in a conversation that was or may have been switched, the CLI holds bypassPermissions and reports `bypass_auto_switch` (0 / 24). `set_permission_mode` gains `answers_bypass_switch_back` (0 / 8) | Schema text | Verified | I · Internal (A watchlist for hosts that offer bypass mode) |
| `--initialize-fields` | absent | present | Section 2 | Verified | A · Observed |

All four appeared somewhere in 2.1.327–2.1.332. The desktop spec's "2.1.327+" for `shell_cwd` can't be narrowed without the intermediate binaries.

## 8. `initialize.mcpServers` / `mcpServersDelivery`

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `initialize.mcpServers` request field | No change. The description is identical: "…as the stdin form of one --mcp-config item, which keeps server credentials… off the command line. Read only at launch under --await-initialize…" | Text compared in both binaries | Verified | — (the 2.1.326 adoption item stands) |
| `mcp_servers_applied` response field | No change; identical description | `mcp_servers_applied` 14 / 14 | Verified | — |
| `mcpServersDelivery`, `CLAUDE_SDK_MCP_SERVERS_ARGV_DEPRECATED` | Present and unchanged in count | 12 / 12 and 2 / 2 | Verified (presence); SDK-side default not checked (out of scope) | — |

## 9. Extractor issues found (for the process owner)

1. **CLI flag and slash-command descHash** is computed over the raw source literal. Template literals with minified identifiers (`--effort`, `--with`, `/fast`, `/ultraplan`) change on every build. Descriptions moved into a variable (`/stickers`) hash as empty. 5 of the 13 descHash changes are noise. Suggested fix: normalize `${…}` to `${}` before hashing, and flag empty descriptions.
2. **`controlRequestsSent`** only matches an inline `{subtype:"…"}` object literal, so a refactor into a builder function looks like a removal (`elicitation`). Suggested fix: also collect `return{subtype:"x",…}` inside exported builders, or cross-check removals against `subtype:"x"` counts.
3. **Settings manifest** records only top-level type plus description hash. Nested enums, maxima and new sub-properties are invisible (section 5b found 8). Suggested fix: hash each property's full sub-schema, or diff the schema recursively.

## Not determined

- Which release between 2.1.327 and 2.1.332 introduced each item. Only the 2.1.326 and 2.1.332 binaries were read.
- The producer of `system/tunnel_dial_failed`. Only a consumer, in the runner, was found.
- Runtime states of the gating feature flags (`tengu_gentle_sky` for `/access`, `tengu_patient_drawbridge` for `update_queued_message`, `tengu_humming_waterfall` for elicitation cancel). Whether `update_queued_message_v1` actually appears in `system/init.capabilities` wasn't checked in a recording.
- Whether `/teleport`'s "send this session to the cloud" moved elsewhere or was dropped. The old wording is gone (3 / 0).
- Whether the bundled client's new `notePromptDraftActivity` appears in SDK 0.3.332 types (SDK `.d.ts` out of scope).
- Contexts of 9 of the 10 new `CLAUDE_CODE_DISABLE_*` names and of the 44 non-host env names.
- Runtime confirmation that the `elicitation` request is unchanged on the wire (static evidence only; runtime is out of scope).
