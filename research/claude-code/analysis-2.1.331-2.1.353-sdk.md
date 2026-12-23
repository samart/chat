# Claude Code 2.1.331 → 2.1.353: Agent SDK

Analyst report for the [differential spec](../../spec/differentials/claude-2.1.331-to-2.1.353.md), 2026-12-22. Where the two differ, the differential spec is the corrected version.

## Summary
1. **No breaking wire change found for a raw-protocol host:** no message, control request or field was removed or renamed in `sdk.d.ts`. Two behaviour changes do break assumptions. A turn with an action auto mode could not check now ends `is_error: true` (2.1.337), and more Bash calls reach `can_use_tool` (2.1.340, 2.1.347).
2. **TypeScript breaks:** `mcpServersDelivery` defaults to `'initialize'` (0.3.333), `setPermissionMode()` returns a value (since 2.1.332), prompt streams refuse control messages (0.3.346), and four tool types are gone.
3. **`can_use_tool` can now arrive for a turn that has already ended** (`non_blocking`). Accept it while idle.
4. **`settings` in `initialize` is opt-in.** It needs two launch flags, and the host must hold the prompt until `settings_applied: true`. The default is still argv.
5. **The eight "new" control subtypes are host -> CLI and absent from `sdk.d.ts`.** Two of them already existed in the 331 CLI.

Evidence is `sdk.d.ts` / `sdk.mjs` 0.3.353 unless noted. "Verified" means read in the bundle or types. I did not exercise any new field at runtime.

## Raw-protocol hosts

**Auto mode could not check an action: B (behaviour), 2.1.337, Verified (docs and changelog)**
- The result has `subtype: "success"`, `is_error: true`, and `result` holds the final assistant text, not an error.
- `permission_denials[].auto_mode_unchecked` is `'no_check_in_session' | 'no_verdict' | 'nobody_to_ask'`. Doc: "It was not judged unsafe… New values are additive."
- The changelog says `claude -p` and SDK runs also exit 1.
- **Host:** if `is_error` is set and any denial carries this field, show the reply normally plus a "not checked" notice, not an API-error card. Opt out with `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR=1`.

**More permission requests: B (behaviour), changelog only**
- 2.1.347, labelled breaking: read-only or `acceptEdits` Bash commands with `$`, brackets, comments, assignments, newlines or non-ASCII letters go to the host. `dontAsk` or no handler denies them.
- 2.1.340: `mv` is no longer covered by `acceptEdits`.

**`can_use_tool`: two public optional fields, both `true` or absent. R, not in 2.1.332, Verified**
- `non_blocking`: "Set when Claude doesn't wait for the answer, as for a call that auto mode blocked in a turn that has ended. A host can leave its message box in place."
  - The official extension reads it and maps it to `defaultToNo` for the card.
  - If ignored: the card still works, but a host that rejects requests while idle, or locks its input, misbehaves.
- `auto_mode_unchecked`: "Show it to a person. An allow covers this call only, so permission updates sent with it are dropped."
  - **Host:** never auto-approve it, and hide "always allow".
  - If ignored: a person's "always allow" is silently not saved, and an auto-approving host runs an unchecked call.
- The reply shape is unchanged.

**`can_use_tool`: undocumented fields. A/U, not in 2.1.332**
- `sdk.mjs` 353 also forwards `prompt_question`, `prompt_detail`, `command_reason`, `tool_warning`, `ask_rule_source`, `protected_file`, `link_outside`, `no_sandbox`, `managed_rules_only`, `turn_in_own_words`, `plan_floor_ask_only`, `checked_call_ask_only` and `ask_only_false_cause`.
- None is in `sdk.d.ts`, and none appeared in our recordings.
- **Host:** tolerate them, and treat any text as untrusted.

**`initialize.askWhenAutoModeCannotCheck?: boolean`: A, 0.3.339, Verified**
- Where the check isn't available, the call goes to `can_use_tool` marked `auto_mode_unchecked` "instead of refusing it. Declare it only where a person answers."
- Calls stay refused when the check fails or times out, and under auto mode deny rules. The first attached client wins.
- If not sent: such calls are refused by default. CLI 2.1.337 and 2.1.339 also made some surfaces, including VS Code, ask more; the mechanism is not visible.
- The official extension never sets it. All 4 occurrences in its bundle are SDK code.

**`initialize.settings`, reply `settings_applied`: A, public in 0.3.345**
- The mechanism already existed untyped in 0.3.331 (`settingsDelivery`, `--initialize-fields`). The doc says CLI 2.1.327+.
- **Host sends:**
  1. Launch with `--await-initialize --initialize-fields=settings` and without `--settings`; passing both is refused.
  2. Put the settings object in the first `initialize`.
  3. Send no prompt until `settings_applied === true`. On false or absent, end the session.
