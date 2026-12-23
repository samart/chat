# GitHub Copilot CLI 1.0.127 → 1.0.130-6: protocol and SDK analysis

**Summary**

1. The protocol is still version 4, and the recorded handshake differs only by one new `connect` reply key. The SDK's version constants, spawn flags, FFI code and `session.d.ts` are unchanged.
2. RPC methods: 1,125 → 1,136, 14 added and 3 removed. **The lead's count is confirmed.** With `$ref`s expanded, 71 common methods changed (the manifest shows 10).
3. Events: 191 → 195, 5 added and 1 removed. With `$ref`s expanded, 18 common events changed (the manifest shows 11). Every payload change is an added optional field.
4. The only removals are in the quota API: `session.quota.*`, the `session.quota_observation` event, and `selectionId` on `account.getQuota`. All 36 "breaking" entries in these sections are quota names. `spec/copilot-cli-spec.md` never mentions quota (0 matches), so **nothing is B for a host built from the spec**.
5. Main adoption items: `approvalPolicy` on `permission.requested`, `quota` on `assistant.usage`, and `trustedRoots`. Two corrected descriptions change what a host should assume: tool `isTerminal`, and `sandboxed` on `tool.execution_complete`.

Evidence shorthand: **api**, **events** and **rc** are `reference/copilot-<ver>/app/package/schemas/{api,session-events,runtime-contracts}.schema.json`. **SDK** is the `dist/` folder of each npm SDK package. "Expanded" means my own comparison of the raw schemas with `$ref`s followed. A second raw comparison, ignoring descriptions, found no definition it had missed. Everything is Verified unless marked Inferred.

## 0. Counts

| Section | 1.0.127 | 1.0.130-6 | Added | Removed | Changed | Breaking |
|---|---|---|---|---|---|---|
| rpcMethods | 1125 | 1136 | 14 | 3 | 10 | 3 |
| sessionEvents | 191 | 195 | 5 | 1 | 11 | 1 |
| schemaTypes | 3225 | 3277 | 62 | 10 | 56 | 10 |
| schemaEnums | 598 | 606 | 17 | 9 | 8 | 9 |
| sdkExports | 1374 | 1403 | 42 | 13 | 240 | 13 |
| package | 7 | 7 | 0 | 0 | 3 | 0 |

- The whole diff has 579 entries: 49 breaking, 189 additive, 341 neutral.
- The three `package` changes are `version`, `gitCommit` (`ab9eb1fe` → `ecd6ce00`) and the platform package versions.

| Block | Public | Internal | Total |
|---|---|---|---|
| server | 225 → 226 | 309 → 313 | 534 → 539 |
| session | 354 → 357 | 159 → 162 | 513 → 519 |
| clientSession | 23 | 7 | 30 |
| clientGlobal | 17 | 31 | 48 |

Numbers to update in the spec:
- methods 1,125 → 1,136
- internal methods 506 → **513**
- server block 534 → **539**, session block 513 → **519**
- typed events 191 → **195**
- event types never written to disk 101 → **103**

## 1. Methods

### Added (14, all `experimental`)

| Method | Visibility | Params → result | Class |
|---|---|---|---|
| `session.account.getQuota` | public | `{sessionId, cachePolicy?}` → `Quota` | A |
| `session.escalate` | public | `{sessionId, userMessage?}` → `{fromModel, target, messageId?}`. Aborts a running Auto/Fusion turn and continues it on a stronger model | A |
| `session.extensions.setDisabled` | public | `{sessionId, ids: string[]}` → `ExtensionList`. Session owner only; not saved to user settings | A |
| `session.index.request` | public | `{sessionId, index: "remote"}` → `{outcome, repository?}`. Outcomes: `queued`, `alreadyIndexed`, `notIndexable`, `refused`, `unavailable`, `noRepository` | A |
| `session.ui.handlePendingFusionFeedback` | public | `{sessionId, requestId, response: "positive"\|"negative", detail?}` → null. `detail` only with a negative rating | A |
| `session.ui.submitFusionFeedbackDetail` | public | `{sessionId, requestId, detail}` → null | A |
| `sessions.readBinaryAsset` | public | `{sessionId, assetId}` → `{asset?}`. The asset has `assetId, type: image\|resource, mimeType, byteLength, data, description?, metadata?` | A |
| `cloudTasks.getMultiplayerEligibility`, `models.resolveDefault`, `remote.getRegisteredFrontendUrl`, `sessions.listLocal`, `session.model.{getSelectionCatalog, getStatus, initializeSelection}` | internal | n/a | I |

