# Claude Code 2.1.326 → 2.1.332: runtime and changelog analysis

Checked 2026-12-08. Scope: CLI 2.1.326 → 2.1.332, SDK 0.3.326 → 0.3.332. All paths are relative to the repo root. The reference packages are under `reference/` (local only).

## Summary

1. **Message shapes:** recomputed over the 36 common mock scenarios plus the hermetic probe. Every change is additive. The new fields are `sandbox_enabled` (in `initialize` and `system/init`), `served_by_anthropic` (in `system/init`), `begun_message_ids` (in `result`) and `served_settings_state` (in `get_settings`; the probe shows it, the mock runs do not). The diff reported no BREAK items.
2. **Sequences:** 3 scenarios differ. All 3 differences are timing races between a subagent's Bash result and other traffic, with no protocol change. The INFO item "`tool_result_meta` optional → always present" comes from one of those races (`subagent_stop_bg`), not from a change in the CLI.
3. **Probe values:** the catalog (models, permission modes, agents, output styles, builtin commands) is unchanged apart from the new `sandbox_enabled` key. Two things the catalog does not track did change:
   - `capabilities` gained `mcp_call_soft_error_result_v1` and `get_usage_detached_v1`, and `system/init` also gained `withdrawn_tools_v1`.
   - The JSON-RPC `id` that the CLI sends to an SDK MCP server is a **number** again (it was the string `"800be771:1"` in 2.1.326). That matches SDK 0.3.327's revert.
4. **Changelogs:** 874 CLI bullets (166 of them `[VSCode]`) and 50 SDK bullets. The cross-check tool's coverage numbers are unreliable because it matches substrings. Counted strictly:
   - CLI: 4 of 23 binary-diff entries are explained and 1 partly. 6 are extractor or minifier artifacts (5 whole entries, plus the `-elicitation` half of `controlRequestsSent`), 1 is cosmetic and 12 are real but silent.
   - SDK: 17 of 29 entries are explained by the SDK changelog and 2 partly, 3 only by the CLI changelog, and 7 are silent.
5. **What a host must do:** these changes come from the changelogs and `sdk.d.ts`, not from the shape diff.
   - Set `isSynthetic: true` on mid-turn text that the user did not type.
   - Echo the SDK MCP `id` as received; it can be a number of 1,048,576 or more.
   - SDK users only: two breaking option validations in 0.3.327, and `setPermissionMode()` now resolves with `{ mode }`.
   - Treat `sandbox_enabled` as `true | false | "unknown"`, where an absent field means no claim (not "off").
   - Nothing in the recordings is breaking.

## How this was measured

- Shapes: `node verification/shape.mjs infer` over `runs/v2.1.{326,332}/mock/<36 common>/transcript.ndjson`, run once with `hermetic/transcript.ndjson` (69 message keys) and once without it (52 keys); then `shape.mjs diff`. The committed `hermetic.shapes.json` files gave the same diff.
- Sequences: `shape.mjs seq` per scenario on both sides. My output for 2.1.332 matches the committed `seq.txt` byte for byte in all 36 scenarios.
- Catalog: `shape.mjs catdiff runs/v2.1.326/hermetic.catalog.json runs/v2.1.332/hermetic.catalog.json`.
- Values: Python scripts (run with `-I`) that compare responses field by field, normalize content per scenario (ids, run ids, paths, durations and mock port removed) and read binary schema text with `mmap`. The scripts and intermediate files are in the scratch folder `c332/a-rt/`.
- Process exits: 26 scenarios exit 0 and 10 exit 1 on **both** versions. The 10 are `error_400/429/500/529`, `interrupt`, `interrupt_pending_approval`, `max_turns`, `queued_cancel`, `subagent_bg_interrupt` and `subagent_interrupt`; each ends on an `is_error` result. The brief's "all 36 exit 0" is therefore not literally true, but nothing changed between the versions (see "Corrections").
- Each version has only one recording, so the "two runs must diff empty" check could not be repeated for 2.1.332.

