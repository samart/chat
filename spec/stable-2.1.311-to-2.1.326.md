# Claude Code CLI 2.1.311 → 2.1.326: what changed between stable releases

This document lists every difference found between two stable releases of the Claude Code CLI: **2.1.311** and **2.1.326**, with Agent SDK 0.3.311 and 0.3.326. It covers what a program that drives the CLI can see:

- the command line;
- the stream-json messages;
- the control protocol;
- the SDK types;
- settings;
- the official VS Code extension.

When this was checked on 2026-11-25, npm's `stable` tag pointed at 2.1.326, and `latest` / `next` pointed at 2.1.332. Releases in between: 2.1.312, 314, 316, 317, 318, 319, 321, 322, 323 and 325.

**Verdict: safe to move from 2.1.311 to 2.1.326.**

- Nothing in the stream-json output or the control protocol was removed or renamed.
- All 36 recorded scenarios and the control-only probe pass on 2.1.326.
- Every change in message shape is additive.

Three things need attention:

1. Treat `tool_result_meta` on `user` tool results as optional.
2. Echo string JSON-RPC ids from in-process (SDK) MCP servers unchanged.
3. If you use the TypeScript SDK with your own CLI binary, set `mcpServersDelivery: 'argv'` explicitly until your minimum CLI is 2.1.326.

This is independent analysis of observed behaviour, not an Anthropic document. Items marked *internal* or *observed* appear only in the binary or the official extension, not in the published types. They can change without notice.

## How this was measured

| Signal | 2.1.311 → 2.1.326 |
| --- | --- |
| Published SDK types (`sdk.d.ts`, `sdk-tools.d.ts`) | 63 changes across messages, control requests, tools, options, settings and exports |
| CLI binary (`--help` and strings from the embedded bundle) | 34 flags, 14 hidden flags, 18 slash commands, 132 environment-variable names, 13 new wire literals |
| Settings JSON schema | 43 changes: 15 added, 28 changed (27 description-only, plus one newly deprecated) |
| Official VS Code extension and SDK `sdk.mjs` | Static read of both bundles |
| Runtime | The same 36 mock-API scenarios and the control-only probe were recorded on both binaries, and the shapes and sequences diffed |
| Changelogs | 1,449 CLI changelog entries across 11 releases, cross-checked against the diffs |

Both binaries were checked against npm's integrity hashes and the SHA-256 in the SDK's `manifest.json`. All runs were hermetic: a throwaway config directory and a local fake of the Messages API, with no real API calls.

## What to do

| Priority | Change | Action |
| --- | --- | --- |
| Must | `user` → `tool_result.tool_result_meta` can be absent. The recorded case is a rejected tool call from a subagent that was being stopped | Treat the field as optional |
| Must | Requests from the CLI to in-process (SDK) MCP servers now carry a **string** JSON-RPC `id`; 2.1.311 used a number | Echo `id` back exactly as received; don't parse it as an integer |
| Must (TypeScript SDK) | 0.3.326 deprecates the current default, `mcpServersDelivery: 'argv'`. A later SDK switches the default to `'initialize'`, which CLIs older than 2.1.326 can't read. The SDK ends those sessions with an error | Set `mcpServersDelivery: 'argv'` explicitly while any supported CLI is below 2.1.326. A host that speaks the raw protocol can keep using `--mcp-config` |
| Should | New message `system/session_writes_lost` | Show a warning: transcript writes failed, so resume may be incomplete |
| Should | New startup-failure reasons: `config_file_invalid`, `initialize_not_first`, `managed_settings_not_delivered`, `sandbox_required_unavailable` | Add error copy. `initialize_not_first` confirms that `initialize` must be the first request |
| Should | New wire type `control_closed` (*observed*, binary only) | A tolerant reader logs and ignores it |
| Should | Built-in tool `ProposeGoal` renamed to `SetGoal` | Rename any tool-specific renderer |
| May | Errors: `api_error_type`, `credential_expires_at`, `invalid_config_file` | Better error copy and login-expiry warnings; details below |
| May | `initialize.mcpServers` / `mcp_servers_applied` (2.1.326 only) | Keeps MCP server `env` and `headers` off the command line, where other local users can read them. Adopt once your minimum CLI is 2.1.326 |