### Quota: what replaced what

| | 1.0.127 | 1.0.130-6 |
|---|---|---|
| `session.quota.get` | `{sessionId}` → `SessionQuotaProjection` | Removed. Nearest: `session.account.getQuota` with `cachePolicy: "cacheOnly"` (Inferred mapping) |
| `session.quota.refresh` | Same shapes | Removed. Nearest: the same method with `cachePolicy: "refresh"` (Inferred mapping) |
| `session.quota.takeWarnings` | `{sessionId}` → `[{warningType, message, url?}]` | Removed; no replacement found in the schema |
| `account.getQuota` params | `{accountId?, selectionId?, gitHubToken?}` | `{accountId?, gitHubToken?, cachePolicy?}`. **`selectionId` removed**; closed object. Don't combine `accountId` with `gitHubToken` |
| `account.getQuota` result | `{quotaSnapshots}` | `{meters (required), details?, quotaSnapshots}`. `quotaSnapshots` is still required but deprecated, and holds only monthly Copilot snapshots |

- **Old projection.** `SessionQuotaProjection` had:
  - required: `snapshots, isFreeUser, isTbbUser, planTier, premiumRequestsBillable, modelCostColumnVisible, delegateAvailable, canSignupForCopilotFree, dynamicWorkflowsEnabled, dynamicWorkflowsUiVisible`
  - optional: `providerQuotas, upgradeUrl, delegateWarning`
- **Where the plan flags went.** `isFreeUser`, `isTbbUser`, `planTier`, `canSignupForCopilotFree`, `upgradeUrl` and the two workflow flags are now in `SessionEntitlements`. Among the changed methods, only the internal `session.capabilities.getLocal` returns it.
- **New `Quota`** is `{meters: QuotaMeter[], details?}`.
  - `QuotaMeter`: `{id, percentRemaining: number|null, unlimited, windowDuration?, windowDisplayName?, resetsAt?}`. An empty list "does not imply exhaustion".
  - `details` is a union on `provider`:
    - `"copilot"`: `{snapshots: {*: CopilotQuotaSnapshot}}`, with the same fields as the old `SessionQuotaSnapshot`
    - `"m365"`: `{providerId, snapshot?, admission?, acquisitionStatus?, httpStatus?, acquisitionError?}`
- **`QuotaCachePolicy`**: `default`, `cacheOnly`, `refresh`.
- **Binary check.** `session.quota.*` strings are gone from the 1.0.130-6 `runtime.node`, so calls should fail with `-32601` (Inferred; not run).
- **Suggested class:** I for spec-built hosts. For a host that already uses quota: B, move to `account.getQuota` or `session.account.getQuota`.

### Changed (71 with refs expanded: 48 public, 23 internal)

All request changes add optional fields, apart from `selectionId` above. Methods the spec names:

| Method | Change | Class |
|---|---|---|
| `session.send` | Only through extension-context attachments: `sensitivityLabel?` | I |
| `session.model.switchTo` | Result only, through `ServiceTierOptions.fallbackTier?` | I |
| `session.eventLog.read` | `binaryReferences?: "resolve"\|"keep"`. The default `resolve` keeps today's inline base64. `keep` returns `assetId` without data; read the bytes with `sessions.readBinaryAsset` | A |
| `session.mode.set`, `models.list`, `session.abort`, `session.permissions.handlePendingPermissionRequest` | Not among the 71 | I |

Other public changes:

