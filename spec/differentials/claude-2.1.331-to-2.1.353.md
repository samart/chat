# Claude Code 2.1.331 → 2.1.353: what changed

This document lists what was found to differ between these versions, on macOS arm64:

- **CLI 2.1.331** (2026-11-23) → **2.1.353** (2026-12-18);
- **Agent SDK** 0.3.331 → 0.3.353;
- the **official VS Code extension** 2.1.331 → 2.1.353.

Neither version is a stable release. On 2026-12-22 npm tags CLI 2.1.352 `stable` and 2.1.356 `latest` and `next`. CLI versions published in between: 2.1.332–337, 339–341 and 345–352. Items marked "since 2.1.332" were already covered by [2.1.326 → 2.1.332](claude-2.1.326-to-2.1.332.md).

**Verdict: Ready, with required host changes.** No stream-json message or control request was removed or renamed; the TypeScript types lost one alpha option, one tool-output field and four tool types. Several behaviours changed in ways that break a host that ignores them, and each has a documented workaround.

What needs attention:

1. **More Bash commands ask for permission.** Read-only and accept-edits commands containing `$`, brackets, comments, assignments, newlines or non-ASCII letters now go to the host (2.1.347). So does every `mv` in accept-edits mode (2.1.340). With `dontAsk` or no handler they are denied.
2. **A run can end with `is_error: true` and exit code 1 although Claude finished its reply**, because an action was refused when auto mode could not check it (2.1.337).
3. **A permission request can arrive after the turn has ended** (`non_blocking`, probably from 2.1.347). Accept it while idle.
4. **Resuming a session that belongs to another account stops the process** (2.1.341, widened in 2.1.348, rolling out).
5. **Auto-compact now starts near 400K tokens, not 1M, on most 1M models** (2.1.334, rolling out). A context meter based on the old window reads too low.
6. **TypeScript SDK hosts that start their own CLI:** `mcpServersDelivery` now defaults to `'initialize'` (0.3.333), which needs CLI 2.1.326 or newer.
7. **Hosts that set `CLAUDE_CONFIG_DIR`, or use `ANTHROPIC_AUTH_TOKEN` with a custom base URL,** must check the two environment changes under "Command line".

This is independent analysis of observed behaviour, not an Anthropic document. Items marked *internal* or *observed* are outside the public surface and can change without notice.

## Is 2.1.353 a good version to support?

Yes, but several bugs that affect hosts are fixed only in 2.1.354.

- **Better than 2.1.331:** `result` no longer holds only the last text block of the final reply, or nothing when the reply ended in thinking (fixed in 0.3.352) or switched to a fallback model (fixed in 2.1.353).
- **Better than 2.1.352 (npm `stable`):** 2.1.353 fixes an invalid managed `sandbox` value blocking all sites on macOS (broken in 352), and subagents starting in an empty folder after a rename (broken in 348).
- **Guard against:** `--json-schema` can report success when the content filter stopped the reply. This is new in 353 and fixed in 354. Validate structured output yourself.
- **Don't build on:** `SubagentStop` hooks that block structured output. Added in 353, reverted in 354.
- **Also fixed only in 354:**
  - `claude -p` and `query()` can end before a background subagent reports, which loses its answer.
  - `claude -p` can exit 1 with "No messages returned from query" when a usage-limit update follows the result. Trust a `result` you have already received over the exit code.
  - `--json-schema` returns no structured output when `--agent` names an agent with a `tools` list.
  - Updates through npm fail on Linux and macOS when the home folder's path has a backslash (new in 353).
- **Before moving to 354 or later:** Opus 5.6 and Sonnet 5.6 become the defaults on most plans and providers. The new default Opus requires data retention unless the organization is confirmed for zero data retention. Set `ANTHROPIC_DEFAULT_OPUS_MODEL` and `ANTHROPIC_DEFAULT_SONNET_MODEL` to hold the models.

## How this was measured

