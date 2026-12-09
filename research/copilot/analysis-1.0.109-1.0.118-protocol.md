# GitHub Copilot CLI 1.0.109 → 1.0.118: protocol and SDK analysis

> **Note added by the lead after verification (2026-12-09).** This report was written against the first build of `verification/diff-copilot-1.0.109-1.0.118.*` (2,247 entries). Two extractor faults found during review were then fixed: 1.0.118 help topics had empty summaries, so `limits`, `logging` and `providers` showed as changed; and an unindented last entry in `help environment` (`COPILOT_SDK_FILE_LOG_PATH`) was filed as native-only. The regenerated diff has **2,244** entries (1,197 additive, 960 neutral, 87 breaking) and 20 help-topic entries (18 changed, 2 added). Counts below that depend on the diff are from the first build.

Analyst report (protocol and SDK role) for the version step 1.0.109 → 1.0.118. Checked on 2026-12-08. Nothing was downloaded and the `copilot` binary was not run; the live handshakes cited here were recorded earlier and are read from `verification/runs/`.

**Summary**

1. The protocol version moved from 3 to 4 and the SDK moved from `@github/copilot-sdk` 1.0.31 to `@microsoft/copilot-sdk` 2.0.5. Each SDK accepts exactly one protocol version, so the old SDK cannot drive the new CLI and the new SDK cannot drive the old CLI. The `connect` request and reply have the same shape apart from the number.
2. The real wire break is `session.create` / `session.resume`: the old SDK sent about 95 flat keys (`requestPermission`, `streaming`, `mcpServers`), the new SDK sends 20 named groups (`permissions.request`, `events.streaming`, `mcp.servers`). The same regrouping hit `session.options.update` (67 → 26 top-level params) and `sessions.open`. The SDK's default transport also flipped from a spawned stdio child to the in-process FFI runtime, and `mode` became a required client option.
3. Events: 12 added, 1 removed (`tool.execution_partial_result`), and all 174 surviving events gained one optional envelope field, `occurredAt`. No envelope field was removed or retyped. 46 events changed inside `data`; the only removals are the deprecated `parentToolCallId` on five turn events and the deprecated `terminal` content block in tool results.
4. RPC: 741 → 1030 methods. 292 added (92 public, 200 internal), 3 removed (`session.accounts.enumerate/get/set`, replaced by six single-purpose methods), 31 changed at the top level and a further 61 changed only in nested fields. Permission request kinds gained `extension-launch`; result kinds and hook types did not change.
5. Of the 63 diff entries labelled breaking in these sections, a host built to `spec/copilot-cli-spec.md` section 3 is directly exposed to none on the wire: every one is either outside the methods the spec uses, a removed optional/deprecated field, or reachable only through the SDK's TypeScript API. ACP `initialize` is unchanged apart from the version string.

**Short names used below**

| Name | Path |
| --- | --- |
| old schema / new schema | `reference/copilot-1.0.109/app/package/schemas/` and `reference/copilot-1.0.118/app/package/schemas/` (`api.schema.json`, `session-events.schema.json`) |
| old SDK | `reference/copilot-1.0.109/sdk-github_copilot-sdk_1.0.31/package/dist/` (`@github/copilot-sdk` 1.0.31) |
| new SDK | `reference/copilot-1.0.118/sdk-microsoft_copilot-sdk_2.0.5/package/dist/` (`@microsoft/copilot-sdk` 2.0.5) |
| the diff | `verification/diff-copilot-1.0.109-1.0.118.json` (and `.md`) |
| old / new handshake | `verification/runs/copilot-1.0.109/handshake/` and `verification/runs/copilot-1.0.118/handshake/` |
| the spec | `spec/copilot-cli-spec.md` section 3 (written against 1.0.117) |

"Verified" means the literal, schema entry or recording exists in the named file. "Inferred" means the claim is assembled from structure or naming and says so.

**Counts recomputed from the files**