| Item | Change | Class |
|---|---|---|
| `session.sendMessages` items | `lifetime?: session\|turn` and `position?: start\|end`, for `system`/`developer` messages | A |
| `session.permissions.configure` | `authorityGrants?: {revision, grants[]}`: expiring typed grants, effect `allow` or `attest`, at most 64. Owner connection only; check `getCapabilities().authorityGrants` first | A |
| `session.permissions.pendingRequests` | `approvalPolicy?`, `commandSummary?` | A |
| `ServiceTierOptions` | `fallbackTier?` (only `default` accepted). The runtime then emits `session.info` with `infoType: "service_tier_fallback"`; `infoType` is a free string | A |
| `ConnectorStatus` | `ssoRequirement?`, `payerSelectionRequirement?` | A |
| `SandboxConfig` | `computerUseBypass?`. If omitted, built-in Computer Use is disabled while MCP sandboxing is on | A |
| MCP server auth config | `redirectPath?` | I |
| Plugin records | `displayName?` | A |
| `sessions.open`, `session.options.update` | `maxImagesRetained?`, `includeAdditionalDirectories?`; `sessions.open` also `requestFusionFeedback?` | A |
| `host.start` result | `publicIdentity?` | I |

## 2. Events

### Removed

`session.quota_observation` was public, experimental and live-only, with `data: {observation: ProviderQuotaState}`. The 13 related SDK types went with it. **Class I**: the spec never mentions it. The replacement is `quota` on two events.

### `quota` on `assistant.usage` and `model.call_failure`

- `quota?: Quota` (shape above): "Updated account quota after merging this response's quota information. Omitted when the response reports no quota."
- Both events are live-only.
- `quotaSnapshots?` stays, was already `internal`, and is now deprecated.
- **Class A**: a public way to show quota per turn.

### Added (all public, experimental)

| Event | Persistence | `data` (required in bold) | Class |
|---|---|---|---|
| `session.escalated` | persisted, replayed on resume | **fromModel**, **target** `{modelId, reasoningEffort?, pattern?, steps?}`, hydraScores | A: show the model change |
| `session.escalation_reset` | persisted | reason (e.g. `model_switch`, `tier_switch`, `user_reset`) | A |
| `session.fusion_feedback_requested` | live only | **requestId**, **reason** (`left_fusion`\|`switched_tier`), modelChangeEventId, previousAutoTier, autoTier, newModel, resolvedModel | I unless opted in |
| `session.fusion_feedback_completed` | live only | Same, plus **response** | I |
| `session.fusion_feedback_detail_submitted` | live only | Same, plus **detail** | I |

- `session.fusion_feedback_requested` goes only to clients that opted in (SDK `interaction.fusionFeedback`, wire `requestFusionFeedback`).
- "Persisted" comes from the schema text ("Durable record") and the missing `ephemeral: true` constant.

### Changed (18)

Every added field is optional. No persistence, visibility or envelope change on any common event.

| Event | Added | Persistence | Class and action |
|---|---|---|---|
| `permission.requested` | `approvalPolicy {hostAutoApprovalAllowed, canAcceptAssistedApproval}` (both required inside), `commandSummary` (experimental, display only) | persisted | **A, recommended.** If both flags are false, a human must decide. Never parse `commandSummary` |
| `tool.execution_complete` | `sandboxEnforcement {decisionCount, engagedCount?, permissiveCount?, inactiveCount?, failedCount?, deniedCount?, outcomeObserved?}` (experimental) | persisted | A |
| `user.message` | `actorLogin?: string\|null` (multiplayer sender) | persisted | A; it is a GitHub login, so treat as personal data |
| `abort` | `originatingMessageId` | persisted | A: match the abort to a message |
| `model.call_failure` | `quota`, `transportErrorOrigin`, `transportFailureOperation`, `transportProtocolReason` | live only | A / I |
| `assistant.usage` | `quota` | live only | A |
| `session.auto_mode_resolved`, `session.fusion_resolved` | `escalation {available, target?, unavailableReason?}` (experimental) | persisted | A: enable an "escalate" button |
| `human_response.recorded` | `predicted` (experimental): the answer came from Next Action Prediction | persisted | A |
| `session.start`, `session.resume`, `session.model_change`, `session.service_tier_changed` | `fallbackTier` inside `ServiceTierOptions` | n/a | I |
| `session.extensions.attachments_pushed` | `sensitivityLabel` | n/a | I |
| `session.compaction_complete` | Internal `summarizerSetupStage` | n/a | I |
| `program.permission_requested`, `program.tool_execution_complete`, `session.usage_record` | Same data types as above; the events are internal | n/a | I |

### Changed descriptions that matter

