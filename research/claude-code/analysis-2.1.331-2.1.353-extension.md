# Claude Code 2.1.331 → 2.1.353: VS Code extension

Analyst report for the [differential spec](../../spec/differentials/claude-2.1.331-to-2.1.353.md), 2026-12-22. Where the two differ, the differential spec is the corrected version.

**Summary**
1. **No wire break found from this surface.** No `subtype:"..."` literal that 331's `extension.js` sent is gone in 353. The nearest risks are `CLAUDE_CODE_IGNORE_PERSISTED_TRUST` changing from `"1"` to `"on"`, and refused starts now arriving as four new `SDKStartupFailureReason` values.
2. The extension now drives queued messages itself: cancel, send now and idle detection, using `command_lifecycle` plus `init.capabilities`.
3. It answers MCP elicitations (`onElicitation`), and always asks for partial messages.
4. The webview reads many new fields: `tool_result_meta`, `api_error_params`, `local_command_run/outcome`, `permission_check_status`, `api_retry`. Many of them are missing from `sdk.d.ts`, so treat those as Observed.
5. `package.json`: settings 28 -> 31, commands 34 -> 66, keybindings 9 -> 32, `main` is now `./start.js`. `engines` is unchanged.

E = `extension.js`, W = `webview/index.js`. Items are Verified by reading the code unless marked. "Since" is given only where 332 or the changelog fixes it. Several W readers sit behind `b()`, which I take to be the "new look" switch (Inferred).

## 1. `query()` options (E, literal `enableFileCheckpointing:!0`)

| Option | Change | Class / host action |
|---|---|---|
| `settingsDelivery` | New: explicit `"argv"`. The SDK changelog deprecates leaving it unset, because a future release defaults to `'initialize'` | A: set it explicitly |
| `includePartialMessages` | `!env.remoteName` -> always `true` (2.1.339, remote windows) | I |
| `onElicitation` | New. Raises a form or link dialog, returns the MCP answer, and raced against Remote Control when connected. An unsafe URL is not offered: a warning row is shown and the answer is `{action:"cancel"}`. Forms 2.1.339, links 2.1.346 | A: implement it |
| `onStartupAuthStatus`, `defaultInitializeTimeoutMs` | New. The timeout is 120000 ms, only on the second start attempt | I |
| `settings` | Adds `disableAllHooks:true`, only for some no-chat probe launches, together with `--strict-mcp-config` | A for hosts that run probes |
| `settingSources` | Untrusted folder behind a process wrapper: `["user","user"]`. Otherwise still user/project/local or user | I |
| `hooks.PreToolUse` | New: save files before Bash (`AutosaveBeforeBash`); deny `getOpenEditors` to subagents; force `ask` for terminal reads by agents; a session-tools hook in the new look | I |
| `hooks.PostToolUse` | New `Skill` matcher | I |
| `canUseTool` | Wrapped: remembers the user's edited version and offers "Open your version" if the edit then fails | A |
| `stderr` | No longer scanned for the Consumer Terms text; replaced by startup failure reasons | R if the host scans stderr for it |
| `onProcessExit`, `initializeTimeoutMs` | Confined mode only, since 2.1.332 | I |

Unchanged, seen in both option blocks: `systemPrompt` preset with `snapshot`, `promptSuggestions`, `perTaskStopAffordance`, `forwardNestedSubagentToolCalls`, `toolConfig`, and the five fixed `extraArgs`.

## 2. Spawn and environment

- **Set on every launch (new):** `CLAUDE_CODE_DESKTOP_RESULT_FIRST=1`, `CLAUDE_CODE_HOST_HONORS_DEFAULT_TO_NO_IN_DIFF=1`, `CLAUDE_CODE_HOST_HONORS_DEFAULT_TO_NO_IN_CHROME=1`. The last two match UI behaviour: when `defaultToNo` is set, saving the diff does not accept, and Chrome tools are not auto-allowed. That they tell the CLI so is Inferred. Class U: don't copy them unless the host does the same.
- **Conditional (new):**
  - `CLAUDE_CODE_HOST_GUARDS_SETUP_TERMINAL=1` for chats without a wrapper
  - `CLAUDE_CODE_EMIT_STOP_HOOK_EVENTS=1`
  - `CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS=saved` for sessions started from a suggestion
  - `CLAUDE_CODE_RESUME_SHOWS_CUT_OFF_CALLS=1`, only on resuming an interrupted turn with gate `tengu_recursive_ember` on