| Signal | 2.1.331 → 2.1.353 |
| --- | --- |
| Integrity | SDK and darwin-arm64 binary tarballs match npm for both versions. Each binary's SHA-256 (331 `4874591d…`, 353 `c4b5965d…`) equals the checksum in the SDK's `manifest.json`, and each VS Code extension bundles the identical binary |
| Manifests | `sdk`, `sdkmjs`, `bin-darwin`, `ext`, `settings-schema` for both versions; each extractor run twice gives identical output |
| Surface diffs | SDK types 81, SDK bundle 4, CLI binary 22, extension 4, settings schema 51 entries |
| Limit on the binary diff | From 2.1.339 the binary holds no readable JavaScript (see "Binary packaging"). The 353 manifest was built by [extract-bundle-pool.py](../../tools/extract-bundle-pool.py), which tests whether a name is present. It can't show how a name is used |
| Help pages | 52 pages for 331, 53 for 353, compared directly |
| Runtime | 38 mock scenarios and the probe on both versions. Exit codes match for every scenario (0 in 28, 1 in the 10 error, limit and interrupt scenarios) and stderr is empty in all |
| Changelogs | CLI: 18 releases, 2,155 bullets, 474 of them `[VSCode]`. SDK: 22 releases, 159 bullets |
| Analysts | Five reports (SDK, command line, VS Code extension, recordings, changelogs), spot-checked by the lead. An independent review of the draft found 11 wrong or overstated claims and 10 omissions; all are corrected here |

## What to do

| Priority | Change | Action |
| --- | --- | --- |
| Must | More Bash commands reach `can_use_tool` (2.1.340, 2.1.347) [B] | Always answer `can_use_tool`. For unattended runs add allow rules such as `Bash(mv *)`. `Bash(rm *)` and `Bash(sed *)` no longer cover those commands when `xargs` runs them |
| Must | `is_error: true` and exit 1 when auto mode could not check an action (2.1.337) [B] | Look for `permission_denials[].auto_mode_unchecked` before showing a failure. Show the reply, and say which actions were refused because they couldn't be checked. Opt out with `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR=1` |
| Must | Resume stops for another account's or API key's session (2.1.341, 2.1.348) [B] | Treat an early exit on resume as possibly this. Ask the person, then restart with `--allow-account-switch` (same session) or `--fork-session` (a copy) |
| Must (if set) | `CLAUDE_CONFIG_DIR` stops `~/.claude` instructions from loading (2.1.347) [B] | Import `@~/.claude/CLAUDE.md` from the custom folder's `CLAUDE.md`, and link its `rules` folder |
| Must (if used) | With `ANTHROPIC_AUTH_TOKEN` and a custom `ANTHROPIC_BASE_URL`, `x-api-key` is no longer set from the token (2.1.353) [B] | If the proxy answers 401, set `ANTHROPIC_API_KEY`, `apiKeyHelper` or a custom header |
| Must (TypeScript SDK) | `mcpServersDelivery` defaults to `'initialize'` (0.3.333) [B] | With a CLI older than 2.1.326, set `'argv'`. A wrapper that reads `--mcp-config` no longer sees the servers |
| Must | `can_use_tool.non_blocking` [R] | Accept permission requests while no turn is running, and leave the message box usable |
| Must (if you set `askWhenAutoModeCannotCheck`) | `can_use_tool.auto_mode_unchecked` [R]. That option is its only documented trigger | Show it to a person. Never approve it automatically, and hide "Always allow": permission updates sent with the answer are dropped |
| Must | Auto-compact near 400K (2.1.334) [R] | When `get_context_usage` has `autoWindowAhead`, use it as the window size (see "Control protocol") |
| Must | New enum values [R] | Set `CLAUDE_CODE_STARTUP_FAILURE_RESULTS=1`; without it, of the four new startup failure reasons only `org_signin_ended` is written. Add text for them and for the two new terminal reasons, with a default for unknown values |
| Should | SDK sessions end background commands, monitors and wakeups once the host is gone, and stream-json carries more `keep_alive` lines (2.1.333) [R] | Keep stdin open while background work matters, and ignore `keep_alive`. `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` opts out |
| Should | Tool calls written after `AskUserQuestion` in the same reply are skipped once it is answered (2.1.345) [R] | Expect a "skipped" result for them |
| Should | `init.plugin_errors` also lists managed plugins that weren't installed (0.3.341) [R] | Don't treat every entry as a failed start |
| Should (behind a proxy) | Some subscription requests use paths under `/v1/messages/` (2.1.352) [R] | Match the `/v1/messages` prefix in proxy rules |
| Should | Plan refused when passed only in the tool input (2.1.352) [R] | Draw the plan card from `can_use_tool`, never from the `ExitPlanMode` tool call. The error is a retry, not a rejection by the person |
| Should | `initialize` reply `resumes_deferred_tool` [R] | If the host uses `PreToolUse` hooks that defer, keep stdin open until that turn's `result` |
| Should | Concurrent subagents limit 20 → 64 (32 with 4 GB of memory or less, 2.1.349) [R] | Set `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` to cap cost |
| Should | `lockedEffortLevel` in managed settings (2.1.340) [R] | The effort picker may have no effect: show the level in force |
| Should | Interrupted text: `message_stop` now comes before the interrupt notice (0.3.348) [R] | Close the turn on `result`, not on either of these |
| Should | Binaries need a stack limit of at least 540 KB and ignore most `BUN_OPTIONS` (2.1.339) [B in constrained containers] | Check `ulimit -s`. Linux may fail to start with `vm.overcommit_memory=2` |
| May | `settingsDelivery: 'initialize'` (0.3.345) [A] | Keeps settings off the command line. Leaving the option unset is deprecated, so set it explicitly |
| May | Queued-message controls: `command_lifecycle` with `lifecycle_idle_v1`, `interrupt.send_now` with `interrupt_send_now_v1` [A, observed] | Offer Edit, Remove and Send now on queued messages |
| May | `tool_result_meta[]` (`remedy`, `call_ended`, refusal fields) [A, internal] | Label stopped, refused and failed calls without matching error text |
| May | `work_in_flight` in the `initialize` reply [A, internal] | Decide whether a process is safe to close. Absent means unknown |
| May | `askWhenAutoModeCannotCheck` (0.3.339) [A] | Set it only if a person answers. Where the safety check isn't available, actions then come to the host. They are still refused when the check fails or times out |
| May | `task_notification.duration_ms`, `tool_progress.description`, `api_retry.usage_limit` [A] | Show them in the matching rows |
| May | `commands[].menuDescription` [A, internal] | Shorter text for the `/` menu |
| May | `Interrupt` hook event (2.1.335); `UserPromptSubmit.attachments` (2.1.348) [A] | Use where the host installs hooks |