| Item | Old → new | Class |
|---|---|---|
| `tool.execution_complete.sandboxed` | "Whether this tool execution ran inside a sandbox container" → "Whether sandboxing was enabled for the session… it does not mean the call ran in a sandbox" | **R** if a host shows a "sandboxed" badge from it |
| Tool definition `isTerminal` (rc `ProtocolExternalToolDefinition`; extension manifest) | "Whether the tool executes commands in a terminal." → "Whether a successful call to the tool ends the current agent turn…" | **A**: don't set it on shell-like tools. The SDK 2.0.14 `types.d.ts` text already matched the new meaning, so this looks like a documentation fix (Inferred) |
| `session.auto_mode_resolved` | Can now also be published on a degraded Fusion fallback with an unchanged model | I |

## 3. `session.create`, `session.resume` and `connect`

`ProtocolSessionCreateRequest` and `ProtocolSessionResumeRequest` have no top-level change. Resume still requires only `sessionId`. **No key was removed, renamed, retyped or made required, so by the schema nothing a host sends today is rejected.** Added optional keys:

| Group | Key | Create | Resume | Class |
|---|---|---|---|---|
| `filesystem` | `trustedRoots: [{path, scope: "session"}]` (both required) | yes | yes | A |
| `extensions` | `disabledExtensions: string[]` | yes | yes | A |
| `interaction` | `requestFusionFeedback` | yes | yes | I |
| `permissions` | `parkOnAutopilotBlock` (experimental) | yes | yes | A |
| `state` | `maxImagesRetained` (min 1, experimental) | yes | yes | A |
| `instructions` | `includeAdditionalDirectories` | yes | yes | A |
| `ServiceTierOptions` | `fallbackTier` | yes | yes | A |

- **`trustedRoots`:**
  - It grants trust only: no file access, sandbox bypass or tool permission.
  - On a warm resume a changed set is rejected. Send the current set again on a cold resume.
  - Rejections carry the code `session_filesystem_trust_rejected`.
- `ManagedSettings` became a closed object in the schema, but its new text says readers keep unknown keys. It is only reached from `ManagedSettingsResponse`, not from create or resume. I.

**`connect`:**
- `sessionModelSelectionCatalog?: boolean` is in api `ConnectResult` (internal, optional): "True when authenticated SDK peers can read session.model.getSelectionCatalog. If absent, probe older owners before using the local cached catalog."
- The npm SDK does not read it (0 matches in `dist/`). The string is in `cli-native.node` and `runtime.node`, so the CLI's own client uses it (Inferred).
- Request, `protocolVersion: 4`, `taskKinds`, `ping`, `status.get`, `session.list`, the `-32601` error and shutdown are unchanged apart from versions and timestamps (both `handshake/transcript.jsonl` files).
- **Class I**: ignore unknown `connect` keys.

## 4. SDK 2.0.14 → 2.0.17-preview.6

| Item | Finding | Class |
|---|---|---|
| Unchanged | `SDK_PROTOCOL_VERSION` 4, `MIN_PROTOCOL_VERSION` 4, all top-level `client.js` constants, `ffiRuntimeHost.js`, `session.d.ts`, `workflow.js`, `options-compatibility.js`. The `client.js` diff has no hunk in the spawn code | I |
| `decisions.d.ts` is back | `CopilotClient.decisions.ask(params)` exists again, plus `listDecisionModels()`. Exports: `CopilotDecisions` and `DecisionError` (`data`, `kind`). `toDecisionError` is not re-exported. The older helpers (`YesNoOptions`, `YesNoResult`, `decisionErrorKind`, …) did not return. The RPC `decisions.ask` was there throughout | A |
| `listModels()` | Shares one `models.list` call and cache with `listDecisionModels()`; result unchanged | I |
| `PermissionHandlerInvocation` | Now exported. Adds `hostAutoApprovalAllowed`, `canAcceptAssistedApproval`, `requiresHumanApproval`, `commandSummary` | **A** |
| Fallback on older CLIs | With no `approvalPolicy`, the SDK allows host auto-approval only if neither `managedApprovalRequired` nor `requestSandboxBypass` is set, and never allows Assisted acceptance. A raw-protocol host should copy this rule | A |
| `acceptAssistedApproval()` | Returns `approve-once` with `source: "assisted_approval"`, `surface: "sdk"`, `outcome: "auto_approved"` | A |
| New options | `trustedRoots`, `disabledExtensions`, `fusionFeedback`, `parkOnAutopilotBlock`, `maxImagesRetained`, `includeAdditionalDirectories`; all optional, on create and resume | A |
| `rpc.quota.*` | Generated wrappers removed; `session.rpc.account.getQuota` added | B only for hosts using it |
| `WorkflowContext.session` | Type narrowed from `CopilotSession` to `JoinedSession`; can only affect code that builds this context itself, such as test mocks (Inferred) | I |
| Joined sessions | `fetch` is now set before tools and canvases register. `sandbox.getHostSupport` appears only when `COPILOT_AUTOIMPROVE_ACTIVATED === "1"`. `joinSession` ignores `disabledExtensions` and `parkOnAutopilotBlock` | I |
| Workflow `shell.run` | Added to the protected internal shell object; not in the public types | I |
| `AhpHost.publicIdentity` | Added | I |