## Command line

**Public flags** (from `--help`):
- Added: `--discard`, `--event <event>`, `--path <absolute>`, `--trusted-folder <absolute>`. These are subcommand flags.
- Removed: `--registry <url>`, also a subcommand flag. Nothing that drives a chat session passes it.
- Help text changed only: 29 flags, including `--model`, `--effort`, `--resume`, `--settings`, `--tools`, `--add-dir`, `--append-system-prompt`, `--verbose`, `--prompt-suggestions` and `--no-session-persistence`. None changed their argument type.

**Hidden flags** (*observed*):
- Added: `--gateway-json`, `--lead-verify-key <time.key>`, `--managed-settings-in-initialize`, `--session-began-as-copy <value>`, `--web`.
- Help text changed only: 9, including `--await-initialize`, `--max-turns`, `--rewind-files` and `--advisor`.

**Slash commands:**
- Added: `/project` and `/use-case`.
- Description changed only: 16, including `/effort`, `/fast`, `/fork`, `/plan`, `/resume`, `/export` and `/status`.
- The command list a host shows comes from `initialize.commands`, so a menu built from that list picks these up without code changes.

**Environment variables** (*internal*, binary strings):
- 124 names added and 8 removed. A few on each side are truncated string fragments rather than real names.
- Removed: `CLAUDE_CODE_DECSTBM`, `CLAUDE_CODE_GB_REFRESH_INTERVAL_MS`, `CLAUDE_CODE_LAZY_ENV_GETTERS`, `CLAUDE_CODE_MCP_HANDED_LISTINGS`, plus four truncated string fragments.
- Hosts may want to know about these additions:
  - `CLAUDE_CODE_DISABLE_ULTRATHINK`
  - `CLAUDE_CODE_DISABLE_SUBAGENT_HANDBACK`
  - `CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES`
  - `CLAUDE_CODE_SUBAGENT_EFFORT`
  - `CLAUDE_CODE_SDK_MCP_TOOL_IDLE_TIMEOUT`
  - `CLAUDE_CODE_STREAM_EVENT_MAX_LINE_BYTES`
  - `CLAUDE_CODE_HOST_OWNED_CONFIG_DIR`
  - `CLAUDE_CODE_HOST_OWNED_SPAWN_ENV`

## stream-json output (CLI → host)

**New message:**

- `system/session_writes_lost` with fields `error_code`, `lost`, `session_id`, `transcript_session_ids` and `uuid`.

**New fields on existing messages** (all optional):

| Message | Field | Notes |
| --- | --- | --- |
| `result` (all error subtypes) | `credential_expires_at`, `invalid_config_file` | `invalid_config_file` points at the settings file that failed to parse |
| `result/success` | `credential_expires_at`, `api_error_type`, `first_request_cache_read_input_tokens` | API failures still arrive as `subtype: "success"` with `is_error: true`. `api_error_type` is one of `rate_limit_error`, `overloaded_error`, `api_error` or `invalid_request_error`; prefer it to the HTTP status |
| `result/error_during_execution` | full `modelUsage` (including `thinkingTokens` and cost) | It was empty after an interrupt before. Cost meters can now update after Stop |
| `assistant` (API error text) | `api_error_type` | Same values as on `result` |
| `system/init` | `ultrathink_available`, `ultrathink_typed_raises`; `plugin_errors` type widened; `plugins[].source` can be `…@builtin` | Both ultrathink flags were `false` under an API key in our runs |
| `system/task_notification` | `summary_is_report`; `handback_report` (*internal*) | When `summary_is_report` is true, `summary` is the agent's final report. `handback_report` carries `text` and an optional `warning` |
| `stream_event/message_start` | `owed_rows` | *Observed*, meaning unknown |
| `user` → `tool_result` | `tool_result_meta` is now optional | See What to do |