- The CLI exits 1 if it cannot apply them. `startup_failure_reason` says why only when `CLAUDE_CODE_STARTUP_FAILURE_RESULTS` is set.
- If the flags are missing: "the field sets nothing", so deny rules would silently not apply.
- Not for cloud sessions, `--bg` or `--worktree --tmux`.
- `applyFlagSettings` is not a substitute for limits needed at launch.
- `sdk.mjs` 353 also accepts `additionalDirectories` in `--initialize-fields`, confirmed by `additional_directories_applied`. Untyped, not in 2.1.332.

**Reply `resumes_deferred_tool?: true`: R if the host uses PreToolUse `defer`; otherwise I. Not in 2.1.332**
- A turn starts with no prompt and a result follows. "A host with nothing to write keeps stdin open until that result."
- If ignored: closing stdin early cuts off the hook callbacks.

**Other additive wire changes**

| Item | Since | Class, action |
|---|---|---|
| `api_retry.usage_limit {rate_limit_type?, resets_at}` (unix seconds) | 0.3.348 | A: show the reset time. One wait is at most 6 h, so a retry may be refused again |
| `task_notification.duration_ms` | 0.3.334 | A: shell tasks only |
| `task_notification.reason: 'unfinished_at_resume'` with `task_type` | 0.3.337 | R: closes a task that had no `task_started` in this process; no turn follows |
| `tool_progress.description` | 0.3.333 | A |
| `get_task_output` reply `task_id` | 0.3.347 | A: if it differs from yours, drop the reply (shared sessions) |
| `get_usage` `utilization_precise` | 0.3.335 | A: display only; use `utilization` to decide whether a limit is reached |
| Context category `id` | 0.3.352 | A: match on it, not on the English name |
| `rename_session.source: 'model'`; `update_settings.source: 'projectConfig'` (only `hasClaudeMdExternalIncludesApproved`) | not in 332 | I/A |
| `list_permission_rules.liveReply` | not in 332 | I: only with capability `permission_rules_live_reply_v1`, which our local runs did not list |
| `rewind_files` reply `skippedForFailedBackup` | 0.3.347 | A |
| `set_permission_mode` reply `{mode?}` typed | since 2.1.332 | A: the SDK maps `manual` to `default` |
| `SDKControlMcpStatusResponse` | not in 332 | I: a type for a payload `sdk.mjs` 331 already read |

**Enums: R, add copy and keep a default branch**
- `TerminalReason`: `conversation_ended`, `five_hour_line_reached`. No doc comment on either.
- `SDKStartupFailureReason`:
  - `resume_target_not_found` (0.3.334): a retry gives the same answer unless something changes.
  - `consumer_terms_review_in_terminal` (0.3.334): the person runs `claude` in a terminal.
  - `consumer_terms_accept_on_web` (0.3.334): the URL is in `errors`.
  - `org_signin_ended`: "Do not log the person out before you offer that sign-in", because logout deletes MCP logins and plugin secrets. It is written on every stream-json run, even without the env variable.
- `PermissionDecisionClassification`: `config` (0.3.336), for an answer the host decided itself. A host with its own auto-approve rules should send it (A).
- `HookEvent`: `PreSkillShellCommand` (since 2.1.332) and `Interrupt` (0.3.335).
  - Interrupt input: `source: user|session|system`, `reason: stop|permission_denied|rewind|other`, `via?: terminal|client`. "Its output is ignored."

**Hook inputs: A**
- `BaseHookInput` gains `model?` and `context_window?` (0.3.345); both appear in the 353 recordings.
- `UserPromptSubmit` gains `attachments?` (0.3.348).
- `mcp_server.built_in?` appears on tool hook inputs only.

## New subtypes in `sdk.mjs`
All are host -> CLI. None is in `sdk.d.ts`. Class A/U: don't depend on them.

| Subtype | Shape sent | In the CLI since |
|---|---|---|
| `update_queued_message` | `message_uuid`, plus changes; reply `outcome` | already in 331 |
| `end_session` | `reason: "host_closing"` | already in 331; that reason is new |
| `decide_held_peer_message` | `hold_id`, `decision: deliver\|drop`, `always?`; reply `outcome` | 332 |
| `set_peer_delivery` | `shows_held_messages`, `session`; reply `always_deliver` | 332 |
| `report_under_notice` | `surface`, `report?` | after 332 |
| `get_spend_tags` / `set_spend_tags` | `{owed}` or `{search, keys}` / `spend_tags` | after 332 |
| `ask_remote_control` | `mcp_server_name`, `message`, `mode`, `url`, `requested_schema`, `elicitation_request_id` | after 332 |