## Command line

**Public flags.** One added, none removed from `claude --help`:

- **Added:** `--allow-account-switch`: "When resuming, let your current sign-in continue a session that was started with another account or an API key (only works with --print)".
- **Removed hidden options of `claude mcp` (2.1.352):** `--xaa`, `--issuer` and `--id-token`, all part of the experimental XAA sign-in for MCP servers. `claude mcp xaa`, `oauth.xaa` and `CLAUDE_CODE_ENABLE_XAA` went too. These servers now use normal OAuth sign-in.
- **`--strict-mcp-config`** now says "Only use built-in MCP servers and those from --mcp-config". The changelog doesn't mention it, and the recordings show the same `mcp_servers` list on both versions, so this may only describe existing behaviour. Don't assume the flag excludes built-in servers.
- **`--allowedTools` and `--tools`** stop the launch on some lists given as several values (2.1.333, partly fixed in 2.1.337). Pass one comma-separated value.

**Subcommands:**

| Command | Change |
| --- | --- |
| `claude accept-program [path]` | New, not in the changelog. Lets Claude Code run a moved or newly installed program such as git or bwrap |
| `claude mcp list`, `claude mcp get` | In an untrusted folder, stdio servers are not started and show "Not checked" (not in the changelog) |
| `claude mcp get` | Secret headers and environment values print as `[REDACTED]` (2.1.346) |
| `claude mcp add --web` | Now in the help: adds the server as a claude.ai connector (hidden in 2.1.331) |
| `claude gateway --check` | New: validates a gateway config file and exits (2.1.334) |

**Exit codes:** `claude -p` with text or JSON output now exits 1 when a skill or command can't build its prompt (2.1.346).

**Hidden flags** (*observed*). The manifest lists 12. The useful one is `--args-from-env`: the SDK can pass the argument list in `CLAUDE_CODE_ARGS_FROM_ENV`, which keeps it out of the process list. It is tied to an SDK option that is missing from `sdk.d.ts`. The rest are for self-hosted runners, remote control and the extension, or are not command-line flags at all: `--include-nits` and `--include-pre-existing` belong to `/code-review`, and `--commit-format-refused` and `--magic-file` appear to be internal strings.

