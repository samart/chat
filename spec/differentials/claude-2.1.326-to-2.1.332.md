# Claude Code 2.1.326 → 2.1.332: what changed

This document lists everything found to differ between two stable releases of Claude Code:

- **CLI 2.1.326** (2026-11-16) → **2.1.332** (2026-11-24);
- **Agent SDK** 0.3.326 → 0.3.332;
- the **official VS Code extension** 2.1.326 → 2.1.332;

all on macOS arm64. It covers the command line, the stream-json output, the control protocol, the Agent SDK, settings and the extension.

- On 2026-12-09 npm tags 2.1.332 `stable`, 2.1.337 `latest` and 2.1.340 `next`.
- Releases in between: 2.1.327, 328, 329, 330 and 331.

**Verdict: Ready. Nothing a host sends or reads was removed or renamed. Every message shape change is additive except one type change: the JSON-RPC `id` of requests to SDK MCP servers is a number again.**

What needs attention:

1. **Echo the SDK MCP request `id` exactly as received.** It is a number again (`1`, not the string `"800be771:1"` of 2.1.326), and it can reach 1,048,576 or more. A host that switched to string handling for 2.1.326 must accept numbers.
2. **Mark relayed mid-turn text `isSynthetic: true`.** From Opus 4.8 on, in sessions where feature flags aren't fetched (cloud sessions, or telemetry off), messages sent mid-turn count as the user's own unless marked.
3. **TypeScript SDK hosts:** options that can't be serialized are now refused before spawn, hook values must be arrays, a `settings` string that isn't valid JSON throws, and `setPermissionMode()` now resolves with `{ mode }`.
4. **Expect more permission prompts.** What counts as inside a working directory changed (2.1.327), so some paths now ask.
5. **Shell start-up files may run before a command is approved, even if it is then refused** (2.1.327). Set `CLAUDE_CODE_DISABLE_SHELL_HEAD_START=1` if a refusal must mean nothing runs. Left Unclassified for a person to decide.

This is independent analysis of observed behaviour, not an Anthropic document. Items marked *internal* or *observed* are outside the public surface and can change without notice.

## How this was measured

| Signal | 2.1.326 → 2.1.332 |
| --- | --- |
| Integrity | SDK and darwin-arm64 binary tarballs match `npm view … dist.integrity`. The binary's SHA-256 (`5b8214f8…`) equals `platforms["darwin-arm64"].checksum` in the SDK's `manifest.json`. The 2.1.332 VS Code extension (darwin-arm64) bundles the identical binary |
| Manifests | `sdk`, `sdkmjs`, `bin-darwin`, `ext`, `settings-schema` for both versions; each extractor run twice gives identical bytes |
| Surface diffs | SDK types 29, SDK bundle 3, CLI binary 23, extension 3, settings schema 13 entries ([diffs](../../verification/)) |
| Raw diffs (second signal) | `--help`: three reworded flags (`--autocompact`, `--name`, `--restricted`). A full recursive diff of the settings schema found 8 changes the manifest misses. Binary byte searches confirmed or refuted each binary entry |
| Runtime | 36 mock scenarios plus the control-only probe recorded on 2.1.332 and compared with 2.1.326 over the same 36. The CLI's exit codes match per scenario on both versions (0 in 26, 1 in the 10 error and interrupt scenarios). Shapes: additive apart from the SDK MCP `id` type. Sequences: 3 differences, all timing races. The review found that `shape.mjs diff` never compared types; it was fixed, and a like-for-like re-run of 2.1.311 → 2.1.325 → 2.1.326 found no type change that earlier reports had missed |
| Changelogs | CLI 874 bullets (166 `[VSCode]`), SDK 50 bullets. The automatic cross-check matches substrings and is unreliable here; strict counts are under "Changelog coverage" |
| Analysts | Four reports (SDK, CLI binary and settings, VS Code extension, runtime and changelog), spot-checked by the lead. An independent review found two wrong claims, four partly wrong ones and about ten omissions; all are corrected here |

## What to do