- **Deleted from the inherited environment (new):** `CLAUDE_CODE_HOST_STARTED_TO_SIGN_IN`, `CLAUDE_CODE_HOST_GUARDS_SETUP_TERMINAL`.
- **`CLAUDE_CODE_IGNORE_PERSISTED_TRUST`: `"1"` -> `"on"`.** Whether `"1"` still works is unknown. Class U: use `on` if the host sets it.
- **Trust:** the changelog says chats start only in trusted folders (2.1.341). Untrusted launches outside the home folder also get `--safe-mode`. Class A.
- **Root:** on `bypass_root` the extension restarts once without bypass permissions. Class A.

## 3. Control requests

**Host -> CLI, new**

| Request | Shape and use | Class |
|---|---|---|
| `interrupt` with `send_now:true, message_uuid` | "Send now" on a queued message. Used only if `init.capabilities` includes `interrupt_send_now_v1`; the reply `nothing_waiting` means too late | A |
| `cancel_async_message` | Existing request, newly called by the extension, for Edit and Remove on a queued message | A |
| `end_session` `{reason}` | Sent on close when no signal would reach the work: Windows mid-turn, or a wrapper running its own version | A for Windows hosts |
| `set_peer_delivery` `{shows_held_messages, session}`, `decide_held_peer_message` `{hold_id, decision: deliver\|drop, always?}` | Approval cards for messages from other sessions | A only if the host shows peer messages |
| `ask_remote_control` `{mcp_server_name, message, mode, url, requested_schema, elicitation_request_id}` | Relays an elicitation to the remote client | I |
| `get_spend_tags`, `set_spend_tags` | Organization spend tags; the UI reads `required_spend_tags` | I unless the org requires tags |
| `report_under_notice` | Feedback variant | I |
| `get_binary_version` | Stale-extension check | I |
| `reinitialize()` (SDK method) | Now called to read `work_in_flight {busy, background_tasks, session_crons}` as an idle test | A |

`update_queued_message` exists in the bundled SDK, but the extension never calls it (`.updateQueuedMessage(` has 0 matches). `background_tasks`, `stop_task` and `get_task_output` are still used; the webview now builds the raw request.

**CLI -> host:** the only newly tested request is `ui_view`, which needs an SDK `uiHost`. Class I.

**`can_use_tool` fields**

| Field | What the UI does | Class |
|---|---|---|
| `non_blocking` | Card defaults to No; the "Auto mode: " prefix is dropped. Typings: Claude isn't waiting, so the message box can stay in place | R |
| `prompt_question`, `prompt_detail` | Shown as the sandbox question text (2.1.353 moves it under the blocked command) | A |
| `no_sandbox` | `dangerouslyDisableSandbox` is hidden from the card and **added back to `updatedInput` on allow** | A |
| `protected_file`, `linkOutside`, `toolWarning` | Extra warnings on the card | A |
| `auto_mode_unchecked` | Parsed by the SDK, but the extension's handler does not forward it. Typings: show it to a person; permission updates sent with an allow are dropped | A |

## 4. Messages and fields newly rendered (W)

- **`command_lifecycle`**: with `lifecycle_idle_v1`, queued rows get Edit, Remove and Send now. `idle:true` ends the turn when no send is outstanding (new look). States handled: queued, started, completed, cancelled, discarded, refused. **R/A: the most useful item to adopt.**
- **`system/api_retry`**: "Retrying in Ns · attempt X of Y", plus "Server overloaded", "Server error" or "No answer from the server". Cleared by later main-thread output or `init`. A.
- **`system/permission_check_status`** (`status:"checking"`, `tool_use_id`): marks calls whose permission check is running, until a message for that call arrives. A.
- **`tool_result_meta[]`**, matched by `id`:
  - refusals: `refused_by`, `hook_framing`, `permission_decision`, `denial_words`, `stop_kind:"user-rejected"`, `non_execution_kind`
  - errors: `file_refusal`, `input_invalid`, `input_changed`
  - `remedy`: MCP sign-in, long sleep, removal risk, failed auto-mode check
  - display: `parts`, `for_claude`

  A: use these instead of matching error text.