**Slash commands.** The headless list has the same 44 names, in a new order.

- Removed: `/design-login`, `/design consent`, `/design revoke` (2.1.349).
- Renamed: `/release-notes` is now `/changelog`; the old name still works (2.1.345).
- Unclear: `/daemon`'s description is gone from the binary and the changelog says nothing.

**Environment variables.** The manifest lists 147 confirmed new names and 32 gone; most are internal. The ones a host may need:

| Variable | Effect | Since |
| --- | --- | --- |
| `CLAUDE_CONFIG_DIR` | When set, `~/.claude` instructions no longer load (breaking) | 2.1.347 |
| `ANTHROPIC_AUTH_TOKEN` | No longer also sent as `x-api-key` to a custom base URL | 2.1.353 |
| `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR` | Turns off the "unchecked action" error result | 2.1.337 |
| `CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG` | Turns off the account check on resume | 2.1.339 in the terminal, 2.1.341 for `claude -p` |
| `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` | Overrides the new default of 64 | default changed in 2.1.349 |
| `CLAUDE_CODE_WEB_SEARCH_MODEL` | Model that runs web searches | 2.1.349 |
| `CLAUDE_CODE_RESTORE_CONFIG_FROM_BACKUP` | `claude -p` restores a damaged `~/.claude.json` | 2.1.348 |

**TLS (breaking, 2.1.347):** certificates that aren't marked as a certificate authority, or are limited to another use, are refused as trusted roots or intermediates.

### Binary packaging

From 2.1.339 the binaries are "compiled ahead of time". This was checked on the 353 packages for macOS arm64, Linux x64 and arm64, and Windows x64.

- The strings are still in the file but run together, so flags, commands and settings can't be read out of it reliably.
- A tool that reads the binary should use the help pages, `sdk.d.ts`, the `initialize` reply and the bundled JavaScript of the SDK and extension.
- The binaries ignore `BUN_INSPECT` and most `BUN_OPTIONS`.

## stream-json output

**Public (`sdk.d.ts`), all additive:**

| Message | Change |
| --- | --- |
| `result` | `permission_denials[].auto_mode_unchecked`: `no_check_in_session`, `no_verdict` or `nobody_to_ask` |
| `result` | `terminal_reason` gains `conversation_ended` and `five_hour_line_reached` |
| `result` | `startup_failure_reason` gains `resume_target_not_found`, `consumer_terms_review_in_terminal`, `consumer_terms_accept_on_web` and `org_signin_ended`. For `org_signin_ended`, don't sign the person out before offering sign-in: that deletes their other logins |
| `system/task_notification` | `duration_ms`; `task_type`; `reason` gains `unfinished_at_resume` (a resumed process closed a task that had no recorded end) |
| `system/api_retry` | `usage_limit {rate_limit_type?, resets_at}`, sent while unattended retry mode waits |
| `tool_progress` | `description` |

**Seen in recordings, not in `sdk.d.ts`** (*internal*; ignore them if absent):

| Field | Meaning |
| --- | --- |
| `written_at` | Event time, on `system/*`, `result` and `command_lifecycle` messages that have no `timestamp` |
| `tool_result_meta[]`: `remedy`, `call_ended`, `stop_kind`, `parts`, `write_kind` | Structured detail about a tool result. `call_ended` is `stopped_before_run`, `stopped_during_run` or `task_stopped` |
| `task_notification.failure`, `report_message_uuids` | Why a subagent failed; which child messages its report repeats |
| `result.tool_calls` | Counts of refused and not-refused calls; seen only after a denial |
| `command_lifecycle.idle` | No `result` is owed. The binary's own text says not to rely on it for an interrupt with `cancel_queued` |
| `api_error_params`, `local_command_run` | Detail behind API errors and slash-command output |
| `init.capabilities` | 11 added, including `lifecycle_idle_v1` and the `rewind_*` set. `silent_resend_files_v1` is gone |
| `init.plugins` | Three more `cc-plugin-*@builtin` entries. Hide built-in ones from a user-facing list |

`claude -p --output-format json` can carry `earlier_results` when background work starts another turn (2.1.353 changelog). It was not recorded.