| Priority | Change | Action |
| --- | --- | --- |
| Must | SDK MCP JSON-RPC `id` is a number again; can be ≥ 1,048,576 [R] | Echo `id` exactly as received, number or string |
| Must | Mid-turn messages count as the user's (Opus 4.8+) [R] | Set `isSynthetic: true` on mid-turn text the user did not type |
| Must (TypeScript SDK) | Stricter `query()` validation (0.3.327, 0.3.330) [B] | Pass hooks as arrays and only serializable options; pass valid JSON in `settings` |
| Should | Working-directory rules tightened (2.1.327) [U] | Expect more `can_use_tool` requests for paths near the working directory |
| Should | Shell start-up runs before approval (2.1.327) [U] | Decide whether to set `CLAUDE_CODE_DISABLE_SHELL_HEAD_START=1` |
| Should | `set_permission_mode` reply carries the mode in effect [A] | Show `response.mode` when present, not the mode asked for (`manual` means `default`) |
| Should | New `system/informational` warnings: `managed_hooks_not_loaded`, `settings_not_in_effect` [R] | Render as informational rows |
| Should | Headless rewind or fork refused with "commands queued" now also covers a message held after a model change (the fork refusal itself already existed in 2.1.326) [R] | Retry after the queue drains |
| May | `--initialize-fields settings,disallowedTools` with `--await-initialize` [A, observed] | Once the minimum CLI is 2.1.332: send `settings` and `disallowedTools` in `initialize`, off the command line, and check `settings_applied` / `disallowed_tools_applied` |
| May | `PreSkillShellCommand` hook event [A] | Guard shell commands that skills run; `updatedInput` is never applied. Don't write it into settings that CLI 2.1.331 or older will read: they open a dialog at start |
| May | `permissions.workingDirectoriesExclude` setting [A] | Keep chosen folders out of an `--add-dir` tree |
| May | `mcp_call.soft_error_result` (capability `mcp_call_soft_error_result_v1`) [A] | Receive an MCP tool's own error as a success reply with `isError: true` |
| May | `prompt_draft_activity` while the user types [A, observed] | Send it at the first key and about every 10 s; the CLI may get the next request ready |
| May | `result.begun_message_ids` [A] | On an interrupt, match streamed partial bubbles to the result |
| May | `set_prompt_suggestions_paused` when the panel is hidden [A] | Pause prompt suggestions while the chat is not visible, as the official extension now does |
| May | `contextOnly: true` on a PostToolUse hook matcher [A, observed] | Let the next tool call start without waiting for that hook |
| Note (IDE integration) | The extension's terminal IDE server dropped 7 of 12 tools and `diagnostics_changed` [R] | A plugin that mirrors the reference's terminal server should follow the 5-tool set (spec "Editor MCP servers") |

## Command line

**Public flags** (`claude --help`): none added or removed. Three descriptions changed:

| Flag | Before | After |
| --- | --- | --- |
| `--autocompact <auto\|tokens>` | "auto, or 100k–1M tokens" | "auto, or at least 100k tokens": the 1M cap is gone (also in the settings `autoCompactWindow` maximum) |
| `-n, --name <name>` | shown in the prompt box, `/resume` picker and terminal title | also "names a new cloud session" |
| `--restricted` | confines the file tools to the working directories | also "starts no plugin language servers" |

The manifest diff also reports `--effort` and `--with` as changed. Their rendered text is identical; only a minified identifier inside a template literal changed.

**Hidden flags: 5 added**, all *observed*:

| Flag | What it does |
| --- | --- |
| `--initialize-fields <names>` | With `--await-initialize`, read `settings` and/or `disallowedTools` from the `initialize` request instead of `--settings` / `--disallowedTools`; the reply reports `settings_applied` / `disallowed_tools_applied`. "SDK use only". Not combinable with `--bg`, `--background`, `--routine` or `--worktree --tmux` |
| `--hold-repository-while-parked` | "Sent by a host on a spare that names a --project-config-root": holds that checkout's MCP servers, plugins, hooks and credential helpers until the session is claimed |
| `--metadata <key=value>` | Labels a session on a self-hosted runner environment (2.1.328) |
| `--organization-gateway` | `claude auth login`: sign in through the organization's identity provider |
| `--json` | `claude auth logout`: write the result as one JSON line |