## A1. Shape changes

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `initialize.sandbox_enabled` | New. `false` in all 37 `initialize` responses (36 scenarios, plus the second run of `resume`) and in the probe. The binary schema types it as `boolean \| "unknown"`: "'unknown' when the read failed … Absent means no claim, never off". It is sent here because "a first prompt's own shell commands run ahead of the first system/init". It is left out on lanes that redact what they persist. | `runs/v2.1.332/mock/*`, `runs/v2.1.332/hermetic`; binary 2.1.332 literal `sandbox_enabled:dt([M(),O("unknown")]).optional()` | Verified | I (A only for a host that runs its own programs in the session folders) |
| `system/init.sandbox_enabled` | New. `false` in all 48 `system/init` messages. Schema text: a host that runs its own programs in the session's folders "reads true as: what this session wrote there is a sandboxed writer's"; it should treat `'unknown'` as possibly on. It is omitted over the Remote Control bridge and by the hosted worker. | same | Verified | I |
| `system/init.served_by_anthropic` | New, `false` in all 48. Schema text: true "when this session's model requests go to Anthropic's own API: the first-party provider, with no other base URL or socket". It is false under the mock because `ANTHROPIC_BASE_URL` points at 127.0.0.1. It is "absent where the process can't tell" and "tells routing alone: a host that sends the session's content to Anthropic must also check ZDR, HIPAA and analytics_disabled". | same; binary literal `served_by_anthropic:M().optional().describe("@internal True when …` | Verified (value). Inferred that the mock base URL is the reason it is `false` | I (A for gating features that send content to Anthropic) |
| `result.begun_message_ids` | New. It lists, in order, the API `msg_*` ids of the **main-thread** responses that began streaming in this turn; subagent messages are not included. In `subagent`, for example, `["msg_mock0053","msg_mock0061"]` leaves out the child's `msg_mock0056`. Values seen across 48 results: <br>• API error results (`error_400/429/500/529`): `[]`, because the synthetic assistant message has a UUID, not a `msg_` id. <br>• Interrupts and `max_turns`: the ids that began. <br>• `/compact` turn: absent, because no model was called. <br>Schema text: "Only where partial messages are on … Empty where none began … Absent … where the turn called no model, threw or only ended a stopped permission card". In the code it is emitted only when `includePartialMessages` is on. | `runs/v2.1.332/mock/{subagent,error_429,compact,interrupt,max_turns}`; binary literals `begun_message_ids:P(o()).optional()` and `hs=()=>ln?{begun_message_ids:[...jr]}:void 0` | Verified | A: on an interrupt, a host can match streamed partial bubbles to the result and drop ids that never produced an `assistant` message. No action required. |
| `get_settings.served_settings_state` | New, probe only: `"ineligible"` under an API key. Enum: `ok`, `pending`, `stale_cache`, `failed`, `ineligible`. It says where the organization's server-managed settings stand. | `runs/v2.1.332/hermetic/transcript.ndjson`; binary literal `served_settings_state:U(["ok","pending","stale_cache","failed","ineligible"])` | Verified | I |
| `user/tool_result.tool_result_meta` optional → always present | Not a CLI change. In 2.1.326 the single tool_result without meta was the rejected Bash call in `subagent_stop_bg`. In 2.1.332 the Bash call finished before `stop_task` arrived, so no rejection was recorded (see A2). | both `subagent_stop_bg` transcripts | Verified | I. Keep treating `tool_result_meta` as optional. |

The binary contains `sandbox_enabled` (4 hits in 2.1.326, 10 in 2.1.332), but 2.1.326 never emitted it on the wire. None of the four new fields appears in `sdk.d.ts` or `sdk.mjs` 0.3.332, so they are internal (Verified, by grep of both packages).