## Control protocol

**CLI → host, `can_use_tool`:**

- `non_blocking` and `auto_mode_unchecked` are public and need handling (see "What to do").
- `auto_mode_offered: true` appears on `ExitPlanMode` requests in 353 (*internal*). By its name, auto mode can be offered as the next mode; that is inferred.
- `sdk.mjs` also forwards 13 undocumented fields, such as `prompt_question`, `no_sandbox`, `protected_file` and `tool_warning`. The extension shows some of them. Tolerate them.
- `hook_callback` and `mcp_message` requests carry `flush: true` beside `request_id`. No documentation was found. Tolerate it.

**Host → CLI, `initialize`:**

| Field | Notes |
| --- | --- |
| `askWhenAutoModeCannotCheck` | Where auto mode's safety check isn't available, actions come to the host. Still refused when the check fails or times out |
| `settings`, answered by `settings_applied` | Needs `--await-initialize --initialize-fields=settings` at launch. Send no prompt until `settings_applied` is `true`; without the flags the field does nothing. Public since 0.3.345, needs CLI 2.1.327 or newer, and already in the 0.3.331 SDK bundle |

**`initialize` reply:** `resumes_deferred_tool` and `settings_applied` (public); `work_in_flight`, `host_worded_asks`, `host_worded_ask_rules` and more `commands[]` fields (*internal*).

**`get_context_usage`: the context meter.** In the 353 recording the reply still says `rawMaxTokens: 1000000`, `autoCompactThreshold: 967000` and `percentage: 2`, but adds `autoWindowAhead: 400000`. The official extension then uses `autoWindowAhead` as the window, recomputes the percentage as `totalTokens / autoWindowAhead`, and shrinks the free segment. Do the same when the field is present. To keep a larger window, set `autoCompactWindow` under `modelSettings`.

**Other replies:** `get_task_output` returns `task_id`; `set_permission_mode` returns `mode` (typed since 0.3.332); `get_usage` rate limits gain `utilization_precise`; `list_permission_rules` accepts `liveReply`.

**New subtypes.** None is typed in `sdk.d.ts`, so don't depend on them:

- already in the 331 CLI, now in the SDK bundle: `update_queued_message`, `end_session`;
- since 2.1.332: `decide_held_peer_message`, `set_peer_delivery`;
- newer: `ask_remote_control`, `get_spend_tags`, `set_spend_tags`, `report_under_notice`.

`subagent_file_changes`, `ui_view` and `quick_reply` are also new strings in the binary. `ui_view` needs an SDK UI host; the other two were not studied.

## Agent SDK (TypeScript) 0.3.331 → 0.3.353

**Behaviour changes:**

- `mcpServersDelivery` default: `'argv'` → `'initialize'` (0.3.333, breaking).
- `settingsDelivery` is new. Unset still means `'argv'` but is deprecated, and a future release will switch the default (0.3.345).
- The SDK ignores a last output line that has no newline. A custom `spawnClaudeCodeProcess` must end every line with one (0.3.347).
- A prompt stream that yields a control message throws a `TypeError` (0.3.346).
- `setPermissionMode()` resolves with `{ mode }` (since 0.3.332).
- Passing `assistant` or `compact_boundary` messages in a prompt stream is deprecated: it warns now and will be refused later. Use `resume` (0.3.345).
- The peer dependency `@modelcontextprotocol/sdk` (v1) is deprecated. A later 0.3.x release replaces it with `@modelcontextprotocol/server` v2. If the app imports v1, add it to the app's own dependencies now (0.3.340).

**Types:**

- Removed: `ClaudeDesignInput` and `ClaudeDesignOutput` (0.3.339), and `SendFeedbackInput` and `SendFeedbackOutput` (0.3.347). The features they described are gone.
- Also removed: `ResolveSettingsOptions.registryPolicyFingerprint` (alpha, Windows; `readRegistryPolicy` is new in its place) and `local_file` on one branch of `ProjectsOutput`. Neither changelog mentions them.
- Added: `Interrupt` (0.3.335) and `PreSkillShellCommand` (since 0.3.332) hook events; `model` and `context_window` on hook input (0.3.345); `PermissionDecisionClassification` value `config` (0.3.336); `allowed_domains` on the Bash and Monitor inputs.

## Settings