**Slash commands.** The `/` menu a host shows comes from `initialize.commands`, so none of these needs host code.

- **Added: `/access`** (view the verification programs your account is in). It is claude.ai-only and behind a feature flag in 2.1.332; the changelog announces it in 2.1.335.
- **MCP skills (beta, 2.1.332):** skills from MCP servers appear as `server:skill`, so command names in `initialize.commands` can contain a colon.
- **Removed: `/loops`.** It was hard-disabled in 2.1.326 (`isEnabled:()=>!1`), so no one could run it; loop management is in `/tasks`.
- **Changed:**
  - `/clear`: loops carry over;
  - `/tasks`: "this session's background work";
  - `/teleport`: "Resume a cloud session here" (the "send this session to the cloud" wording is gone);
  - `/tui`: `default` renamed `classic` (`/tui default` still works);
  - `/status`: wording only.
- **Not real changes:** `/fast` and `/ultraplan` changed only in how the description is stored. `/stickers` likewise, but it also gained an `isEnabled` check, so a modules "disabled" list can turn it off.

**Environment variables** (binary strings): 62 names added (one, `CLAUDE_CODE_EXTRA_`, is a prefix fragment), 12 removed. The removed ones are all test fixtures or internal. Added names a host may care about:

- `CLAUDE_CODE_DISABLE_RESPONSE_COMPRESSION`: sends `accept-encoding: identity`, for gateways that damage compressed responses;
- `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME`: stops `claude -p --resume` from running a tool call a hook deferred;
- eight `CLAUDE_CODE_HOST_*` names. Three are set by the official extension (`READS_NO_BASH_EDIT_DIFF`, `SHOWS_CONNECTION_NOTICE`, `STARTED_AHEAD`), so they are *observed*; the rest are internal.

## stream-json output

All new fields are optional and *internal* (in neither `sdk.d.ts` nor `sdk.mjs`):

| Message | Field | Notes |
| --- | --- | --- |
| `system/init` | `sandbox_enabled` | `false` in every recording. Typed `boolean \| "unknown"`; absent means "no claim", not "off" |
| `system/init` | `served_by_anthropic` | `false` under the mock (the base URL is local). True when model requests go to Anthropic's own API; a host that sends content to Anthropic must still check ZDR, HIPAA and analytics settings |
| `result` (success, `error_during_execution`, `error_max_turns`) | `begun_message_ids` | The main thread's `msg_*` ids that began streaming this turn (subagents excluded); `[]` on API errors; absent on `/compact` and when partial messages are off |
| `system/init.capabilities` | + `withdrawn_tools_v1`, `mcp_call_soft_error_result_v1`, `get_usage_detached_v1` | Feature detection |

**New `system` messages** (CLI → host, *internal*):

- `system/shell_cwd`: the folder a main-thread Bash or PowerShell call left its shell in. Sent only to a host that marks a hook matcher `replacedByFrame: 'shell_cwd'`.
- `system/task_list_statuses`: task statuses the CLI set itself, with no `TaskUpdate` call showing the change. Any host may receive it; a tolerant reader logs it.

**Also:**

- `tool_result_meta[].rewritten_by_plugin` is set when a plugin rewrote a tool result.
- `SDKMessageOrigin.subkind` gains `'external-event'`; treat enums as open.
- The `task_started.prompt` field can be absent on a resumed subagent run; keep the prompt from the earlier `task_started`.

## Control protocol