- The binary's schema text marks the peer pair and `ask_remote_control` `@internal`. The peer pair is stdin-only.
- The extension calls all of them except `update_queued_message`.
- Existing requests also gained untyped fields: `interrupt` (`send_now` with `message_uuid`, `cancel_loop_wakeups`), `mcp_set_servers.connect_in_background`, `mcp_status.with_config_errors`.

## How `sdk.mjs` spawns the CLI
- **MCP servers (B for TypeScript apps that start their own CLI):** by default `--mcp-config` is replaced by `--await-initialize`, with servers in `initialize.mcpServers`. This needs CLI 2.1.326+. 2.1.331 and 2.1.353 both qualify, so the risk is an older binary or a wrapper that filters `--mcp-config`. `'argv'` restores the old form.
- **Settings:** still `--settings` by default. With your own executable and inline settings, you get one `CLAUDE_SDK_SETTINGS_ARGV_DEPRECATED` warning. "A future release defaults to `'initialize'`." Set it explicitly now.
- **Environment:** the variables set are the same, except that `CLAUDE_SECURESTORAGE_CONFIG_DIR` is now set on every platform for `sessionStore` resume (Windows only before). An internal, non-option path can move argv to `CLAUDE_CODE_ARGS_FROM_ENV` with `--args-from-env`.
- No other launch flag differs in the argv builder.

## TypeScript users only
- **B:** `setPermissionMode()` returns `Promise<SDKControlSetPermissionModeResponse | undefined>`.
- **B:** a control message in a prompt stream throws `TypeError`; `update_environment_variables` is skipped with a warning.
- **B (alpha, Windows):** `registryPolicyFingerprint` was replaced by `readRegistryPolicy`, with a different meaning.
- **R:** query options are copied at call time, so later mutation has no effect (0.3.349).
- **R:** a custom spawner must end every line with a newline (0.3.347).
- **Deprecated:** `assistant` / `compact_boundary` items in prompt streams, and the MCP SDK v1 peer dependency (still `^1.29.0` in 0.3.353).
- **A:** new `./testing` export (alpha).

## Tool types
- **`ClaudeDesign*`: gone, not renamed (I).** Removed in 0.3.339 as "unused". The 2.1.349 changelog says standalone Claude Design has closed. Binary mentions fall from 29 to 1.
- **`SendFeedback*`: gone with the tool (I), 0.3.347.** The setting still loads but does nothing. Keep a generic tool card for old transcripts.
- The `init` tool lists are identical in both versions' recordings (26 tools).
- All other tool changes are additive:
  - `Bash`/`Monitor` `allowed_domains` (auto mode only; show it on the card).
  - `Read` `notText` and `part`; page images in `outputDir` are now temporary.
  - `TaskUpdate.openBlockers`, `gitOperation.pr.changed`, `NotebookEdit.old_cell_type`, `ExitPlanMode.reportsToCaller`, `ScheduleWakeup.endsTurnWhenAlone`, `Monitor.endsWithFinalResponse`, `ReportFindings.branch`, `leftOut`, Artifact `search`/`origin`.

## Settings types
All additive: `customHeadersHelper`, `inferenceIdpOidc`, `lockedEffortLevel`, `pluginRedirects`, `permissions.webFetchAllowRulesSkipAsk`, many `sandbox` keys. `modelPricing.cacheWrite` is now optional beside `cacheWrite5m` / `cacheWrite1h`. The settings analyst has the detail.

## Correction for the lead
the shape diff marks `system/status.permissionMode` as BREAK, "field removed". It is a coverage gap: the field is present in the 353 hermetic recording. In 353 the `plan_mode` scenario never reached `ExitPlanMode`.

## Not determined
- Why `plan_mode` diverged in 353.
- When the CLI sends the undocumented `can_use_tool` fields.
- What the two new `TerminalReason` values mean.
- Why capability `silent_resend_files_v1` is in 331's `init` but not 353's. The 331 and 353 extension bundles do not use it.
- Whether a long-lived stream-json process exits 1 after a later clean turn once an unchecked action occurred.
- Whether `claude-cli-go` handles any of this. A privacy plugin (`cc-plugin-privacy`) refused my one combined command that would have searched it. I did not retry, so check `is_error` handling and idle-time `can_use_tool` there.
