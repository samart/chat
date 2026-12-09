# Claude Code 2.1.326 → 2.1.332: Agent SDK analysis

**Summary**

1. Nothing a raw-protocol host sends or reads was removed or renamed. All 29 entries in `diff-sdk-326-332.md` are additive or widen a type. The single typed break is for TypeScript callers: `Query.setPermissionMode()` now returns `Promise<SDKControlSetPermissionModeResponse | undefined>` instead of `Promise<void>`.
2. The default for `mcpServersDelivery` did **not** change. It is still `'argv'`, still deprecated, and still warned about with the same `CLAUDE_SDK_MCP_SERVERS_ARGV_DEPRECATED` text. The 0.3.326 advice stands.
3. The new behaviour is visible only in `sdk.mjs` (Observed). Two undocumented options, `settingsDelivery` and `disallowedToolsDelivery` (default `'argv'`), move `settings` and `disallowedTools` into `initialize`. The SDK then passes `--initialize-fields settings,disallowedTools` plus `--await-initialize`, and ends the session unless the reply confirms `settings_applied` or `disallowed_tools_applied`. Separately, `initialize` gains `offersBypassSwitchBack` and `keepsBypassHeld`, and `set_permission_mode` gains `answers_bypass_switch_back`. This confirms the Desktop finding.
4. `prompt_draft_activity` has exactly one SDK call site: the undocumented method `Query.notePromptDraftActivity()`, which sends `{subtype:"prompt_draft_activity"}` with no payload. Nothing in the SDK calls it on its own, so it is sent only when host code calls it.
5. The SDK changelog lists stricter validation (0.3.327 and 0.3.330), and the bundle code confirms it for TypeScript hosts. Hook values must be arrays, options that cannot be serialized are refused before spawn, an unparseable `settings` JSON string now throws, and `createSdkMcpServer()` servers inside an agent's `mcpServers` are ignored with a warning. Also new: the SDK sets `BUN_ENABLE_CRASH_REPORTING=0` for the CLI child unless the host set a crash-report variable.

Date checked: 2026-12-08. The SDK package paths below are relative to `reference/sdk-pkgs/` (gitignored). Paths under `verification/` are relative to the repo root. Stability tags: **Stable** means the item is in the public `.d.ts`; **Observed** means it appears only in `sdk.mjs`. Class suggestions follow `verification/triage.md` §2. The consumer assumed is a raw-protocol host built from the spec (the Go client). Where a TypeScript SDK host differs, the table says so.

## How this was measured

| Signal | 0.3.326 → 0.3.332 | Source |
| --- | --- | --- |
| Surface diff entries | 29: controlRequests 1, controlResponses 1, tools 5, queryMethods 1, settings 5, exports 13, stringEnums 3 | `verification/diff-sdk-326-332.md`, recounted from the file |
| Independent manifest diff | The same 29 entries, plus the `hookEvents` list (33 → 34, `+PreSkillShellCommand`), which the .md does not show as its own section. Section sizes: controlResponses 12 → 13, exports 265 → 268, settings 182 → 185, options 70 → 70, queryMethods 30 → 30, tools 90 → 90 | `verification/manifests/sdk-0.3.{326,332}.json` |
| `source.strippedMemberHoles` | 79 → 90 (11 more internal members stripped from the public types) | same manifests |
| `sdk.mjs` CLI flag literals | 56 → 57 (`+--initialize-fields`, nothing removed) | regex over both bundles |
| `sdk.mjs` object literals `{subtype:"…"}` | 59 → 60 distinct subtypes (`+prompt_draft_activity`). Payload keys changed only on `initialize` and `set_permission_mode` | scratch `reqs.py` |
| Options destructured by `query()` | 63 → 65 (`+settingsDelivery`, `+disallowedToolsDelivery`). Undocumented reads from the options object: `+offersBypassSwitchBack`, `+keepsBypassHeld`, `+allowedControlRequests`, `+hostSpawn`, `+onProcessExit` | scratch `opts.py` |
| Argument builder, normalized statement diff | 5 changed statements, all for the new deliveries | scratch `seg.py` |
| SDK changelog | 6 releases (0.3.327–0.3.332), 50 bullets, 42 protocol-relevant | `verification/changelog-sdk-326-332.json` |