| Section | Old | New | Diff entries | Added | Removed | Changed | Labelled breaking |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rpcMethods` | 741 | 1030 | 326 | 292 | 3 | 31 | 4 |
| `sessionEvents` | 175 | 186 | 187 | 12 | 1 | 174 | 6 |
| `schemaTypes` | 2413 | 2999 | 946 | 605 | 19 | 322 | 32 |
| `schemaEnums` | 508 | 570 | 74 | 62 | 0 | 12 | 2 |
| `sdkExports` | 1070 | 1327 | 525 | 271 | 14 | 240 | 19 |
| `package` | 7 | 7 | 3 | 0 | 0 | 3 | 0 |

The diff labels 87 entries breaking overall; 63 fall in these six sections. The three `package` entries are the version, the build commit and the platform package versions; none is a protocol change (Verified: the diff, `package › version`, `buildMetadata`, `optionalDependencies`).

Two limits of the manifest diff matter for reading it:

- It compares only the top-level params of each method and the top-level `data` fields of each event. A direct comparison of the two schemas with every `$ref` expanded finds 92 changed methods (not 31) and 46 events with a changed payload (the manifest diff shows field-level changes on 36; the other 138 of its 174 changed events differ only by envelope or description hash). The extra items are listed in sections 3 and 4 and in the appendices.
- The core methods `session.create`, `session.resume`, `session.detach`, `session.getMessages`, `session.list` and `status.get` are in neither schema (Verified: no `rpcMethod` with those names in either `api.schema.json`). Their changes are visible only in SDK code (section 5).

---

## 1. Protocol version 3 → 4: what a client must change

### 1.1 Handshake

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `connect` result `protocolVersion` | 3 → 4 | old handshake `transcript.jsonl` id 1: `"protocolVersion":3,"version":"1.0.109"`; new handshake id 1: `"protocolVersion":4,"version":"1.0.118"` | Verified |
| `connect` request used in the recordings | Identical: `{"supportedTaskKinds":["agent","client","shell"]}` | both `transcript.jsonl`, id 1 | Verified |
| `connect` result shape in the recordings | Identical keys: `ok`, `protocolVersion`, `version`, `taskKinds` | both `transcript.jsonl`, id 1 | Verified |
| `ping`, `status.get`, `session.list`, unknown method, `runtime.shutdown` | Same replies apart from the version numbers; unknown method still returns `-32601 "Unhandled method no.such.method"`; both runs exit 0 | both `transcript.jsonl`, ids 2 to 6 and `meta.exit` | Verified |
| `connect` params in the schema | Three optional fields added: `githubClientId`, `githubClientSecret`, `entra.oneAuthApplicationId` | schema comparison, `server.connect` (visibility `internal` in both) | Verified |
| `connect` result in the schema | One optional field added: `runtimeHostConfiguration` | same | Verified |
| What the SDK sends in `connect` | New SDK adds `githubClientId`, `githubClientSecret` and `entra.oneAuthApplicationId`; everything else is the same (`entra`, `entraTokenProvider`, `token`, `supportedTaskKinds`, optional `enableGitHubTelemetryForwarding`, `clientInfo`) | `verifyProtocolVersion()` in both `client.js` | Verified |
| `ping` fallback | Still there for runtimes without `connect`. New: if `githubClientId` is set and the runtime lacks `connect`, the SDK throws "This runtime does not support GitHub OAuth client configuration." | new SDK `client.js`, `verifyProtocolVersion()` | Verified |
| Framing | No change: `Content-Length` framing; first bytes on stdout are `Content-Length: 124` in both runs | both `transcript.jsonl`, `meta.stdout_nonframed_prefix` | Verified |

### 1.2 SDK version check

| Item | Old SDK | New SDK | Evidence | Status |
| --- | --- | --- | --- | --- |
| `SDK_PROTOCOL_VERSION` (max) | 3 | 4 | `sdkProtocolVersion.js`: `const SDK_PROTOCOL_VERSION = 3;` / `= 4;` | Verified |
| `MIN_PROTOCOL_VERSION` | 3 | 4 | `client.js`: `const MIN_PROTOCOL_VERSION = 3;` / `= 4;` | Verified |
| Accepted range | 3 to 3 | 4 to 4 | `serverVersion < MIN_PROTOCOL_VERSION \|\| serverVersion > maxVersion` throws "SDK protocol version mismatch: SDK supports versions ..." | Verified |
| Pinned CLI | `COPILOT_CLI_VERSION = "1.0.109"` | `"1.0.118"` | `cliVersion.js`; `package.json` `copilotCliVersion` | Verified |

Consequence: SDK 1.0.31 refuses CLI 1.0.118 and SDK 2.0.5 refuses CLI 1.0.109. There is no overlap. A hand-written client only needs to accept 4, but see 1.4 and section 5 for the request shape that goes with it. (The refusal is Verified from the constants and the two recorded replies; it was not exercised live.)

### 1.3 Package rename

| Item | Old | New | Evidence | Status |
| --- | --- | --- | --- | --- |
| npm name | `@github/copilot-sdk` | `@microsoft/copilot-sdk` | both `package.json` `name` | Verified |
| Version | 1.0.31 | 2.0.5 | `version` | Verified |
| Platform packages | `@github/copilot-sdk-<platform>` 1.0.31 | `@microsoft/copilot-sdk-<platform>` 2.0.5 | `optionalDependencies` | Verified |
| Source repository field | `github/copilot-agent-runtime`, `src/sdk/nodejs` | same | `repository` | Verified |
| Entry points | `.` and `./extension` | adds `./extension-manifest.schema.json` | `exports` | Verified |
| Dependencies | `koffi` 3.3.6 | `koffi` 3.3.8; `lossless-json`, `vscode-jsonrpc` 10.0.0 and `zod` unchanged | `dependencies` | Verified |
| When the rename happened | pairs up to CLI 1.0.112 | 2.0.0 pairs with CLI 1.0.113 | The boundary is given in the task brief and was not re-derived here. The 1.0.116 manifest already has `CreateSessionOptions` and no `SessionConfig` (`verification/manifests/copilot-1.0.116.json`, `sdkExports`) | Inferred for the exact version; Verified that the change is in place by 1.0.116 |

### 1.4 Options shape: flat `SessionConfig` → grouped `CreateSessionOptions`

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| Type names | `SessionConfig`, `SessionConfigBase`, `ResumeSessionConfig` removed; `CreateSessionOptions`, `SessionOptionsBase`, `ResumeSessionOptions` added, plus one interface per group (`SessionToolOptions`, `SessionPermissionOptions`, `SessionInteractionOptions`, `SessionEventOptions`, `SessionMcpOptions`, `SessionHookOptions`, `SessionInferenceOptions`, `SessionAgentOptions`, `SessionStateOptions`, `SessionGitHubOptions`, `SessionExecutionOptions`, `SessionPolicyOptions`, `SessionSkillOptions`, `SessionPluginOptions`, `SessionInstructionOptions`, `SessionFilesystemOptions`, `SessionGitOptions`, `SessionExperimentOptions`, `SessionExtensionOptions`, `SessionCanvasOptions`) | the diff, `sdkExports` (removed and added entries from `types.d.ts`) | Verified |
| Method signatures | `createSession(config: SessionConfig)` → `createSession(config: CreateSessionOptions)`; `resumeSession(sessionId, config: ResumeSessionConfig)` → `(sessionId, config: ResumeSessionOptions)` | both `client.d.ts` | Verified |
| Old flat keys still accepted by the SDK at run time | Yes, as an untyped compatibility layer: 90 session-option renames and 14 client-option renames are applied before use (for example `mcpServers` → `mcp.servers`, `onPermissionRequest` → `permissions.onRequest`, `streaming` → `events.streaming`, `tools` (array) → `tools.definitions`). The `.d.ts` calls it "Private type-erasure compatibility, not an alternative public options API" | new SDK `generated/options-compatibility.js` (`sessionOptionMigrations`, `clientOptionMigrations`); `optionsCompatibility.d.ts` | Verified |
| Not migrated | `provider` throws "provider is no longer supported; use inference.providers and inference.models". Flat hook callbacks inside `hooks` are moved to `hooks.handlers`; an unknown `hooks` key throws "Unsupported hooks option; use hooks.handlers for hook callbacks" | new SDK `optionsCompatibility.js` | Verified |
| Client options | Flat `CopilotClientOptions` keys regrouped: `connection` → `runtime`; `baseDirectory`, `sessionIdleTimeoutSeconds` → `runtime.*`; `logLevel`, `telemetry`, `onGetTraceContext` → `observability.*`; `gitHubToken`, `useLoggedInUser`, `onGitHubTelemetry` → `github.*`; `onListModels`, `requestHandler` → `models.*`; `builtinPluginDirectories` → `plugins.builtinDirectories`; `extensionLaunchProvider` → `extensions.launchProvider`; `installationConfirmationHandler` → `installations.confirmationHandler`. `env` and `workingDirectory` moved onto the spawned connection | `clientOptionMigrations`; the diff, `sdkExports › CopilotClientOptions`; new SDK `client.js` "Configure env and workingDirectory on RuntimeConnection.forSpawnedStdio/forSpawnedTcp, not on CopilotClientOptions." | Verified |
| `mode` is now required | Old: optional, `"empty" \| "copilot-cli"`, default `"copilot-cli"`. New: required, `"empty" \| "coding-agent"`; the constructor throws "mode is required and must be 'coding-agent' or 'empty'" and its `options` argument is no longer optional | both `types.d.ts` (`CopilotClientMode`); new SDK `client.js`; both `client.d.ts` constructor | Verified |

The wire request that results from these options is compared in section 5.

### 1.5 Transports and spawn flags

| Item | Old SDK | New SDK | Evidence | Status |
| --- | --- | --- | --- | --- |
| Default transport | Spawned stdio child: with `COPILOT_SDK_DEFAULT_CONNECTION` unset or `stdio` the default is `{ kind: "stdio" }`; `inprocess` is opt-in | In-process FFI: `forDefault()` returns `forInProcess()` unless the variable is `stdio` | old `client.js`: `if (!value \|\| value.toLowerCase() === "stdio") { return { kind: "stdio" }`; new `types.js`: `if (!value \|\| value.toLowerCase() === "inprocess") { return RuntimeConnection.forInProcess(options)` | Verified |
| Connection kinds | `stdio`, `tcp` (spawn then connect), `uri` (connect to a running runtime), `inprocess` | `spawned-stdio`, `spawned-tcp`, `tcp` (connect to a running runtime, now `forTcp(host, port, opts)`), `inprocess` | both `types.js` factories; the diff `sdkExports` (`StdioRuntimeConnection`, `UriRuntimeConnection` removed; `SpawnedStdioRuntimeConnection`, `SpawnedTcpRuntimeConnection` added; `TcpRuntimeConnection` +`host`, `port` now required) | Verified |
| Old kinds rejected | n/a | A connection object whose `kind` is not one of the four new names throws "Unsupported runtime connection kind; use the current RuntimeConnection factories" | new SDK `optionsCompatibility.js` | Verified |
| Flags when spawning | `[...extra, "--headless", "--no-auto-update"]`, then `--log-level L`, `--stdio` or `--port N`, `--auth-token-env COPILOT_SDK_AUTH_TOKEN`, `--no-auto-login`, `--session-idle-timeout N` | Identical list and order. Only the kind names tested in the code changed (`"stdio"` → `"spawned-stdio"`, `"tcp"` → `"spawned-tcp"`) | `startCLIServer()` in both `client.js` (a line diff of the 40-line argument block shows only the kind names and an error message) | Verified |
| Flags for the in-process host | `[cli, "--embedded-host", "--no-auto-update"]` plus `--log-level`, `--auth-token-env`, `--no-auto-login`, `--session-idle-timeout`, `--cli-login-sync-integration-id=<id>` | Same | `buildArgvJson()` in both `ffiRuntimeHost.js`; the in-process argument block in both `client.js` | Verified |
| FFI symbols | `copilot_runtime_host_start`, `host_shutdown`, `connection_open`, `connection_write`, `connection_close`, `connection_set_ui_thread_handler`, `connection_run_ui_action` | Same, plus an optional `copilot_runtime_owned_host_connection_admit` that is looked up and tolerated if missing | both `ffiRuntimeHost.js` | Verified |
| `COPILOT_*`, `GITHUB_*` and `OTEL_*` identifiers in SDK code | 22 distinct | The same 22 (the default-connection variable moved from `client.js` to `types.js`) | grep of `COPILOT_*`, `GITHUB_*`, `OTEL_*` in `client.js`, `ffiRuntimeHost.js`, `runtimeArtifacts.js`, `types.js` of both SDKs | Verified |
| TCP ready line, timeouts | `/listening on port (\d+)/i`; `RUNTIME_SHUTDOWN_TIMEOUT_MS = 1e4` | Same | both `client.js` | Verified |

A host that spawns `copilot --headless --stdio` itself (the transport the spec recommends for other languages) needs no flag change. The recordings used `--headless --no-auto-update --stdio --no-auto-login` on both versions (Verified: `meta.argv` in both transcripts).

---

## 2. The event envelope

Every event definition in `session-events.schema.json` repeats the envelope inline. Comparing the envelope properties (everything except `type` and `data`) of all 174 events present in both versions:

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `occurredAt` | **Added**, optional, `string` (`date-time`), on all 174 of 174 common events and on all 12 new ones. Schema text: "ISO 8601 time the event happened, when it was recorded elsewhere and copied into this session later, such as a sub-agent's event forwarded to its parent. The envelope `timestamp` is when this copy was recorded." | new schema, any event definition, `properties.occurredAt`; computed by `env.py` over both schemas: one change class, "added `occurredAt`", count 174 | Verified |
| `id`, `timestamp`, `parentId` | No change: required; `parentId` is `string \| null` | same comparison: no removed or retyped envelope property in any event | Verified |
| `ephemeral`, `agentId`, `checkpoint` | No change: optional (`ephemeral` is a required `true` on live-only events) | same | Verified |
| Live-only classification | No common event moved between live-only and persisted. Counts: 88 required-true plus 1 optional-true in 1.0.109; 96 plus 1 in 1.0.118. The increase is the 9 new live-only events minus the removed `tool.execution_partial_result` | per-event comparison of `properties.ephemeral.const` and `required` | Verified |
| When it landed | `occurredAt` is already on all 185 events in 1.0.116 | `reference/copilot-1.0.116/app/package/schemas/session-events.schema.json` | Verified |
| Runtime literal | `occurredAt` occurs 0 times in the 1.0.109 `runtime.node` and 8 times in the 1.0.118 one | byte search of `prebuilds/darwin-arm64/runtime.node` in both packages | Verified |

This is why the manifest diff reports 174 changed events: the `@envelope` hash changed on every one. The envelope in the spec (`{id, timestamp, parentId, ephemeral?, agentId?, type, data}`) lists neither `checkpoint` (present in both versions) nor `occurredAt` (new). A host that ignores unknown envelope keys is unaffected; a strict decoder must allow `occurredAt`. A host that orders or timestamps forwarded sub-agent events should prefer `occurredAt` when present (Inferred from the schema description; no recording contains the field).

---

## 3. Session events

### 3.1 Added (12)

| Event | Persistence | Top-level `data` fields | What it is (schema description) | First seen |
| --- | --- | --- | --- | --- |
| `ide.add_file_reference` | live only | `reference` | An IDE request to attach a file or selection to the composer. | 1.0.116 or earlier |
| `ide.connection_changed` | live only | `connectedIde`, `retainedIde`, `selection` | Live IDE state. This state never restores a connection from session history. | 1.0.116 or earlier |
| `ide.elicitation_complete` | live only | `elicitationId` | An IDE elicitation completion notification. | 1.0.116 or earlier |
| `ide.selection_changed` | live only | `selection` | A validated selection from the live IDE, or an explicit clear. | 1.0.116 or earlier |
| `prompt_cache_prefix_change` | live only | `model`, `requestId`, `declared`, `reasons`, `changes`, `undeclaredCount`, `unobservedDeclarationCount` | Content-free comparison of consecutive logical request prefixes before transport. | 1.0.116 or earlier |
| `prompt_cache_tool_update` | live only | `admittedBytes`, `additionalBytes`, `budgetRebase`, `rebase` | Admission outcome for a newly prepared tool update, not its later replay. | 1.0.116 or earlier |
| `session.feedback_nudge` | live only | `frustratedMessageCount`, `modelSwitchCount`, `abortCount`, `failedTaskCount` | Live-only suggestion that the host invite the user to share the session as feedback, emitted at most once per session when online-eval signals show the user is clearly fr... | 1.0.118 |
| `session.permission_grants_recorded` | persisted | `reset`, `urlsRevoked`, `removedApprovals`, `approvals`, `denials`, `mcpApprovals`, `urls`, `urlDomains`, `paths` | Internal durable record of one change to the grants that answers to permission prompts made for the rest of the session. A resume replays the records in order, so the ses... | 1.0.116 or earlier |
| `session.sandbox_state_changed` | live only | `incarnation`, `revision`, `config`, `configSource`, `disabledForSession`, `autoApproveBypass`, `sessionOverride` | Read-only sandbox state after a live session policy transition. | 1.0.116 or earlier |
| `session.sensitivity_label_observation` | live only | `provider`, `turnId`, `interactionId`, `requestId`, `outcome`, `label`, `failure` | A provider-reported sensitivity label observation for one model request. Each observation describes only its own request; it neither sets nor clears a session-level label... | 1.0.116 or earlier |
| `session.tool_baseline` | persisted | `model`, `surface`, `tools`, `withDefinitions`, `baselineId`, `updateServers`, `updateDefinitions`, `toolOrigins` | The order in which the last request sent its top-level tool definitions, | 1.0.116 or earlier |
| `session.tool_update` | persisted | `baselineId`, `blocks` | Exact provider-native tool updates admitted at this position in model history. | 1.0.116 or earlier |

Evidence: new schema, the event definitions; "first seen" from the 1.0.116 manifest (`verification/manifests/copilot-1.0.116.json`, `sessionEvents`). All Verified. None of these is part of a normal turn. `session.permission_grants_recorded` is described by the schema as an "Internal durable record". `session.feedback_nudge` is the only event new in 1.0.118 itself.

### 3.2 Removed (1)

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `tool.execution_partial_result` (`{toolCallId, partialOutput}`, live-only) | Removed. It was already marked deprecated in 1.0.109: "Deprecated merged replacement snapshot of shell output. Use tool.shell_output for append-only, stream-tagged output instead." | old schema `ToolExecutionPartialResultEvent`, `ToolExecutionPartialData` (`"deprecated": true`); absent from the new schema; the literal `tool.execution_partial_result` occurs once in the 1.0.109 `runtime.node` and 0 times in the 1.0.118 one | Verified |
| Replacement | `tool.shell_output` `{toolCallId, text, sequence, stream?}`: append-only chunks, live-only, present in both versions | both schemas, `ToolShellOutputData` | Verified |
| When | Already gone in 1.0.116 | 1.0.116 schema | Verified |

### 3.3 Field changes on events in a normal turn

Paths are inside `data`. "+" added, "-" removed. Every added field is optional.

| Event | Change | Evidence | Status |
| --- | --- | --- | --- |
| `user.message` | + `agentAuthored` (marked `visibility: internal`; "Only automatic permission decisions read it"), + `hasSubmittedTask`, + `responsesTextFormat` | new schema `UserMessageData` | Verified |
| `assistant.turn_start` | + `toolTurnBudget` `{limit, used}` | `ToolTurnBudget` (new type) | Verified |
| `assistant.message` | - `parentToolCallId` (was optional and `deprecated: true`: "Tool call ID of the parent tool invocation when this event originates from a sub-agent"); + `fusion.occurredAt`, + `fusion.turnId` | old schema `AssistantMessageData.properties.parentToolCallId`; the diff `sessionEvents › assistant.message` | Verified |
| `assistant.message_delta` | - `parentToolCallId`; + `fusion` | the diff `sessionEvents › assistant.message_delta` | Verified |
| `assistant.message_start`, `assistant.reasoning`, `assistant.reasoning_delta`, `assistant.tool_call_delta` | + `fusion` | schema comparison | Verified |
| `assistant.usage` | - `parentToolCallId`; + `afterResume`, `attemptIndex`, `retryIndex`, `logicalRequestId`, `resumeGeneration`, `fusion.occurredAt`, `fusion.turnId`. The `apiEndpoint` enum gained `/interactions` | the diff `sessionEvents › assistant.usage`; `schemaEnums › events/AssistantUsageApiEndpoint` | Verified |
| `tool.execution_start` | - `parentToolCallId`; + `fusion.occurredAt`, `fusion.turnId` | the diff `sessionEvents › tool.execution_start` | Verified |
| `tool.execution_complete` | - `parentToolCallId`; - the `terminal` variant of `result.contents[]` (`{type:"terminal", text, exitCode?, cwd?}`, already "Deprecated for shell command exit metadata. Use ToolExecutionCompleteContentShellExit instead."); + `result.toolReferences`; + `fusion.occurredAt`, `fusion.turnId` | old schema `ToolExecutionCompleteContentTerminal`; `ToolExecutionCompleteContent` variants 7 → 6 | Verified |
| `tool.shell_output` | + `fusion.occurredAt`, `fusion.turnId` | schema comparison | Verified |
| `permission.requested` | + request kind `extension-launch` in both `permissionRequest` and `promptRequest` (section 6); + `assistedApproval.userFeedbackUpload` on every prompt kind; + `message` on a failed `assistedApprovalAssessment`; the `assistedApproval.evaluation.reasonCode` enum gained `credential-exposure` and `credential-minting` (35 → 37 values); + `fusion.occurredAt`, `fusion.turnId` | schema comparison; `PermissionApprovalEvaluation.reasonCode` | Verified |
| `permission.completed` | + `extension-launch` as an approval kind under `approved-for-session` and `approved-for-location`; + `blocker.permissionRecovery.attempts[].reviewIncomplete`. Result kinds unchanged | schema comparison | Verified |
| `session.start` | + `maxToolTurns`, + `providerRouting` | new schema `StartData` | Verified |
| `session.resume` | + `maxToolTurns`, `providerRouting`, `responsesReasoningKept`, `responsesReasoningOverridden` | schema comparison | Verified |
| `session.error` | + `turnId` (matches `assistant.turn_start.turnId`), + `dlpBlock` (`prompt_dlp_blocked` \| `inline_restricted`; the schema says to rewind to the `user.message` named by `originatingMessageId`) | new schema `DlpBlockKind` | Verified |
| `session.idle` | No change to `data` | not among the 46 events with payload differences; its diff entry has only the `@envelope` op | Verified |
| `assistant.turn_end`, `assistant.intent`, `assistant.idle`, `external_tool.requested`, `external_tool.completed` | No change to `data` | same check | Verified |

`parentToolCallId` was removed from seven events in total (the five above plus `program.tool_execution_start` and `program.tool_execution_complete`); it remains, in both versions, on `assistant.turn_start`, `assistant.turn_end`, `hook.start`, `hook.end`, `model.call_start` and `model.call_failure` (Verified: path search over the expanded `data` of every event in both schemas). The envelope `agentId` is the supported way to attribute an event to a sub-agent ("Sub-agent instance identifier. Absent for events from the root/main agent"). That hosts should switch to it is Inferred from the two descriptions.

The full list for all 46 changed events is in Appendix A.

---

## 4. RPC methods

### 4.1 Counts

| Block | Direction | 1.0.109 (public + internal) | 1.0.118 (public + internal) |
| --- | --- | --- | --- |
| `server` | client → CLI | 309 (161 + 148) | 495 (218 + 277) |
| `session` | client → CLI, per session | 386 (325 + 61) | 459 (351 + 108) |
| `clientSession` | CLI → client, per session | 27 (23 + 4) | 30 (23 + 7) |
| `clientGlobal` | CLI → client, connection-wide | 19 (11 + 8) | 46 (17 + 29) |
| Total | | 741 (520 + 221) | 1030 (609 + 421) |

"Internal" is the schema's own flag, `"visibility": "internal"`; a method without the flag is public. Every method in both versions has `"stability": "experimental"`. Methods with `"access": "trusted-cli-host"` went from 17 to 49; notifications (`"notification": true`) from 4 to 9. No surviving method changed its visibility; one (`session.mcp.configureGitHub`) gained `access: trusted-cli-host`. (Verified: computed from both `api.schema.json` files.) The manifest diff's "neutral" label on 200 added methods corresponds to the internal ones.

For reference, 1.0.117 had 1,004 methods and 1.0.118 adds 26 more and removes none (Verified: `verification/manifests/copilot-1.0.117.json`).

### 4.2 Removed (3)

| Method (all `session`, public) | Params → result before | Replacement in 1.0.118 | Would a spec host call it? | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| `session.accounts.enumerate` | `{sessionId, query: AuthEnumerateQuery}` → `AuthEnumerateValue` (a union over `providers`, `accounts`, `loginAccounts`) | `session.accounts.list {sessionId, refresh?}` → `AccountsList`; `session.authProviders.list` | No. Spec section 3 names no account method | the diff `rpcMethods › session.accounts.enumerate`; new schema | Verified |
| `session.accounts.get` | `{sessionId, query: AuthReadQuery}` → `AuthReadValue` (`activeAccount`, `lastErrors`, `status`) | `session.accounts.getActive {sessionId}` → `AccountsGetActiveResult`; `session.accounts.lastErrors {sessionId}` → `AuthValidationErrors` | No | `rpcMethods › session.accounts.get` | Verified |
| `session.accounts.set` | `{sessionId, command: AuthWrite}` → `AuthWriteResult` (`logout`, `setCredentials`, `switchActive`) | `session.accounts.logout {sessionId, accountId?}` → boolean; `session.accounts.setCredentials {sessionId, host, login, token}`; `session.accounts.switchActive {sessionId, accountId}` | No | `rpcMethods › session.accounts.set` | Verified |

The three were already gone in 1.0.116 (Verified: 1.0.116 manifest). That each new method "replaces" one branch of the old unions is Inferred from the matching names and parameters. Related: account identifiers changed from `selectionId` to `accountId` in the `session.accounts.login.begin/advance` results, and the enums `AccountKind` and `LoginProviderKind` were renamed in place (`githubDotCom` → `gitHub`, `proxima` → `gitHubEnterpriseCloud`, `loki` → `microsoft365Copilot` for `AccountKind`). The value pairing is Inferred from the diff listing three removed and three added values; the diff itself (`schemaEnums › api/AccountKind`, `api/LoginProviderKind`) is Verified.

### 4.3 Changed: the 31 in the manifest diff

"Spec host" means a host that calls only what spec section 3 names. All changes are to params unless marked "result".

| Method | Visibility | Change, before → after | Spec host calls it? | Status |
| --- | --- | --- | --- | --- |
| `environments.list` | public (server) | params: `+useConfiguredAccount: boolean?` | No | Verified |
| `git.workingDirectoryContext` | internal (server) | params type renamed `GitCwdRequest` → `GitContextRequest`: + `includeDefaultBranch`, + `includeBaseCommit` (both optional); result + `defaultBranch`. The diff marks `cwd` as newly required, but `cwd` was already required in 1.0.109 (`GitCwdRequest.required: ["cwd"]`), so that label is an artifact of the type rename | No | Verified |
| `instructions.discover` | public (server) | params: `+configDir: string?` | No | Verified |
| `mcp.config.add` | public (server) | params: `+configDir: string?` | No | Verified |
| `mcp.config.disable` | public (server) | params: `+configDir: string\|null?` | No | Verified |
| `mcp.config.enable` | public (server) | params: `+configDir: string\|null?` | No | Verified |
| `mcp.config.remove` | public (server) | params: `+configDir: string?` | No | Verified |
| `mcp.discover` | public (server) | params: `+includeConfiguration: boolean?`, `+options: McpDiscoveryOptions?`, `+pluginDirectories: string[]?`; result: `+diagnostics: McpDiscoveryDiagnostic[]?`, `+servers[].configuration: McpDiscoveryServerConfig?` | No | Verified |
| `network.setProvider` | public (server) | params: `+authenticateBasic: NetworkAuthenticateBasicOptions?` | No | Verified |
| `session.mcp.startServer` | public (session) | params: `+config.ide: McpIdeConfig`, `+config.socketPath: string`, `~config: McpSerializableServerConfig? → McpStartServerConfig?`, `~config.type: McpServerConfigHttpType? → McpServerConfigLocalType` | No | Verified |
| `session.mcp.stopServer` | public (session) | params: `+transport: McpServerConfigLocalType?` | No | Verified |
| `session.metadata.contextInfo` | public (session) | params: `+resolveOutputTokenLimit: boolean?` | No | Verified |
| `session.model.switchTo` | public (session) | params: `+fusionTier: FusionTier?` | Yes. Additive: one optional param | Verified |
| `session.options.update` | public (session) | top-level params 67 → 26: 59 flat params removed, 18 added (`agents`, `enableConfigDiscovery`, `events`, `execution`, `experiments`, `git`, `github`, `hooks`, `inference`, `instructions`, `interaction`, `mcp`, `permissions`, `plugins`, `policy`, `skills`, `state`, `tools`), 8 kept (`clientName`, `integrationId`, `lspClientName`, `model`, `sessionCapabilities`, `sessionId`, `settings`, `workingDirectory`). See 4.5 | No. Not named in the spec. **Breaking** for any host that does call it | Verified |
| `session.permissions.configure` | public (session) | params: `+hostPolicyPreCheck: PermissionsConfigureHostPolicyPreCheck?` | No | Verified |
| `session.send` | public (session) | params: `+agentAuthored: boolean?`, `+maxToolTurns: integer?`, `+sendAdmissionId: string?` | Yes. Additive: three optional params; `maxToolTurns` is already in the spec | Verified |
| `session.sendAndWait` | internal (session) | params: `+agentAuthored: boolean?`, `+maxToolTurns: integer?`, `+sendAdmissionId: string?` | No (internal; the spec uses `session.send`) | Verified |
| `session.sendMessages` | public (session) | params: `+maxToolTurns: integer?` | No | Verified |
| `session.ui.handleHumanAskUser` | internal (session) | params: `+decisionContext: PermissionDecisionContext?` | No | Verified |
| `session.ui.handleHumanExitPlanMode` | internal (session) | params: `+decisionContext: PermissionDecisionContext?` | No | Verified |
| `session.ui.handleHumanUserInput` | internal (session) | params: `+decisionContext: PermissionDecisionContext?`, `+response.attachments: UserInputImageAttachment[]?` | No | Verified |
| `session.ui.handlePendingElicitation` | public (session) | params: `+decisionContext: PermissionDecisionContext?` | Possibly (it is the reply path for the `elicitation.requested` event the spec lists). Additive | Verified |
| `session.ui.handlePendingExitPlanMode` | public (session) | params: `+decisionContext: PermissionDecisionContext?` | Possibly (event-based reply path; the spec names the direct `exitPlanMode.request`). Additive | Verified |
| `session.ui.handlePendingUserInput` | public (session) | params: `+decisionContext: PermissionDecisionContext?`, `+response.attachments: UserInputImageAttachment[]?` | Possibly (event-based reply path for user input; the spec names the direct `userInput.request`). Additive | Verified |
| `sessions.reloadPluginHooks` | public (server) | params: `+requiredManagedPluginSpecs: string[]?`, `+strictManagedPolicy: boolean?` | No | Verified |
| `sessions.save` | public (server) | params: `+force: boolean \| null?` | No | Verified |
| `skills.config.setSkillDisabled` | public (server) | params: `+configDir: string?` | No | Verified |
| `skills.discover` | public (server) | params: `+blockUserAndWorkspaceSkills: boolean?`, `+builtinDir: string?`, `+configDir: string?`, `+configOverride: any?`, `+homeDirectory: string?` | No | Verified |
| `skills.getDiscoveryPaths` | public (server) | params: `+configDir: string?`, `+homeDirectory: string?` | No | Verified |
| `user.settings.diagnoseProblems` | internal (server) | params: `+allowHttpAuthHooks: boolean?`, `+allowLocalhostHooks: boolean?` | No | Verified |
| `user.settings.validate` | internal (server) | params: `+context: UserSettingsHostContext?` | No | Verified |

Evidence for every row: the diff, `rpcMethods › <method>`, cross-checked against a direct comparison of the two `api.schema.json` files with `$ref`s expanded (`rpc.py`); all 31 manifest entries were reproduced by the direct comparison.

### 4.4 Changed only in nested fields (61 more)

The manifest diff does not see these because the top-level param names did not change. The ones that touch what a spec host uses:

| Method | Visibility | Change | Spec host calls it? | Status |
| --- | --- | --- | --- | --- |
| `connect` | internal | params + `githubClientId`, `githubClientSecret`, `entra.oneAuthApplicationId`; result + `runtimeHostConfiguration` | Yes. Additive | Verified |
| `session.permissions.handlePendingPermissionRequest` | public | + optional `selectedOptionId` on the result kinds `approve-once`, `approve-for-session`, `approved`, `denied-interactively-by-user`, `user-not-available`; + approval kind `extension-launch` `{kind, extensionName}` under `approve-for-session`, `approve-for-location`, `approved-for-session`, `approved-for-location` | Yes. Additive | Verified |
| `session.tools.handlePendingToolCall` | public | + `result.skipLargeOutputProcessing` | Yes. Additive | Verified |
| `session.permissions.setMode` | public | result + `reason` | Yes. Additive | Verified |
| `models.list` | public | result - `models[].billing.tokenPrices.cachePrice`, - `.contextMax`, and the same two under `.longContext` (all four were optional). `cacheReadPrice`, `cacheWritePrice`, `cacheWrite1hPrice`, `maxPromptTokens` remain | Yes. Only a host that displays those two price fields is affected | Verified |
| `session.tools.set` | public | + `tools[].exposure`, + `tools[].onlyOverridesBuiltInTool` | No (the spec declares tools in `session.create`) | Verified |
| `sessions.open` | public | `SessionOpenOptions` regrouped like `session.create`: 87 top-level option fields → 36 | No (the spec uses `session.create`). Breaking for a host that calls it with flat options | Verified |

The other 54 are additive except: `session.accounts.login.begin/advance` (result `selectionId` → `accountId`), `session.workflow.getRunDetail` (result - `agents[].requestedModel`, - `agents[].resolvedModel`), `session.mcp.reloadWithConfig` (internal; result - `filteredServers[].enterpriseName`) and the five `sandbox.proxyCa.*` methods (params - `sandboxConfig.userPolicy.experimental`, replaced by `userPolicy.capabilities` and `seatbelt.extraMachLookups`). A spec host calls none of these. The full list is in Appendix C.

### 4.5 `session.options.update` in detail

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| Top-level params | 67 → 26 | both schemas, `session.options.update` params (`SessionUpdateOptionsParams`) | Verified |
| Kept | `clientName`, `integrationId`, `lspClientName`, `model`, `sessionCapabilities`, `sessionId`, `settings`, `workingDirectory` | same | Verified |
| Added | `agents`, `enableConfigDiscovery`, `events`, `execution`, `experiments`, `git`, `github`, `hooks`, `inference`, `instructions`, `interaction`, `mcp`, `permissions`, `plugins`, `policy`, `skills`, `state`, `tools` (each a `SessionUpdate…Options` group except `enableConfigDiscovery`) | same | Verified |
| Removed and found under a group with the same leaf name (33) | `additionalContentExclusionPolicies` → `policy.additionalContentExclusionPolicies`; `askUserDisabled` → `interaction.askUserDisabled`; `autopilot` → `execution.autopilot`; `availableTools` → `tools.availableTools`; `capi` → `github.capi`; `coauthorEnabled` → `git.coauthorEnabled`; `contextTier` → `inference.contextTier`; `continueOnAutoMode` → `execution.continueOnAutoMode`; `copilotUrl` → `github.copilotUrl`; `disabledSkills` → `skills.disabledSkills`; `enableHostGitOperations` → `git.enableHostGitOperations`; `enableReasoningSummaries` → `inference.enableReasoningSummaries`; `envValueMode` → `mcp.envValueMode`; `eventsLogDirectory` → `state.eventsLogDirectory`; `eventsLogIncludesSubagents` → `state.eventsLogIncludesSubagents`; `excludedBuiltinAgents` → `agents.excludedBuiltinAgents`; `excludedTools` → `tools.excludedTools`; `imageGeneration` → `tools.imageGeneration`; `includedBuiltinAgents` → `agents.includedBuiltinAgents`; `includedBuiltinSkills` → `skills.includedBuiltinSkills`; `logInteractiveShells` → `tools.logInteractiveShells`; `manageScheduleEnabled` → `tools.manageScheduleEnabled`; `maxInlineBinaryBytes` → `tools.maxInlineBinaryBytes`; `reasoningEffort` → `inference.reasoningEffort`; `reasoningSummary` → `inference.reasoningSummary`; `runningInInteractiveMode` → `interaction.runningInInteractiveMode`; `shell` → `tools.shell`; `shellProcessFlags` → `tools.shellProcessFlags`; `skipCustomInstructions` → `instructions.skipCustomInstructions`; `skipEmbeddingRetrieval` → `state.skipEmbeddingRetrieval`; `suppressCustomAgentPrompt` → `agents.suppressCustomAgentPrompt`; `trajectoryFile` → `state.trajectoryFile`; `verbosity` → `inference.verbosity` | leaf-name match between the old flat params and the new one-level group fields | Verified for the names; that the meaning is unchanged is Inferred |
| Removed with no same-named field one level down (26) | `agentContext`, `agentDirectories`, `allowAllMcpServerInstructions`, `customAgentsLocalOnly`, `disabledInstructionSources`, `enableFileHooks`, `enableOnDemandInstructionDiscovery`, `enableScriptSafety`, `enableSessionStore`, `enableSkills`, `enableStreaming`, `featureFlags`, `hookDirectories`, `ignoredSkillsLocations`, `installedPlugins`, `instructionDirectories`, `isExperimentalMode`, `modelCapabilitiesOverrides`, `organizationCustomInstructions`, `provider`, `sandboxConfig`, `sandboxConfigSource`, `sessionLimits`, `shellInitProfile`, `skillDirectories`, `toolFilterPrecedence`. Several are renamed inside a group in the SDK's migration table (for example `enableSkills` → `skills.enabled`, `featureFlags` → `experiments.flags`, `sandboxConfig` → `permissions.sandbox`, `sessionLimits` → `execution.limits`); others may no longer be changeable after creation. The new description reads "Patches the genuinely-mutable subset of session options." | new schema; new SDK `generated/options-compatibility.js` | Verified for the list; the fate of each is Not determined |

### 4.6 Added: 292 methods by namespace

92 are public and 200 internal. By block: server 57 public + 129 internal; session 29 + 47; clientGlobal 6 + 21; clientSession 0 + 3. 28 of the 67 namespace rows below are new namespaces. "What it enables" is a one-line reading of the schema descriptions (Verified that the methods and descriptions exist; the one-line summary is mine). Every method name is in Appendix B.

| Block | Namespace | Added | Public | Internal | New namespace? | What it enables; most useful methods |
| --- | --- | --- | --- | --- | --- | --- |
| `clientGlobal` | `acp` | 1 | 0 | 1 | yes | Telemetry callback to the embedding host around ACP session admission. |
| `clientGlobal` | `embedder` | 7 | 0 | 7 | yes | Callbacks to the application that embeds the runtime in-process: shutdown staging, send admission, foreground switch, IDE MCP client. |
| `clientGlobal` | `mcp` | 2 | 0 | 2 | yes | CLI asks the original requester to show an MCP OAuth URL and reports flow status. |
| `clientGlobal` | `network` | 1 | 1 | 0 | no | `network.authenticateBasic`: the CLI asks the host for proxy Basic-auth credentials. Paired with the new `authenticateBasic` option of `network.setProvider`. |
| `clientGlobal` | `remoteHosts` | 2 | 0 | 2 | yes | Notifications about remote (AHP) host state and session changes. |
| `clientGlobal` | `runtimeHost` | 12 | 3 | 9 | yes | Callbacks to the runtime controller. Public: `runtimeHost.agentRegistryPrepareSpawn`, `runtimeHost.agentRegistrySpawn` (host launches child agents), `runtimeHost.foregroundSessionChange`. Internal: MCP OAuth store, shutdown and cleanup hooks. |
| `clientGlobal` | `sessionHandoff` | 2 | 2 | 0 | yes | `sessionHandoff.confirm` (CLI asks before handing a session to a mismatching repository) and `sessionHandoff.progress` (notification). |
| `clientSession` | `hostPolicy` | 1 | 0 | 1 | yes | `hostPolicy.preCheck`: host-side, side-effect-free policy decision before the assisted-permissions judge. Enabled by `session.permissions.configure.hostPolicyPreCheck`. |
| `clientSession` | `persistence` | 1 | 0 | 1 | yes | Wait for host-held persistence resources. |
| `clientSession` | `remote` | 1 | 0 | 1 | yes | Send-admission check for a remote submission. |
| `server` | `account` | 8 | 1 | 7 | no | Device-code login steps, relay bootstrap and process login (internal). Public: `account.logoutCurrent`. |
| `server` | `acp` | 3 | 0 | 3 | yes | Serve and stop ACP from a trusted in-process host. |
| `server` | `agents` | 7 | 6 | 1 | no | Authoring and validating agent files without a session: `agents.createFile`, `agents.generateFileContent`, `agents.listToolCategories`, `agents.validateName`, `agents.validateSpawnAgentName`, `agents.validateSpawnCwd`. |
| `server` | `ahp` | 16 | 0 | 16 | yes | Outgoing Agent Host Protocol connections and their logs (all internal and trusted-host only). |
| `server` | `cafeMetrics` | 1 | 0 | 1 | no | One CLI-readiness metric. |
| `server` | `cloudTasks` | 2 | 0 | 2 | no | Read and list Mission Control cloud tasks. |
| `server` | `contextBoard` | 1 | 1 | 0 | yes | `contextBoard.getConsolidationPrompt`: runtime-owned prompt for an agent that consolidates a session context board. |
| `server` | `feedback` | 3 | 0 | 3 | yes | Start, read and cancel a feedback archive upload. |
| `server` | `fetch` | 5 | 5 | 0 | yes | HTTP through the runtime with its proxy settings: `fetch.create`, `fetch.send`, `fetch.read`, `fetch.cancel`, `fetch.resolveProxy`. The schema says it is "Available to all SDK clients and extensions". |
| `server` | `git` | 27 | 0 | 27 | no | Git queries and worktree operations run by the runtime (status, diff, branches, worktrees, commit). All internal. |
| `server` | `globalState` | 1 | 0 | 1 | no | Diagnostics for the global state file. |
| `server` | `host` | 13 | 4 | 9 | no | Host controller: `host.transports.start/stop/wait` (start an extra JSON-RPC or ACP transport on the same engine; needs native host admission), `host.callbacks.register`. Internal: session retention, defaults, credentials. |
| `server` | `logging` | 4 | 4 | 0 | yes | A runtime-redacted log file granted to the SDK connection: `logging.file.open/write/flush/close`. |
| `server` | `managedSettings` | 1 | 0 | 1 | no | Ingest and retain managed policy for a trusted host. |
| `server` | `mcp` | 13 | 4 | 9 | no | Public: `mcp.discoverPluginServers`, `mcp.secrets.save/delete/deleteServer`. Internal: read, write and merge MCP config files, GitHub MCP resolution, Computer Use overlay. |
| `server` | `mcpSource` | 1 | 0 | 1 | yes | Prepare GitHub-authenticated MCP grants before a session opens. |
| `server` | `memories` | 2 | 1 | 1 | yes | `memories.import`: validate and store semantic-memory JSONL (dry run supported). |
| `server` | `permissions` | 4 | 4 | 0 | no | `permissions.extensionApprovals.grant/list/revoke` (user-scoped plugin-extension approvals) and `permissions.folderTrust.addTrusted` (remember a trusted folder without a session). |
| `server` | `plugins` | 8 | 3 | 5 | no | Public: `plugins.activate`, `plugins.scanDirectories`, `plugins.marketplaces.migrateRetiredDefault`. Internal: inventory and policy resolution. |
| `server` | `providers` | 4 | 4 | 0 | no | Edit saved BYOK provider config without a session: `providers.config.read`, `.updateProvider`, `.updateModel`, `.removeModel`. |
| `server` | `remoteHosts` | 12 | 0 | 12 | yes | Create, connect and drive remote AHP hosts and their sessions. All internal. |
| `server` | `runtime` | 1 | 0 | 1 | no | Open an authorization URL in the platform browser. |
| `server` | `sandbox` | 19 | 9 | 10 | no | Public: nine more `sandbox.proxyCa.*` methods for the credential-proxy certificate authority per config directory (create, trust, rotate, remove, decline). Internal: sandbox settings and onboarding. |
| `server` | `secrets` | 3 | 2 | 1 | no | `secrets.filter` (redact text with the runtime filter) and `secrets.removeFilterValues`. |
| `server` | `sessions` | 12 | 3 | 9 | no | Public: `sessions.findByName`, `sessions.hasEvents`, `sessions.import` (import a session from JSONL). Internal: active list, remote paging, Forge proposals, process-exit flush. |
| `server` | `shell` | 1 | 1 | 0 | yes | `shell.buildInteractiveEnvironment`: filter a host environment for an interactive shell. |
| `server` | `skills` | 9 | 5 | 4 | no | Public: `skills.load`, `skills.installSource`, `skills.removeSource`, `skills.invalidate`, `skills.getCacheGeneration`. Internal: skill resources. |
| `server` | `telemetry` | 1 | 0 | 1 | yes | Set host editor attribution. |
| `server` | `user` | 4 | 0 | 4 | no | Settings helpers (write keys, per-directory load, compute id). |
| `session` | `session (root)` | 2 | 0 | 2 | no | `session.retainView` / `session.releaseView`: keep a session alive for a view. |
| `session` | `session.accounts` | 6 | 6 | 0 | no | Replaces the three removed methods: `session.accounts.list`, `.getActive`, `.lastErrors`, `.logout`, `.setCredentials`, `.switchActive`. |
| `session` | `session.agent` | 1 | 0 | 1 | no | Fetch a remote custom agent's prompt. |
| `session` | `session.authProviders` | 1 | 1 | 0 | yes | `session.authProviders.list`: sign-in providers and whether this transport supports each. |
| `session` | `session.eventLog` | 2 | 0 | 2 | no | Trusted host publishes an event; resolve binary references. |
| `session` | `session.extensions` | 7 | 0 | 7 | no | Configure, inspect and shut down the session extension service. |
| `session` | `session.gitHubAuth` | 2 | 0 | 2 | no | Resolve the session's current auth state. |
| `session` | `session.github` | 1 | 0 | 1 | yes | Create a secret gist with the session's credentials. |
| `session` | `session.history` | 1 | 1 | 0 | no | `session.history.importConversation`: append imported user, assistant and tool messages without running a model. |
| `session` | `session.host` | 2 | 0 | 2 | yes | Controls for the private embedding host. |
| `session` | `session.managedSettings` | 1 | 1 | 0 | no | `session.managedSettings.refresh`: re-read device policy and managed settings for a live session. |
| `session` | `session.mcp` | 6 | 2 | 4 | no | Public: `session.mcp.callTool` (call a session MCP tool with the normal permission checks), `session.mcp.ide.state`. Internal: inspect config, stop plugin servers. |
| `session` | `session.mcpSource` | 1 | 0 | 1 | yes | Trusted CLI host manages a live IDE client. |
| `session` | `session.memory` | 1 | 1 | 0 | yes | `session.memory.importRecord`: import one memory through the session's cloud memory service. |
| `session` | `session.model` | 7 | 2 | 5 | no | Public: `session.model.getSelectionPolicy` (pricing, enablement, context tiers for a picker), `session.model.switchFusionTier`. Internal: catalog description, prompt refinement, default resolution. |
| `session` | `session.name` | 1 | 0 | 1 | no | Generate a friendly session name. |
| `session` | `session.permissions` | 3 | 2 | 1 | no | Public: `session.permissions.notifyPendingPromptShown` (tell the CLI the prompt was rendered; fires the notification hook), `session.permissions.folderTrust.addSessionTrusted`. |
| `session` | `session.persistence` | 1 | 0 | 1 | yes | Flush durable state. |
| `session` | `session.plugins` | 6 | 3 | 3 | no | Public: `session.plugins.checkUpdate`, `session.plugins.marketplaces.checkUpdate`, `session.plugins.marketplaces.search`. |
| `session` | `session.provider` | 2 | 2 | 0 | no | `session.provider.updateModel`, `session.provider.updateProvider`: edit one BYOK entry in place. |
| `session` | `session.remote` | 7 | 1 | 6 | no | Public: `session.remote.getFrontendUrl` (Mission Control task URL). Internal: attach, reattach, admission. |
| `session` | `session.research` | 1 | 0 | 1 | yes | List stored research reports. |
| `session` | `session.sandbox` | 5 | 2 | 3 | no | Public: `session.sandbox.getState`, `session.sandbox.resetSessionChoices`. |
| `session` | `session.skills` | 5 | 2 | 3 | no | Public: `session.skills.getDefinitions`, `session.skills.getDiagnostics`. |
| `session` | `session.skillsSource` | 1 | 0 | 1 | yes | Trusted-host skill diagnostics. |
| `session` | `session.telemetry` | 1 | 1 | 0 | no | `session.telemetry.reload`: reload OpenTelemetry settings. |
| `session` | `session.tools` | 1 | 1 | 0 | no | `session.tools.reportProgress`: report progress for a pending host tool call; it becomes a `tool.execution_progress` event. |
| `session` | `session.ui` | 1 | 1 | 0 | no | `session.ui.snapshot`: read pending prompts and native service state for an attached view. |

Most useful to a host built on the spec (all public, all Verified in the new schema):

- `session.permissions.notifyPendingPromptShown`: lets the CLI know the approval prompt is on screen.
- `session.tools.reportProgress`: progress for long-running host tools.
- `session.ui.snapshot`: recover pending prompts after attaching to a session.
- `session.history.importConversation` and `sessions.import`: bring an existing transcript in.
- `session.model.getSelectionPolicy`: data for a model picker.
- `session.accounts.*` and `session.authProviders.list`: account switching UI.
- `session.mcp.callTool`: call an MCP tool directly.
- `fetch.*`: HTTP through the runtime's proxy configuration.
- `network.authenticateBasic` (CLI → client): only sent if the host registers `network.setProvider` with `authenticateBasic`.

---

## 5. Core methods outside the schema

These are compared from the SDK source, because neither schema describes them.

### 5.1 `session.create`

| Item | Old SDK (1.0.31) | New SDK (2.0.5) | Evidence | Status |
| --- | --- | --- | --- | --- |
| Overall shape | One flat object, about 95 top-level keys | About 14 top-level scalar keys plus 20 groups: `policy`, `inference`, `experiments`, `tools`, `canvases`, `extensions`, `interaction`, `agents`, `github`, `filesystem`, `execution`, `permissions`, `mcp`, `hooks`, `events`, `instructions`, `state`, `git`, `skills`, `plugins` | `sendRequest("session.create", { ... })` in both `client.js` | Verified |
| Unchanged scalar keys | `model`, `sessionId`, `name`, `clientName`, `systemMessage`, `workingDirectory`, `enableConfigDiscovery`, `cloud`, trace context, `diagnostics`, `lifecycleDiagnostics` | same | same | Verified |
| Approvals | `requestPermission: bool`, `permissionMode`, `sandboxConfig` | `permissions: {request, mode, sandbox}` | same | Verified |
| Questions | `requestUserInput`, `requestElicitation`, `requestExitPlanMode`, `requestAutoModeSwitch`, `requestAutoModeRecovery`, `askUserVariant`, `commands[]` | `interaction: {requestUserInput, requestElicitation, requestExitPlanMode, requestAutoModeSwitch, requestAutoModeRecovery, askUserVariant, commands[]}` plus new `interaction.requestShellAuthentication` | same | Verified |
| Host tools | `tools: [{name, title, description, parameters, overridesBuiltInTool, skipPermission, hasHandler, defer, metadata, isTerminal, idempotent, namespace}]`, `toolSearch`, `imageGeneration`, `availableTools`, `excludedTools`, `largeOutput` | `tools: {definitions: [...same fields plus `onlyOverridesBuiltInTool`, `exposure`], search, imageGeneration, availableTools, excludedTools, largeOutput}` | same | Verified |
| Hooks | `hooks: bool`, `enableFileHooks`, `hookDirectories` | `hooks: {hasHandlers, enableRepositoryHooks, enableHostHooks, directories}` | same | Verified |
| Streaming | `streaming`, `includeSubAgentStreamingEvents` | `events: {streaming, includeSubAgentStreamingEvents}` | same | Verified |
| MCP | `mcpServers`, `mcpOAuthTokenStorage`, `authClientIdMetadataUrl`, `envValueMode: "direct"`, `disabledMcpServers`, `requestMcpApps` | `mcp: {servers, oauthTokenStorage, authClientIdMetadataUrl, envValueMode: "direct", disabledServers, enableApps}` | same | Verified |
| Model and reasoning | `reasoningEffort`, `reasoningSummary`, `contextTier`, `allowMultipleToolCalls`, `provider`, `providers`, `models`, `modelCapabilities`, `enableCitations` | `inference: {reasoningEffort, reasoningSummary, contextTier, allowMultipleToolCalls, defaultProvider, providers, models, capabilities, enableCitations}`; no single `provider` | same | Verified |
| Agents | `customAgents`, `customAgentsLocalOnly`, `defaultAgent`, `agent`, `agentDirectories`, `includedBuiltinAgents`, `excludedBuiltinAgents` | `agents: {definitions, localDiscoveryOnly, default, selected, directories, includedBuiltinAgents, excludedBuiltinAgents}` | same | Verified |
| GitHub | `gitHubToken`, `gitHubTokenProviderRegistrationId`, `capi`, `enableSessionTelemetry`, `enableManagedSettings`, `interactiveUser`, `githubMcpToolConfig`, `enableGitHubTelemetryForwarding` | `github: {token, tokenProviderRegistrationId, capi, telemetryEnabled, fetchManagedSettings, interactiveUser, mcp, telemetryForwarding}` | same | Verified |
| Limits | `sessionLimits`, `autopilot` | `execution: {limits, maxToolTurns, autopilot}` (`maxToolTurns` is new and validated by `validateMaxToolTurns`) | same | Verified |
| Other renames | `configDir`; `isExperimentalMode`, `featureFlags`, `expAssignments`; `enableSkills`, `skillDirectories`, `disabledSkills`, `hasSkillProvider`; `enableSessionStore`, `infiniteSessions`, `memory`, `hasMemoryStore`; `trustWorkingDirectory`, `additionalDirectories`, `enableFileChangeTracking`; `allowedModels`, `managedSettings` | `configDirectory`; `experiments: {enableExperimentalMode, flags, assignments}`; `skills: {enabled, directories, disabledSkills, hasProvider}`; `state: {enableCrossSessionStore, infiniteSessions, memory, hasMemoryStore, ...}`; `filesystem: {trustWorkingDirectory, additionalDirectories, trackFileChanges}`; `policy: {allowedModels, managedSettings, ...}` | same | Verified |
| New keys with no old equivalent | n/a | `sessionLifecycleMode`, `extensionSources`, `extensionPaths`, `hooks.enableHostHooks`, `interaction.requestShellAuthentication`, `execution.maxToolTurns`, `inference.defaultProvider`, tool `exposure` and `onlyOverridesBuiltInTool` | same | Verified |
| Response fields read by the SDK | `sessionId`, `workspacePath`, `capabilities`, `permissionModeResult` | Same four | destructuring after the call in both `client.js` | Verified |
| After create | optional `session.eventLog.registerInterest` for `mcp.oauth_required` | Same, plus `configureHostPolicyPreCheck(...)` when `permissions.hostPolicyPreCheck` is set | new `client.js` | Verified |
| Runtime knows the grouped names | The 1.0.109 `runtime.node` does not contain the literals `hasHandlers`, `localDiscoveryOnly` or `requestShellAuthentication` | The 1.0.118 `runtime.node` contains all three (5, 11 and 5 occurrences) | byte search of both `prebuilds/darwin-arm64/runtime.node` | Verified for the literals; that 1.0.109 would reject or ignore the grouped request is Inferred |
| Runtime still accepts the flat shape? | n/a | The flat literal `requestPermission` still occurs 3 times in the 1.0.118 `runtime.node`, but it also names other things (for example `permissionRequest` hooks), so this proves nothing | same | Not determined |

### 5.2 `session.resume`

| Item | Old SDK | New SDK | Evidence | Status |
| --- | --- | --- | --- | --- |
| Shape | Flat, same keys as create | Grouped, same groups as create | `sendRequest("session.resume", { ... })` in both `client.js` | Verified |
| Resume-only keys | `allowTranscriptRecovery`, `continuePendingWork`, `disableResume`, `openCanvases`, `requestedEnvironmentVariables`, `workflows` | `allowTranscriptRecovery`, `continuePendingWork`, `suppressResumeEvent`, `canvases.open`, `requestedEnvironmentVariables`, `workflows` | key lists extracted from both request blocks (`sdkreq.py`) | Verified |
| Renames | wire key `disableResume`, filled from the option `suppressResumeEvent`; `openCanvases` | wire key `suppressResumeEvent`; `canvases.open` | old `client.js`: `disableResume: config.suppressResumeEvent,`; new `client.js`: `suppressResumeEvent: config.suppressResumeEvent,`. The literal `suppressResumeEvent` occurs once in the 1.0.109 `runtime.node` and 10 times in the 1.0.118 one | Verified |
| Create-only keys | `name`, `cloud`, `trustWorkingDirectory`, `refreshCustomInstructions` | `name`, `cloud`, `filesystem.trustWorkingDirectory`, `instructions.refreshCustomInstructions` | same | Verified |

### 5.3 `session.send`

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| SDK request building | None: `{ sessionId, ...message }` in both | `session.js`, `sendRequest("session.send", ...)` in both SDKs | Verified |
| `MessageOptions` | + `maxToolTurns` | the diff `sdkExports › MessageOptions` | Verified |
| Schema params | + `agentAuthored`, + `maxToolTurns`, + `sendAdmissionId` (all optional) | the diff `rpcMethods › session.send` | Verified |
| Result | `{messageId}` in both | both schemas, `SendResult` | Verified |

### 5.4 Other hand-written calls

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `session.detach`, `session.getMessages`, `session.abort`, `session.list`, `session.getMetadata`, `session.getLastId`, `session.delete`, `session.getForeground`, `session.setForeground`, `status.get`, `auth.getStatus`, `models.list`, `ping`, `plugins.builtin.set`, `sessionFs.setProvider`, `llmInference.setProvider`, `session.eventLog.registerInterest`, `sessions.findByPrefix`, `session.sendAndWait` | Called by both SDKs under the same names | list of `sendRequest("…")` literals in `client.js` and `session.js` of both SDKs | Verified for the names; params were not compared line by line |
| `session.autoImprove.executeEvaluator` | New hand-written call in the new SDK | new `session.js` | Verified |
| `extension.initialized` (notification to the CLI) | Sent by both | both `client.js` | Verified |
| `GetAuthStatusResponse.authType` | + `"account"`, `"token-provider"`, `"copilot-api-token"` | both `types.d.ts` | Verified |

---

## 6. Permission request kinds and result kinds

Computed from the `kind` discriminators in both schemas.

| Item | 1.0.109 | 1.0.118 | Added | Removed | Evidence | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `permission.requested.permissionRequest` kinds | 12 | 13 | `extension-launch` | none | events schema, `PermissionRequest` union | Verified |
| `permission.requested.promptRequest` kinds | 13 | 14 | `extension-launch` | none | events schema, `PermissionPromptRequest` union | Verified |
| `handlePendingPermissionRequest` result kinds | 16 | 16 | none | none | api schema, `session.permissions.handlePendingPermissionRequest` params `result` | Verified |
| `permission.completed` result kinds | 10 | 10 | none | none | events schema | Verified |
| Session approval kinds (`UserToolSessionApproval`) | 10 | 11 | `extension-launch` | none | api schema | Verified |
| Approval kinds under `approve-for-session` | 11 | 12 | `extension-launch` | none | api schema, `PermissionDecisionApproveForSessionApproval` | Verified |
| Optional `selectedOptionId` on five result kinds | absent | present | | | section 4.4 | Verified |

The 13 request kinds in 1.0.118 are `shell`, `write`, `read`, `mcp`, `url`, `memory`, `custom-tool`, `hook`, `extension-management`, `extension-permission-access`, `extension-env-access`, `extension-launch`, `workflow`. The spec's "13 request kinds" matches 1.0.118; 1.0.109 had 12. `extension-launch` carries `{extensionName, capabilities?, toolCallId?}`.

One kind was demoted rather than removed: `extension-permission-access` is still in the schema, but its type is now flagged `"visibility": "internal"` and described as "Legacy durable extension capability-consent request." The new SDK no longer exports its three TypeScript interfaces (`PermissionRequestExtensionPermissionAccess`, `PermissionPromptRequestExtensionPermissionAccess`, `UserToolSessionApprovalExtensionPermissionAccess`), which is why the diff lists them as removed SDK exports. (Verified: new events schema, `PermissionRequestExtensionPermissionAccess.visibility`; no such interface in the new `generated/session-events.d.ts`.) Whether 1.0.118 still emits this kind is Not determined.

The 16 result kinds (unchanged): `approve-once`, `approve-for-session`, `approve-for-location`, `approve-permanently`, `approve-read-only-for-session`, `reject`, `user-not-available`, `approved`, `approved-for-session`, `approved-for-location`, `cancelled`, `denied-by-rules`, `denied-by-content-exclusion-policy`, `denied-by-permission-request-hook`, `denied-interactively-by-user`, `denied-no-approval-rule-and-could-not-request-from-user`.

---

## 7. Hook types and CLI → client requests

| Item | 1.0.109 | 1.0.118 | Change | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| `hooks.invoke` params | `{sessionId, hookType, input}` | same | none | both api schemas, `HookInvokeRequest` (identical JSON) | Verified |
| `HookType` enum | 15 values | 15 values | none: `preToolUse`, `preMcpToolCall`, `postToolUse`, `postToolUseFailure`, `userPromptSubmitted`, `userPromptTransformed`, `sessionStart`, `sessionEnd`, `errorOccurred`, `agentStop`, `subagentStart`, `subagentStop`, `notification`, `permissionRequest`, `preCompact` | both api schemas, `HookType.enum` | Verified |
| Hook types the SDK dispatches | 12 | 12 | none (the first 12 above; the SDK has no handler for `notification`, `permissionRequest`, `preCompact`) | `_handleHooksInvoke` `handlerMap` in both `session.js`; `SessionHooks` in both `types.d.ts` | Verified |
| Schema CLI → client methods, per session (`clientSession`) | 27 | 30 | + `hostPolicy.preCheck`, `persistence.barrier`, `remote.checkSendAdmission` (all internal); none removed | both api schemas | Verified |
| Schema CLI → client methods, connection-wide (`clientGlobal`) | 19 | 46 | + 27: `acp.telemetry`, 7 `embedder.*`, 2 `mcp.oauth.*`, `network.authenticateBasic`, 2 `remoteHosts.*`, 12 `runtimeHost.*`, 2 `sessionHandoff.*`; none removed. Nine of the `runtimeHost.*` methods are new in 1.0.118 itself | both api schemas; 1.0.117 schema for the last sentence | Verified |
| Hand-written CLI → client requests the SDK handles | `userInput.request`, `exitPlanMode.request`, `autoModeSwitch.request`, `systemMessage.transform` | the same four plus `shellAuthentication.request` and `shellAuthentication.cancel` | + 2 | `onRequest("…")` registrations in both `client.js` | Verified |
| `shellAuthentication.*` on the CLI side | literal `shellAuthentication.request` absent from `runtime.node` | present once; opt-in through `interaction.requestShellAuthentication` in `session.create` | new | byte search; new SDK `client.js` | Verified |
| Schema-defined requests the SDK registers by hand | `hooks.invoke`, `host.materializeSession`, `host.validateAuthentication`, `installations.confirm`, `memoryStore.store`, `network.authenticateNegotiate`, `network.resolveProxy`, `sessionManagement.create`, `skillProvider.list`, `skillProvider.read` | the same plus `hostPolicy.preCheck`, `network.authenticateBasic` | + 2 | same | Verified |
| Notifications the SDK listens for | `session.event`, `session.lifecycle`, `host.authenticationCancelled`, `host.sessionReleased` (plus generated: `gitHubTelemetry.event`, `host.exited`) | the same plus `runtimeHost.extensionHostStateChanged` (plus generated: `sessionHandoff.progress`) | + 2 | `onNotification("…")` in `client.js` and `generated/rpc.js` of both SDKs | Verified |

For a spec host: `userInput.request`, `exitPlanMode.request` and `hooks.invoke` are unchanged in name; the `user_input.requested` event and the SDK's `UserInputRequest` gained an optional `imageAttachmentConstraints`; the `user_input.completed` event and the `session.ui.handlePendingUserInput` reply gained optional image `attachments`; the SDK's `UserInputResponse` gained `decisionContext` (Verified: new events schema; new api schema; `UserInputRequest`, `UserInputResponse` in the diff `sdkExports`). Whether the direct `userInput.request` reply accepts `attachments` is Not determined, because that request is outside the schema. No new request is sent unless the host opts in through the corresponding `session.create` flag or provider registration (Inferred from the opt-in flags; not exercised live).

---

## 8. SDK export changes that are not mirrors of the schema

The diff has 525 `sdkExports` entries. Splitting by the file each export comes from: 426 are from `generated/rpc.d.ts` or `generated/session-events.d.ts` (mirrors of the two schemas) and 99 are hand-written API. The hand-written ones:

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `CopilotClient` constructor | `options` now required; `mode` required (section 1.4) | both `client.d.ts` | Verified |
| `CopilotClient.createSession` / `resumeSession` | parameter types renamed (section 1.4) | both `client.d.ts` | Verified |
| `CopilotClient.listModels()` | returns `Model[]` (generated type) instead of the hand-written `ModelInfo[]`; `ModelInfo` removed | both `client.d.ts`; the diff `sdkExports › ModelInfo` | Verified |
| `CopilotClient` new methods | `onExtensionHostStateChanged(handler)`, `setExtensionHostStateNotificationsEnabled(enabled)` | new `client.d.ts` | Verified |
| `CopilotSession` | + `setFusionTier(fusionTier)`; `setTools` now typed from `CreateSessionOptions["tools"]["definitions"]`; `setModel` options changed | both `session.d.ts`; the diff `sdkExports › CopilotSession` | Verified |
| `CopilotClientOptions` | 16 flat fields removed, 8 groups added (`runtime`, `github`, `observability`, `models`, `plugins`, `extensions`, `installations`, `sessionHandoff`) plus `resolveSessionFsProvider` | the diff `sdkExports › CopilotClientOptions` | Verified |
| New client option interfaces | `ClientGitHubOptions` (with new `clientId`, `clientSecret`), `ClientObservabilityOptions`, `ClientModelOptions`, `ClientPluginOptions`, `ClientExtensionOptions`, `ClientInstallationOptions`, `OwnedRuntimeOptions` | the diff, added entries from `types.d.ts` | Verified |
| `RuntimeConnection` factories | `forStdio` → `forSpawnedStdio`, `forTcp(opts)` → `forSpawnedTcp(opts)`, `forUri(url)` → `forTcp(host, port, opts)`, `forInProcess` kept, `forDefault` added on `RuntimeConnection` (the old SDK resolved the default inside `CopilotClient`, next to `static DEFAULT_CONNECTION_ENV_VAR`) | both `types.js` | Verified |
| Shell authentication | new `ShellAuthenticationHandler`, `ShellAuthenticationRequest` `{requestId, program, prompt, inputKind, command, cwd}`, `ShellAuthenticationResponse` `{action, value}`; registered through `interaction.onShellAuthenticationRequest` | the diff, added entries | Verified |
| User input types | `UserInputHandler`, `UserInputRequest` (with `imageAttachmentConstraints`), `UserInputResponse` (with `decisionContext`) are new named exports | the diff, added entries | Verified |
| Decision attribution | new function `createAttributedResult`; `PromptDecisionLabel`, `ElicitationHandlerResult`; `ExitPlanModeResult` + `decisionContext`; `ElicitationContext` + `_meta`, `requestId`; `ElicitationResult` + `_meta` | the diff; new `index.js` exports `createAttributedResult` | Verified |
| Host policy pre-check | `HostPolicyPreCheckOptions` `{onRequest, policyRevision}` under `permissions.hostPolicyPreCheck` | the diff; new `client.js` `configureHostPolicyPreCheck` | Verified |
| Tools | `Tool` + `exposure`, `onlyOverridesBuiltInTool`; new `ToolExposure`; `ToolInvocation` + `reportProgress`; `ToolResultObject` + `skipLargeOutputProcessing` | the diff | Verified |
| Messages and agents | `MessageOptions` + `maxToolTurns`; `CustomAgentConfig` + `maxToolTurns` | the diff | Verified |
| Providers | `ProviderConfig` removed (single-provider option gone); `NamedProviderConfig` + `apiKeyCommand`, `transport`; `CapiSessionOptions` + `enabled`, `fusionTier`; `NetworkConfig` + `authenticateBasic` | the diff | Verified |
| Workflows | `SessionWorkflowApi` + `start`; `WorkflowAgentOptions` + `timeoutSeconds`, `agent` retyped; `WorkflowContext` and `WorkflowDefinition` + `agents`; new `WorkflowAgentReference`, const `WORKFLOW_AGENT_OPTION_KEYS` | the diff; new `index.js` | Verified |
| Extension entry point | `JoinSessionConfig` → `JoinSessionOptions`; new `JoinedSession` with `fetch` | the diff `sdkExports › extension:*` | Verified |
| Settings JSON helpers | new `SettingsResponse`, `ExactSettingsResponse`, `SettingsResponseOptions` (`numericMode`) from `settingsJson.d.ts`; new modules `jsonValue.js`, `settingsJson.js`, `optionsCompatibility.js` | new SDK file list; the diff | Verified |
| Runtime (non-type) exports of the main entry | Only two new values: `WORKFLOW_AGENT_OPTION_KEYS`, `createAttributedResult`. Nothing removed | sorted comparison of the export lists in both `index.js` | Verified |
| Moved, not removed | `ModelBilling`, `ModelCapabilities`, `ModelPolicy` moved from `types.d.ts` to `generated/rpc.d.ts`. The diff labels them breaking because the hand-written field list disappeared, but the generated `ModelBilling` still has `multiplier` and `tokenPrices`, and `ModelPolicy` still has `state` and `terms` (`terms` is now optional; `ModelCapabilities.limits` is now optional with a named type) | new `generated/rpc.d.ts` (`export interface ModelBilling`, `ModelPolicy`, `ModelCapabilities`) | Verified |

---

## 9. ACP

| Item | Change | Evidence | Status |
| --- | --- | --- | --- |
| `initialize` request used | Identical (`protocolVersion: 1`, no fs or terminal capabilities) | both `acp-initialize.jsonl`, line 2 | Verified |
| `initialize` result | Identical except `agentInfo.version` (`1.0.109` → `1.0.118`) and the install path inside `authMethods[0]._meta.terminal-auth.command` | both `acp-initialize.jsonl`, line 3; a key-by-key comparison finds only the raw line and the timing differ | Verified |
| Unchanged values | `protocolVersion: 1`; `agentCapabilities`: `auth.logout`, `loadSession: true`, `mcpCapabilities {http: true, sse: true}`, `promptCapabilities {image: true, audio: false, embeddedContext: true}`, `sessionCapabilities {close, list}`; `agentInfo.name` and `title` "Copilot"; one auth method `copilot-login` | same | Verified |
| Launch arguments | `--acp --no-auto-update` on both | `meta.argv` | Verified |
| New ACP-related RPC | `acp.serve`, `acp.shutdown`, `acp.requestShutdown` (internal, trusted host), `host.transports.start` (public; can start an ACP transport on an existing engine), CLI → client `acp.telemetry` | new api schema | Verified |

Only `initialize` was recorded. Session-level ACP behaviour was not compared.

---

## 10. Verdicts for every entry labelled breaking in these sections (63)

"Spec host" = a host written to spec section 3 that speaks JSON-RPC directly. "Only via SDK" = the break is in the TypeScript API of the SDK, not on the wire.

| # | Section › key | What the diff says | Spec host hits it? | Why |
| --- | --- | --- | --- | --- |
| 1 | `rpcMethods` › `session.accounts.enumerate` | removed | No | Account methods are not in spec section 3. Replaced by single-purpose `session.accounts.*` methods (4.2) |
| 2 | `rpcMethods` › `session.accounts.get` | removed | No | Account methods are not in spec section 3. Replaced by single-purpose `session.accounts.*` methods (4.2) |
| 3 | `rpcMethods` › `session.accounts.set` | removed | No | Account methods are not in spec section 3. Replaced by single-purpose `session.accounts.*` methods (4.2) |
| 4 | `rpcMethods` › `session.options.update` | changed: -additionalContentExclusionPolicies, -agentContext, -agentDirectories, -allowAllMcpServerInstructions, -askUserDisabled and 54 more | No | `session.options.update` is not in spec section 3. A host that calls it with flat params breaks (4.5) |
| 5 | `sessionEvents` › `assistant.message` | changed: -parentToolCallId | No | Only the deprecated optional `parentToolCallId` was removed; the spec does not use it. A host that nests sub-agent output by this field must use the envelope `agentId` |
| 6 | `sessionEvents` › `assistant.message_delta` | changed: -parentToolCallId | No | Only the deprecated optional `parentToolCallId` was removed; the spec does not use it. A host that nests sub-agent output by this field must use the envelope `agentId` |
| 7 | `sessionEvents` › `assistant.usage` | changed: -parentToolCallId | No | Only the deprecated optional `parentToolCallId` was removed; the spec does not use it. A host that nests sub-agent output by this field must use the envelope `agentId` |
| 8 | `sessionEvents` › `tool.execution_complete` | changed: -parentToolCallId | No | Only the deprecated optional `parentToolCallId` was removed; the spec does not use it. A host that nests sub-agent output by this field must use the envelope `agentId` |
| 9 | `sessionEvents` › `tool.execution_partial_result` | removed | No | Not in the spec's turn sequence; already deprecated. A host that shows live shell output from it must use `tool.shell_output` |
| 10 | `sessionEvents` › `tool.execution_start` | changed: -parentToolCallId | No | Only the deprecated optional `parentToolCallId` was removed; the spec does not use it. A host that nests sub-agent output by this field must use the envelope `agentId` |
| 11 | `schemaEnums` › `api/AccountKind` | changed: ~@values | No | Only used by account and login methods |
| 12 | `schemaEnums` › `api/LoginProviderKind` | changed: ~@values | No | Only used by account and login methods |
| 13 | `schemaTypes` › `api/AccountStatus` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 14 | `schemaTypes` › `api/AccountsEnumerateRequest` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 15 | `schemaTypes` › `api/AccountsGetRequest` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 16 | `schemaTypes` › `api/AccountsSetRequest` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 17 | `schemaTypes` › `api/AuthEnumerateQuery` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 18 | `schemaTypes` › `api/AuthEnumerateValue` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 19 | `schemaTypes` › `api/AuthLoginAccount` | changed: -selectionId | No | `selectionId` → `accountId` in login results; account methods are outside the spec |
| 20 | `schemaTypes` › `api/AuthLoginIdentity` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 21 | `schemaTypes` › `api/AuthReadQuery` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 22 | `schemaTypes` › `api/AuthReadValue` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 23 | `schemaTypes` › `api/AuthStatusDto` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 24 | `schemaTypes` › `api/AuthWrite` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 25 | `schemaTypes` › `api/AuthWriteResult` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 26 | `schemaTypes` › `api/McpFilteredServer` | changed: -enterpriseName | No | Result of internal `session.mcp.reloadWithConfig` |
| 27 | `schemaTypes` › `api/ModelBillingTokenPrices` | changed: -cachePrice, -contextMax | No, unless it shows these prices | `models.list` is in the spec, but only two optional price fields (`cachePrice`, `contextMax`) were removed |
| 28 | `schemaTypes` › `api/ModelBillingTokenPricesLongContext` | changed: -cachePrice, -contextMax | No, unless it shows these prices | `models.list` is in the spec, but only two optional price fields (`cachePrice`, `contextMax`) were removed |
| 29 | `schemaTypes` › `api/ProviderConfig` | removed | Only via SDK | Single-provider option removed; on the wire it was part of flat session options. Use `inference.providers` and `inference.models` |
| 30 | `schemaTypes` › `api/ProviderDescriptor` | removed | No | Types of the removed `session.accounts.enumerate/get/set` |
| 31 | `schemaTypes` › `api/SandboxConfigUserPolicy` | changed: -experimental | No | `userPolicy.experimental.seatbelt.keychainAccess` removed from sandbox config; the spec does not send sandbox policy |
| 32 | `schemaTypes` › `api/SandboxConfigUserPolicyExperimental` | removed | No | `userPolicy.experimental.seatbelt.keychainAccess` removed from sandbox config; the spec does not send sandbox policy |
| 33 | `schemaTypes` › `api/SandboxConfigUserPolicyExperimentalSeatbelt` | removed | No | `userPolicy.experimental.seatbelt.keychainAccess` removed from sandbox config; the spec does not send sandbox policy |
| 34 | `schemaTypes` › `api/SessionOpenOptions` | changed: -additionalContentExclusionPolicies, -additionalDirectories, -agentContext, -agentDirectories, -allowAllMcpServerInstructions and 67 more | No | `sessions.open` is not in the spec (it uses `session.create`). Options regrouped the same way |
| 35 | `schemaTypes` › `api/SessionUpdateOptionsParams` | changed: -additionalContentExclusionPolicies, -agentContext, -agentDirectories, -allowAllMcpServerInstructions, -askUserDisabled and 54 more | No | Params type of `session.options.update` (4.5) |
| 36 | `schemaTypes` › `api/WorkflowAgentSummary` | changed: -requestedModel, -resolvedModel | No | Result of `session.workflow.getRunDetail` |
| 37 | `schemaTypes` › `events/AssistantMessageData` | changed: -parentToolCallId | No | Same `parentToolCallId` removal as the matching event |
| 38 | `schemaTypes` › `events/AssistantMessageDeltaData` | changed: -parentToolCallId | No | Same `parentToolCallId` removal as the matching event |
| 39 | `schemaTypes` › `events/AssistantUsageData` | changed: -parentToolCallId | No | Same `parentToolCallId` removal as the matching event |
| 40 | `schemaTypes` › `events/ToolExecutionCompleteContentTerminal` | removed | No | Deprecated `terminal` content block of tool results; `shell_exit` block remains. Only a host that renders `terminal` blocks notices |
| 41 | `schemaTypes` › `events/ToolExecutionCompleteData` | changed: -parentToolCallId | No | Same `parentToolCallId` removal as the matching event |
| 42 | `schemaTypes` › `events/ToolExecutionPartialData` | removed | No | Type of the removed `tool.execution_partial_result` event |
| 43 | `schemaTypes` › `events/ToolExecutionPartialResultEvent` | removed | No | Type of the removed `tool.execution_partial_result` event |
| 44 | `schemaTypes` › `events/ToolExecutionStartData` | changed: -parentToolCallId | No | Same `parentToolCallId` removal as the matching event |
| 45 | `sdkExports` › `CopilotClientOptions` | changed: -baseDirectory, -builtinPluginDirectories, -connection, -env, -extensionLaunchProvider and 12 more | Only via SDK | Options regrouped (1.4). Old flat keys are still migrated at run time, but TypeScript code no longer compiles |
| 46 | `sdkExports` › `ModelBilling` | changed: -multiplier, -tokenPrices | Only via SDK (mostly a false positive) | Type moved to `generated/rpc.d.ts`; the fields still exist there (section 8) |
| 47 | `sdkExports` › `ModelCapabilities` | changed: -limits, -supports | Only via SDK (mostly a false positive) | Type moved to `generated/rpc.d.ts`; the fields still exist there (section 8) |
| 48 | `sdkExports` › `ModelInfo` | removed | Only via SDK | `listModels()` now returns the generated `Model` |
| 49 | `sdkExports` › `ModelPolicy` | changed: -state, -terms | Only via SDK (mostly a false positive) | Type moved to `generated/rpc.d.ts`; the fields still exist there (section 8) |
| 50 | `sdkExports` › `PermissionPromptRequestExtensionPermissionAccess` | removed | Only via SDK | Kind now flagged internal in the schema; SDK stopped exporting the type (section 6) |
| 51 | `sdkExports` › `PermissionRequestExtensionPermissionAccess` | removed | Only via SDK | Kind now flagged internal in the schema; SDK stopped exporting the type (section 6) |
| 52 | `sdkExports` › `ProviderConfig` | removed | Only via SDK | `provider` option throws in the new SDK |
| 53 | `sdkExports` › `ResumeSessionConfig` | removed | Only via SDK | Options regrouped (1.4). Old flat keys are still migrated at run time, but TypeScript code no longer compiles |
| 54 | `sdkExports` › `SessionConfig` | removed | Only via SDK | Options regrouped (1.4). Old flat keys are still migrated at run time, but TypeScript code no longer compiles |
| 55 | `sdkExports` › `SessionConfigBase` | removed | Only via SDK | Options regrouped (1.4). Old flat keys are still migrated at run time, but TypeScript code no longer compiles |
| 56 | `sdkExports` › `StdioRuntimeConnection` | removed | Only via SDK | Connection kinds renamed (1.5) |
| 57 | `sdkExports` › `TcpRuntimeConnection` | changed: ~port | Only via SDK | Connection kinds renamed (1.5) |
| 58 | `sdkExports` › `ToolExecutionCompleteContentTerminal` | removed | Only via SDK | TypeScript mirror of the removed event or content block |
| 59 | `sdkExports` › `ToolExecutionPartialData` | removed | Only via SDK | TypeScript mirror of the removed event or content block |
| 60 | `sdkExports` › `ToolExecutionPartialResultEvent` | removed | Only via SDK | TypeScript mirror of the removed event or content block |
| 61 | `sdkExports` › `UriRuntimeConnection` | removed | Only via SDK | Connection kinds renamed (1.5) |
| 62 | `sdkExports` › `UserToolSessionApprovalExtensionPermissionAccess` | removed | Only via SDK | Kind now flagged internal in the schema; SDK stopped exporting the type (section 6) |
| 63 | `sdkExports` › `extension:JoinSessionConfig` | removed | Only via SDK | Renamed `JoinSessionOptions` in the `/extension` entry point |

Tally: No: 43, Only via SDK: 20. No entry is a certain break for a spec host. Evidence for each row is the diff entry named in the second column plus the section of this report named in the last column. All rows are Verified as diff entries; each verdict is a judgement against the text of spec section 3.

What does break a hand-written host moving from 1.0.109 to 1.0.118 is not in this table, because the diff cannot see it: the `session.create` / `session.resume` request shape (section 5). The spec already documents the grouped shape (`session.create.tools.definitions`, `hooks.hasHandlers`), so a host built to the spec is on the new shape, and would be wrong against 1.0.109 rather than against 1.0.118.

---

## Appendix A: field changes on all 46 changed events

Paths are inside `data`, with `$ref`s expanded. `<kind=x>` marks one variant of a union; `[]` an array element; `{*}` a map value. A `?` after the type means optional. Repeated per-kind lines are merged ("any of N kinds"). 149 rows. Source: direct comparison of the two `session-events.schema.json` files (`ev.py`); Verified. Children of an added or removed object are not listed separately.


**Normal turn (user, assistant, tool, permission, session start/resume/error)** (17 events)

| Event | Change | Field (path inside `data`) | Type |
| --- | --- | --- | --- |
| `user.message` | added | `agentAuthored` | `boolean?` |
| `user.message` | added | `hasSubmittedTask` | `boolean?` |
| `user.message` | added | `responsesTextFormat` | `ResponsesTextFormat?` |
| `assistant.turn_start` | added | `toolTurnBudget` | `ToolTurnBudget?` |
| `assistant.message_start` | added | `fusion` | `FusionAttribution?` |
| `assistant.message` | added | `fusion.occurredAt` | `string?` |
| `assistant.message` | added | `fusion.turnId` | `string?` |
| `assistant.message` | removed | `parentToolCallId` | `string?` |
| `assistant.message_delta` | added | `fusion` | `FusionAttribution?` |
| `assistant.message_delta` | removed | `parentToolCallId` | `string?` |
| `assistant.reasoning` | added | `fusion` | `FusionAttribution?` |
| `assistant.reasoning_delta` | added | `fusion` | `FusionAttribution?` |
| `assistant.tool_call_delta` | added | `fusion` | `FusionAttribution?` |
| `assistant.usage` | added | `afterResume` | `boolean?` |
| `assistant.usage` | added | `attemptIndex` | `integer?` |
| `assistant.usage` | added | `fusion.occurredAt` | `string?` |
| `assistant.usage` | added | `fusion.turnId` | `string?` |
| `assistant.usage` | added | `logicalRequestId` | `string?` |
| `assistant.usage` | added | `resumeGeneration` | `string?` |
| `assistant.usage` | added | `retryIndex` | `integer?` |
| `assistant.usage` | removed | `parentToolCallId` | `string?` |
| `tool.execution_start` | added | `fusion.occurredAt` | `string?` |
| `tool.execution_start` | added | `fusion.turnId` | `string?` |
| `tool.execution_start` | removed | `parentToolCallId` | `string?` |
| `tool.execution_complete` | added | `fusion.occurredAt` | `string?` |
| `tool.execution_complete` | added | `fusion.turnId` | `string?` |
| `tool.execution_complete` | added | `result.toolReferences` | `string[]?` |
| `tool.execution_complete` | removed | `parentToolCallId` | `string?` |
| `tool.execution_complete` | removed | `result.contents[]<type=terminal>.cwd` | `string?` |
| `tool.execution_complete` | removed | `result.contents[]<type=terminal>.exitCode` | `integer?` |
| `tool.execution_complete` | removed | `result.contents[]<type=terminal>.text` | `string` |
| `tool.execution_complete` | removed | `result.contents[]<type=terminal>.type` | `"terminal"` |
| `tool.shell_output` | added | `fusion.occurredAt` | `string?` |
| `tool.shell_output` | added | `fusion.turnId` | `string?` |
| `permission.requested` | added | `assistedApprovalAssessment<status=failed>.message` | `string?` |
| `permission.requested` | added | `fusion.occurredAt` | `string?` |
| `permission.requested` | added | `fusion.turnId` | `string?` |
| `permission.requested` | added | `permissionRequest<kind=extension-launch>.capabilities` | `string[]?` |
| `permission.requested` | added | `permissionRequest<kind=extension-launch>.extensionName` | `string` |
| `permission.requested` | added | `permissionRequest<kind=extension-launch>.kind` | `"extension-launch"` |
| `permission.requested` | added | `permissionRequest<kind=extension-launch>.toolCallId` | `string?` |
| `permission.requested` | added | `permissionRequest<kind=memory>.assistedApproval.userFeedbackUpload` | `boolean?` |
| `permission.requested` | added | `promptRequest<any of 13 kinds>.assistedApproval.userFeedbackUpload` | `boolean?` |
| `permission.requested` | added | `promptRequest<kind=extension-launch>.assistedApproval` | `PermissionAssistedApproval?` |
| `permission.requested` | added | `promptRequest<kind=extension-launch>.capabilities` | `string[]?` |
| `permission.requested` | added | `promptRequest<kind=extension-launch>.extensionName` | `string` |
| `permission.requested` | added | `promptRequest<kind=extension-launch>.kind` | `"extension-launch"` |
| `permission.requested` | added | `promptRequest<kind=extension-launch>.toolCallId` | `string?` |
| `permission.requested` | retyped | `permissionRequest<kind=memory>.assistedApproval.evaluation.reasonCode` | values added: "credential-exposure", "credential-minting" |
| `permission.requested` | retyped | `promptRequest<any of 13 kinds>.assistedApproval.evaluation.reasonCode` | values added: "credential-exposure", "credential-minting" |
| `permission.completed` | added | `blocker.permissionRecovery.attempts[].reviewIncomplete` | `boolean?` |
| `permission.completed` | added | `result<kind=approved-for-location>.approval<kind=extension-launch>.extensionName` | `string` |
| `permission.completed` | added | `result<kind=approved-for-location>.approval<kind=extension-launch>.kind` | `"extension-launch"` |
| `permission.completed` | added | `result<kind=approved-for-session>.approval<kind=extension-launch>.extensionName` | `string` |
| `permission.completed` | added | `result<kind=approved-for-session>.approval<kind=extension-launch>.kind` | `"extension-launch"` |
| `session.start` | added | `maxToolTurns` | `integer?` |
| `session.start` | added | `providerRouting` | `any?` |
| `session.resume` | added | `maxToolTurns` | `integer?` |
| `session.resume` | added | `providerRouting` | `any?` |
| `session.resume` | added | `responsesReasoningKept` | `boolean?` |
| `session.resume` | added | `responsesReasoningOverridden` | `boolean?` |
| `session.error` | added | `dlpBlock` | `DlpBlockKind?` |
| `session.error` | added | `turnId` | `string?` |

**Sub-agents, programs, model calls, Fusion** (9 events)

| Event | Change | Field (path inside `data`) | Type |
| --- | --- | --- | --- |
| `assistant.fusion_phase_completed` | added | `readOnly` | `boolean?` |
| `model.call_failure` | added | `fusion.occurredAt` | `string?` |
| `model.call_failure` | added | `fusion.turnId` | `string?` |
| `model.call_start` | added | `fusion.occurredAt` | `string?` |
| `model.call_start` | added | `fusion.turnId` | `string?` |
| `program.permission_requested` | added | `assistedApprovalAssessment<status=failed>.message` | `string?` |
| `program.permission_requested` | added | `fusion.occurredAt` | `string?` |
| `program.permission_requested` | added | `fusion.turnId` | `string?` |
| `program.permission_requested` | added | `permissionRequest<kind=extension-launch>.capabilities` | `string[]?` |
| `program.permission_requested` | added | `permissionRequest<kind=extension-launch>.extensionName` | `string` |
| `program.permission_requested` | added | `permissionRequest<kind=extension-launch>.kind` | `"extension-launch"` |
| `program.permission_requested` | added | `permissionRequest<kind=extension-launch>.toolCallId` | `string?` |
| `program.permission_requested` | added | `permissionRequest<kind=memory>.assistedApproval.userFeedbackUpload` | `boolean?` |
| `program.permission_requested` | added | `promptRequest<any of 13 kinds>.assistedApproval.userFeedbackUpload` | `boolean?` |
| `program.permission_requested` | added | `promptRequest<kind=extension-launch>.assistedApproval` | `PermissionAssistedApproval?` |
| `program.permission_requested` | added | `promptRequest<kind=extension-launch>.capabilities` | `string[]?` |
| `program.permission_requested` | added | `promptRequest<kind=extension-launch>.extensionName` | `string` |
| `program.permission_requested` | added | `promptRequest<kind=extension-launch>.kind` | `"extension-launch"` |
| `program.permission_requested` | added | `promptRequest<kind=extension-launch>.toolCallId` | `string?` |
| `program.permission_requested` | retyped | `permissionRequest<kind=memory>.assistedApproval.evaluation.reasonCode` | values added: "credential-exposure", "credential-minting" |
| `program.permission_requested` | retyped | `promptRequest<any of 13 kinds>.assistedApproval.evaluation.reasonCode` | values added: "credential-exposure", "credential-minting" |
| `program.tool_execution_complete` | added | `fusion.occurredAt` | `string?` |
| `program.tool_execution_complete` | added | `fusion.turnId` | `string?` |
| `program.tool_execution_complete` | added | `result.toolReferences` | `string[]?` |
| `program.tool_execution_complete` | removed | `parentToolCallId` | `string?` |
| `program.tool_execution_complete` | removed | `result.contents[]<type=terminal>.cwd` | `string?` |
| `program.tool_execution_complete` | removed | `result.contents[]<type=terminal>.exitCode` | `integer?` |
| `program.tool_execution_complete` | removed | `result.contents[]<type=terminal>.text` | `string` |
| `program.tool_execution_complete` | removed | `result.contents[]<type=terminal>.type` | `"terminal"` |
| `program.tool_execution_start` | added | `fusion.occurredAt` | `string?` |
| `program.tool_execution_start` | added | `fusion.turnId` | `string?` |
| `program.tool_execution_start` | removed | `parentToolCallId` | `string?` |
| `subagent.completed` | added | `interactionId` | `string?` |
| `subagent.failed` | added | `interactionId` | `string?` |
| `subagent.started` | added | `interactionId` | `string?` |

**Questions to the user** (5 events)

| Event | Change | Field (path inside `data`) | Type |
| --- | --- | --- | --- |
| `elicitation.completed` | added | `_meta` | `map<any>?` |
| `elicitation.requested` | added | `_meta` | `map<any>?` |
| `human_response.recorded` | added | `response.action` | `HumanResponseAskUserAction?` |
| `human_response.recorded` | added | `response.dismissed` | `boolean?` |
| `user_input.completed` | added | `attachments` | `UserInputImageAttachment[]?` |
| `user_input.requested` | added | `imageAttachmentConstraints` | `UserInputImageAttachmentConstraints?` |

**Other (cache, sandbox, system)** (3 events)

| Event | Change | Field (path inside `data`) | Type |
| --- | --- | --- | --- |
| `prompt_cache_break` | added | `excessTokens` | `integer?` |
| `prompt_cache_break` | added | `rewriteChangedFields` | `string[]?` |
| `prompt_cache_break` | added | `rewriteExplainsShortfall` | `boolean?` |
| `prompt_cache_break` | added | `rewriteIndexExact` | `boolean?` |
| `prompt_cache_break` | added | `rewriteIndexLowerBound` | `integer?` |
| `prompt_cache_break` | added | `rewriteIsInsertion` | `boolean?` |
| `prompt_cache_break` | added | `rewritePartKinds` | `string[]?` |
| `prompt_cache_break` | added | `rewritePreviousPartKinds` | `string[]?` |
| `prompt_cache_break` | added | `rewriteRole` | `string?` |
| `prompt_cache_break` | added | `rewriteTokenOffset` | `integer?` |
| `sandbox.decision` | added | `<kind=policy_resolved>.allowTempStorage` | `boolean\|null?` |
| `sandbox.decision` | added | `<kind=policy_resolved>.managedControls` | `SandboxManagedControl[]?` |
| `system.notification` | added | `responsesTextFormat` | `ResponsesTextFormat?` |

**Session state and accounting** (12 events)

| Event | Change | Field (path inside `data`) | Type |
| --- | --- | --- | --- |
| `session.compaction_complete` | added | `attemptMetrics.capacityRefreshOutcome` | `string?` |
| `session.compaction_complete` | added | `attemptMetrics.capacitySource` | `string?` |
| `session.compaction_complete` | added | `attemptMetrics.dispatchWaitMs` | `integer?` |
| `session.compaction_complete` | added | `attemptMetrics.inferredContextLimitTokens` | `number?` |
| `session.compaction_complete` | added | `fusion` | `FusionAttribution?` |
| `session.compaction_start` | added | `rejectedRequestTokens` | `integer?` |
| `session.compaction_start` | added | `rejectionKind` | `string?` |
| `session.fusion_completed` | added | `errorMessage` | `string?` |
| `session.fusion_completed` | added | `failureReason` | `string?` |
| `session.fusion_completed` | added | `reasoningEffort` | `string?` |
| `session.fusion_completed` | added | `reviewSkippedReason` | `string?` |
| `session.fusion_resolved` | added | `primaryReasoningEffort` | `string?` |
| `session.info` | added | `providerRouting` | `any?` |
| `session.model_change` | added | `providerRouting` | `any?` |
| `session.permission_recovery` | added | `attempts[].reviewIncomplete` | `boolean?` |
| `session.shutdown` | added | `accountingSnapshot.agentMetrics{*}.invocationCount` | `integer?` |
| `session.shutdown` | added | `agentInvocationCounts` | `map<integer>?` |
| `session.shutdown` | added | `agentMetrics{*}.invocationCount` | `integer?` |
| `session.skills_loaded` | added | `errors` | `string[]?` |
| `session.skills_loaded` | added | `warnings` | `string[]?` |
| `session.task_complete` | added | `blocker.permissionRecovery.attempts[].reviewIncomplete` | `boolean?` |
| `session.usage_checkpoint` | added | `accountingSnapshot.agentMetrics{*}.invocationCount` | `integer?` |
| `session.usage_checkpoint` | added | `agentInvocationCounts` | `map<integer>?` |
| `session.usage_record` | added | `apiCallIdFromUsageId` | `boolean?` |
| `session.usage_record` | added | `usage.afterResume` | `boolean?` |
| `session.usage_record` | added | `usage.attemptIndex` | `integer?` |
| `session.usage_record` | added | `usage.fusion.occurredAt` | `string?` |
| `session.usage_record` | added | `usage.fusion.turnId` | `string?` |
| `session.usage_record` | added | `usage.logicalRequestId` | `string?` |
| `session.usage_record` | added | `usage.resumeGeneration` | `string?` |
| `session.usage_record` | added | `usage.retryIndex` | `integer?` |
| `session.usage_record` | removed | `usage.parentToolCallId` | `string?` |

The remaining 128 common events have no `data` change; their only difference is the `occurredAt` envelope field (and for a few, description text).

---

## Appendix B: all 292 added RPC methods

`~` marks `visibility: internal`; `!` marks `access: trusted-cli-host`; `(n)` marks a notification. Source: new `api.schema.json`; Verified.

- **clientGlobal / acp** (1): `~acp.telemetry`
- **clientGlobal / embedder** (7): `~embedder.agentRegistrySpawn`, `~embedder.finalizeShutdown`, `~embedder.managedIdle(n)`, `~embedder.mcpClient`, `~embedder.prepareShutdown`, `~embedder.sendAdmission`, `~embedder.setForeground`
- **clientGlobal / mcp** (2): `~mcp.oauth.authorizationUrl`, `~mcp.oauth.flowStatus`
- **clientGlobal / network** (1): `network.authenticateBasic`
- **clientGlobal / remoteHosts** (2): `~remoteHosts.sessionChanged(n)`, `~remoteHosts.stateChanged(n)`
- **clientGlobal / runtimeHost** (12): `runtimeHost.agentRegistryPrepareSpawn`, `runtimeHost.agentRegistrySpawn`, `~runtimeHost.extensionHostStateChanged(n)`, `runtimeHost.foregroundSessionChange`, `~runtimeHost.mcpOauthAuthorizationUrl`, `~runtimeHost.mcpOauthFlowStatus`, `~runtimeHost.mcpOauthStoreRead`, `~runtimeHost.mcpOauthStoreWrite`, `~runtimeHost.memorySnapshot`, `~runtimeHost.prepareShutdown`, `~runtimeHost.sessionCleanup`, `~runtimeHost.sessionClosed`
- **clientGlobal / sessionHandoff** (2): `sessionHandoff.confirm`, `sessionHandoff.progress(n)`
- **clientSession / hostPolicy** (1): `~hostPolicy.preCheck`
- **clientSession / persistence** (1): `~persistence.barrier`
- **clientSession / remote** (1): `~remote.checkSendAdmission`
- **server / account** (8): `~account.deviceCodeLogin.advance`, `~account.deviceCodeLogin.begin`, `~account.deviceCodeLogin.cancel`, `~account.deviceCodeLogin.openBrowser`, `~account.getGitHubApiUrlIfAuthenticated`, `~account.getRelayBootstrapConfig`, `~account.loginProcess`, `account.logoutCurrent`
- **server / acp** (3): `~acp.requestShutdown!`, `~acp.serve!`, `~acp.shutdown!`
- **server / agents** (7): `agents.createFile`, `agents.generateFileContent`, `agents.listToolCategories`, `~agents.loadFilePrompt`, `agents.validateName`, `agents.validateSpawnAgentName`, `agents.validateSpawnCwd`
- **server / ahp** (16): `~ahp.connectionLogs.close!`, `~ahp.connectionLogs.flush!`, `~ahp.connectionLogs.open!`, `~ahp.connectionLogs.write!`, `~ahp.connections.attachSession!`, `~ahp.connections.authenticate!`, `~ahp.connections.connect!`, `~ahp.connections.create!`, `~ahp.connections.createSession!`, `~ahp.connections.detachSession!`, `~ahp.connections.dispose!`, `~ahp.connections.disposeSession!`, `~ahp.connections.readEvents!`, `~ahp.connections.reconnect!`, `~ahp.connections.refresh!`, `~ahp.connections.selectSession!`
- **server / cafeMetrics** (1): `~cafeMetrics.recordCliReady!`
- **server / cloudTasks** (2): `~cloudTasks.getSession`, `~cloudTasks.list`
- **server / contextBoard** (1): `contextBoard.getConsolidationPrompt`
- **server / feedback** (3): `~feedback.upload.cancel`, `~feedback.upload.read`, `~feedback.upload.start`
- **server / fetch** (5): `fetch.cancel`, `fetch.create`, `fetch.read`, `fetch.resolveProxy`, `fetch.send`
- **server / git** (27): `~git.branchExists`, `~git.branchName`, `~git.changeCounts`, `~git.commitAll`, `~git.createAndPushBranch`, `~git.createIssueWorktree`, `~git.createPullRequestWorktree`, `~git.createWorktree`, `~git.createWorktreeFromBase`, `~git.currentBranch`, `~git.defaultBranch`, `~git.detectRemoteHosts`, `~git.diff`, `~git.diffChanges`, `~git.findRoot`, `~git.findRootChecked`, `~git.inheritWorktreeTrust`, `~git.isValidBranchName`, `~git.moveWorktreeChanges`, `~git.readHeadFile`, `~git.remoteUrl`, `~git.remotes`, `~git.repositoryIdentifier`, `~git.switchBranch`, `~git.workingTreeStatus`, `~git.worktreeChangeSummary`, `~git.worktreeNameAvailable`
- **server / globalState** (1): `~globalState.getDiagnostics`
- **server / host** (13): `host.callbacks.register`, `~host.callbacks.registerApplication`, `~host.configureSessionDefaults`, `~host.configureTelemetry`, `~host.credentials`, `~host.getOrCreateComputeId`, `~host.prepareMcpGithubAuth`, `~host.releaseSessionRetention`, `~host.retainSession`, `~host.setForegroundSession`, `host.transports.start`, `host.transports.stop`, `host.transports.wait`
- **server / logging** (4): `logging.file.close`, `logging.file.flush`, `logging.file.open`, `logging.file.write`
- **server / managedSettings** (1): `~managedSettings.ingestAndRetain`
- **server / mcp** (13): `~mcp.computerUse.applyConfiguration`, `~mcp.config.composeAdditional`, `~mcp.config.files`, `~mcp.config.mergeSources`, `~mcp.config.read`, `~mcp.config.userServerNamesForConfigDir`, `~mcp.config.write`, `mcp.discoverPluginServers`, `~mcp.github.resolveForInvocation`, `~mcp.resolveGitHubConfig`, `mcp.secrets.delete`, `mcp.secrets.deleteServer`, `mcp.secrets.save`
- **server / mcpSource** (1): `~mcpSource.prepareGitHubAuth!`
- **server / memories** (2): `memories.import`, `~memories.importSemantic`
- **server / permissions** (4): `permissions.extensionApprovals.grant`, `permissions.extensionApprovals.list`, `permissions.extensionApprovals.revoke`, `permissions.folderTrust.addTrusted`
- **server / plugins** (8): `plugins.activate`, `~plugins.builtin.discover`, `~plugins.builtin.resolveActivation`, `~plugins.inspectInventory`, `plugins.marketplaces.migrateRetiredDefault`, `~plugins.policy.resolveForInvocation`, `plugins.scanDirectories`, `~plugins.sources.resolve`
- **server / providers** (4): `providers.config.read`, `providers.config.removeModel`, `providers.config.updateModel`, `providers.config.updateProvider`
- **server / remoteHosts** (12): `~remoteHosts.authenticateResources`, `~remoteHosts.command`, `~remoteHosts.connect`, `~remoteHosts.create`, `~remoteHosts.createSession`, `~remoteHosts.deleteSession`, `~remoteHosts.dispose`, `~remoteHosts.getState`, `~remoteHosts.listSessions`, `~remoteHosts.reconnect`, `~remoteHosts.subscribeSession`, `~remoteHosts.unsubscribeSession`
- **server / runtime** (1): `~runtime.openPlatformBrowser`
- **server / sandbox** (19): `~sandbox.configsEqual`, `~sandbox.consumeOnboarding`, `~sandbox.getLearningModeStart`, `~sandbox.getPolicyPresentation`, `~sandbox.getTemporaryDirectory`, `~sandbox.normalizeInput`, `sandbox.proxyCa.createForConfigDir`, `sandbox.proxyCa.decline`, `sandbox.proxyCa.getDeclined`, `sandbox.proxyCa.getStatusForConfigDir`, `sandbox.proxyCa.removeForConfigDir`, `sandbox.proxyCa.rotateForConfigDir`, `sandbox.proxyCa.rotateIfUntrusted`, `sandbox.proxyCa.trustCertificate`, `sandbox.proxyCa.trustForConfigDir`, `~sandbox.settings.getPath`, `~sandbox.settings.load`, `~sandbox.settings.persistPathGrant`, `~sandbox.settings.update`
- **server / secrets** (3): `secrets.filter`, `~secrets.filterForHost`, `secrets.removeFilterValues`
- **server / sessions** (12): `sessions.findByName`, `~sessions.forgeProposals.failStale`, `~sessions.forgeProposals.reconcile`, `~sessions.forgeProposals.workspaceBefore`, `sessions.hasEvents`, `sessions.import`, `~sessions.importSemantic`, `~sessions.listActive`, `~sessions.listRemotePage`, `~sessions.prepareProcessExit`, `~sessions.resolvePersistedPrefix`, `~sessions.validateName`
- **server / shell** (1): `shell.buildInteractiveEnvironment`
- **server / skills** (9): `skills.getCacheGeneration`, `skills.installSource`, `skills.invalidate`, `skills.load`, `skills.removeSource`, `~skills.resources.discover`, `~skills.resources.install`, `~skills.resources.remove`, `~skills.resources.setEnabled`
- **server / telemetry** (1): `~telemetry.setHostEditorAttribution`
- **server / user** (4): `~user.settings.getOrCreateAhpEnvironmentComputeId`, `~user.settings.loadForWorkingDirectory`, `~user.settings.repositoryDisabledNames`, `~user.settings.writeKeys`
- **session / session (root)** (2): `~session.releaseView`, `~session.retainView`
- **session / session.accounts** (6): `session.accounts.getActive`, `session.accounts.lastErrors`, `session.accounts.list`, `session.accounts.logout`, `session.accounts.setCredentials`, `session.accounts.switchActive`
- **session / session.agent** (1): `~session.agent.fetchRemotePrompt`
- **session / session.authProviders** (1): `session.authProviders.list`
- **session / session.eventLog** (2): `~session.eventLog.publish!`, `~session.eventLog.resolveBinaryReferences!`
- **session / session.extensions** (7): `~session.extensions.configure`, `~session.extensions.configureHost`, `~session.extensions.getHostState`, `~session.extensions.inspectService`, `~session.extensions.setManagementTools`, `~session.extensions.setManagementToolsEnabled`, `~session.extensions.shutdown`
- **session / session.gitHubAuth** (2): `~session.gitHubAuth.resolveCurrentAuthInfo`, `~session.gitHubAuth.resolveCurrentState`
- **session / session.github** (1): `~session.github.createSecretGist`
- **session / session.history** (1): `session.history.importConversation`
- **session / session.host** (2): `~session.host.updateControls`, `~session.host.watchClose`
- **session / session.managedSettings** (1): `session.managedSettings.refresh`
- **session / session.mcp** (6): `session.mcp.callTool`, `~session.mcp.externalClient.exchange!`, `session.mcp.ide.state`, `~session.mcp.inspectConfiguration`, `~session.mcp.releaseSessionDisable`, `~session.mcp.stopPluginServers`
- **session / session.mcpSource** (1): `~session.mcpSource.ideClient!`
- **session / session.memory** (1): `session.memory.importRecord`
- **session / session.model** (7): `~session.model.describeClientCatalog`, `~session.model.describeLoadError`, `~session.model.generateBranchSlug`, `session.model.getSelectionPolicy`, `~session.model.refinePrompt`, `~session.model.resolveDefault`, `session.model.switchFusionTier`
- **session / session.name** (1): `~session.name.generate`
- **session / session.permissions** (3): `session.permissions.folderTrust.addSessionTrusted`, `session.permissions.notifyPendingPromptShown`, `~session.permissions.repositoryDisabledNames`
- **session / session.persistence** (1): `~session.persistence.flush`
- **session / session.plugins** (6): `session.plugins.checkUpdate`, `~session.plugins.inspectExtensionContributions`, `~session.plugins.inspectInventory`, `session.plugins.marketplaces.checkUpdate`, `session.plugins.marketplaces.search`, `~session.plugins.resolveActivation`
- **session / session.provider** (2): `session.provider.updateModel`, `session.provider.updateProvider`
- **session / session.remote** (7): `~session.remote.attachMissionControl`, `session.remote.getFrontendUrl`, `~session.remote.publishState!`, `~session.remote.readProjection!`, `~session.remote.reattach!`, `~session.remote.sendWithAdmission!`, `~session.remote.waitForStart`
- **session / session.research** (1): `~session.research.listReports`
- **session / session.sandbox** (5): `~session.sandbox.getCachedEnforcementStatus`, `session.sandbox.getState`, `~session.sandbox.invokeOwned!`, `~session.sandbox.registerProxySecrets`, `session.sandbox.resetSessionChoices`
- **session / session.skills** (5): `session.skills.getDefinitions`, `session.skills.getDiagnostics`, `~session.skills.inspectInventory`, `~session.skills.resources.install`, `~session.skills.resources.remove`
- **session / session.skillsSource** (1): `~session.skillsSource.getDiagnostics!`
- **session / session.telemetry** (1): `session.telemetry.reload`
- **session / session.tools** (1): `session.tools.reportProgress`
- **session / session.ui** (1): `session.ui.snapshot`

---

## Appendix C: the 61 methods changed only in nested fields

`+` added, `-` removed, `~` retyped; paths are inside params or result. Source: direct schema comparison (`rpc.py`); Verified.

| Method | Visibility | Change |
| --- | --- | --- |
| `account.getWebUrl` | internal (server) | params: `+authOwnerId: string?` |
| `azureMl.registration` | public (server) | params: `+entries.provider.apiKeyCommand: string?` |
| `cloudTasks.delete` | internal (server) | params: `+requireCredential: boolean?`; result: `+credentialResolved: boolean?` |
| `commands.list` | public (server) | params: `+forgeAgentEnabled: boolean?`, `+includeUnavailable: boolean?`; result: `+commands[].availableAtSessionStart: boolean?`, `+commands[].cliArgsJson: string?`, `+commands[].displayName: string?`, `+commands[].pluginName: string?`, `+commands[].skillName: string?`, `+commands[].source: string?`, `+commands[].stopsQueueProcessing: boolean?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `connect` | internal (server) | params: `+entra.oneAuthApplicationId: string?`, `+githubClientId: string?`, `+githubClientSecret: string?`; result: `+runtimeHostConfiguration: boolean?` |
| `entraToken.getToken` | public (clientGlobal) | result: `+<kind=identity>.tenantId: string` |
| `globalState.load` | internal (server) | result: `+feedbackNudgeLastShownAt: string?` |
| `globalState.loadForConfigDir` | internal (server) | result: `+feedbackNudgeLastShownAt: string?` |
| `managedSettings.ingest` | internal (server) | params: `+authTokenEnvVar: string?` |
| `managedSettings.loadRemoteControl` | internal (server) | params: `+authTokenEnvVar: string?` |
| `managedSettings.resolveStartupPolicy` | internal (server) | params: `+authTokenEnvVar: string?` |
| `mcp.config.list` | public (server) | params: `+configDir: string?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `models.list` | public (server) | result: `-models[].billing.tokenPrices.cachePrice: number?`, `-models[].billing.tokenPrices.contextMax: integer?`, `-models[].billing.tokenPrices.longContext.cachePrice: number?`, `-models[].billing.tokenPrices.longContext.contextMax: integer?` |
| `plugins.install` | public (server) | result: `+plugin.team: boolean?` |
| `plugins.list` | public (server) | params: `+pluginDirectories: string[]?`, `+workingDirectory: string?`; result: `+plugins[].team: boolean?`, `+warnings: string[]?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `plugins.marketplaces.browse` | public (server) | result: `+plugins[].managedDesiredEnabled: boolean?` |
| `plugins.marketplaces.list` | public (server) | params: `+configOverride: any?`, `+managedSettings: any?`, `+workingDirectory: string?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `plugins.update` | public (server) | result: `+warnings: string[]?` |
| `plugins.updateAll` | public (server) | params: `+configOverride: any?`, `+managedSettings: any?`, `+workingDirectory: string?`; result: `+results[].warnings: string[]?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `sandbox.proxyCa.checkRelevance` | public (server) | params: `+sandboxConfig.allowTempStorage: boolean?`, `+sandboxConfig.userPolicy.capabilities: string[]?`, `+sandboxConfig.userPolicy.network.extraCaCertificates: string[]?`, `+sandboxConfig.userPolicy.seatbelt.extraMachLookups: string[]?`, `-sandboxConfig.userPolicy.experimental: SandboxConfigUserPolicyExperimental?` |
| `sandbox.proxyCa.create` | public (server) | params: `+sandboxConfig.allowTempStorage: boolean?`, `+sandboxConfig.userPolicy.capabilities: string[]?`, `+sandboxConfig.userPolicy.network.extraCaCertificates: string[]?`, `+sandboxConfig.userPolicy.seatbelt.extraMachLookups: string[]?`, `-sandboxConfig.userPolicy.experimental: SandboxConfigUserPolicyExperimental?` |
| `sandbox.proxyCa.getStatus` | public (server) | params: `+sandboxConfig.allowTempStorage: boolean?`, `+sandboxConfig.userPolicy.capabilities: string[]?`, `+sandboxConfig.userPolicy.network.extraCaCertificates: string[]?`, `+sandboxConfig.userPolicy.seatbelt.extraMachLookups: string[]?`, `-sandboxConfig.userPolicy.experimental: SandboxConfigUserPolicyExperimental?` |
| `sandbox.proxyCa.rotate` | public (server) | params: `+sandboxConfig.allowTempStorage: boolean?`, `+sandboxConfig.userPolicy.capabilities: string[]?`, `+sandboxConfig.userPolicy.network.extraCaCertificates: string[]?`, `+sandboxConfig.userPolicy.seatbelt.extraMachLookups: string[]?`, `-sandboxConfig.userPolicy.experimental: SandboxConfigUserPolicyExperimental?` |
| `sandbox.proxyCa.trust` | public (server) | params: `+sandboxConfig.allowTempStorage: boolean?`, `+sandboxConfig.userPolicy.capabilities: string[]?`, `+sandboxConfig.userPolicy.network.extraCaCertificates: string[]?`, `+sandboxConfig.userPolicy.seatbelt.extraMachLookups: string[]?`, `-sandboxConfig.userPolicy.experimental: SandboxConfigUserPolicyExperimental?` |
| `session.accounts.login.advance` | public (session) | result: `+<kind=completed>.result.accounts[].accountId: string`, `-<kind=completed>.result.accounts[].selectionId: string` |
| `session.accounts.login.begin` | public (session) | result: `+step<kind=completed>.result.accounts[].accountId: string`, `-step<kind=completed>.result.accounts[].selectionId: string` |
| `session.autopilotObjective.getState` | public (session) | result: `+state.createdAt: string?`, `+state.resumeCount: integer?` |
| `session.commands.list` | public (session) | result: `+commands[].availableAtSessionStart: boolean?`, `+commands[].cliArgsJson: string?`, `+commands[].displayName: string?`, `+commands[].pluginName: string?`, `+commands[].skillName: string?`, `+commands[].source: string?`, `+commands[].stopsQueueProcessing: boolean?` |
| `session.commands.respondToQueuedCommand` | public (session) | params: `+result.error: string?` |
| `session.extensions.getPolicy` | public (session) | result: `+managedAllowedSources: ManagedExtensionSource[] \| null?` |
| `session.extensions.list` | public (session) | result: `+configured: boolean?`, `+explicitOptOut: boolean?`, `+extensions[].logPath: string?`, `+extensions[].modulePath: string?` |
| `session.extensions.reconcile` | public (session) | result: `+configured: boolean?`, `+explicitOptOut: boolean?`, `+extensions[].logPath: string?`, `+extensions[].modulePath: string?` |
| `session.gitHubAuth.getAllAuthAvailable` | internal (session) | result: `+[].hasGitHubToken: boolean?` |
| `session.gitHubAuth.getStatus` | public (session) | result: `+hasGitHubToken: boolean?` |
| `session.mcp.configureGitHub` | internal (session) | flags: access None→trusted-cli-host |
| `session.mcp.reloadWithConfig` | internal (session) | params: `+config.policyCheckTrigger: string?`; result: `-filteredServers[].enterpriseName: string?` |
| `session.metadata.snapshot` | public (session) | result: `+runtimeInstanceId: string?` |
| `session.permissions.getCapabilities` | public (session) | result: `+hostPolicyPreCheck: boolean?` |
| `session.permissions.handlePendingPermissionRequest` | public (session) | params: `+result<kind=approve-for-location>.approval<kind=extension-launch>.extensionName: string`, `+result<kind=approve-for-location>.approval<kind=extension-launch>.kind: "extension-launch"`, `+result<kind=approve-for-session>.approval<kind=extension-launch>.extensionName: string`, `+result<kind=approve-for-session>.approval<kind=extension-launch>.kind: "extension-launch"`, `+result<kind=approve-for-session>.selectedOptionId: string?`, `+result<kind=approve-once>.selectedOptionId: string?`, `+result<kind=approved-for-location>.approval<kind=extension-launch>.extensionName: string`, `+result<kind=approved-for-location>.approval<kind=extension-launch>.kind: "extension-launch"` and 5 more |
| `session.permissions.locations.addToolApproval` | public (session) | params: `+approval<kind=extension-launch>.extensionName: string`, `+approval<kind=extension-launch>.kind: "extension-launch"` |
| `session.permissions.setMode` | public (session) | result: `+reason: string?` |
| `session.plugins.getDefaults` | public (session) | result: `+extraKnownMarketplaces{*}.source.path: string\|null?`, `+extraKnownMarketplaces{*}.source.ref: string\|null?` |
| `session.plugins.install` | public (session) | result: `+plugin.team: boolean?` |
| `session.plugins.list` | public (session) | result: `+plugins[].team: boolean?`, `+plugins[].verifiedSource: InstalledPluginVerifiedSource?` |
| `session.plugins.marketplaces.browse` | public (session) | result: `+plugins[].managedDesiredEnabled: boolean?` |
| `session.plugins.update` | public (session) | result: `+warnings: string[]?` |
| `session.provider.add` | public (session) | params: `+providers[].apiKeyCommand: string?` |
| `session.provider.sync` | public (session) | params: `+providers[].apiKeyCommand: string?` |
| `session.providers.models.prepareConfiguration` | public (session) | result: `+provider.apiKeyCommand: string?` |
| `session.tools.handlePendingToolCall` | public (session) | params: `+result.skipLargeOutputProcessing: boolean?` |
| `session.tools.set` | public (session) | params: `+tools[].exposure: ProtocolExternalToolExposure?`, `+tools[].onlyOverridesBuiltInTool: boolean?` |
| `session.tools.taskCompleteEventData` | public (session) | result: `+blocker.permissionRecovery.attempts[].reviewIncomplete: boolean?` |
| `session.usage.getMetrics` | public (session) | result: `+agentMetrics{*}.invocationCount: integer?` |
| `session.workflow.getRunDetail` | public (session) | result: `-agents[].requestedModel: string?`, `-agents[].resolvedModel: string?` |
| `sessions.configureSessionExtensions` | internal (server) | params: `+exposeManagementTools: boolean?`, `+includeSources: string[]?`, `+launchProcesses: boolean?`, `+managementToolsEnabled: boolean?`, `+retainProcessesIfUnchanged: boolean?` |
| `sessions.loadDeferredRepoHooks` | public (server) | result: `+sourceWorkspace: string?` |
| `sessions.open` | public (server) | `options` regrouped: 87 → 36 top-level option fields (`agents`, `clientKind`, `clientName`, `configDirectory`, `detachedFromSpawningParentEngagementId`, `detachedFromSpawningParentSessionId`, `enableConfigDiscovery`, `events`, `execution`, `experiments`, `filesystem`, `git`, `github`, `hooks`, `inference`, `instructions`, `integrationId`, `interaction`, `lifecycleDiagnostics`, `lspClientName`, `mcp`, `model`, `name`, `permissions`, `plugins`, `policy`, `remoteDefaultedOn`, `remoteExporting`, `remoteSteerable`, `sessionCapabilities`, `sessionId`, `sessionLifecycleMode`, `skills`, `state`, `tools`, `workingDirectory`) |
| `user.settings.edit` | internal (server) | params: `+context: UserSettingsHostContext?` |
| `user.settings.loadForEdit` | internal (server) | params: `+configDir: string?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `user.settings.loadWithWarning` | internal (server) | params: `+context: UserSettingsHostContext?`; params were not declared in 1.0.109 (`null`); now an optional object |
| `user.settings.update` | internal (server) | params: `+ifFieldsMatch: {}?`; result: `+applied: boolean?` |

---

## Not determined

- **Does 1.0.118 still accept the old flat `session.create` / `session.resume` request?** The new SDK always sends the grouped form. Flat literals remain in the 1.0.118 runtime binary but are ambiguous. Answering needs a live call, which was out of scope (no binary runs).
- **Does 1.0.109 reject, or silently ignore, the grouped form?** Its runtime lacks the grouped literals, so the groups are probably ignored as unknown keys; not tested.
- **The `session.create` and `session.resume` responses.** Neither is in a schema. The SDK reads the same four fields on both versions; other fields were not compared.
- **Exact CLI version of each change between 1.0.110 and 1.0.115.** Only 1.0.109, 1.0.116, 1.0.117 and 1.0.118 are on disk. Everything in this report except `session.feedback_nudge`, 26 RPC methods and nine `runtimeHost.*` callbacks was already present in 1.0.116. The SDK pairing boundary (1.0.112 / 1.0.113) is taken from the brief.
- **What protocol version 4 means by itself.** No changelog or code comment ties the number to a specific change. The regrouped session options are the largest wire change in the range, so they are the likely reason (Inferred).
- **Fate of the 26 `session.options.update` params with no same-named field in a group** (section 4.5): renamed, moved deeper, or no longer changeable after creation.
- **Whether `extension-permission-access` requests are still emitted** now that the kind is flagged internal.
- **Event order and real payloads.** No turn was recorded on either version, so every event claim comes from the schemas. Whether `occurredAt`, `toolTurnBudget`, `hasSubmittedTask` and the other new optional fields are actually populated in an ordinary turn is unknown.
- **ACP beyond `initialize`**, and the AHP modes, were not compared.
- **Param-level changes of the hand-written calls in 5.4** other than create, resume and send.
- **Other platforms.** Binary literal searches used the macOS arm64 `runtime.node` only.

## Evidence

- Manifests: `verification/manifests/copilot-1.0.109.json`, `copilot-1.0.116.json`, `copilot-1.0.117.json`, `copilot-1.0.118.json`.
- Diff: `verification/diff-copilot-1.0.109-1.0.118.json` and `.md`.
- Schemas: `reference/copilot-<ver>/app/package/schemas/api.schema.json` and `session-events.schema.json` for 1.0.109, 1.0.116, 1.0.117, 1.0.118 (`reference/` is local only and not committed).
- SDKs: `reference/copilot-1.0.109/sdk-github_copilot-sdk_1.0.31/package/dist/` and `reference/copilot-1.0.118/sdk-microsoft_copilot-sdk_2.0.5/package/dist/` (`client.js`, `session.js`, `types.js`, `types.d.ts`, `client.d.ts`, `session.d.ts`, `ffiRuntimeHost.js`, `sdkProtocolVersion.js`, `cliVersion.js`, `optionsCompatibility.js`, `generated/options-compatibility.js`, `generated/rpc.js`, `index.js`) and each `package.json`.
- Runtime binaries (literal searches only): `reference/copilot-<ver>/app/package/prebuilds/darwin-arm64/runtime.node`.
- Recordings: `verification/runs/copilot-1.0.109/handshake/` and `verification/runs/copilot-1.0.118/handshake/` (`transcript.jsonl`, `acp-initialize.jsonl`).
- Baseline study: `research/copilot/protocol.md` (1.0.117).
- The comparison scripts named in the text (`env.py`, `ev.py`, `rpc.py`, `sdkreq.py`) were throwaway scripts kept outside the repo; each reads only the files listed above.