The only things removed for an SDK host are the 13 quota-observation types, the `rpc.quota` wrappers and `AccountGetQuotaRequest.selectionId`.

## 5. The hash-only `sdkExports` changes

Of 240 changed entries, **213 are cosmetic and 27 are real** (found by expanding `extends` in the `.d.ts` files).

| Cause | Count |
|---|---|
| Event interfaces now `extends SessionEventMetadata` instead of repeating the envelope fields | 160 |
| RPC types now `extends <Name>Fields` | 52 |
| `SandboxStateChangedData`: declaration identical; only the comment text after it differs | 1 |

The 27 real entries are 23 types plus 4 `extension:` entries, 2 of which repeat a type already in the 23:
- **Data types:** `AbortData`, `AssistantUsageData`, `AttachmentExtensionContext`, `AutoModeResolvedData`, `ConnectorStatus`, `FusionResolvedData`, `HumanResponseRecordedData`, `McpServerAuthConfigRedirectPort`, `ModelCallFailureData`, `SandboxConfig`, `ServiceTierOptions`, `ToolExecutionCompleteData`, `UserMessageData`
- **Session options:** `Session{Extension,Filesystem,Instruction,Interaction,Permission,State}Options`
- **Hand-written:** `AhpHost`, `CanvasCallbackSession`, `CopilotClient`, `WorkflowContext`
- **`extension:` entries:** `CanvasCallbackSession`, `JoinSessionOptions`, `JoinedSession`, `WorkflowContext`

## 6. Enums (34 entries)

| Entries | What happened | Class |
|---|---|---|
| 1 | `PrAutoGoal` gains `changed`. **The only enum in the three schemas whose values changed**; used by the internal `session.prAuto.*` | I |
| 7 | `Provider*` quota enums became internal; values unchanged | I |
| 9 | Removed: 8 from the events schema, plus api `ProviderQuotaAcquisitionStatus`, renamed `M365QuotaAcquisitionStatus` with the same three values | I |
| 17 | Added, for the new methods and events above | A / I |

No enum that a host already switches on gained or lost a value. This includes permission kinds, abort reasons and session modes.

## 7. Extractor artifacts

- `session.prAuto.stop` "-sessionId" is a false positive: its params became an `anyOf` and `sessionId` is still required.
- `account.getQuota` shows only a type-name and description change, which hides the loss of `selectionId`. The `AccountGetQuotaRequest` entry shows it only inside the alias text.
- `session.account.getQuota` and `session.model.getStatus` are listed with empty params because of `anyOf`.
- `runtime-contracts.schema.json` is not read, so every section 3 session key is missing from the `rpcMethods`, `sessionEvents` and `schema*` sections.
- 61 changed methods and 7 changed events are missing from the manifest diff because they changed only through a `$ref`.

## Not determined

- Whether the 1.0.130-6 server rejects or ignores `selectionId` on `account.getQuota`. The schema is closed, but nothing was run.
- Whether `approvalPolicy` is always present on live `permission.requested` events. The schema says only "Absent on older runtimes and historical events"; no turn was recorded.
- Which of 1.0.128, 1.0.129 or 1.0.130-0 to -5 introduced each change; those versions were not extracted.
- What replaces the quota warnings that `takeWarnings` returned.