The schema has 20 keys added, none removed and 31 changed, mostly in wording.

| Key | What it does | Class |
| --- | --- | --- |
| `sandbox.credentials.preset` | The default, `standard`, stops sandboxed commands reading SSH, cloud and similar logins (2.1.341). `none` restores access | R for sandbox users |
| `lockedEffortLevel` | Managed only: applies instead of `/effort`, `--effort` and the environment variable. A lower `maxEffortLevel` still applies | R |
| `customHeadersHelper` | A command that prints request headers as JSON | A for gateway users |
| `modelPricing` | Separate 5-minute and 1-hour cache-write prices; affects the reported cost | I |
| `pluginRedirects`, `inferenceIdpOidc`, `permissions.webFetchAllowRulesSkipAsk` | Managed only | I |
| `sandbox.limits`, `sandbox.filesystem.{allow,deny}`, `sandbox.network.*` | Finer sandbox rules, partly macOS only | I |

**Changed behaviour:**

- In auto mode, `sandbox.autoAllowBashIfSandboxed` no longer approves sandboxed commands (2.1.345).
- Invalid managed `sandbox` values are no longer ignored: they can restrict commands or stop startup (breaking, 2.1.345). `claude doctor` lists most of them.
- On Linux the sandbox starts the system's `bwrap` and `socat`, whatever comes first on `PATH` (breaking, 2.1.346).
- `git status`, `git diff` and `git log` ask first when only a folder inside the repository is trusted (2.1.349).
- A sandboxed command to a site that isn't allowed yet fails at once, and the question comes after the turn (2.1.349).
- `disableAllHooks` in user settings wins over a project's `settings.json`, but not over `settings.local.json` (2.1.353).

## Official VS Code extension 2.1.331 → 2.1.353

**What it does that a host may copy:**

- **Queued messages:** Edit, Remove and Send now, driven by `command_lifecycle`. It uses `cancel_async_message`, and `interrupt` with `send_now` and `message_uuid`. The reply `nothing_waiting` means it was too late.
- **Permission cards:** they no longer take the keyboard from the message box (2.1.341), and accidental approval by Enter or a digit was fixed (2.1.345 to 2.1.349). For a call that would run outside the sandbox, the card hides `dangerouslyDisableSandbox` and adds it back to `updatedInput` on allow.
- **MCP questions:** it now answers elicitations (`onElicitation`), for forms and links.
- **Progress rows:** retry countdowns from `system/api_retry`, and a "checking permission" state from `system/permission_check_status`.
- **Trust:** chats start only in trusted folders (2.1.341).

**Launch changes:**

- `settingsDelivery: "argv"` is set explicitly, and partial messages are always on.
- `CLAUDE_CODE_IGNORE_PERSISTED_TRUST` changed from `"1"` to `"on"`. Whether `"1"` still works was not tested, so use `on`.
- It no longer scans stderr for the Consumer Terms text. Startup failure reasons replace that.
- New `CLAUDE_CODE_HOST_*` variables describe its own UI. Don't copy them unless your UI behaves the same way.

**`package.json`:** settings 28 → 31, commands 34 → 66, keybindings 9 → 32; `engines` unchanged.

## Runtime behaviour

**Shapes.** Every change is additive. The shape diff reports `system/status.permissionMode` as removed, but that is a coverage gap: the old `plan_mode` script no longer reaches that step, and the 353 probe still emits the field.

**Plan mode** (2.1.352). The recordings cover three cases:

| Scenario | What Claude does | 2.1.331 | 2.1.353 |
| --- | --- | --- | --- |
| `plan_mode_file` | Writes the plan file, then calls `ExitPlanMode` | Asks, with `plan` and `planFilePath` in the input | The same |
| `plan_mode_nofile` | Calls `ExitPlanMode` with no plan anywhere | Asks, with an empty input | The same |
| `plan_mode` | Passes a plan in the input, with no plan file | Asks, with an empty input (a blank plan) | Refused with "The user was not shown your plan…". No hook call and no `can_use_tool` |

**Interrupt while text is streaming.** "[Request interrupted by user]" now follows `message_stop`; before, it came ahead of it. It still comes before `result`.

**Timing only:** `subagent_stop_bg`, and the order of a child's tool result against the main thread's text in `subagent_bg_interrupt*`.