- **`api_error_params`**: `remedy`, `refusal`, `login_expired`, `api_key_unused`, `plan_limit_line`, `stream_cut_line`, `context_full`, `rate_limit_info`. They choose the sign-in, limit and compaction advice. A.
- **`local_command_run {command, args, form, plugin}`, `local_command_outcome {kind, shell_line_end}`**: render slash-command output as a command answer; `kind:"failed"` renders as an error. A.
- **`conversation_reset`** (top-level type): the UI records `user_message_uuid` as the last clear, clears required spend tags, and re-reads peer delivery. A.
- **`system/informational.prompt_submit_outcome`**: `prompt_kept:false` with `blocked_by_hook` or `no_verdict` is recognized as a prompt that was not kept. A.
- **`system/session_metadata`**: a model or effort change triggers a re-read of applied settings. A.
- **`result.credential_expires_at`**: stored as the sign-in expiry. The changelog adds a warning in the last 3 days (2.1.352). A.
- **`thinking_duration_ms`, `thinking_display`**: set the thinking row's reported time. A.
- **`system/quick_reply`**: shown only with gate `tengu_vscode_quick_replies`. I.
- **Background tasks**: one list skips `ambient`, `off_host`, and tasks whose `parent_task_id` is also listed. A.
- **New user-message fields sent**: `text_not_typed`, `quick_reply`, `sent_at_rest`, `initiator`. I.

**Not used by the extension:** `written_at` and `report_message_uuids` have 0 matches in E and W in 331, 332 and 353. The single `usage_limit` match is a voice-call end cause.

## 5. UI behaviour

- **Permissions** (changelog): prompts leave the keyboard in the message box (2.1.341), and accidental approval by Enter or digits is fixed (2.1.345 to 2.1.349). A: follow this.
- **Plan mode:** approving a plan sets the mode first. If `auto` is refused, it may fall back to `acceptEdits`. An interrupted plan-mode turn is held instead of resumed when the user's initial mode is set to something other than plan. A. (The approval steps were not compared with 331.)
- **Interrupt:** Stop still sends a plain `interrupt`. Before that it now releases held prompts.
- **Effort** (changelog): `/effort` without a level opens the model picker (2.1.339). I.

## 6. `package.json`

- New settings: `newLook` (default false; the changelog says new installs start in it, 2.1.339), `transcriptWidth`, `openSessionsInActiveGroup`.
- `initialPermissionMode` gains `""` ("last used").
- Removed command: `claude-vscode.installPlugin`. Most new commands are session-list actions.
- The Windows focus key moved from Ctrl+Escape to Alt+Y.
- Two new activation events. `start.js` only caches compiled code.

All I.

## 7. Startup failures and exits

- **New reasons:** `resume_target_not_found`, `consumer_terms_review_in_terminal`, `consumer_terms_accept_on_web`, `org_signin_ended`. **R: handle them, with a default for unknown values.**
- **UI actions:**
  - `org_config_refused`, `org_signin_ended`: sign in
  - `gateway_signin_required`: gateway sign-in (new)
  - `org_config_required_unavailable`, `remote_settings_required_unavailable` (the second is new): Try again
  - terms: open a terminal or claude.ai
- **Crash:** the page now gets `processEnd {hadStarted, by: exit code or signal, report: {sentence, output}}`, taken from the SDK error's `sentence` and `stderrTail`. Automatic continuation needs gate `tengu_snoopy_finch`. A: show the stderr tail.
- `CLAUDE_CODE_EXIT_CAUSE_ON_STDERR` appears only in variable-name lists; I found no place that sets it.

## Not determined

- Whether a non-VS Code host receives the capabilities, `permission_check_status` or `tool_result_meta` fields. Check the recordings; I found no "capabilit" text in the shape diff.
- What the CLI does with the new `CLAUDE_CODE_*` variables.
- Whether the UI renders a `failure` field on `task_notification`.
- The UI action for `resume_target_not_found`, and the `reason` value of `end_session`.
- `request_user_dialog` kinds beyond the new MCP dialog, confined-mode changes after 2.1.332, and most new gates.
- Model picker and thinking-level code were not compared line by line.