| Direction | Change |
| --- | --- |
| Host → CLI | `initialize` can carry `offersBypassSwitchBack`, `keepsBypassHeld`, `settings` and `disallowedTools` (the last two only with `--initialize-fields`). Hook matchers can carry `contextOnly` and `replacedByFrame` |
| CLI → host | `initialize` response: `sandbox_enabled`; `settings_applied` / `disallowed_tools_applied` when those fields were sent; capabilities `mcp_call_soft_error_result_v1`, `get_usage_detached_v1` |
| Host → CLI | `set_permission_mode` can carry `answers_bypass_switch_back`; the reply's optional `mode` is now typed (`SDKControlSetPermissionModeResponse`). On the wire the reply was already `{"mode":…}` in 2.1.326 |
| Host → CLI | `mcp_call` gains `soft_error_result` |
| Host → CLI (new, *internal*) | `update_queued_message` (reprioritize a queued message; capability `update_queued_message_v1`), `decide_held_peer_message`, `set_peer_delivery`, `dictate` (VS Code voice dictation), `log_host_events` (host telemetry), `update_cloud_session`, `reload_connectors` |
| CLI → host | `mcp_message` JSON-RPC `id` is a number again |
| CLI → host | `elicitation` unchanged: the binary now builds it in a helper function, which the manifest's pattern misses, so the diff shows a false removal |

`initialize.mcpServers` / `mcp_servers_applied` (added in 2.1.326) are unchanged. The accepted control subtypes, permission modes, hook events in the probe, models and command catalog are unchanged apart from the `sandbox_enabled` key.

## Agent SDK (TypeScript) 0.3.326 → 0.3.332

- **Typed changes (29 entries: 14 additive, 15 neutral type-text changes):**
  - `mcp_call.soft_error_result`;
  - `SDKControlSetPermissionModeResponse`, with `Query.setPermissionMode()` now returning it: a compile-time break for code typed `Promise<void>`;
  - the `PreSkillShellCommand` hook event with `PreSkillShellCommandHookInput` and `…HookSpecificOutput`;
  - startup failure reasons `initialize_fields_not_delivered` and `sideload_flags_disabled`;
  - settings `allowNestedModelAccessUnderForceLogin`, `desktopMcpServersListScope`, `downloadsMirrorUrl`, `permissions.workingDirectoriesExclude`, `mcp_tool` hook `onFailure`;
  - tool output fields on `CronCreate` (`maxAgeMs`, `otherOneShots`; recurring jobs now expire after 30 days, not 7), `Monitor` (`keptInSandboxByCheck`), `ReportFindings` (`severity`) and `Artifact` (`listedKind`).
- **`mcpServersDelivery` is unchanged:** still `@default 'argv'`, still deprecated with the same warning. The 2.1.326 advice to set `'argv'` explicitly stands.
- **New in `sdk.mjs` only (*observed*, all off unless a host sets them):**
  - options `settingsDelivery` and `disallowedToolsDelivery` (`'argv'` default or `'initialize'`, which passes `--initialize-fields` and `--await-initialize` and ends the session if the reply does not confirm);
  - `offersBypassSwitchBack`, `keepsBypassHeld`, `allowedControlRequests`, `hostSpawn`, `onProcessExit`;
  - `Query.notePromptDraftActivity()`, `logHostEvents()` and `dictate()`.
- **Environment:** the SDK now sets `BUN_ENABLE_CRASH_REPORTING=0` for the CLI child unless the host set a crash-report variable.
- **Browser SDK** (`browser-sdk.d.ts`, outside the diff tool): `fetchStream` was removed from the types, but `browser-sdk.js` still honours it at run time; `processing_at` was added (0.3.331).
- **Also typed:** `ResolveSettingsOptions.registryPolicyFingerprint` (@alpha) and `ResolvedSettings.registryPolicyDifferedFromFingerprint` (Windows registry policy re-read every 6 hours, 0.3.328); `remoteControlMetaKeys` in SDK MCP server config.
- **Behaviour, TypeScript SDK only:**
  - a `createSdkMcpServer()` server inside an agent's `mcpServers` is now ignored with a warning (0.3.327);
  - with `onFailure: "block"` hooks, `query()` ends with an error when a session was already running without them;
  - `prewarm` / `claim`: without `projectConfigRoot`, every claim is refused when the folder's project or local settings set `env`, `model`, `fallbackModel` or `permissions.defaultMode`, or `.claude/agents` supplies the main agent (not in either changelog).