**Auto-compact window.** Debug logs show an effective window of 980,000 tokens throughout 331 and 380,000 throughout 353. The harness runs with telemetry off, where the change is already on; other sessions may get it later.

## Ignorable for most hosts

- Spend tags, peer messages, remote-control relays and voice features.
- Hidden flags and variables for self-hosted runners, cloud sessions and Claude Desktop.
- `host_worded_asks`, `toolSearch`, `apiProvider`, `commands[].source`.
- Wording-only changes in help and settings.

## Changelog coverage

The automatic cross-check marks 14 of 22 binary entries and 45 of 81 SDK entries as explained. It matches substrings and is wrong in both directions: it calls `--xaa` silent, although 2.1.352 explains it, and `--trust-only` explained, although no line mentions it.

**Changed without a changelog line:**

- `claude accept-program`, the `--strict-mcp-config` wording, and "Not checked" in `claude mcp list` and `get`;
- the field `can_use_tool.non_blocking` (the behaviour behind it seems to be the late prompts of 2.1.347 and 2.1.349), `resumes_deferred_tool`, `conversation_ended`, `five_hour_line_reached`, `org_signin_ended`;
- all the *internal* fields listed above, and most new environment variables.

**In the changelog but in no diff:** `earlier_results` (2.1.353) and `allowedAdminConsoleOrgUUIDs` (2.1.336).

## This repo's Go client

Checked after the analysis, for items 2 and 3 at the top. No recording has either frame, so these tests use a fake CLI that sends them.

- **Late permission requests:** the client accepts them at any time while stdin is open. After `EndInput()`, or with `Prompt()`, stdin closes when the turn ends and a late request can't be answered.
- **Finished replies with `is_error`:** the reply arrives intact. When the process exits, the error text is "Claude Code returned an error result: " plus Claude's normal reply, as in the TypeScript SDK.
- **Added:** `NonBlocking` and `AutoModeUnchecked` on the permission request, `Message.UncheckedDenials()`, and the same list on `ErrorResultError`.
- **Fixed:** the demo sent the typed answer to a late request to the chat, so the approval was never answered.
- The client's integration tests pass against the real 2.1.353 binary.
- **Baseline since moved:** the client now targets 2.1.353 by default and keeps 2.1.311 as a second [profile](../../claude-cli-go/PARITY.md#profiles). [transport-0.3.353.md](../../research/parity/transport-0.3.353.md) lists the SDK rules it follows.

## Not determined

- What the account stop on resume looks like on stream-json. No recording covers two accounts, and `startup_failure_reason` has no value for it.
- Which accounts already get the two "rolling out" changes (account stop, 400K auto-compact).
- When the undocumented `can_use_tool` fields and `flush` are sent, and why.
- The exact meaning of `conversation_ended` and `five_hour_line_reached`.
- Whether a long-lived process still exits 1 when a clean turn follows an "unchecked action" turn.
- Whether `/daemon` still exists in the terminal, and when `accept-program` blocks a program in headless use.

## Evidence

- Analyst reports: [SDK](../../research/claude-code/analysis-2.1.331-2.1.353-sdk.md), [command line](../../research/claude-code/analysis-2.1.331-2.1.353-cli.md), [VS Code extension](../../research/claude-code/analysis-2.1.331-2.1.353-extension.md), [recordings](../../research/claude-code/analysis-2.1.331-2.1.353-runtime.md), [changelogs](../../research/claude-code/analysis-2.1.331-2.1.353-changelog.md)
- Diffs: [sdk](../../verification/diff-sdk-331-353.md), [sdkmjs](../../verification/diff-sdkmjs-331-353.md), [bin](../../verification/diff-bin-331-353.md), [ext](../../verification/diff-ext-331-353.md), [settings](../../verification/diff-settings-331-353.md)
- Changelog cross-checks: [CLI](../../verification/changelog-cli-331-353.json), [SDK](../../verification/changelog-sdk-331-353.json)
- Recordings and help pages: [v2.1.331](../../verification/runs/v2.1.331/), [v2.1.353](../../verification/runs/v2.1.353/)
- Manifests: [verification/manifests/](../../verification/manifests/) `*-2.1.331`, `*-2.1.353`, `*-0.3.331`, `*-0.3.353`