**New `system/informational` warnings:**

- `managed_mcp_arrived`;
- a warning when a tool-list entry doesn't look like a complete permission rule.

**New observed literals in the binary:**

- control and message subtypes:
  - `session_writes_lost`, `set_has_subscribers`
  - `start_folder`, `start_shell_task`
  - `placed`, `ui_placed`, `ui_notify`, `ui_notify_cancel`
  - `voice_call_talk`
  - `late_allow_not_run`, `set_message_waiting`, `prompt_draft_activity`
- top-level type `control_closed`.

The last three subtypes in that list belong to cloud sessions; the binary labels the two requests among them as coming from a cloud client, not a host.

**Message order** was the same across all 36 scenarios. The only differences were timing:

- a reply to `set_permission_mode` arriving in a different position;
- text deltas collapsing differently;
- a race when stopping a background agent.

## Control protocol

| Direction | Change |
| --- | --- |
| Host → CLI | `initialize` gains `mcpServers` (2.1.326 only). It is read only under `--await-initialize`, and each entry is handled like one `--mcp-config` item |
| CLI → host (response) | `initialize` response gains `hook_on_failure_supported`, `other_hook_ask_outranks_host`, `hooks_when_unanswered_kept` (*internal*) and `mcp_servers_applied`. If `mcp_servers_applied` is absent, the servers were not applied |
| Host → CLI | `mcp_call` gains `check_permissions` |
| Host → CLI | `reload_plugins` gains `refuse_if_busy` |
| Host → CLI | New request `set_has_subscribers` (`has_subscribers`) |
| CLI → host (response) | `read_file` response gains `lossy` |
| CLI → host (response) | `cancel_async_message` response names the dropped message (`message_uuid`) |
| CLI → SDK MCP server | JSON-RPC `id` is now a string |
| CLI → host (error) | Error replies carry a typed `error_code` (`unsupported_request`) from SDK 0.3.325 onwards; prefer it to matching the error text |

Nothing else changed:

- the set of control subtypes the CLI accepts;
- the permission modes;
- the hook events;
- the command catalog in the probe.

## Agent SDK (TypeScript) 0.3.311 → 0.3.326

- **Options:**
  - New `mcpServersDelivery: 'argv' | 'initialize'` (see What to do).
  - When it is left unset with `pathToClaudeCodeExecutable`, the SDK emits a `DeprecationWarning` (`CLAUDE_SDK_MCP_SERVERS_ARGV_DEPRECATED`).
- **`Query` methods:** `reloadPlugins` gains `refuseIfBusy`.
- **New exports:**
  - `archiveSession`, `unarchiveSession`
  - `matchDeniedModels` and its result type `DeniedModelsMatch`
  - `SDKSessionWritesLostMessage`
- **Enums:**
  - `BUILTIN_TOOL_NAMES`: `ProposeGoal` replaced by `SetGoal`.
  - `SDKStartupFailureReason`: four new values (listed under What to do).
  - `USAGE_TRANSITION_PREFIXES`: adds `Now using credits`.
- **Tool types:**
  - New output fields: `Grep` / `Glob` gain `timedOut`; `Bash` gains `backgroundWakesOwner`; `CronDelete` gains `endedLoopWakeup`.
  - New input field: `Artifact` gains `page_token`.
  - Type text changed on `AskUserQuestion`, `TaskCreate`, `ProposeSkills` and `PushNotification`.
- **SDK behaviour** (from `sdk.mjs` and the SDK changelog):
  - Hook `onFailure` support, reported back as `hook_on_failure_supported`.
  - A 660 s hold on prompts before the `initialize` response.
  - On resume or continue with the bundled binary, the SDK passes `--await-initialize` automatically.

## Settings

- **Added:**
  - `autoMode` (`allow`, `soft_deny`, `hard_deny`, `environment`, `classifyAllShell`)
  - `skipAutoPermissionPrompt`, `useAutoModeDuringPlan`
  - `disableReplyCheck`, `disableWindowsBashCommandSplit`
  - `permissions.blockWritesOutsideWorkingDirectories`, `permissions.blockReadsExemptPaths`, `permissions.workingDirectoriesAsGiven`, `permissions.denyInsteadOfPrompting`, `permissions.disableAutoMode`