## Messages, control requests and control responses

| Item | Change | Evidence | Verified / Inferred | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `mcp_call` request (host → CLI) | Gains optional `soft_error_result?: boolean`. With it, a tool's own error result (`CallToolResult.isError`) comes back as the success subtype with `isError: true`, the server's text and `resource_link` content, `structuredContent` and `_meta`, instead of an error reply. Hosts detect support through the `mcp_call_soft_error_result_v1` capability; CLIs without it ignore the member. Warning from the doc: "A sender that takes the success subtype for the tool's success must not set it." The `check_permissions` doc adds: "An agent hook gets no tools. A PreToolUse hook that times out refuses the call" | `sdk.d.ts` 0.3.332 `SDKControlMcpCallRequest`: `"soft_error_result?: boolean;"`, `"Feature-detected as \`mcp_call_soft_error_result_v1\`"`; `diff-sdk-326-332.md` › controlRequests › mcp_call | Verified | Stable | **I** (the spec host does not send `mcp_call`). **A** for a host that renders MCP tool UIs (Desktop pattern). The SDK itself has no `mcp_call` sender (0 hits in either `sdk.mjs`) |
| `set_permission_mode` response | New `SDKControlSetPermissionModeResponse = { mode?: PermissionMode }`: "The permission mode now in effect, which can differ from the one asked for. `claude -p` names it; other hosts may answer with no payload." | `sdk.d.ts` 0.3.332 ~5762–5770; `diff-sdk-326-332.md` › controlResponses | Verified | Stable | **A**. The spec's control table lists the response as "—". The mode pill should show `response.mode` when present, not the requested mode |
| `set_permission_mode` request | The SDK now sends `answers_bypass_switch_back` from an undocumented second argument, `setPermissionMode(mode, {answersBypassSwitchBack})`. The typed request is unchanged (`subtype`, `mode`) | `sdk.mjs` 0.3.332: `"set_permission_mode",mode:e,answers_bypass_switch_back:t?.answersBypassSwitchBack`; 0.3.326: `async setPermissionMode(e){await this.request({subtype:"set_permission_mode",mode:e})}` | Verified | Observed | **I** (watchlist) |
| `set_permission_mode` reply mapping in the SDK | The SDK reads `response.mode`, maps `"manual"` to `"default"` (the alias already existed in 0.3.326's mode helper), and returns `{mode}` only for one of the six known modes; otherwise `undefined` | `sdk.mjs` 0.3.332: `o=r==="manual"?"default":r;return typeof o==="string"&&Object.hasOwn(DJe,o)?{mode:o}:void 0` | Verified | Observed | **I**. A raw host should apply the same normalisation |
| `initialize` request | Four new keys sent from `initConfig`: `offersBypassSwitchBack`, `keepsBypassHeld`, `settings`, `disallowedTools`. The typed `SDKControlInitializeRequest` is unchanged (23 keys in both versions) | `sdk.mjs` 0.3.332 `buildInitializeRequest`: `"offersBypassSwitchBack:this.initConfig?.offersBypassSwitchBack,keepsBypassHeld:this.initConfig?.keepsBypassHeld"` … `"settings:this.initConfig?.settings,disallowedTools:this.initConfig?.disallowedTools"`; grep count 0 in 0.3.326 | Verified | Observed | **I** now. **A** later: settings in `initialize` keep them off the command line |
| `initialize` hook matchers | Each matcher now also carries `contextOnly` and `replacedByFrame` when the host's matcher sets them. 0.3.326 sent `{matcher, hookCallbackIds, timeout, onFailure}` + `whenUnanswered` | `sdk.mjs` 0.3.332: `"onFailure:a.onFailure,contextOnly:a.contextOnly,replacedByFrame:a.replacedByFrame"` | Verified | Observed (neither is in `.d.ts`) | **I** |
| `initialize` response | The SDK reads two new keys, `settings_applied` and `disallowed_tools_applied`, and ends the session if either is not `true` after it sent that field: "Claude Code did not confirm the settings and disallowedTools sent in the initialize request, so the session was ended… For a cloud session, set settingsDelivery and disallowedToolsDelivery to 'argv'…" | `sdk.mjs` 0.3.332: `o.settings_applied!==!0`, `o.disallowed_tools_applied!==!0`; `_applied` names 7 → 9 | Verified | Observed | **I** |
| `prompt_draft_activity` (host → CLI) | `async notePromptDraftActivity(){await this.request({subtype:"prompt_draft_activity"})}`. The method appears once in the bundle and has no caller, so it is sent only when host code calls it. Not in `.d.ts`. The 2.1.326 report labelled this subtype a cloud-client request | `sdk.mjs` 0.3.332; `diff-sdkmjs-326-332.md` › observedWire; `diff-bin-326-332.md` › `controlRequestsSent` | Verified (call site, no payload). What the CLI does with it: Not determined | Observed | **I** (watchlist) |
| Other uncalled passthroughs | `logHostEvents(e,t)` and `dictate(e)` send whatever request object the caller passes; no caller, no fixed subtype | `sdk.mjs` 0.3.332; 0 hits in 0.3.326 | Verified | Observed | **I** |
| CLI → host requests the SDK answers | Unchanged: the same 14 subtypes, and the same 4 `remote_*` left unanswered. New: when the undocumented `allowedControlRequests` option is set, any other subtype throws "Control request not allowed by this host" | `sdk.mjs` both versions | Verified | Observed | **I** |
| `SDKMessageOrigin` (on `user` messages) | Adds `subkind: 'external-event'`: "the server's own notice of an event outside the session (… such as a webhook's…; the text can quote a third party)". Webhook and PR-steward deliveries "can be absent" a subkind | `sdk.d.ts` 0.3.332 `subkind?: … \| 'external-event';` | Verified | Stable | **I**. **R** only if the host shows origin badges |
| `SDKStartupFailureReason` | +`initialize_fields_not_delivered` ("as managed_settings_not_delivered, for --initialize-fields and the settings or disallowedTools that it names; also when a named field's own flag (--settings, --disallowedTools) is passed too") and +`sideload_flags_disabled` ("managed settings set disableSideloadFlags, and the launch names plugins, agents or MCP servers of its own"). The `cwd_unavailable` description is widened to cover non-UTF-8 folder names | `sdk.d.ts` 0.3.332; `diff-sdk-326-332.md` › stringEnums | Verified | Stable | **R + A** (startup-failure copy) |
| `task_started.prompt` (doc only) | "Absent on a subagent run that Claude Code resumed with text of its own…; keep the prompt an earlier task_started gave." (changelog 0.3.327) | `sdk.d.ts` 0.3.332 ~6949 | Verified (doc). Runtime: Inferred | Stable | **R** (agent map must not overwrite the stored prompt) |
| `tool_result_meta[].rewritten_by_plugin` | Set by the SDK's transcript-to-message conversion when `toolResultRewritten`. `tool_result_meta` is in neither `.d.ts` | `sdk.mjs` 0.3.332: `...f&&{rewritten_by_plugin:!0}`; changelog 0.3.332 | Verified (SDK side) | Observed | **I** (+A: a "changed by a plugin" marker) |

## Options and `Query` methods

| Item | Change | Evidence | Verified / Inferred | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `Query.setPermissionMode` | `Promise<void>` becomes `Promise<SDKControlSetPermissionModeResponse \| undefined>`. "record `mode`, not the argument… Rejects where the mode is refused." | `sdk.d.ts` 0.3.332 line 3247; changelog 0.3.332 | Verified | Stable | **B** for TypeScript code typed as `Promise<void>` (compile only). **A** otherwise |
| Public `Options` | No key added or removed (70 → 70). Doc-only additions on `AgentDefinition.mcpServers` (createSdkMcpServer deprecated) and `enableFileCheckpointing` (an admin's managed false keeps it off) | manifests; `sdk.d.ts` diff | Verified | Stable | **I** |
| `mcpServersDelivery` default | **Unchanged** `@default 'argv'`. The deprecation doc, warning text and code are identical; the code still treats `undefined` as argv (`ED=ge==="initialize"&&yD&&!lm`) | both `sdk.d.ts` (doc block diff empty); both `sdk.mjs` warning text | Verified (two signals) | Stable | **B (latent)**, carried over with no new action |
| `settingsDelivery`, `disallowedToolsDelivery` (new, undocumented) | `'argv'` (default) or `'initialize'`, anything else throws. Settings go through `initialize` only when `settings` is unset or a JSON-object string (not a path); sandbox is folded in; `--settings` and sandbox are dropped from argv. A non-empty `disallowedTools` list goes through `initialize`, and `--disallowedTools` is dropped | `sdk.mjs` 0.3.332: `settingsDelivery:bd="argv",disallowedToolsDelivery:Cd="argv"`, `"Invalid settingsDelivery. Expected 'argv' or 'initialize'."`, `settings:Ad?void 0:wd,settingsViaInitialize:Ad!==void 0`, `sandbox:Ad?void 0:u`; `.d.ts` 0 hits | Verified | Observed | **I** (watchlist), **A** once typed |
| `offersBypassSwitchBack`, `keepsBypassHeld` | Read from options and forwarded unchanged in `initialize` | `sdk.mjs` 0.3.332 | Verified (forwarding). Meaning: Not determined | Observed | **I** |
| `allowedControlRequests` | Allow-list of CLI → host request subtypes | `sdk.mjs` 0.3.332 | Verified | Observed | **I** |
| `hostSpawn`, `onProcessExit` | `hostSpawn` replaces Node's `spawn`: `(this.options.hostSpawn??dJe)(t,n,{cwd:r,stdio:["pipe","pipe","pipe"],signal:s,env:o,windowsHide:!0})`. `onProcessExit` runs on the child's `exit`. The `.d.ts` newly imports `ChildProcess` and `SpawnOptions as SpawnOptions_2`, but no visible declaration uses `SpawnOptions_2` (probably the stripped members' types) | `sdk.mjs` 0.3.332; `sdk.d.ts` lines 5 and 11 | Verified (code). The import link is Inferred | Observed | **I** |
| Stricter `query()` input (0.3.327) | Pre-spawn serialisation check: "The session was not started, because the ${r} option can't be sent to Claude Code…"; "hooks.${s} must be an array of matchers"; "…hooks must be an array of callbacks" | `sdk.mjs` 0.3.332 `k5` (0 hits in 0.3.326); changelog "Breaking" | Verified | Observed | **B** for TypeScript hosts passing a Set, generator or object. **I** for raw hosts |
| Unparseable `settings` string (0.3.330) | Throws "Invalid JSON provided to the settings option."; 0.3.326 ignored it (`try{o=ze(r)}catch{}`) | both `sdk.mjs` | Verified | Observed | **B** for affected TypeScript hosts. **I** otherwise |
| In-process servers in `agents[].mcpServers` (0.3.327) | Ignored, warning `CLAUDE_SDK_AGENT_IN_PROCESS_SERVER` ("…works only in the top-level mcpServers option… This will be an error in a later release.") | `sdk.mjs` 0.3.332 (warning codes 1 → 2) | Verified | Stable (doc) / Observed (code) | **R** for TypeScript hosts using it. **I** for raw hosts |

## SDK behaviour: CLI arguments and environment (`sdk.mjs` only)

| Item | Change | Evidence | Verified / Inferred | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `--initialize-fields <names>` | New. Passed as `settings`, `disallowedTools`, or both (comma-joined) | `sdk.mjs` 0.3.332: `if(Kt.length>0)Q.push(nt("--initialize-fields",Kt.join(",")))`; CLI side: `diff-bin-326-332.md` `+--initialize-fields` [observed] | Verified | Observed | **I** |
| `--await-initialize` | Now also passed for `settingsViaInitialize` and `disallowedToolsViaInitialize` | normalized builder diff | Verified | Observed | **I** |
| `--disallowedTools` | Omitted when it goes through `initialize` | normalized builder diff | Verified | Observed | **I** |
| `--settings`, sandbox | Omitted when settings go through `initialize` | query setup diff | Verified | Observed | **I** |
| Every other flag | Unchanged (75 → 77 statements; only the rows above plus a helper rename) | scratch `args-*.txt` | Verified | — | — |
| `BUN_ENABLE_CRASH_REPORTING` | New. If neither it nor `BUN_CRASH_REPORT_URL` is non-empty in the child env, the SDK sets `BUN_ENABLE_CRASH_REPORTING="0"` (case-insensitive on win32) | `sdk.mjs` 0.3.332: `…if(!Dt.some((le)=>c[le])){…c.BUN_ENABLE_CRASH_REPORTING="0"}`; absent in 0.3.326 | Verified | Observed | **I** |
| Other environment the SDK sets | Unchanged: `CLAUDE_CODE_ENTRYPOINT="sdk-ts"` if unset, `NODE_OPTIONS` deleted, `DEBUG` handling, `CLAUDE_AGENT_SDK_VERSION` | normalized env-block diff | Verified | Observed | — |
| Env-name catalog strings | 1043 → 1082 (+60, −21). Almost all come from an embedded catalog of CLI variable names; the "removed" `CLAUDE_PROJECT_DIR` and `CLAUDE_PLUGIN_DATA` were Monitor description text. The only new name the SDK acts on is `BUN_ENABLE_CRASH_REPORTING` | regex and context reads | Verified | Internal | **I** |
| MCP protocol version for SDK servers | Unchanged `"2025-11-25"` | both bundles | Verified | Observed | — |

## Tool types (`sdk-tools.d.ts`)

| Item | Change | Evidence | V/I | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `ArtifactOutput` | List items gain `listedKind?: string` | ~459 | Verified | Stable | **I** |
| `CronCreateOutput` | +`maxAgeMs?: number` ("0 = never"), +`otherOneShots?: {id, humanSchedule, prompt}[]` | ~4384–4395 | Verified | Stable | **I** (+A) |
| `CronCreateInput` (doc only, not in the diff) | Recurring jobs auto-expire after **30 days** (was 7); a durable save that fails is reported as "Session-only" | ~2910 | Verified | Stable | **I** |
| `MonitorOutput` | +`keptInSandboxByCheck?: boolean` | ~4311 | Verified | Stable | **I** |
| `ReportFindingsInput` / `Output` | Findings +`severity?: "important" \| "pre_existing" \| "nit"`; "One-sentence statement" becomes "Statement of the defect" | ~1068–1087, ~3862–3881 | Verified | Stable | **I** (+A) |

## Settings type

| Item | Change | Evidence | V/I | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `allowNestedModelAccessUnderForceLogin` | New, for runner hosts only; honoured only from local admin sources | ~9620 | Verified | Stable | **I** |
| `desktopMcpServersListScope` | New, Desktop only. "The Claude Code CLI reads nothing from this key, but written alone in a higher managed source it makes that source lead" | ~8240 | Verified | Stable | **I** |
| `downloadsMirrorUrl` | New, managed only. It must be exactly `https://claude.fedstart.com/claude-downloads` | ~10109 | Verified | Stable | **I** |
| `hooks` (mcp_tool) | +`onFailure?: 'continue' \| 'block'` (changelog 0.3.328) | ~8115 | Verified | Stable | **I** |
| `permissions.workingDirectoriesExclude` | New. "read only from --settings and from settings that program sends"; absolute paths treated as outside every working directory; does not change the sandbox (changelog 0.3.329) | ~7756 | Verified | Stable | **A** (keep secret folders out of reach) |
| Description-only changes | `availableModels`, `allowedMcpServers` / `deniedMcpServers`, URL query matching, `prependPlugins`, `attributionProject`, `autoCompactWindow` (no upper bound), `managedSettingsMerge`, `fileCheckpointingEnabled` | `sdk.d.ts` diff | Verified | Stable | **I** |

## Exports and enums

| Item | Change | Evidence | V/I | Stability | Class |
| --- | --- | --- | --- | --- | --- |
| `HOOK_EVENTS` / `HookEvent` | +`PreSkillShellCommand` (33 → 34) | lines 1036 and 1069 | Verified | Stable | **A** (+R if hook events are rendered by name) |
| `PreSkillShellCommandHookInput` | `tool_name` (Bash or PowerShell), `tool_input.command`, `tool_use_id` ("names no tool call in the transcript"), `command_name`, `command_source?`, `invoked_by: 'user' \| 'claude' \| 'other'` | ~2959 | Verified | Stable | **A** |
| `PreSkillShellCommandHookSpecificOutput` | `permissionDecision?` ("deny, ask and defer all keep it from running"), `permissionDecisionReason?`, `updatedInput?` ("Never applied. Any value keeps the command from running.") | ~2986 | Verified | Stable | **A** |
| `HookInput`, `SyncHookJSONOutput` | The unions gain the two types | 1071, ~10723 | Verified | Stable | **I** |
| Guard-hook set in the bundle | `new Set(["PreToolUse","PermissionRequest","PreSkillShellCommand"])` | `sdk.mjs` 0.3.332 | Verified (literal). Semantics: Inferred | Observed | **I** |
| `ResolveSettingsOptions` | +`registryPolicyFingerprint` (`@alpha`, Windows) | ~3811 | Verified | Stable | **I** |
| `ResolvedSettings` | +`registryPolicyDifferedFromFingerprint?: true`; 6 h re-read on Windows while no policy is held | ~3684–3739 | Verified | Stable | **I** |
| Exported functions | The same 21 names | grep | Verified | Stable | — |
| Outside the diff tool's scope | `browser-sdk.d.ts`: **`fetchStream` removed** (public API removal), `processing_at` added. `bridge.d.ts`: `sessionNotBridge?: true`. `core.d.ts` and `agentSdkTypes.d.ts` identical | `diff` of each file | Verified | Stable | **I** (note the removal) |

## Earlier Desktop finding (SDK 0.3.331), checked against 0.3.332

| Item | 0.3.326 | 0.3.332 | Status |
| --- | --- | --- | --- |
| `initialize.offersBypassSwitchBack`, `keepsBypassHeld` | absent | forwarded from undocumented options | **Confirmed**, Observed |
| `initialize.settings` | absent | when `settingsDelivery: 'initialize'` | **Confirmed**, Observed |
| `initialize.disallowedTools` | absent | when `disallowedToolsDelivery: 'initialize'` and the list is non-empty | **Confirmed**, Observed |
| `--initialize-fields` | absent | passed by the SDK; public `.d.ts` mentions it only in the `initialize_fields_not_delivered` doc | **Confirmed** |
| `prompt_draft_activity` | no sender | `notePromptDraftActivity()`, no internal caller | **Confirmed** |
| `system/shell_cwd` | 0 hits | 0 hits | Not an SDK item (CLI analyst) |
| New, not in the Desktop list | — | `answers_bypass_switch_back`, `allowedControlRequests`, `hostSpawn`, `onProcessExit`, matcher `contextOnly` / `replacedByFrame` | New |

All of these are gated: unless a host sets the undocumented options, 0.3.332 sends none of them.

## Changelog items for the CLI and runtime analysts

| Item | Changelog | Class (provisional) |
| --- | --- | --- |
| SDK MCP JSON-RPC `id` reverted from string back to **number**. The spec says "a string from 2.1.326"; echoing the id unchanged still works | 0.3.327 | **R** (doc fix; confirm by recording) |
| `id` can be ≥ 1,048,576 while an earlier request is unanswered | 0.3.330 | **I** |
| Reconnect fix reverted, then redone | 0.3.327, 0.3.330 | **I** |
| `system/informational` `managed_hooks_not_loaded` and `settings_not_in_effect` (not in `sdk.mjs` or `.d.ts`) | 0.3.329, 0.3.330 | **R** |
| `task_notification.output_file` for foreground subagents | 0.3.331 | **I** |
| Keychain save error is now `invalid_request` with `api_error_status: null` | 0.3.329 | **R** |
| `rewind_conversation` refused with "commands queued"; `rewindFiles()` refused under managed false | 0.3.329, 0.3.331 | **R** |
| `CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME` | 0.3.328 | **I** |

## Changelog coverage

The tool marks 10 entries explained and 19 silent. Reading the bullets by hand moves the PreSkillShellCommand types, `HookInput`, `SyncHookJSONOutput` and both `SDKControlSetPermissionModeResponse` entries into explained. That gives about 16 explained and 12 silent, with `SDKStartupFailureReason` half explained. The truly silent entries:

- `mcp_call.soft_error_result`;
- the 5 tool-type changes;
- the 3 new settings keys;
- `SDKMessageOrigin` `external-event`;
- `ResolveSettingsOptions` and `ResolvedSettings`;
- `initialize_fields_not_delivered`.

No changelog line mentions any of the Observed `sdk.mjs` changes, except the validation and agent-server items: not the delivery options, `--initialize-fields`, the bypass fields, `prompt_draft_activity`, or `BUN_ENABLE_CRASH_REPORTING`.

## Suggested spec edits

- The `set_permission_mode` response becomes optional `mode` (the mode in effect; `manual` means `default`), 2.1.332+.
- `mcp_message`: the id is a number again from 2.1.327 (changelog; confirm).
- The `mcpServersDelivery` latent B row is unchanged.
- Add startup-failure copy for the two new reasons.
- Agent map: keep the earlier `task_started.prompt`.

## Not determined

- What the CLI does on `prompt_draft_activity`.
- The meaning of `offersBypassSwitchBack`, `keepsBypassHeld` and `answers_bypass_switch_back` (only their forwarding is verified).
- What `contextOnly` and `replacedByFrame` do in the CLI.
- Which 11 members explain `strippedMemberHoles` 79 → 90. New blank holes after `Options.managedSettings` (+2), `HookCallbackMatcher.onFailure` (+2) and in `McpSdkServerConfig` (+1) fit `settingsDelivery`/`disallowedToolsDelivery`, `contextOnly`/`replacedByFrame` and `remoteControlMetaKeys`. This is Inferred.
- Whether 2.1.332 actually returns `settings_applied`, `disallowed_tools_applied` and `mode` at runtime, and whether it advertises `mcp_call_soft_error_result_v1` (no recordings were read).

## Evidence

- `verification/diff-sdk-326-332.md`, `verification/diff-sdkmjs-326-332.md`, `verification/diff-bin-326-332.md` (cross-check only).
- `verification/manifests/sdk-0.3.{326,332}.json` and `sdkmjs-0.3.{326,332}.json`.
- `reference/sdk-pkgs/v0.3.{326,332}/package/{sdk.d.ts,sdk-tools.d.ts,sdk.mjs,browser-sdk.d.ts,bridge.d.ts,package.json}`.
- `reference/changelogs/SDK-CHANGELOG.md` (0.3.327–0.3.332) and `verification/changelog-sdk-326-332.json`.
