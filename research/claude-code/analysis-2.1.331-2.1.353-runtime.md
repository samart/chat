# Claude Code 2.1.331 → 2.1.353: runtime recordings

Analyst report for the [differential spec](../../spec/differentials/claude-2.1.331-to-2.1.353.md), 2026-12-22. Where the two differ, the differential spec is the corrected version.

> **Lead's note:** the missing plan-mode scenarios were added and recorded on both versions after this report (`mock/plan_mode_file`, `mock/plan_mode_nofile`). With a saved plan file, and with no plan at all, 2.1.353 still sends `can_use_tool`. Only a plan passed in the tool input with no file is refused.

## Summary
1. **No confirmed wire break. The largest behaviour change is the auto-compact window: 1M in 331, 400K in 353.** It applied to every scenario in this harness. A host context meter based on `percentage`, `rawMaxTokens` or `autoCompactThreshold` is now wrong.
2. `plan_mode` is a **real CLI change (2.1.352) that exposes an invalid mock script**. `ExitPlanMode` with no saved plan file is now rejected before the hook and permission steps. A plan with a file on disk was not exercised in 353.
3. After an interrupt while text is streaming, "[Request interrupted by user]" now follows `message_stop`. **It still comes before `result`**, so closing the turn on `result` stays safe.
4. The shape diff's `BREAK system/status.permissionMode` is a **false alarm** (scenario coverage).
5. Everything else is additive. Most new fields are `@internal` and missing from `sdk.d.ts`. Exit codes, stderr, the tool list, agents and output styles are unchanged.

Paths below are relative to `verification/runs/v2.1.{331,353}/`. "Pool doc" means a schema description string found in the 353 binary. It is the CLI's own text, but there is no code around it.

## 1. plan_mode: class R (host), plus a mock fix. Since 2.1.352
**What happens (Verified, `mock/plan_mode/transcript.ndjson`)**
- The mock returns the same `ExitPlanMode {"plan":"1. Create notes.txt\n2. Done"}` on both versions.
- `system/init.tools` lists `ExitPlanMode` on both, and the tools sent to the API are identical (13). So the tool was not renamed or newly deferred.
- **331:** hook (`tool_input: {}`), then `can_use_tool` (`input: {}`), then approval with `tool_use_result.plan: null`. That was approval of a blank plan.
- **353:** no hook callback and no `can_use_tool`. An error `tool_result` arrives at once:
  > The user was not shown your plan: this tool shows them the plan file, not a plan in its input, and there is no file at …/config/plans/<slug>.md. Write the whole plan to that file, then call this tool again. If you can't write files, give the plan in your reply, then call this tool with no input.

  It carries `tool_result_meta[].remedy: {"kind":"advice_to_claude"}`.
- `set_permission_mode` is missing only because the runner sends it in reply to that `can_use_tool`. The second request therefore stays in plan mode, on Sonnet instead of Haiku.
- Changelog 2.1.352: "Fixed plan mode asking you to approve a blank plan when Claude hadn't saved the plan to its file".

**Host action**
- Draw the plan card only on `can_use_tool`, never on the `ExitPlanMode` `tool_use` block.
- Treat this error as a normal retry, not as a user rejection. It has no `permission_decision`.

**Mock fix (not applied, untested)**
- In `mock-api.mjs`, make the script three steps: `Write {file_path:"__PLAN__", content:"1. Create notes.txt\n2. Done"}`, then `ExitPlanMode {}`, then the text.
- Substitute `__PLAN__` in `sse()` the way `__CWD__` is done. Take the path from the whole request body, e.g. `/([^\s"\\]+\/plans\/[\w-]+\.md)/`. The pool has "No plan file exists yet. You should create your plan at ".
- `run-scenario.mjs` needs no change: `maxTurns` 4 is enough and `Write` is already offered. Expect one extra hook callback.
- Add it as a new scenario (e.g. `plan_mode_file`), so old recordings stay comparable, and **run it on both versions**.
- Check with `--bodies` that the path is in `messages`; that dump drops `system`.