## Settings

**Added:**

| Key | What it does |
| --- | --- |
| `permissions.workingDirectoriesExclude` | Absolute paths treated as outside every working directory; read only from `--settings` and settings the host sends. Allows nothing by itself and does not affect the sandbox |
| `allowNestedModelAccessUnderForceLogin` | Self-hosted runners: lets a nested `claude` use the runner's model access under a forced login (admin sources only) |
| `desktopMcpServersListScope` | Claude Desktop only: where managed MCP allow and deny lists apply in the app |
| `downloadsMirrorUrl` | Managed-only mirror for installs and updates (Claude for Government) |

**Changed:**

- **Missed by the manifest diff,** found by the recursive schema diff: the `PreSkillShellCommand` hook event (33 → 34), `mcp_tool` hook `onFailure`, `autoCompactWindow` losing its 1,000,000 maximum, and URL query matching in `deniedMcpServers[].serverUrl`.
- **Also missed by the manifest diff** (descriptions): `pluginDigests` (two places), `modelSettings.*.autoCompactWindow`, `sandbox.credentials.envVars[].injectHosts`. In all, the recursive diff finds 9 paths the manifest misses.
- **Description changes** (9 keys):
  - organization-provided MCP servers can be denied by users but not kept out by project settings;
  - gateway attribution groups;
  - `fileCheckpointingEnabled`: only an administrator's `false` applies in an SDK session.

## Official VS Code extension 2.1.326 → 2.1.332

**Bundled SDK:** 0.3.332. The extension bundles the same CLI binary as npm.

**Control requests the extension sends.** `request({subtype:…})` literals go from 55 to 56; counting every call path, distinct outgoing subtypes go from 55 to 58:

- **`prompt_draft_activity`** (new) is sent while the person types: at the first key, then at most every 10 s, only when the session is idle and the text is not a slash command being typed. It has no payload, errors are ignored, and it is never sent in the confined mode below. The 2.1.326 report filed this subtype as a cloud-only non-goal. Because the official UI now uses it, it moves to Adoption.
- **`set_prompt_suggestions_paused`** is now used. It sends `paused: true` when the panel is hidden and `false` when it is shown. The manifest diff misses this because the literal already existed.
- **`dictate`** (speech-to-text through the CLI) and **`log_host_events`** (the extension's own telemetry, relayed through the CLI) are new, each behind a feature gate.

**`query()` options:**

| Option | Change |
| --- | --- |
| `settings` | New. Flag settings (`deniedMcpServers` for servers switched off in an untrusted start; `permissions.defaultMode` when launching in bypass mode with a different new-chat mode). Sent as `--settings`, because the SDK's `settingsDelivery` defaults to argv |
| `offersBypassSwitchBack`, `keepsBypassHeld` | New. The bypass switch-back flow: the `initialize` response's `bypass_auto_switch` block, plus `answers_bypass_switch_back` on `set_permission_mode`. The CLI honours them only for the VS Code extension |
| `hooks.PostToolUse` | The diagnostics hook matcher gains `contextOnly: true`, so the next tool call need not wait for the diagnostics answer |
| `onProcessExit`, `initializeTimeoutMs`, `hostSpawn`, `allowedControlRequests` | New, used only in a "confined" mode. That mode is set by macOS managed preferences (`claudeBinaryPath`, `claudeBinaryArgs`), which run an administrator's program with `--claude-version 2.1.332 --`, a filtered environment, and only `auto` and `plan` modes |
| `workspaceTrust` | Removed from the options after the CLI reports `workspace_trust_recorded`, so a restart does not attest again |
| `settingSources`, `thinking`, `extraArgs`, `supportedDialogKinds` (4 kinds), `promptSuggestions`, `mcpServersDelivery` (still unset) | Unchanged |

**Environment set for the CLI:**

- **On every spawn:** `CLAUDE_CODE_HOST_READS_NO_BASH_EDIT_DIFF=1` and `BUN_ENABLE_CRASH_REPORTING=0`.
- **Chat launches:** `CLAUDE_CODE_HOST_SHOWS_CONNECTION_NOTICE=1`; on pre-started launches also `CLAUDE_CODE_HOST_STARTED_AHEAD=1`.
- **Deleted from the inherited environment:** `ELECTRON_RUN_AS_NODE` and `VSCODE_CWD`.
- **Untrusted folders:** sign-in-only launches now start outside the folder, in the extension's `untrusted-start` storage folder, with `PWD` set.

**Terminal IDE server (WebSocket): 12 → 5 tools.**

- Kept: `openDiff`, `getDiagnostics`, `close_tab`, `closeAllDiffTabs`, `executeCode`.
- Removed: `openFile`, `getOpenEditors`, `getWorkspaceFolders`, `getCurrentSelection`, `getLatestSelection`, `checkDocumentDirty`, `saveDocument`.
- The `diagnostics_changed` notification is gone.
- The lockfile, port range, auth header and `CLAUDE_CODE_SSE_PORT` are unchanged.
- The in-process `claude-vscode` server still has only `getDiagnostics`.

**Webview:**

- **New renderers:**
  - `system/peer_message_hold` (a held message from another session);
  - `advisor` tool results ("Advisor has reviewed the conversation");
  - `system/notification` for one key.
- **New UI:** bypass switch-back and auto-mode setup, dictation, a workspace-trust line.
- **CLI → host subtype tests in `extension.js`:** unchanged (43).

**`package.json`:**

- **Settings 24 → 28:** + `claudeCode.contextUsageThreshold` (show the context indicator above N%, default 50), `escapeStopsClaude`, `pinPrompt`, `showFixActions`.
- **Commands 30 → 34:** + resolve merge conflicts, add to chat, fix test failure, add notebook cell to chat. There are new menus in the Explorer, source control, testing and notebooks.
- **Unchanged:** `engines`, activation events and keybindings.

## Runtime behaviour

**Shapes over the 36 common scenarios plus the probe: additive, except one type change.** The probe's `mcp_message` request `id` (and the echoed `mcp_response.id`) changed from string to number.

- The new fields above, plus `get_settings.served_settings_state`, which the probe shows as `"ineligible"` under an API key.
- `tool_result_meta` looked "always present" in 2.1.332 only because of a race. Keep treating it as optional.

**Sequences: 3 differences, all timing.**

- In `subagent_bg_interrupt` and `subagent_bg_interrupt_affordance`, a subagent's roughly 270 ms Bash result and the main thread's 150 ms text deltas swapped order by a few milliseconds.
- In `subagent_stop_bg`, the harness's `stop_task`, about 265 ms after the child's hook reply, arrived 20 ms after Bash finished in 2.1.332 and before it finished in 2.1.326. The 2.1.326 report already called this scenario a race; the harness should fix the ordering.

**Content:**

- `compact_boundary` post-compaction tokens 2,492 → 2,511.
- `get_context_usage` system-prompt bucket 10,000 → 11,000 tokens.
- Two command descriptions changed (`/code-review`, `/clear`).
- Error results, `api_error_type`, task notifications, permission suggestions and interrupt texts are unchanged.

## Ignorable for most hosts

- Internal host → CLI requests for cloud sessions, peer messages, dictation, telemetry and connectors.
- Hidden flags for spares, self-hosted runners and `auth`.
- `/access`; `/loops` (never enabled).
- 62 added and 12 removed environment-variable names.
- Settings for Claude Desktop, self-hosted runners and the government mirror.
- Description-only flag, slash-command and setting changes.

## Changelog coverage

The automatic cross-check reports 16 of 23 CLI-binary entries and 10 of 29 SDK entries explained, but it matches substrings and is wrong in both directions (for example `loops` matches "`/loop`'s"). Counted by hand:

- **CLI binary:** 4 of 23 entries explained and 1 partly; 6 are extractor or minifier artifacts, 1 is cosmetic, and 12 are real but silent. The silent ones:
  - `--initialize-fields` and the other hidden flags;
  - the `--autocompact`, `--name` and `--restricted` wording;
  - `/access` (announced only in 2.1.335);
  - the `/loops` removal;
  - `prompt_draft_activity`;
  - the ten new wire subtypes.
- **SDK:** 17 of 29 explained, 2 partly, 3 only by the CLI changelog, 7 silent: `soft_error_result`, the `Artifact` and `Monitor` output fields, the three runner, Desktop and mirror settings, and `SDKMessageOrigin.subkind`.
- The 12th silent CLI item is `/clear` ("loops carry over").
- **Not announced at all:** the new `system/init` and `result` fields and the new capabilities. The observed SDK options are announced only in part.
- **Behaviour changes announced only in Fixed or Improved bullets** that a host should know:
  - `claude -p` exits 1 on a full disk (2.1.330);
  - Edit and Write results report a `canUseTool` `updatedInput` change (0.3.331);
  - `rewindFiles` is refused under a managed `fileCheckpointingEnabled: false` (0.3.331);
  - a keychain save error is now `invalid_request` with `api_error_status: null` (0.3.329);
  - `--model default` falls back to an older model instead of stopping (2.1.332);
  - `fast_mode_state` now describes the session's model (0.3.330);
  - `claude --teleport -p` exits 1 until the branch is switched (2.1.330), and `claude auth login` exits 1 when the login can't be saved (2.1.332);
  - SDK and Desktop sessions on third-party providers, or with telemetry or feature flags off, end the turn when closed with a question open (2.1.328);
  - with `CLAUDE_CODE_FORK_SUBAGENT=0`, subagents wait for their own subagents, and `claude -p` caps background waits at 10 minutes (`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS`, 2.1.328);
  - a `deniedMcpServers` name entry now hides only the named claude.ai connector, not others at its URL (2.1.330);
  - `task_notification.output_file` now also names a foreground subagent's output file (0.3.331);
  - the queued-message count on `result` now includes sends held back in hosted remote sessions.

## Not determined

- Which release between 2.1.327 and 2.1.331 introduced each item; only 2.1.326 and 2.1.332 were read.
- `PreSkillShellCommand` at runtime: the probe does not call `get_hooks_listing`.
- `served_by_anthropic` and `sandbox_enabled` in a real first-party session or with the sandbox on; both were `false` under the mock.
- The meaning of `withdrawn_tools_v1`, `get_usage_detached_v1`, `offersBypassSwitchBack`, `keepsBypassHeld`, `contextOnly` and `replacedByFrame` beyond their schema text.
- The producer of `system/tunnel_dial_failed`.
- Run-to-run determinism for 2.1.332: there is one recording per version.

## Evidence

- Analyst reports in [research/claude-code/](../../research/claude-code/):
  - [CLI binary and settings](../../research/claude-code/analysis-2.1.326-2.1.332-cli.md)
  - [Agent SDK](../../research/claude-code/analysis-2.1.326-2.1.332-sdk.md)
  - [VS Code extension](../../research/claude-code/analysis-2.1.326-2.1.332-extension.md)
  - [runtime and changelog](../../research/claude-code/analysis-2.1.326-2.1.332-runtime-changelog.md)
- Diffs:
  - [diff-sdk-326-332.md](../../verification/diff-sdk-326-332.md)
  - [diff-sdkmjs-326-332.md](../../verification/diff-sdkmjs-326-332.md)
  - [diff-bin-326-332.md](../../verification/diff-bin-326-332.md)
  - [diff-ext-326-332.md](../../verification/diff-ext-326-332.md)
  - [diff-settings-326-332.md](../../verification/diff-settings-326-332.md)
- Changelog cross-checks:
  - [changelog-cli-326-332.json](../../verification/changelog-cli-326-332.json)
  - [changelog-sdk-326-332.json](../../verification/changelog-sdk-326-332.json)
- Recordings:
  - [verification/runs/v2.1.326/](../../verification/runs/v2.1.326/)
  - [verification/runs/v2.1.332/](../../verification/runs/v2.1.332/)
- Manifests: [verification/manifests/](../../verification/manifests/) `*-2.1.332`, `*-0.3.332`