## A2. Sequence differences

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `subagent_bg_interrupt` | A subagent's `user/tool_result` ("child-ran") and a main-thread `text_delta` swapped order. The subagent's Bash took 270 ms after its hook in 2.1.326 (1471→1741 ms) and 274 ms in 2.1.332 (1502→1776 ms). The main thread's mock deltas arrive every ~150 ms, landing at 1746 ms in 2.1.326 and 1770 ms in 2.1.332. Which one comes first depends on a few milliseconds. | `runs/v2.1.{326,332}/mock/subagent_bg_interrupt/transcript.ndjson` (the `ms` field) | Verified | Timing |
| `subagent_bg_interrupt_affordance` | The same race. The tool_result came 15 ms before a delta in 2.1.326 (1723 vs 1738 ms) and 8 ms after one in 2.1.332 (1746 vs 1754 ms). | same scenario | Verified | Timing |
| `subagent_stop_bg` | The harness sends `stop_task` about 265 ms after the child's hook reply (1485→1750 ms in 2.1.326, 1446→1713 ms in 2.1.332). <br>• In 2.1.326 the child's Bash had not finished, so it was rejected: the tool_result is "The user doesn't want to proceed with this tool use…" with no meta, followed by "[Request interrupted by user for tool use]". <br>• In 2.1.332 Bash finished at 1693 ms, 20 ms before the stop: tool_result "child-ran" with meta, then "[Request interrupted by user]". <br>The 2.1.326 adoption report already called this scenario a race. | `runs/v2.1.{326,332}/mock/subagent_stop_bg/transcript.ndjson` | Verified | Timing. Follow-up: give the harness a fixed ordering (stop before the child's tool can finish) |

The other 33 scenarios have identical sequences.

## A3. Catalog and value differences

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| Catalog | The only change is `+ initialize_keys: sandbox_enabled`. Unchanged: models (`default`/`opus` → `claude-opus-5-5`, `fable` → `claude-fable-5-2`, `haiku` → `claude-haiku-5-5`, `sonnet` → `claude-sonnet-5-5`), `unavailable_models` (empty), permission modes (`acceptEdits, auto, bypassPermissions, default, dontAsk, plan`), agents (5), output styles (5), builtin commands (44), accepted subtypes (11), model capability keys (10). | `shape.mjs catdiff`; a key-by-key comparison of both `hermetic.catalog.json` files | Verified | I |
| Hook events | Empty on both sides: the hermetic probe does not call `get_hooks_listing`, so `PreSkillShellCommand` was not checked at runtime. | `hermetic.catalog.json` `hook_events: []` | Verified (gap) | see "Not determined" |
| `initialize.capabilities` | Gains `mcp_call_soft_error_result_v1` and `get_usage_detached_v1`. The first is the feature flag for the new `mcp_call.soft_error_result`; the second is for a detached `get_usage`. | probe and mock `initialize` responses; `sdk.d.ts` 0.3.332 doc for `soft_error_result` ("Feature-detected as `mcp_call_soft_error_result_v1`"); binary literal "a CLI that does not list the capability get_usage_detached_v1 may ignore it" | Verified | A (feature detection) |
| `system/init.capabilities` | Gains `withdrawn_tools_v1`, `mcp_call_soft_error_result_v1` and `get_usage_detached_v1`. `tools`, `slash_commands`, `mcp_servers`, `skills` and `agents` are unchanged in `mcp_tool`. | `runs/v2.1.{326,332}/mock/mcp_tool` | Verified (presence). The meaning of `withdrawn_tools_v1` is not determined | I |
| SDK MCP JSON-RPC `id` | The CLI's `mcp_message` to the probe's SDK server has `"id": 1` in 2.1.332 and `"id": "800be771:1"` in 2.1.326. The host's response echoes it. This is the wire evidence for SDK 0.3.327: "Changed the JSON-RPC `id` of requests to an SDK MCP server back from a string to a number". 0.3.330 adds that an `id` can be 1,048,576 or more while an earlier request is unanswered. | `runs/v2.1.{326,332}/hermetic/transcript.ndjson` | Verified | R. The 2.1.326 report's R item ("string id") is reversed: echo `id` exactly as received, number or string |
| Command descriptions | `/code-review` ("plus broken CLAUDE.md rules and cleanups…") and `/clear` ("loops carry over, and the old one stays in /resume") changed. Names, count and `builtin` flags are unchanged. | probe `initialize.commands` | Verified | I (the `/` menu reads `initialize.commands`) |
| `set_permission_mode` reply | Unchanged on the wire: `{"mode":"plan"}` and `{"mode":"default"}`, and error code `invalid_mode` with the same mode list. The SDK 0.3.332 change is typing only. | probe and `plan_mode`, both versions | Verified | I for a raw-protocol host |
| `get_context_usage` | System prompt bucket 10000 → 11000 tokens, Skills 2064 → 2067. The values are quantized by the mock's `count_tokens`. | probe | Verified (values). Inferred that the system prompt is slightly larger | I |

## A4. Content changes beyond shapes

The comparison covered `result` (`subtype`, `is_error`, `terminal_reason`, `api_error_status`, `api_error_type`, `result` text, `errors`, `num_turns`, `stop_reason`, denials), every `system/*` message other than init/status/progress, tool_result and user text, assistant text and error flag, `can_use_tool` / `hook_callback` requests with their permission suggestions, and control errors. Ids, run ids, timestamps, paths and the mock port were normalized.

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `compact` | `compact_boundary.compact_metadata.post_tokens` 2492 → 2511 | `runs/v2.1.{326,332}/mock/compact` | Verified | I |
| `subagent_stop_bg` | Tool_result text and interrupt text differ, from the race in A2 | as A2 | Verified | Timing |
| `error_400/429/500/529` | `api_error_type` (`invalid_request_error`/`rate_limit_error`/`api_error`/`overloaded_error`), `terminal_reason` and the result text are identical apart from the mock gateway port (8792 vs 8794, a harness value) | the four scenarios | Verified | none |
| All other scenarios | No content difference after normalization: `task_notification`, `summary_is_report`, `api_retry`, `permission_suggestions` and the interrupt texts all match. `task_notification.output_file` was already present for foreground subagents in 2.1.326, so SDK 0.3.331's bullet on it shows no difference here. | content-diff script output | Verified | none |
| Debug-log warnings and errors | The only difference is a `[Stall] tool_dispatch_end … outcome=error` line in 2.1.326 only, which is the `subagent_stop_bg` race | `runs/*/mock/*/debug-*.log` | Verified | none |

## B1. Changelog per release

Bullet counts were recomputed from `verification/changelog-cli-326-332.json`, and they agree with a direct parse of `reference/changelogs/CHANGELOG.md`.

| Release | CLI bullets | of which `[VSCode]` | protocol-flagged | SDK bullets (0.3.N) | SDK protocol-flagged |
| --- | --- | --- | --- | --- | --- |
| 2.1.327 | 173 | 10 | 87 | 9 | 7 |
| 2.1.328 | 144 | 3 | 81 | 10 | 9 |
| 2.1.329 | 130 | 17 | 61 | 10 | 8 |
| 2.1.330 | 142 | 28 | 67 | 8 | 7 |
| 2.1.331 | 135 | 78 | 33 | 8 | 7 |
| 2.1.332 | 150 | 30 | 65 | 5 | 4 |
| Total | 874 | 166 | 394 | 50 | 42 |

Changes that matter to a program driving the CLI:

| Release | Item | Change (quoted briefly) | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- | --- |
| 327 | SDK options | "Breaking: Changed `query()`, `startup()` and `prewarm()` to refuse options that can't be sent to Claude Code" | SDK changelog 0.3.327 | Verified (text) | B for SDK hosts |
| 327 | Hook options | "Breaking: Changed hook options to require arrays" | SDK changelog 0.3.327 | Verified (text) | B for SDK hosts that pass a Set or object |
| 327 | SDK MCP id | "Changed the JSON-RPC `id` … back from a string to a number"; 0.3.326's fix for lost results is reverted | SDK changelog; probe (A3) | Verified | R |
| 327 | Agent `mcpServers` | "Deprecated `createSdkMcpServer()` servers in an agent's `mcpServers`: ignored with a warning" | SDK changelog; `sdk.d.ts` doc comment | Verified | R |
| 327 | `claude -p` start | "Fixed `claude -p` hanging before its first request when the fetch of a model's settings stalled … after 10 seconds"; the first subagent on a model waits "10 in `claude -p`" seconds for that model's settings | CLI 327#34, 327#155 | Verified (text) | I |
| 327 | Permissions tightened | "Changed what counts as inside a working directory, so some paths now ask for permission"; `blockReadsOutsideWorkingDirectories` asks or denies more often | CLI 327#134–136 | Verified (text) | U: expect more `can_use_tool` |
| 328 | `mcp_tool` hooks | "Added `"onFailure": "block"` for `mcp_tool` hooks" | CLI 328#1; `diff-sdk` `settings › hooks` | Verified | A |
| 328 | Deferred tools | "Added `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME`, which lets a host stop `claude -p --resume` … from running a tool call that a hook deferred" | CLI 328#4; `diff-bin` `envVars` | Verified | A |
| 328 | Managed PostToolUse | "no longer fire for calls refused before they ran" | CLI 328#126 | Verified (text) | U |
| 328 | Open question at close | "Claude Desktop and Agent SDK sessions on third-party providers or with telemetry or feature flags off … end the turn when closed with a question open" | CLI 328#132 | Verified (text) | U |
| 329 | Managed hooks | Warning when managed hooks fail to load: `system/informational` tagged `managed_hooks_not_loaded` | CLI 329#1; SDK 0.3.329 | Verified (text); not in the recordings | R |
| 329 | Rewind | Headless rewind/fork no longer goes ahead while a message is queued; it is refused with "commands queued" | CLI 329#46; SDK 0.3.329 | Verified (text) | R (retry on that error) |
| 329 | Keychain error | `error` is now `invalid_request`, not `authentication_failed`, and `api_error_status` is `null`, not 401 | SDK 0.3.329 | Verified (text) | R (error copy) |
| 329 | Setting | `permissions.workingDirectoriesExclude`, "read only from `--settings` and settings the host sends" | SDK 0.3.329; `diff-sdk`/`diff-settings` | Verified | A |
| 330 | Invalid settings | Warning tagged `settings_not_in_effect` when `settings` or a settings file fails validation | SDK 0.3.330 | Verified (text) | R |
| 330 | `fast_mode_state` | The `initialize` response's `fast_mode_state` now describes the session's model, not the default model | SDK 0.3.330 | Verified (text) | I |
| 330 | `claude -p` exit | Exits 1 with an error on a full disk, where it used to exit 0 silently | CLI 330#41 | Verified (text) | I |
| 330 | `max_tokens` retry | Removed in 329 (329#112), restored in 330 (330#86): no net change | CLI | Verified (text) | I |
| 331 | Startup failure | "Added `sideload_flags_disabled` to `startup_failure_reason`" | SDK 0.3.331; `diff-sdk` `stringEnums › SDKStartupFailureReason` | Verified | R |
| 331 | Edit/Write results | Now report that `canUseTool` changed the text through `updatedInput` | SDK 0.3.331 | Verified (text) | I |
| 331 | `rewindFiles` | Refused under a managed `fileCheckpointingEnabled: false` | SDK 0.3.331; `sdk.d.ts` doc comment | Verified | R |
| 332 | Hook event | "Added a `PreSkillShellCommand` hook event" | CLI 332#1; `diff-sdk` `stringEnums › HookEvent` | Verified (static only) | A |
| 332 | Mid-turn messages | "mark relayed text `isSynthetic: true`": mid-turn messages count as the user's from Opus 4.8 on | CLI 332#103; SDK 0.3.332 | Verified (text) | A, and a host action |
| 332 | `setPermissionMode()` | Now resolves with `{ mode }` or `undefined` | SDK 0.3.332; `diff-sdk` `queryMethods › setPermissionMode` | Verified | A (record the returned mode) |
| 332 | `--model default` | "move to an older model when that model isn't available, instead of stopping with an error" | CLI 332#100 | Verified (text) | U (the model shown may differ from the one asked for) |
| 332 | MCP skills | "Added skills from MCP servers (beta). They show as `server:skill` in the `/` menu" | CLI 332#0 | Verified (text) | I (the `/` menu reads `initialize.commands`) |

## B2. Surface-change bullets mapped to diff entries

This table covers every Added, Changed, Removed or Deprecated bullet that names a flag, setting, environment variable, hook event, protocol field or SDK API, plus the protocol-relevant Fixed bullets. "No surface entry" means no `diff-*-326-332` file has an entry for it.

| Bullet | Diff entry | Verified or Inferred |
| --- | --- | --- |
| 327#1 `claude mcp add-json <name> -` (stdin) | No surface entry (a positional `-`, not a flag) | Verified |
| 327#5 header `x-claude-code-managed-settings-checksum` | No surface entry | Verified |
| 327#6 `attributionProject` billing group | `diff-settings` `attributionProject`, `attributionProjectPolicy.default` (description) | Verified |
| 327#7 `/tui classic` | `diff-bin` `slashCommands › /tui` ("(classic \| fullscreen)") | Verified |
| 327#107 `CLAUDE_CODE_DISABLE_SHELL_HEAD_START` | `diff-bin` `envVars`? Not among the added names, so it predates 2.1.326 or was missed | Inferred |
| 327#135/136 `permissions.blockReadsOutsideWorkingDirectories` | No surface entry (behaviour only) | Verified |
| 328#1 `onFailure` for `mcp_tool` hooks | `diff-sdk` `settings › hooks` (`onFailure?: 'continue' \| 'block'`) | Verified |
| 328#4 `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME` | `diff-bin`/`diff-sdkmjs`/`diff-ext` `envVars` | Verified |
| 328#5 `allowManagedModsOnly` | No surface entry | Verified |
| 328#10 `--metadata key=value` (self-hosted runner) | `diff-bin` `cliHiddenFlags › --metadata` | Verified |
| 328#125, 330#103 `deniedMcpServers` | `diff-settings` `deniedMcpServers` (description) | Verified |
| 328#128/129 `CLAUDE_CODE_FORK_SUBAGENT`, `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` | No surface entry (names not among the env vars added) | Verified |
| 329#2 `/loop` wakeups etc. in `/tasks` | `diff-bin` `slashCommands › /tasks` ("this session's background work"). Probably also explains `/loops` removed | Verified (/tasks); Inferred (/loops) |
| 329#111 Stop/SubagentStop `background_tasks` lists `monitor` | No surface entry | Verified |
| 330#0 Enterprise Admin Console sign-in | Probably `diff-bin` `cliHiddenFlags › --organization-gateway` (on `claude auth login`: "Sign in to your organization's gateway through its identity provider") | Inferred |
| 330#2 `CLAUDE_CODE_FULL_SIGN_IN_LINK` | `diff-bin` `envVars` | Verified |
| 330#6 `claude plugin install --json` fields | No surface entry. The hidden `--json` in `diff-bin` belongs to `claude auth logout`, not to plugin install | Verified |
| 330#101 recurring tasks run 30 days | `diff-sdk` `tools › CronCreateOutput` (+`maxAgeMs`; doc 7 → 30 days) | Verified |
| 331#4 `CLAUDE_CODE_DISABLE_RESPONSE_COMPRESSION` | `diff-bin` `envVars` | Verified |
| 331#5 `CLAUDE_GATEWAY_IDP_CONNECT_BY_HOSTNAME` | No surface entry (not a `CLAUDE_CODE_*` name) | Verified |
| 331#7 plugin `optionalDependencies` | No surface entry | Verified |
| 332#1 `PreSkillShellCommand` | `diff-sdk` `stringEnums › HOOK_EVENTS/HookEvent`, `exports › PreSkillShellCommandHookInput/…SpecificOutput/HookInput/SyncHookJSONOutput` | Verified |
| 332#103 `isSynthetic` | No surface entry (already in `sdk.d.ts` 0.3.326) | Verified |
| 332#110 `/autocompact` | Related: `diff-bin` `cliFlags › --autocompact` ("at least 100k tokens", was "100k–1M") and the settings `autoCompactWindow` doc. The upper limit was removed silently | Verified (text); Inferred (link) |
| SDK 0.3.327 hook arrays and option validation | No surface entry (runtime validation) | Verified |
| SDK 0.3.327 SDK MCP id back to a number | No static entry. Runtime: probe `mcp_message.id` (A3) | Verified |
| SDK 0.3.327 `createSdkMcpServer` in agent `mcpServers` deprecated | No diff entry (doc comment only in `sdk.d.ts`) | Verified |
| SDK 0.3.328 `onFailure` for `mcp_tool` hooks | `diff-sdk` `settings › hooks` | Verified |
| SDK 0.3.328 `resolveSettings()` re-reads every 6 hours on Windows | `diff-sdk` `exports › ResolveSettingsOptions` (+`registryPolicyFingerprint`), `ResolvedSettings` (+`registryPolicyDifferedFromFingerprint`) | Verified |
| SDK 0.3.329 `workingDirectoriesExclude` | `diff-sdk` `settings › permissions`; `diff-settings` `permissions.workingDirectoriesExclude` | Verified |
| SDK 0.3.329 `managed_hooks_not_loaded`; 0.3.330 `settings_not_in_effect` | No surface entry (informational tags are not extracted) | Verified |
| SDK 0.3.331 `sideload_flags_disabled` | `diff-sdk` `stringEnums › SDKStartupFailureReason` | Verified |
| SDK 0.3.331 `processing_at` in `getCcrEvent()` | No surface entry (the browser SDK is not tracked) | Verified |
| SDK 0.3.331 `task_notification.output_file` for foreground subagents | No surface entry. The field was already in the 2.1.326 recordings | Verified |
| SDK 0.3.332 `tool_result_meta[].rewritten_by_plugin` | No surface entry: present in `sdk.mjs` and the binary, absent from `sdk.d.ts` | Verified |
| SDK 0.3.332 `setPermissionMode()` → `{ mode }` | `diff-sdk` `queryMethods › setPermissionMode`, `controlResponses`/`exports › SDKControlSetPermissionModeResponse`, `exports › Query` | Verified |

## B3. Coverage recomputed

**The tool's numbers.**
- CLI: 16 of 23 binary-diff entries explained, 7 silent (`changelog-cli-326-332.json`).
- SDK: 10 of 29 explained, 19 silent (`changelog-sdk-326-332.json`).

**Why they are unreliable.** `tools/extract-changelog.py` marks an entry explained if the normalized key appears anywhere in the concatenated changelog text (alphanumerics only). That causes errors in both directions:
- False explained: `loops` matches "`/loop`'s", `access` matches any "access", `name`, `with`, `effort` and `json` match unrelated text, and `elicitation` matches a logging bullet.
- False silent: `PreSkillShellCommandHookInput` and `SDKControlSetPermissionModeResponse` are covered by bullets that name the feature but not the type.

**Strict CLI count (23 entries).**

| Group | Entries | Count |
| --- | --- | --- |
| Explained | `--metadata` (328#10), `/tasks` (329#2/#110), `/tui` (327#7, which the tool marked silent), `/teleport` (329#10, weak) | 4 |
| Partly explained | `envVars` (+62 −12; 4 of the added names appear in 327–331 bullets) | 1 |
| Extractor or minifier artifacts | `--effort` and `--with`: same text, only the template variable was renamed (`${Hi.join` → `${ba.join`). `/stickers`: the description moved into a variable, so the hash is of an empty string. `/fast` and `/ultraplan`: getter templates (Inferred). The `-elicitation` half of `controlRequestsSent` is also an artifact (see below). | 5 entries + ½ |
| Cosmetic | `/status` (a comma was added) | 1 |
| Real but silent | `--autocompact`, `--name` ("Also names a new cloud session."), `--restricted` ("starts no plugin language servers"), hidden `--hold-repository-while-parked`, `--initialize-fields`, `--json` (on `auth logout`), `--organization-gateway`, `/access`, `/clear`, `/loops` removed, `controlRequestsSent` (+`prompt_draft_activity`), `subtypeLiterals` (+10) | 12 |

**Strict SDK count (29 entries).**

| Group | Entries | Count |
| --- | --- | --- |
| Explained by the SDK changelog | `setPermissionMode`, `SDKControlSetPermissionModeResponse` ×2, `Query`, `settings › hooks`, `settings › permissions`, `Settings`, `HOOK_EVENTS` ×2, `HookEvent` ×2, `HookInput`, `PreSkillShellCommandHookInput`, `…HookSpecificOutput`, `SyncHookJSONOutput`, `ResolveSettingsOptions`, `ResolvedSettings` | 17 |
| Partly explained | `SDKStartupFailureReason` ×2: `sideload_flags_disabled` is explained, `initialize_fields_not_delivered` is not | 2 |
| Explained only by the CLI changelog | `CronCreateOutput` (330#101), `ReportFindingsInput`/`Output` (the `severity` field matches 328#124's Important/Pre-existing/Nit) | 3 |
| Silent | `mcp_call.soft_error_result`, `ArtifactOutput` (+`listedKind`), `MonitorOutput.keptInSandboxByCheck`, `allowNestedModelAccessUnderForceLogin`, `desktopMcpServersListScope`, `downloadsMirrorUrl`, `SDKMessageOrigin.subkind` + `'external-event'` | 7 |

**The significant silent changes:**

| Item | Change | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| `/loops` removed | Gone from the binary's command table (2.1.326: "List, create, and delete loops"). It was never in the hermetic `initialize.commands`, so the 44 builtin commands are unchanged. `/clear` now says "loops carry over", and `/tasks` lists `/loop` wakeups (329#2). | `diff-bin` `slashCommands › /loops`; binary command descriptions | Verified (removal); Inferred (replaced by `/tasks`) | I |
| `controlRequestsSent` loses `elicitation` | **Extractor artifact.** 2.1.332 builds the request in a helper that returns `{subtype:"elicitation",mcp_server_name,…}`, which the regex `request({subtype:` no longer matches. The literal is still there. `diff-ext` and `diff-sdkmjs` show no removal. | binary 2.1.332 literal `return{subtype:"elicitation",mcp_server_name:e` | Verified | none. Fix the extractor regex |
| `prompt_draft_activity` sent by the extension and SDK | The VS Code extension 2.1.332 now calls `query.notePromptDraftActivity()` from webview typing, fire-and-forget. `sdk.mjs` has the method but it is not in `sdk.d.ts`. CLI schema text: "Send it at the first key and about every 10 seconds while typing … Between turns the CLI may use the time to get the next request ready". The CLI handled it already in 2.1.326. The 2.1.326 report filed it as an internal cloud subtype and a non-goal. | `diff-ext`/`diff-sdkmjs` `controlRequestsSent`; `reference/vsix-2.1.332/x/extension/extension.js`; binary describe text | Verified | A (Observed): optional pre-warm while the user types |
| Hidden flags | `--initialize-fields <names>`: "Read these fields of the initialize control request in place of their flags … settings for --settings, disallowedTools for --disallowedTools … (SDK use only; requires --await-initialize)". `sdk.mjs` 0.3.332 passes it from undocumented options `settingsViaInitialize`/`disallowedToolsViaInitialize`, with the new startup failure reason `initialize_fields_not_delivered`. `--hold-repository-while-parked`: for a host's spare process. `--organization-gateway`: `auth login`. `--json`: `auth logout`. | binary option text; `sdk.mjs` 0.3.332 | Verified | A (later): keeps `settings` and `disallowedTools` off argv, like `mcpServersDelivery` |
| `sandbox_enabled`, `served_by_anthropic`, `begun_message_ids`, `served_settings_state` | Wire-only, `@internal`, in neither changelog | A1 | Verified | I/A |
| New capabilities | `mcp_call_soft_error_result_v1`, `get_usage_detached_v1`, `withdrawn_tools_v1` | A3 | Verified | A/I |
| `mcp_call.soft_error_result` | Asks for the tool's own `isError` result, returned as a success reply with `isError: true`; feature-detected by the capability. "A sender that takes the success subtype for the tool's success must not set it." | `diff-sdk` `controlRequests › mcp_call`; `sdk.d.ts` 0.3.332 | Verified | A |
| `PreSkillShellCommand` | Covered by the changelog (the tool's "silent" is wrong). Input carries `tool_name`, `tool_input.command`, `command_name`, `invoked_by` (`user`/`claude`/`other`). Output: `permissionDecision`; `updatedInput` is "Never applied". | `sdk.d.ts` 0.3.332 | Verified | A |
| `SDKControlSetPermissionModeResponse` | Covered by 0.3.332's `setPermissionMode` bullet (the tool's "silent" is wrong). `mode?` is optional: "`claude -p` names it; other hosts may answer with no payload". | `sdk.d.ts` 0.3.332 | Verified | A |
| Settings | `downloadsMirrorUrl` (Claude for Government mirror), `desktopMcpServersListScope` (desktop app only), `allowNestedModelAccessUnderForceLogin` (self-hosted runner) | `diff-settings`, `diff-sdk` | Verified | I |
| `SDKMessageOrigin.subkind` `'external-event'` | New enum value on message origins | `sdk.d.ts` diff | Verified | R (treat enums as open) |

## B4. Behaviour changes announced only in Fixed or Improved bullets

| Item | Change (quoted briefly) | Evidence | Verified or Inferred | Class |
| --- | --- | --- | --- | --- |
| Shell start-up before approval | "shell start-up files may now run before it's approved, even if it's refused; set `CLAUDE_CODE_DISABLE_SHELL_HEAD_START=1` to turn this off" | CLI 327#107 ("Improved") | Verified (text) | U. Affects hosts that rely on deny meaning "nothing runs" |
| Headless resume | "Fixed headless sessions losing stored messages on resume when a message was sent again with the same UUID" | 327#22 | Verified (text) | I |
| Background agents and `canUseTool` | Fixed a background agent being reported as still running after waiting 30 s or more on a permission prompt | 327#58; SDK 0.3.327 | Verified (text) | I |
| Interrupt and background agents | "Fixed the model saying background agents were still running after an SDK interrupt had stopped them" | 328#52; SDK 0.3.328 | Verified (text) | I |
| `stopTask` race | "Fixed Claude still waiting for a background agent that `stopTask()` stopped just as it finished" | 330#36; SDK 0.3.330 | Verified (text). The same race the harness hits in `subagent_stop_bg` | I |
| `-p --continue` hook environment | Variables a `SessionStart` hook writes to `CLAUDE_ENV_FILE` now reach Bash with `continue` | 330#40; SDK 0.3.330 | Verified (text) | I |
| `--continue`/`--resume` | No longer open an empty session when the last saved message has a bad timestamp | 330#13 | Verified (text) | I |
| `reload_plugins` | A removed plugin's MCP server no longer stays connected in headless sessions | 329#37; SDK 0.3.329 | Verified (text) | I |
| `listSessions()` | Without a limit it no longer opens every transcript at once, which could leave sessions out | SDK 0.3.331 | Verified (text) | I (archive and history view) |
| Foreground fork | "Fixed headless and cloud sessions reporting a foreground fork's Agent call as finished the moment the fork started" | 332#44 | Verified (text) | I (agent map) |
| Usage limit | "Fixed a usage limit being reported as reached to Remote Control, IDE and SDK clients after it had already reset" | 332#20 | Verified (text) | I |
| API error text | Raw "JSON Parse error" / "The operation was aborted." are no longer shown when a non-streaming retry breaks | 332#37 | Verified (text) | I |
| `--fallback-model` | A family name is no longer dropped when `availableModels` allows only an older version | 332#25 | Verified (text) | I |
| Memory | Lower memory use in `claude -p` and SDK sessions; idle sessions release large tool-result data after 30 s; `--replay-user-messages` no longer keeps echoes | 329#88, 332#94; SDK 0.3.329 | Verified (text) | I |
| `--disallowedTools` | Fixed for some rules with parentheses | 327#16 | Verified (text) | I |
| `--agents` | Agents passed with `--agents` are no longer lost once plugins load | 327#30 | Verified (text) | I |
| `auth login` exit code | Now exits 1 when the login could not be saved | 332#8 | Verified (text) | I |

## Corrections to the brief

| Item | Brief said | Found | Verified or Inferred |
| --- | --- | --- | --- |
| Exit codes | "All 36 scenarios exit 0 on 2.1.332" | 26 exit 0 and 10 exit 1, the same set as 2.1.326. These are the error and interrupt scenarios, where the last result has `is_error`. | Verified (`harness_exit` records) |
| Shape list | four ADOPT fields | There is also `get_settings.served_settings_state`. It appears only when the probe is included; the 36 mock scenarios alone do not show it. | Verified |
| Catalog | only `+ sandbox_enabled` | Correct, but the catalog does not track `capabilities` (3 new values) or the SDK MCP id type. Both changed (A3). | Verified |
| "controlRequestsSent losing elicitation" | silent change | Extractor artifact; the request is still built in 2.1.332 | Verified |
| `PreSkillShellCommand`, `SDKControlSetPermissionModeResponse` | named as silent | Both are explained by SDK 0.3.332 bullets; the matcher missed them | Verified |
| Changelog coverage 16/23 and 10/29 | tool output | Strict counts are in B3 | Verified |

## Not determined

- **`PreSkillShellCommand` at runtime:** the probe does not call `get_hooks_listing` and no scenario uses it. The static evidence is `sdk.d.ts` only.
- **Values in a real first-party session:** `served_by_anthropic` and `sandbox_enabled` were never `true` or `"unknown"` in these runs. A real first-party session, or one with the sandbox on, would show them.
- **`withdrawn_tools_v1` and `get_usage_detached_v1`:** their meaning was not read beyond the capability names and one line of schema text.
- **Determinism:** each version has one run, so there is no 2.1.332 run-to-run check. The three timing differences show the subagent scenarios are race-prone near 265–275 ms.
- **Wire behaviour not exercised by the mock:**
  - `begun_message_ids` with `--include-partial-messages` off; the code says it is then absent.
  - Interaction with `rewritten_by_plugin`, which needs a mod `session.append` hook.
  - `isSynthetic` handling under Opus 4.8+.
- **Whether `/access` relates to 332#7:** 332#7 adds the Cyber Verification Program tier to the startup header, and `/access` is "View the verification programs your account is in". That they are the same feature is a guess.
- **`CLAUDE_CODE_DISABLE_SHELL_HEAD_START`:** it is not among the env vars added in `diff-bin`, although 327#107 introduces it. Either the name predates 2.1.326 or the extractor missed it. Not checked.