## 2. Auto-compact window: class R. Changelog 2.1.334 / SDK 0.3.334
- `debug-*.log` shows `effectiveWindow=980000` on all 97 lines in 331, and 326 and 332 show the same in `text`. 353 shows `380000` on all 96. Verified.
- Changelog: "near 400K on most current 1M models, `-p` and SDK runs too (rolling out; on now with third-party providers or telemetry off)". The harness sets `DISABLE_TELEMETRY=1`; a telemetry-on host may get it later.
- In the 353 probe, `get_context_usage` still says `rawMaxTokens: 1000000`, `autoCompactThreshold: 967000` and `percentage: 2`, but adds **`autoWindowAhead: 400000`**.
- The 353 webview replaces `rawMaxTokens` with it, recomputes `percentage = totalTokens / autoWindowAhead`, and shrinks the free row (`{autoWindowAhead:t}=e`).
- **Host:** do the same when the field is present. To keep 1M, set `autoCompactWindow` under `modelSettings`.
- "Ahead" probably means the window that applies from the next turn; the probe ran no turn (Inferred).

## 3. Order after an interrupt: class I, or R if you key on it. SDK 0.3.348
Scenarios: `interrupt`, `queued_interrupt`, `queued_cancel`, both `subagent_bg_interrupt*`. The text is `[Request interrupted by user]`.

| 326, 331, 332 | 353 |
|---|---|
| `assistant` (`aborted:true`) | `assistant` (`aborted:true`) |
| **`user/text`** | `content_block_stop`, `message_delta`, `message_stop` |
| `content_block_stop`, `message_delta`, `message_stop` | **`user/text`** |
| `result/error_during_execution` | `result/error_during_execution` |

- Changelog: "Fixed `includePartialMessages` sending an interrupted reply's `message_stop` only after the interrupt notice".
- **Host:** closing on `result` is safe. Remove any workaround for stream events arriving after the marker.
- Unchanged on both: in `subagent_bg_interrupt`, the *subagent's* marker (with `parent_tool_use_id`) arrives after `result`.
- `interrupt_pending_approval` has the same order on both.

## 4. Other sequence differences: timing, class I
- `subagent_stop_bg`: `stop_task` raced the child's Bash. In 353 it won, so the child got a rejection result. **326 has the same sequence**; 331 and 332 do not.
- `subagent_bg_interrupt*`, delta versus child `tool_result`: 332 already differs from 331 in the same way.

## 5. Shape differences
**Worth using (A)**

| Field | Value and when | Use |
|---|---|---|
| `written_at` | `"2026-12-23T01:05:03.031Z"` on `system/*` (except `thinking_tokens`), `result`, `command_lifecycle`. Only on messages with no `timestamp`; never on stream events or control frames | Event time; fall back to receive time |
| `work_in_flight` (initialize) | `{background_tasks:0, session_crons:0, session_cron_list:[], busy:false}` | "Safe to kill or reload?". The extension calls a process idle when it is present, not `busy`, and both counts are 0. Absent means unknown |
| `task_notification.failure`, `remedy.kind:"api_error"` | `{message, details:"error type invalid_request, HTTP 400, request id …"}` when a subagent fails | Show `message`, fold `details` |
| `report_message_uuids` | 9 completed-agent notifications | Hide those child messages if you show the report. A later notice for the same task replaces the list |
| `task_notification.duration_ms` | `2069`, shell tasks only (0.3.334, public) | Show it |
| `tasks[].start_time` | epoch ms on `background_tasks_changed` | Timer when `task_started` was missed |
| `tool_result_meta[].call_ended` | `stopped_before_run`, `stopped_during_run`, `task_stopped` | Label stopped calls. `stopped_during_run` may have had effects. Name already in the 331 and 332 binaries |
| `menuDescription`, `descriptionEnding` | "Review the current diff or a PR for bugs"; `" (dynamic workflow)"` | `/` menu text: `menuDescription \|\| description`, keep the ending when cutting |
| Hook input `model`, `context_window` | `"claude-haiku-5-5"`, `{context_window_size:1000000}` (0.3.345, public). This is the model's window, not the compaction window | Optional |