- **Changed:**
  - Marketplace entries gain `engines`.
  - `subagentStatusLine` is now marked deprecated.
- **Description-only changes** (27): these include `cleanupPeriodDays`, `fastMode`, `enabledPlugins`, `idleCompaction` and several `sandbox.*` keys.

## Official VS Code extension 2.1.311 → 2.1.326

Both versions send the same 55 outgoing control subtypes. Every difference is additive.

- **Prompt suggestions:**
  - The extension asks the CLI for `promptSuggestions: true`.
  - From 2.1.326, the new `claudeCode.promptSuggestions` setting (default `true`) controls it.
- **Per-folder trust:**
  - In an untrusted folder, the extension passes `settingSources` with only `user`.
  - It sends a `workspaceTrust` attestation in `initialize`.
  - New flags: `--ignore-persisted-trust` (or `CLAUDE_CODE_IGNORE_PERSISTED_TRUST=1`) and `--safe-mode`.
- **Startup failures:**
  - The extension sets `CLAUDE_CODE_STARTUP_FAILURE_RESULTS=1`.
  - It respawns the CLI once if `initialize` times out and the process has died.
- **New handled messages** (*observed*): `system/session_writes_lost`, `plugin_install`, `notification` and `dev_intent`.
- **Cloud-session requests** (*observed*): `get_cloud_session`, `get_cloud_session_transcript` and `list_cloud_sessions`.
- **Dialog kind:** `request_user_dialog` adds `send_to_project_remote_control_offer`. The CLI sends it only to clients that declare it.
- **Removed:** the command `claude-vscode.createWorktree`.

## Ignorable for most hosts

- The `fable` model alias now maps to `claude-fable-5-2` (it was 5-1). A model picker built from `initialize` picks this up automatically.
- The new subcommand flags, hidden flags, slash commands and environment variables listed above.
- The internal cloud-session subtypes.

## Changelog coverage

The changelogs explain only part of the surface change:

- The SDK changelog explains 2 of 9 SDK surface changes in 0.3.325 → 0.3.326.
- The CLI changelog explains 29 of 53 binary changes in 2.1.325 → 2.1.326.
- Changes found only by diffing:
  - the `SetGoal` rename;
  - `control_closed`;
  - `set_has_subscribers`;
  - the three cloud-session subtypes;
  - most new `initialize` response keys.

## Evidence

- Per-version adoption reports with reasoning: [claude-chat-plugin-spec.md › CLI change verification](claude-chat-plugin-spec.md#cli-change-verification), specifically the 2.1.311 → 2.1.325 and 2.1.325 → 2.1.326 reports.
- Surface diffs:
  - [diff-sdk-311-326.md](../verification/diff-sdk-311-326.md)
  - [diff-bin-311-326.md](../verification/diff-bin-311-326.md)
  - [diff-settings-311-326.md](../verification/diff-settings-311-326.md)
  - [diff-ext-311-326.md](../verification/diff-ext-311-326.md)
  - [diff-sdkmjs-311-326.md](../verification/diff-sdkmjs-311-326.md)
- Manifests: [verification/manifests/](../verification/manifests/) (`*-2.1.311`, `*-2.1.326`, `*-0.3.311`, `*-0.3.326`).
- Recordings:
  - [verification/runs/v2.1.311/](../verification/runs/v2.1.311/)
  - [verification/runs/v2.1.326/](../verification/runs/v2.1.326/)
  - what 2.1.311 emits, scenario by scenario: [scenarios-2.1.311.md](../verification/scenarios-2.1.311.md)
- Changelog cross-checks:
  - [changelog-cli-300-325.json](../verification/changelog-cli-300-325.json)
  - [changelog-cli-325-326.json](../verification/changelog-cli-325-326.json)
  - [changelog-sdk-325-326.json](../verification/changelog-sdk-325-326.json)