**Optional or ignorable (I)**
- `parts`: `[{kind, length}]`. Lengths matched the text in all 7 results that have it. Pool doc: use it only if you know every kind and the lengths add up (UTF-16 units).
- `write_kind`: `"create"` on Write.
- `stop_kind`: `"user-rejected"`, only on subagent messages, for drawing. The 353 webview reads it.
- `result.tool_calls`: `{refused:{read_only,sent,may_change}, not_refused:{…}}`. Seen only in `tool_deny`; `permission_denials` already covers it.
- `command_lifecycle.idle`: `true`, seen once, on the `cancelled` frame in `queued_cancel`. It means no `result` is owed. The pool doc says **not to rely on it for an interrupt with `cancel_queued`**, and that absence proves nothing. Gated by the init capability `lifecycle_idle_v1`.
- `api_error_params`: `{server_message:"mock: overloaded"}` for 429/500/529, `{context_full:"single_exchange"}` for 400. The field name existed in 331; these values are new.
- `local_command_run`: `{command:"compact", args:""}` on the replayed `/compact` output row.
- `commands[].source`: `"workflow"`, on `deep-research` only.
- `hostLineRunsOwn`: `true` on `compact`, `autocompact`, `auto-mode-setup`. Tied to the host's own turn-source label.
- `host_worded_asks`, `host_worded_ask_rules`: both `true`. Pool doc: "Desktop host only"; the CLI accepts host-written words for a hook's `ask` card. Don't send them.
- `toolSearch`: `{enabled:true, mode:"tst", reason:"tst_enabled"}`. `apiProvider`: `"firstParty"` in `get_settings.applied`.
- `get_task_output` now returns `task_id` (0.3.347).

**`status.permissionMode` was not removed.** It appears only on the status sent when the mode changes. `plan_mode` no longer reaches that step, but the 353 probe still emits it for `plan` and `default` (`hermetic/transcript.ndjson`).

## 6. `flush` on control requests: class I
- It sits on the envelope, beside `request_id`: `"flush": true`.
- It is on all 38 `hook_callback` and all 3 `mcp_message` requests, and on none of the 8 `can_use_tool`.
- I found no documentation, and nothing in the SDK or extension bundle that reads it from a control request.
- Inferred: a hint to relays to pass the line on without batching, since the CLI is waiting on a machine answer. **Host:** nothing beyond answering promptly and tolerating unknown envelope fields.

## 7. Differences the shape diff can't show
- **Command order (0.3.346):** same 44 commands, common ones first (`compact, clear, goal, usage, code-review, …`). Don't rely on position. Class I.
- **Built-in plugins:** `cc-plugin-flag-gate`, `cc-plugin-flag` and `cc-plugin-verbs` (all `@builtin`) now also appear. The changelog says the verbs mod now runs in `-p`, SDK and IDE. Filter `path:"builtin"` from any user-facing plugin list.
- **New capabilities (init and/or initialize):** `lifecycle_idle_v1`, `rewind_replaces_restart_v1/v2`, `rewind_if_unanswered_v1`, `rewind_refuse_if_open_elsewhere_v1`, `side_question_message_v1`, `side_question_hooks_v1`, `mcp_set_servers_starts_in_v1`, `ask_remote_control_permission_v1`, `draft_activity_no_model_request_v1`, `file_attachments_keep_existing_v1`, `comment_images_v1`, `voice_call_talk_line_v1:next`. **Gone from init: `silent_resend_files_v1`**; check whether the host tests for it.
- **Agent `tool_use_result`:** `content` no longer starts with the `<tools-used-before-summary>` block (0.3.335). That text moved to `toolsUsedLine`; `adviceNotes` is new. The model-facing `tool_result` still has it. R only if the host strips that block.
- **Background Bash:** `tool_use_result` gains `backgroundOutputPath`.
- **Compaction summary:** the trailing "Continue the conversation from where it left off…" text is gone. R only if matched on.
- **Mock API:** 129 requests on each side, with the same tool sets and no new beta names. Three differences:
  - one extra `count_tokens` call (28 to 29);
  - `plan_mode` step 1 on Sonnet (section 1);
  - one fewer `subagent_child_stuck` request (the race in section 4).
- **Exit codes:** the same ten scenarios exit 1 on 326, 331, 332 and 353, with empty stderr. The probe exits 0.

## Not determined
- What 353's `can_use_tool` for `ExitPlanMode` holds when a plan file exists, and whether `ExitPlanMode {}` without a file is accepted. Needs the new scenario.
- System prompt size: the mock doesn't log it. The probe estimate is 11,000 tokens on both, but its mock always answers 1,000 per count, so this proves little.
- Exact versions for fields with none given. The names `work_in_flight`, `hostLineRunsOwn`, `report_message_uuids`, `autoWindowAhead` and `write_kind` are absent from the 332 binary, so they came after 2.1.332.
- The purpose of `flush` beyond inference.
- Whether a telemetry-on host already gets the 400K window.
