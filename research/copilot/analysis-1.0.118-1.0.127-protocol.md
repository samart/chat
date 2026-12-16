# GitHub Copilot CLI 1.0.118 → 1.0.127: protocol and SDK analysis

> **Note added by the lead after the independent review (2026-12-16).** Checked against the 1.0.127 schemas: `account.getCurrentAuth` returns only `authInfo` and `authErrors`, but `account.getAllUsers` entries (`AccountAllUsers`) still have an optional `token`, so only the first stopped returning credentials. `hooks.listResources` and the `account.authChanged` notification are internal. The resume change (no `permissions.request: true` without a handler) is in SDK 2.0.14, not the CLI. The differential spec carries the corrected statements.

**Summary**

1. The protocol version is still 4. The recorded `connect` request and reply have the same shape. SDK 2.0.14 still accepts only protocol 4, and its transports, spawn flags, client options and FFI symbols are unchanged. ACP `initialize` adds a top-level `_meta` (`steering.supported: true`, `github.com/copilot.approveReadOnlyShellCommands: false`).
2. Events went from 186 to 191: 5 added, none removed, and the envelope is unchanged. With `$ref`s expanded, 22 events changed their payload (the manifest sees 14). Every change adds an optional field. The turn events a host uses that changed are `user.message`, `assistant.usage`, `tool.execution_complete`, `permission.requested`, `permission.completed`, `session.start`, `session.resume` and `session.error`.
3. RPC methods went from 1,030 to 1,125: 112 added (21 public, 91 internal) and 17 removed. The per-session account API (`session.accounts.*`, `session.authProviders.list`) is split into connection-wide `account.*` methods (`list`, `authenticate.*`, `authProvider.list`) and a new `session.account.{getActive,lastErrors,logout,setActive}`. `session.tools.getBuiltinAgentFlagOverrides` was removed with no replacement. With `$ref`s expanded, 147 methods changed (23 in the manifest). Of the methods spec section 3 names, only `session.mode.set`, `session.model.switchTo` and `models.list` changed, and only by adding fields.
4. New file `schemas/runtime-contracts.schema.json` (305 definitions, no methods). It is the first published schema for the `session.create` / `session.resume` requests and the `session.event` notification, and the manifest pipeline does not read it. SDK 2.0.14 adds a few keys to create and resume, and resume no longer sends `permissions.request: true` when the caller gave no handler. `session.send` is unchanged.
5. 59 entries in these sections are labelled breaking: 34 "No" and 25 "Only via SDK"; none hits a spec host on the wire. The five "-sessionId" entries are false positives. Two real breaks are labelled neutral: `account.logout` now returns `null`, and `account.getCurrentAuth` / `getAllUsers` no longer return credentials.

**Short names used below**

| Name | Path |
| --- | --- |
| old schema / new schema | `reference/copilot-1.0.118/app/package/schemas/` and `reference/copilot-1.0.127/app/package/schemas/` |
| old SDK / new SDK | `reference/copilot-1.0.118/sdk-microsoft_copilot-sdk_2.0.5/package/dist/` and `reference/copilot-1.0.127/sdk-microsoft_copilot-sdk_2.0.14/package/dist/` |
| the diff | `verification/diff-copilot-1.0.118-1.0.127.json` (and `.md`) |
| old / new handshake | `verification/runs/copilot-1.0.118/handshake/` and `verification/runs/copilot-1.0.127/handshake/` |
| the spec | `spec/copilot-cli-spec.md` section 3 |

- Checked on 2026-12-15. Nothing was downloaded and no binary was run.
- Scripts are in the session scratchpad:
  - `rpc.py`, `ev.py` and `flat.py`: schema comparison with `$ref`s expanded.
  - `perm.py`: permission kinds, hook types, CLI → client methods.
  - `wire.py` and `wire2.py`: SDK request keys.
  - `acp.py`: ACP comparison.
- "Verified" means the literal, schema entry or recording exists. "Inferred" means the claim is put together from structure or naming.

**Counts recomputed from the files**

| Section | 1.0.118 | 1.0.127 | Diff entries | Added | Removed | Changed | Labelled breaking |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `rpcMethods` | 1030 | 1125 | 152 | 112 | 17 | 23 | 16 |
| `sessionEvents` | 186 | 191 | 19 | 5 | 0 | 14 | 0 |
| `schemaTypes` | 2999 | 3225 | 366 | 240 | 14 | 112 | 15 |
| `schemaEnums` | 570 | 598 | 38 | 31 | 3 | 4 | 3 |
| `sdkExports` | 1327 | 1374 | 148 | 71 | 24 | 53 | 25 |
| `package` | 7 | 7 | 3 | 0 | 0 | 3 | 0 |

- The diff has 960 entries in total (87 breaking, 365 additive, 508 neutral). 59 of the 87 breaking entries are in these sections.
- Section sizes come from `verification/manifests/copilot-1.0.{118,127}.json`.
- The three `package` entries are `version`, `buildMetadata.gitCommit` (`24482e5a` → `ab9eb1fe`) and the platform `optionalDependencies` versions. None of them is a protocol change.

Two limits of the manifest diff matter here:

- **Top level only.** It sees only top-level params, result type names and `data` fields.
  - The expanded comparison finds 147 changed methods (124 more than the diff) and 22 changed events (8 more).
  - It also shows the five "-sessionId" entries are false positives: the extractor does not look inside `anyOf` (section 4.3).
- **Unread schema file.** It does not read the new `runtime-contracts.schema.json` (Verified: 0 occurrences of `runtime-contracts` in the diff, the 1.0.127 manifest and `tools/*.py`).

---

## 1. Protocol version and handshake

### 1.1 Handshake

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `connect` result | Same shape, `protocolVersion` still 4: `{"ok":true,"protocolVersion":4,"version":"1.0.127","taskKinds":["agent","shell","client"]}` | new handshake `transcript.jsonl` id 1; old: same with `"1.0.118"` | Verified |
| `connect` request in the recordings | Identical: `{"supportedTaskKinds":["agent","client","shell"]}` | both transcripts, id 1 | Verified |
| `connect` params and result in the schema | No change: `server.connect` is not among the 147 changed methods | expanded comparison (`rpc.py`) | Verified |
| `ping`, `status.get`, `session.list`, unknown method, `runtime.shutdown` | Same replies apart from version and timestamp; `-32601 "Unhandled method no.such.method"`; exit 0 | both transcripts, ids 2–6, `meta.exit` | Verified |
| Launch arguments | `--headless --no-auto-update --stdio --no-auto-login` in both | `meta.argv` | Verified |
| Framing | `Content-Length` framing; first bytes `Content-Length: 124` in both | `meta.stdout_nonframed_prefix` | Verified |
| New connection-wide notification `account.authChanged` | The CLI pushes `{authInfo?: AuthIdentity, selectionId?}` "once after connect when the runtime has already loaded the account state, otherwise when it first loads". It was not seen in the 1.0.127 recording (offline, `--no-auto-login`). A strict host must tolerate an unsolicited notification after `connect` | new api schema, `clientGlobal.account.authChanged` (`notification: true`, internal); no such line in new `transcript.jsonl` | Verified (schema, absence in recording); the run-time trigger is Inferred |

### 1.2 SDK protocol constants

| Item | 2.0.5 | 2.0.14 | Evidence | Verified or Inferred |
| --- | --- | --- | --- | --- |
| `SDK_PROTOCOL_VERSION` | 4 | 4 | `sdkProtocolVersion.js` | Verified |
| `MIN_PROTOCOL_VERSION` | 4 | 4 | `client.js` line 52 in both | Verified |
| `COPILOT_CLI_VERSION` | `"1.0.118"` | `"1.0.127"` | `cliVersion.js`; `package.json` `copilotCliVersion` | Verified |
| Bundled copy in `app/package/copilot-sdk/` | 4 / 4, `"0.0.0-dev"` | 4 / 4, `"0.0.0-dev"`; `decisions.d.ts` dropped as in the npm SDK | `index.js` literals; directory listing | Verified |
| What the SDK sends in `connect` and the version check | Unchanged. The only change is that the private field `negotiatedProtocolVersion` was removed | `client.js` diff (the only hunk in `verifyProtocolVersion` removes `this.negotiatedProtocolVersion = serverVersion;`) | Verified |
| Package metadata | Name, `exports`, dependencies (`koffi` 3.3.8, `lossless-json` 4.3.3, `vscode-jsonrpc` 10.0.0, `zod` 4.6.7) and `engines` are unchanged. The file list loses `decisions.js`, `decisions.d.ts` and `cjs/decisions.js` | both `package.json`; `find` comparison | Verified |

SDK 2.0.5 and 2.0.14 can both talk to either CLI as far as the version check goes. This is inferred from both accepting exactly 4; it was not run.

### 1.3 Transports, spawn flags and FFI

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `RuntimeConnection` factories and default (in-process) | No change | `types.js` diff only adds `MCPRawServerConfig` | Verified |
| Spawn argument list | No change | `client.js` diff has no hunk in the argument block of `startCLIServer()` | Verified |
| FFI | Only the inbound decode changed: `koffi.decode(bytesPtr, "uint8", length)`. Symbols are unchanged | `ffiRuntimeHost.js` diff (16 lines) | Verified |
| Startup failure reporting (SDK behaviour) | New `CliExitedBeforePortError`, a 1 s grace (`REFUSED_CONNECTION_EXIT_GRACE_MS = 1e3`) to collect the exit code; the stderr buffer is capped at the last 8,192 characters; message is `CLI server exited with code N` or `signal S` | `client.js` diff | Verified |
| Shutdown ordering (SDK behaviour) | For `spawned-stdio`, the SDK now waits for `runtime.shutdown` (10 s timeout) before marking the connection disconnected | `client.js` diff (`runtimeShutdownComplete`) | Verified |
| `COPILOT_*`, `GITHUB_*` and `OTEL_*` identifiers in SDK code | 23 → 23: `COPILOT_AUTOIMPROVE_EXECUTION_TOKEN` renamed `COPILOT_EXTENSION_EXEC_ARGV_TOKEN` | grep of all `dist/*.js` | Verified |

---

## 2. Envelope

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| Envelope properties (`id`, `timestamp`, `parentId`, `ephemeral`, `agentId`, `checkpoint`, `occurredAt`) and `required` | No change on any of the 186 common events | `ev.py`: the envelope-change counter is empty | Verified |
| Live-only classification | No common event changed. Live-only counts go from 96 required-true plus 1 optional-true (97) to 100 plus 1 (101): four of the five new events are live-only | `ev.py`: the ephemeral-change list is empty | Verified |
| Manifest second signal | The diff shows no `@envelope` op on any event. Only 14 events are changed, against 174 in the step before, when the envelope did change | the diff, `sessionEvents` | Verified |

The spec's "97 types are never written to disk" becomes 101.

---

## 3. Session events

### 3.1 Added (5)

| Event | Visibility | Persistence | `data` fields (required in bold) | What it is (schema text) | Verified or Inferred |
| --- | --- | --- | --- | --- | --- |
| `assistant.service_tier_wait` | public, experimental | live only | **turnId**, model, **serviceTier**, **retryAfterSeconds**, **remainingBudgetSeconds**, **attempt**, discardedMessageIds, discardedReasoningIds | "An ephemeral wait before retrying a model request after a service-tier capacity refusal." | Verified |
| `next_action_prediction.changed` | public, experimental | live only | **epoch**, **revision**, **suggestions** (`NextActionSuggestion[]`: id, kind, text, answers, continues) | "Current memory-only suggestions; keep the snapshot with the highest (epoch, revision)." Opt-in through `session.options.update` `execution.nextActionPrediction.enabled` (the default is false) | Verified |
| `session.service_tier_changed` | public, experimental | persisted | **serviceTier** (`ServiceTierOptions {tier, timeoutSeconds?}`) | "The session service-tier preference changed. This durable event restores the preference on resume." | Verified |
| `session.fusion_follow_up_started` | **internal** | live only | **fusionId**, **turnKind**, **model**, syntheticModel, policy, previousPattern | HydraFusion turn that runs on an already-bound model | Verified |
| `session.fusion_route_context_prepared` | **internal** | live only | **fusionId**, constituentsMs, routeContextMeasureMs, routeCompactionMs | HydraFusion phase durations for telemetry | Verified |

Evidence: new events schema, the `*Event` definitions and their `visibility`. None of the five is part of a normal turn unless the host opts into flex service tiers or next-action prediction.

### 3.2 Removed

None (Verified: `ev.py` "removed []").

### 3.3 Payload changes on events in a normal turn

Paths are inside `data`. Every addition is optional, and nothing was removed or retyped.

| Event | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `user.message` | + `hostInstructionsBefore`, + `hostInstructionsAfter` (`HostInstructionData[] {content, messageId, role: developer\|system}`): "Ordered host instructions delivered immediately before/after this message" | `UserMessageData`; the diff `sessionEvents › user.message` | Verified |
| `assistant.usage` | + `routedAutoTier` (string): the Auto tier the router used | the diff `sessionEvents › assistant.usage` | Verified |
| `tool.execution_complete` | + `result.sensitivityLabel {id, name, color?, isEncrypted?, tooltip?}`: "for display only; never sent to the model" | expanded comparison (the manifest misses it) | Verified |
| `permission.requested` | + `permissionRequest<shell>.readOnly`; + `sandboxPathGrant.rerunMayRepeatSideEffects` on `shell`, `read`, `write` and on prompt `commands`; + `<workflow>.args`; + prompt `path.intention` and `path.fullCommandText`; + prompt `extension-launch` / `extension-permission-access` `.rememberedConsent`. Kinds unchanged (section 6) | expanded comparison | Verified |
| `permission.completed` | + `blocker.permissionRecovery.runState.recentOutcomes` | expanded comparison | Verified |
| `session.start` | + `serviceTier` (`ServiceTierOptions`) | the diff | Verified |
| `session.resume` | + `serviceTier` | the diff | Verified |
| `session.error` | + `retryAfterSeconds`: "Set on `errorCode: "flex_capacity_unavailable"`" | `ErrorData` | Verified |
| `session.idle`, `assistant.turn_start`, `assistant.intent`, `assistant.message_start`, `assistant.message`, `assistant.message_delta`, `assistant.reasoning`, `assistant.reasoning_delta`, `assistant.turn_end`, `assistant.idle`, `tool.execution_start`, `tool.shell_output`, `external_tool.requested`, `external_tool.completed` | No change to `data` | not among the 22 events with payload differences, and no diff entry | Verified |

All 22 changed events are listed in Appendix A.

---

## 4. RPC methods

### 4.1 Counts

| Block | 1.0.118 (public + internal) | 1.0.127 (public + internal) |
| --- | --- | --- |
| `server` | 495 (218 + 277) | 534 (225 + 309) |
| `session` | 459 (351 + 108) | 513 (354 + 159) |
| `clientSession` | 30 (23 + 7) | 30 (23 + 7) |
| `clientGlobal` | 46 (17 + 29) | 48 (17 + 31) |
| Total | 1030 (609 + 421) | 1125 (619 + 506) |

- All methods are still `experimental`.
- No surviving method changed its visibility or `access`.
- Methods with `access: trusted-cli-host`: 49 → 58 (all 9 are new).
- Notifications: 9 → 10 (+ `account.authChanged`).

(Verified: `rpc.py` over both `api.schema.json`.)

### 4.2 Removed (17) and what replaced them

| Removed method | Visibility | Replacement in 1.0.127 | Spec host calls it? | Evidence | Verified or Inferred |
| --- | --- | --- | --- | --- | --- |
| `session.accounts.list {sessionId, refresh?}` → `Account[]` | public | `account.list` (server, no params) → `AccountList` (`Account[]`; `Account` lost `active` and `switchable`). "Lists the calling connection's saved accounts… Does not include external credentials or session-specific state." | No | old and new schema; the diff `rpcMethods › session.accounts.list` | Verified (method); replacement Inferred from name and description |
| `session.accounts.getActive` → `{account, authInfo}` | public | `session.account.getActive` → `Account \| null` ("Does not discover or apply credentials") | No | same | Verified / Inferred |
| `session.accounts.lastErrors` | public | `session.account.lastErrors` (same description and result type `AuthValidationErrors`) | No | same | Verified |
| `session.accounts.logout {accountId?}` | public | `session.account.logout {sessionId}` (active account only, "without selecting a fallback"); for any other account, `account.logout {accountId?}` (the description says so) | No | `session.account.logout` description: "To remove another saved account, use account.logout." | Verified |
| `session.accounts.switchActive {accountId}` | public | `session.account.setActive {accountId}` | No | same | Inferred |
| `session.accounts.setCredentials {host, login, token}` | public | No one-to-one successor. `account.login {host, login?, token}` (public) and `session.gitHubAuth.setCredentials {credentials?}` (public) exist in both versions | No | both schemas | Inferred |
| `session.accounts.login.begin {kind, method?, mode?, accountId?}` | public | `account.authenticate.begin`: a union by `kind` (`gitHub {method?}`, `gitHubEnterpriseCloud {host, method?}`, `entra {accountId?, interaction?}`, `entraEmu …`). It "does not contact the provider or select an account" and returns `{flowId}` only. `mode: selectAccount` is gone | No | `AccountAuthenticateBeginRequest` | Verified / Inferred |
| `session.accounts.login.advance {flowId, input?}` | public | `account.authenticate.advance {flowId, allowPlaintext?}` → `AccountAuthenticateStep` (kinds `open-url`, `device-code {userCode, verificationUri, expiresIn, interval}`, `plaintext-consent-required`, …). "A completed flow saves the account without activating it" | No | `AccountAuthenticateStep` | Verified / Inferred |
| `session.accounts.login.cancel` | public | `account.authenticate.cancel {flowId}` | No | same | Inferred |
| `session.authProviders.list` | public | `account.authProvider.list` (no params) → the same `AuthProvidersList` type | No | both schemas | Verified |
| `account.deviceCodeLogin.begin {host}` | internal | `account.authenticate.begin` with `method: "device-code"` (public). The four-verb shape (begin, advance, cancel, openBrowser) survives as internal `account.webReauthorize.*`, which is browser reauthorization of one saved GitHub.com account and still returns `AuthLoginBegun` / `AuthLoginStep` | No | `AuthenticateMethod` enum `web`, `device-code` | Inferred |
| `account.deviceCodeLogin.advance`, `.cancel`, `.openBrowser` | internal | `account.authenticate.advance` / `.cancel`; there is no `openBrowser` (`authenticate` returns an `open-url` step) | No | same | Inferred |
| `session.gitHubAuth.lastAuthErrors` | internal | `session.account.lastErrors` (public, same result type) | No | both schemas | Inferred |
| `session.gitHubAuth.logout` | internal | `session.account.logout` | No | same | Inferred |
| `session.tools.getBuiltinAgentFlagOverrides` → `{removeTaskSubagent}` | public | **None.** `removeTaskSubagent` occurs in no 1.0.127 schema. The 1.0.127 TUI still calls `this.api.getBuiltinAgentFlagOverrides?.()??{}`, so it falls back to `{}` | No | grep of new schemas (0 hits); `cli-main.js` literal `getBuiltinAgentFlagOverrides(){return await this.api.getBuiltinAgentFlagOverrides?.()??{}}`; `runtime.node` 1.0.127 has 0 hits for both literals | Verified |

In the SDK, the generated `rpc.js` of 2.0.14 has `session.account.{getActive,lastErrors,logout,setActive}` and none of `session.accounts.*` (Verified by grep).

**Accounts are now connection-scoped** (Inferred from descriptions). Listing and authenticating accounts no longer needs a session, and "active" is a per-session property read with `session.account.getActive`.

Related nested changes the diff labels neutral:

- **`account.logout` result.** It changed from `{hasMoreUsers}` to `null`.
- **Credential-free identity.** `account.logout` params and the results of `account.getCurrentAuth` / `account.getAllUsers` changed `authInfo` from `AuthInfo` to `AuthIdentity`.
  - `AuthInfo` is a union whose `env`, `token` and `gh-cli` variants carry `token`, `api-key` carries `apiKey` and `hmac` carries `hmac`.
  - `AuthIdentity` has `{type, host, login?, envVar?, registrationId?, copilotUser?}` and no secret.
  - A caller that read a token from `account.getCurrentAuth` no longer gets one.
  - Evidence: the diff `schemaTypes › api/AccountGetCurrentAuthResult`, `api/AccountAllUsers`, `api/AccountLogoutRequest` (all labelled neutral); `AuthInfo` and `AuthIdentity` definitions in both schemas. Verified.

### 4.3 Changed: the 23 in the manifest diff

| Method | Visibility | Change (params unless "result") | Spec host calls it? | Verified or Inferred |
| --- | --- | --- | --- | --- |
| `account.getGitHubApiUrlIfAuthenticated` | internal | params none → `{sessionId?: string\|null}` | No | Verified |
| `account.getRelayBootstrapConfig` | internal | params none → `{sessionId?: string\|null}` | No | Verified |
| `account.logout` | public | + `accountId?`; `authInfo` `AuthInfo` → `AuthIdentity`; result `{hasMoreUsers}` → `null` | No. **Breaking** for a caller that reads `hasMoreUsers` (labelled neutral) | Verified |
| `ahp.connections.create` | internal | + `sessionId?`, + `transport<missionControl>.gitHubAccountId?` | No | Verified |
| `host.configureSessionDefaults` | internal | + `additionalEnvVarNamesToFilterFromShellsAndMcp`, `expectManagedMcpPolicy`, `powerShellPromptPrewarm`, `useCliSessionCapabilities` | No | Verified |
| `host.setForegroundSession` | internal | + `expectedPublication?`, `returnPublication?`; result `null` → `{applied, publication?}` | No | Verified |
| `host.start` | public | + `homeWorkingRoots?`, `workspaces?` (the SDK `AhpHostOptions` gained both) | No | Verified |
| `llmInference.httpRequestStart` (CLI → client) | public | + `traceparent?`, `tracestate?` | No | Verified |
| `plugins.builtin.set` | public | + `requireLaunchApproval?` | No | Verified |
| `sandbox.settings.update` | internal | + `filesystemEdits?`, `validationSessionId?` | No | Verified |
| `session.extensions.reconcile` | public | params type object → `anyOf [{not:{}}, object]`; `sessionId` is still required in the object; + `hostReadiness?`. The diff's "-sessionId" is a false positive | No | Verified |
| `session.extensions.reload` | public | same pattern; + `hostOptions?` | No | Verified |
| `session.gitHubAuth.refreshCopilotUser` | internal | + `apply?`, `host?`, `userAgent?`; result flat identity → union by `status`: `refreshed {authInfo: AuthIdentity}` \| `authentication-required` \| `unavailable` | No | Verified |
| `session.mcp.oauth.authenticate` | internal | + `configuredScope?`, `serverName?` | No | Verified |
| `session.model.clearStartupSeed` | internal | + `configProviderId`, `gptDefaultModelEnabled`, `isStaff`, `sessionModelOverride` | No | Verified |
| `session.model.getCurrent` | public | params optional (`anyOf [{not:{}}, object]`, `sessionId` still required inside); + `applyManagedDefaults?` (property marked internal); result + `serviceTier?` | No. "-sessionId" is a false positive | Verified |
| `session.model.getSelectionPolicy` | public | same pattern; + `snapshot?` | No. False positive | Verified |
| `session.permissions.configure` | public | + `approveReadOnlyShellPermissionRequests?`, `boundTargets?` (`{targets}`), `delegatedUserMessages?` (`{revision, messages}`) | No | Verified |
| `session.sandbox.resetSessionChoices` | public | + `expectedChoice?`; result + `choiceRevision?` | No | Verified |
| `session.sendMessages` | public | + `sendAdmissionId?`, + `messages[].role?` (`SendMessageRole`) | No (the spec uses `session.send`) | Verified |
| `session.shutdown` | public | + `recordFirst?` (property marked internal: "Only the original trusted in-process CLI host may request this") | No (the spec uses `session.detach` and then `runtime.shutdown`) | Verified |
| `session.suspend` | public | params optional (same pattern); + `preservePendingPermissions?` | No. False positive | Verified |
| `user.settings.loadRepo` | internal | + `context?`, `hookSourcesOnly?`; result + `hookSources?` | No | Verified |

Evidence for every row: the diff, `rpcMethods › <method>`, cross-checked with `rpc.py`, which reproduces all 23.

### 4.4 Changed only in nested fields (124 more)

The ones that touch what a spec host uses:

| Method | Change | Spec host calls it? | Verified or Inferred |
| --- | --- | --- | --- |
| `session.model.switchTo` | result + `confirmation.historyConversionModelDisplayName?`, + `modelState.serviceTier?`; params unchanged (`compactionDecision` was already present) | Yes. Additive | Verified |
| `session.mode.set` | result + `confirmation.historyConversionModelDisplayName?` | Yes. Additive | Verified |
| `models.list` | params + `includeUtilityModels?`; result + `models[].customModel?`, `.issues?`, `.supportedServiceTiers?`, `.utility?` | Yes. Additive | Verified |
| `session.tools.set` | + `tools[].targetBinding?` | No (the spec declares tools in `session.create`) | Verified |
| `session.options.update` | + `execution.nextActionPrediction?`, `inference.serviceTier?`, `tools.programmaticToolCalling?`, two sandbox `userPolicy` fields | No | Verified |
| `sessions.open` | the same additions under every `kind`; `policy.managedSettings.permissions.disableBypassPermissionsMode` `string` → `boolean \| string` (widening); + `policy.managedSettings.sandbox?` | No | Verified |
| Unchanged (expanded comparison) | `connect`, `ping`, `runtime.shutdown`, `session.send`, `session.abort`, `session.interruptMainTurn`, `session.permissions.setMode`, `session.history.compact`, `session.history.rewind`, `session.eventLog.read`, `session.permissions.handlePendingPermissionRequest`, `session.tools.handlePendingToolCall`, `hooks.invoke`, `session.ui.handlePending{Elicitation,ExitPlanMode,UserInput}`, all 19 `session.queue.*` | n/a | Verified |

The other 118 are additive except:

- **`authOwnerId` removed** from the params of internal `account.getWebUrl`, `featureFlags.resolveStartupGates`, `gitHubFetch.request`, `gitHubFetch.executeOperation` and `mcp.resolveGitHubConfig`.
- **Credential-free identity.** `account.getCurrentAuth` and `account.getAllUsers` changed from `AuthInfo` to `AuthIdentity` (4.2).
- **Optional option descriptions.** In `decisions.ask`, `options[].description` and `levels[].description` became optional (a widening). The result gained a required `answers[<score>].tied`.

The added enum values are result-side widenings that a strict decoder must tolerate:

- the `CatalogCapability` value `catalog-reference-mcp-installation`;
- `CatalogUnavailableReason` `policy-unavailable`;
- three refusal reasons;
- `GitHubSecretGistUseCase` `export`.

The full list is in Appendix C.

### 4.5 Added: 112 methods by namespace

21 are public and 91 internal:

- server: 7 public and 36 internal;
- session: 14 public and 53 internal;
- clientGlobal: 0 public and 2 internal.

8 of the 40 namespace rows are new namespaces. Every name is in Appendix B.

| Block | Namespace | Added | Public | Internal | New? | What it enables (from schema descriptions) |
| --- | --- | --- | --- | --- | --- | --- |
| server | `account` | 10 | 5 | 5 | no | Public: `account.list`, `account.authProvider.list`, `account.authenticate.{begin,advance,cancel}`, which replace `session.accounts.*` login and listing. Internal: `account.resolveCurrentState`, `account.webReauthorize.*` |
| server | `sandbox` | 2 | 2 | 0 | no | `sandbox.checkRequirements` (list host dependencies for filesystem and network isolation) and `sandbox.verifyRequirements` (run a test sandbox) |
| server | `cloudTasks` | 7 | 0 | 7 | no | Rebuild remote Mission Control sessions from logs (`assembleSessionEvents`, `replaySessionEvents`, `resolveResumeTarget` …) |
| server | `models` | 4 | 0 | 4 | no | Startup and headless model resolution; 3 are trusted-host only |
| server | `sessions` | 5 | 0 | 5 | no | `sessions.forgeProposals.*`, `sessions.reserveNew` |
| server | other existing (`agents`, `catalog`, `extensions`, `feedback`, `hooks`, `host`, `logging`, `mcp`, `providers`, `user`) | 14 | 0 | 14 | no | All internal: `host.events.flush`, `logging.runtime.forward` (trusted), `mcp.registry.{filterConfig,resolvePolicy}`, `providers.resolveContext` (trusted), `user.settings.writeAllIfUnchanged` … |
| server | `debug` | 1 | 0 | 1 | yes | `debug.collectLogsForHost` |
| session | `session.account` | 4 | 4 | 0 | yes | `getActive`, `lastErrors`, `logout`, `setActive` (replace `session.accounts.*`) |
| session | `session.nextActionPrediction` | 4 | 4 | 0 | yes | `suggest`, `updateInput`, `reportInteraction`, `reportSessions`; paired with the `next_action_prediction.changed` event |
| session | `session.model` | 17 | 1 | 16 | no | Public: `session.model.setServiceTier {serviceTier}` → `{serviceTier}`. Internal: `listWatch.*` (7), selection and policy helpers |
| session | `session.permissions` | 5 | 1 | 4 | no | Public: `checkSamplingApproval` (MCP sampling). Internal: `evaluateManagedDenial`, `recordPreServiceDecision`, `setRuntimeOwnedCustomTools`, `locations.checkSamplingApproval` |
| session | `session.eventLog` | 1 | 1 | 0 | no | `evict`: release in-memory copies of persisted events |
| session | `session.mcp` | 2 | 1 | 1 | no | Public: `getThirdPartyPolicy` |
| session | `session.providers` | 1 | 1 | 0 | no | `models.listDiscovered` |
| session | `session.sandbox` | 1 | 1 | 0 | no | `grantPathWithoutRerunForRequest`, paired with the new `sandboxPathGrant.rerunMayRepeatSideEffects` on permission requests |
| session | `session.agent`, `.connectors`, `.customizations`, `.gitHubAuth`, `.history`, `.host`, `.managedSettings`, `.metadata`, `.provider`, `.skills` | 22 | 0 | 22 | no | All internal: GitHub CLI authorization for connectors (6), file-change tracking (4), agent metadata generation (4), credential application (4) … |
| session | `session.memoryPressure`, `.prAuto`, `.taskAnalytics`, `.capabilities` | 8 | 0 | 8 | yes | Internal: emergency compaction under memory pressure (trusted), pull-request automation controller, task-analytics flush (trusted), local capabilities |
| clientGlobal | `account` | 1 | 0 | 1 | yes | `account.authChanged` notification (section 1.1) |
| clientGlobal | `runtimeHost` | 1 | 0 | 1 | no | `drainSessionTelemetry` |

Namespaces that disappeared: `session.accounts` and `session.authProviders` (Verified).

---

## 5. Core requests outside `api.schema.json`

### 5.0 New: `runtime-contracts.schema.json`

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| New schema file | `schemas/runtime-contracts.schema.json`, `definitions` only (305; 99 also appear in `api.schema.json`, 14 in the events schema, 206 in neither). Absent in 1.0.118 | directory listings; `shasum` | Verified |
| `ProtocolSessionCreateRequest` | 44 top-level properties: the groups the SDK sends (`agents`, `canvases`, `events`, `execution`, `experiments`, `extensions`, `filesystem`, `git`, `github`, `hooks`, `inference`, `instructions`, `interaction`, `mcp`, `permissions`, `plugins`, `policy`, `skills`, `state`, `tools`) plus scalars, and host-internal ones (`authContextId`, `providerContextId`, `providerPresent`, `hasGitHubToken`, `cachedModels`, `internalCorrelationIds`, `remoteSession`, `traceparent`, `tracestate`, `workflows`) | the definition | Verified |
| `ProtocolSessionResumeRequest` | 47 top-level properties, `required: ["sessionId"]`; adds `allowTranscriptRecovery`, `continuePendingWork`, `suppressResumeEvent`, `observePromptEvents`, `attachmentId`, `requestedEnvironmentVariables` | the definition | Verified |
| `ProtocolSessionEventNotification` | `{sessionId, event}`, both required | the definition | Verified |
| Use for a hand-written host | The first published JSON Schema for the `session.create` / `session.resume` bodies, which spec section 3.3 calls "hand-written in the SDK". Neither the SDK nor the manifest pipeline reads it | grep: no `runtime-contracts` in SDK files or `tools/` | Verified (file); usefulness Inferred |
| Agreement with SDK 2.0.14 | Every group key the SDK sends at the top level is a property of the create and resume definitions. Extraction was coarse; where the SDK builds a key through a spread, the tool did not capture it | `wire2.py` | Inferred |

### 5.1 `session.create` (SDK request building)

| Item | 2.0.5 | 2.0.14 | Evidence | Verified or Inferred |
| --- | --- | --- | --- | --- |
| Wire keys (coarse count) | 148 | 152; none removed | `wire.py` over `sendRequest("session.create", …)` in both `client.js` | Verified |
| Added | n/a | `inference.serviceTier`, `tools.definitions[].targetBinding`, `tools.programmaticToolCalling`, `extensions.requireRepositoryTrust` | `client.js` diff | Verified |
| `permissions.request` | `!!config.permissions?.onRequest` | same | `client.js` lines 2104 / 2181 | Verified |
| After create | `updateSessionOptionsForMode` sends `session.options.update` | Same request; the merged config is returned when host handoffs exist (internal) | `client.js` diff | Verified |

### 5.2 `session.resume`

| Item | 2.0.5 | 2.0.14 | Evidence | Verified or Inferred |
| --- | --- | --- | --- | --- |
| Wire keys (coarse count) | 150 | 155; none removed | `wire.py` | Verified |
| Added | n/a | Same four as create, plus `filesystem.trustWorkingDirectory` (resume accepts only `"session"`; the AHP host path throws "trustWorkingDirectory only supports 'session' on resume.") | `client.js` diff; `ResumeSessionFilesystemOptions` | Verified |
| `permissions.request` without a handler | `config.permissions?.onRequest !== defaultJoinSessionPermissionHandler`, so **`true`** when `onRequest` is undefined | `!!onRequest && onRequest !== default…`, so **`false`** | `client.js` 2573 / 2655 | Verified |
| What omitting `onRequest` means | d.ts: "permission requests are surfaced as events and left pending" | d.ts: "When omitted and no other connected client handles permissions, the runtime denies requests that need approval (`user-not-available`). Return `{ kind: "no-result" }` to leave a request pending" | `types.d.ts` diff, `SessionPermissionOptions` | Verified (text); run-time behaviour Not determined |

A spec host that sends `permissions.request: true` itself and answers with `handlePendingPermissionRequest` is unaffected (Inferred).

### 5.3 `session.send`

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| SDK request building | None: `{ sessionId: this.sessionId, ...message }` in both | `session.js` lines 652 / 697 | Verified |
| Schema params and result | Unchanged | not among the 147 changed methods | Verified |

### 5.4 Other hand-written calls

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `session.autoImprove.executeEvaluator` → `session.shell.execArgv` | Renamed and reshaped. `runRoot`, `writableRoots` and the flat limits are replaced by `readonlyPaths` and a `limits {timeoutMs, stdoutBytes, stderrBytes}` group. It is exposed as a non-enumerable, frozen `ctx.shell.execArgv` on command handlers and workflow contexts, and authorized by `COPILOT_EXTENSION_EXEC_ARGV_TOKEN`. In neither `api.schema.json` | `session.js` diff; literal counts in `runtime.node`: old name 1 → 0, new name 0 → 1 | Verified |
| `session.workflow.agent` | Now sent through `sendCancellableRequest`, with optional `includeUsage` (returns `{result, model, usage}`), and `workingDirectory`, `sandbox`, `serviceTier` passed through | `session.js` diff | Verified |

---

## 6. Permission kinds, hook types and CLI → client methods

| Item | 1.0.118 | 1.0.127 | Evidence | Verified or Inferred |
| --- | --- | --- | --- | --- |
| `permission.requested.permissionRequest` kinds | 13 | 13, same list | `perm.py` | Verified |
| `promptRequest` kinds | 14 | 14 | same | Verified |
| `handlePendingPermissionRequest` result kinds | 16 | 16, same list | same | Verified |
| `permission.completed` result kinds | 10 | 10 | same | Verified |
| `UserToolSessionApproval` / approve-for-session approval kinds | 11 / 12 | 11 / 12 | same | Verified |
| `HookType` | 15 | 15, same list | same | Verified |
| `hooks.invoke` params | `{sessionId, hookType, input}` | same | same | Verified |
| Hook types the SDK dispatches (`handlerMap`) | 12 | 12, same | `session.js` in both | Verified |
| `clientSession` methods | 30 | 30, same list | same | Verified |
| `clientGlobal` methods | 46 | 48: + `account.authChanged` (notification), + `runtimeHost.drainSessionTelemetry` (both internal) | same | Verified |
| Requests and notifications the SDK registers by hand | 18 `onRequest` and 5 `onNotification` | Same 18; notifications + `account.authChanged` (dispatched to `client.onAuthChanged`, which is `@internal` and stripped from `client.d.ts`) | grep of `client.js` and `session.js` | Verified |

`userInput.request`, `exitPlanMode.request`, `autoModeSwitch.request`, `shellAuthentication.*` and `systemMessage.transform` are unchanged in name.

---

## 7. SDK export and option changes that are not mirrors of the schema

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `CopilotClient.decisions` / `CopilotDecisions` | Removed, together with `decisionErrorData`, `decisionErrorKind`, `DecisionCallOptions`, `DecisionsAskResultWithNames`, `YesNoOptions` and `YesNoResult` (the module `decisions.js` is gone). The RPC `decisions.ask` stays and is still generated (`client.rpc.decisions.ask`) | `index.js` and `client.js` diffs; generated `rpc.js` has `"decisions.ask"` once | Verified |
| `CopilotSession.setModel` | **Behaviour change:** it now calls `switchModel` and **throws `ModelSwitchConfirmationRequiredError`** when `status === "confirmation_required"`; before, it returned silently | `session.js` diff | Verified |
| `CopilotSession.switchModel(model, {…, compactionDecision?})` | New; returns `ModelSwitchToResult`. New `ModelSwitchCompactionDecision = "compact" \| "cancel"` | `session.d.ts` | Verified |
| `CopilotSession.setServiceTier(ServiceTierOptions)` | New; calls `session.model.setServiceTier` | `session.js` | Verified |
| Session options | `inference.serviceTier`; `tools.programmaticToolCalling {enabled?}` (exposes the `run_program` tool; off by default); `Tool.targetBinding`; `extensions.requireRepositoryTrust`; `ResumeSessionOptions.filesystem.trustWorkingDirectory: "session"`; `NamedProviderConfig.allowRequestRewrites`; `ManagedSettings.sandbox`; `ManagedSettingsPermissions.disableBypassPermissionsMode: boolean \| string` | `types.d.ts` diff; the diff `sdkExports` | Verified |
| Extension entry point | `joinSession` strips `extensions.requireRepositoryTrust` and `tools.programmaticToolCalling` | `extension.js` / `.d.ts` diffs | Verified |
| Canvas callbacks | `ctx` is now `CanvasOpenContext` / `CanvasCloseContext` / `CanvasActionContext` with `workingDirectory` and a live `session` handle (`CanvasCallbackSession`; `session.workingDirectory` is deprecated) | `canvas.d.ts`; `session.js` `createCanvasCallbackSession` | Verified |
| `MCPRawServerConfig` / `rawMcpServerConfig` | New in `types.js`, used to pass an MCP server config through unchanged; not exported from `index.js` or any `.d.ts` | `types.js`, `client.js` diffs; 0 hits in `index.js` | Verified (internal) |
| `AhpHostOptions` | + `workspaces`, `homeWorkingRoots` | `host.d.ts` | Verified |
| `WorkflowAgentOptions` / `WORKFLOW_AGENT_OPTION_KEYS` | + `serviceTier` | `workflow.d.ts` | Verified |
| `CopilotClientOptions`, `RuntimeConnection` factories, default connection, `mode`, migration tables | No change | not in the diff `sdkExports`; `optionsCompatibility.js` and `generated/options-compatibility.js` diffs are empty | Verified |

Split of the 148 `sdkExports` entries:

- 95 added or removed entries carry a source file: 75 from generated files (58 `generated/rpc.d.ts`, 17 `generated/session-events.d.ts`) and 20 hand-written (8 `canvas.d.ts`, 7 `decisions.d.ts`, 4 `types.d.ts`, 1 `session.d.ts`).
- The 53 changed-shape entries carry no source file in the diff.

---

## 8. ACP

| Item | Change | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `initialize` request | Identical (`protocolVersion: 1`, no fs or terminal) | both `acp-initialize.jsonl`, line 2 | Verified |
| `initialize` result: new `_meta` | `"_meta": {"github.com/copilot": {"approveReadOnlyShellCommands": false}, "steering": {"supported": true}}` (absent in 1.0.118) | key-by-key comparison (`acp.py`): 18 → 20 leaf keys | Verified |
| Other differences | `agentInfo.version` 1.0.118 → 1.0.127 and the scrubbed install path in `authMethods[0]._meta.terminal-auth.command` | same | Verified |
| Unchanged | `protocolVersion: 1`; `agentCapabilities`: `auth.logout`, `loadSession`, `mcpCapabilities {http, sse}`, `promptCapabilities {image: true, audio: false, embeddedContext: true}`, `sessionCapabilities {close, list}`; `authMethods[0].id` | same | Verified |
| Launch | `--acp --no-auto-update` in both; exit 0 | `meta` | Verified |

`approveReadOnlyShellCommands` matches the new `session.permissions.configure.approveReadOnlyShellPermissionRequests` and `permissionRequest<shell>.readOnly` (Inferred from naming). Only `initialize` was recorded.

---

## 9. Verdicts for every entry labelled breaking in these sections (59)

"Spec host" means a host written to spec section 3 that speaks JSON-RPC directly. "Only via SDK" means the break is in the SDK's TypeScript API, not on the wire.

| # | Section › key | Diff says | Spec host hits it? | Why |
| --- | --- | --- | --- | --- |
| 1 | `rpcMethods` › `session.accounts.getActive` | removed | No | Not in spec section 3. Replacement: `session.account.getActive` (result is now `Account\|null`, was `{account, authInfo}`) |
| 2 | `rpcMethods` › `session.accounts.lastErrors` | removed | No | Replacement: `session.account.lastErrors` (same result type) |
| 3 | `rpcMethods` › `session.accounts.list` | removed | No | Replacement: `account.list` (connection-scoped, no `sessionId`, no `refresh`) |
| 4 | `rpcMethods` › `session.accounts.login.advance` | removed | No | Replacement: `account.authenticate.advance {flowId, allowPlaintext?}` |
| 5 | `rpcMethods` › `session.accounts.login.begin` | removed | No | Replacement: `account.authenticate.begin` (union by `kind`) |
| 6 | `rpcMethods` › `session.accounts.login.cancel` | removed | No | Replacement: `account.authenticate.cancel {flowId}` |
| 7 | `rpcMethods` › `session.accounts.logout` | removed | No | Replacement: `session.account.logout` (active only) or `account.logout {accountId?}` |
| 8 | `rpcMethods` › `session.accounts.setCredentials` | removed | No | No one-to-one successor; `account.login` and `session.gitHubAuth.setCredentials` exist in both versions |
| 9 | `rpcMethods` › `session.accounts.switchActive` | removed | No | Replacement: `session.account.setActive {accountId}` |
| 10 | `rpcMethods` › `session.authProviders.list` | removed | No | Replacement: `account.authProvider.list` |
| 11 | `rpcMethods` › `session.extensions.reconcile` | changed: -sessionId | No | False positive: params became `anyOf [{not:{}}, object]` and `sessionId` is still required inside |
| 12 | `rpcMethods` › `session.extensions.reload` | changed: -sessionId | No | False positive (same) |
| 13 | `rpcMethods` › `session.model.getCurrent` | changed: -sessionId | No | False positive (same) |
| 14 | `rpcMethods` › `session.model.getSelectionPolicy` | changed: -sessionId | No | False positive (same) |
| 15 | `rpcMethods` › `session.suspend` | changed: -sessionId | No | False positive (same) |
| 16 | `rpcMethods` › `session.tools.getBuiltinAgentFlagOverrides` | removed | No | No replacement; the 1.0.127 TUI falls back to `{}` |
| 17 | `schemaEnums` › `api/AuthLoginMethod` | removed | No | Replaced by `AuthenticateMethod` (`web`, `device-code`) |
| 18 | `schemaEnums` › `api/AuthLoginMode` | removed | No | `mode` (`default`, `selectAccount`) was dropped along with `session.accounts.login.begin` |
| 19 | `schemaEnums` › `api/DecisionErrorKind` | removed | No | Became an extensible string (`x-extensible-enum`, the same 10 values) |
| 20 | `schemaTypes` › `api/Account` | changed: -active, -switchable | No | "Active" is now per session (`session.account.getActive`) |
| 21–23 | `schemaTypes` › `api/AccountDeviceCodeLogin{Advance,Begin,}Request` | removed | No | Types of the removed internal `account.deviceCodeLogin.*` |
| 24 | `schemaTypes` › `api/AccountLogoutResult` | removed | No | `account.logout` now returns `null`; not a spec method |
| 25–30 | `schemaTypes` › `api/AccountsGetActiveResult`, `AccountsList`, `AccountsListRequest`, `AccountsLogoutRequest`, `AccountsSetCredentialsRequest`, `AccountsSwitchActiveRequest` | removed | No | Types of removed `session.accounts.*` |
| 31–33 | `schemaTypes` › `api/AuthLogin{Advance,Begin,Cancel}Request` | removed | No | Types of removed `session.accounts.login.*` |
| 34 | `schemaTypes` › `api/ToolsGetBuiltinAgentFlagOverridesResult` | removed | No | Type of a removed method |
| 35–40 | `sdkExports` › `AccountsGetActiveResult`, `AccountsList`, `AccountsListRequest`, `AccountsLogoutRequest`, `AccountsSetCredentialsRequest`, `AccountsSwitchActiveRequest` | removed | Only via SDK | Generated mirrors of removed schema types |
| 41–50 | `sdkExports` › `AuthLoginAccount`, `AuthLoginAdvanceRequest`, `AuthLoginBeginRequest`, `AuthLoginBegun`, `AuthLoginCancelRequest`, `AuthLoginMethod`, `AuthLoginMode`, `AuthLoginResultDto`, `AuthLoginResultStatus`, `AuthLoginStep` | removed | Only via SDK | No longer re-exported from `index.d.ts`. `AuthLoginAccount`, `AuthLoginBegun`, `AuthLoginResultDto`, `AuthLoginResultStatus` and `AuthLoginStep` still exist in the schema for internal `account.webReauthorize.*`, and `generated/rpc.d.ts` still declares `AuthLoginStep` |
| 51 | `sdkExports` › `CopilotClient` | changed: -decisions | Only via SDK | `client.decisions` removed; use `client.rpc.decisions.ask` |
| 52–54 | `sdkExports` › `CopilotDecisions`, `DecisionCallOptions`, `DecisionsAskResultWithNames` | removed | Only via SDK | `decisions.d.ts` removed |
| 55 | `sdkExports` › `SessionAccountsLogoutResult` | removed | Only via SDK | Generated type of the removed `session.accounts.logout` |
| 56–59 | `sdkExports` › `YesNoOptions`, `YesNoResult`, `decisionErrorData`, `decisionErrorKind` | removed | Only via SDK | `decisions.d.ts` removed |

**Tally: No 34, Only via SDK 25, Yes 0.** Each row is Verified as a diff entry; each verdict is a judgement against spec section 3.

Not in this table, but worth a host's attention:

- **Labelled neutral, but breaking for callers.** `account.logout` result changed from `{hasMoreUsers}` to `null`. `account.getCurrentAuth` and `account.getAllUsers` no longer return credentials (4.2).
- **Resume flag change.** In SDK 2.0.14, `session.resume` without `onRequest` now sends `permissions.request: false` (5.2).
- **SDK behaviour change.** `setModel` now throws on `confirmation_required` (section 7).
- **Unsolicited notification.** `account.authChanged` can arrive after `connect` (1.1).

---

## Appendix A: all 22 events with payload changes

All changes are additions of optional fields, and no field was removed or retyped. Source: `ev.py`.

| Event | In the manifest diff? | Added (path inside `data`) |
| --- | --- | --- |
| `assistant.usage` | yes | `routedAutoTier` |
| `mcp.oauth_required` | yes | `configuredScope` |
| `model.call_failure` | yes | `responseIdsFromGitHub`, `runtimeRequestId`, `transportConnectStage`, `transportErrorKind`, `transportErrorPhase`, `transportFailureClass`, `transportNetworkErrorCode`, `websocketAttemptDisposition`, `websocketConnectionReused`, `websocketSawResponseCreated`, `websocketStreamedToConsumer` |
| `permission.completed` | no | `blocker.permissionRecovery.runState.recentOutcomes` |
| `permission.requested` | no | `permissionRequest<shell>.readOnly`; `permissionRequest<read\|shell\|write>.sandboxPathGrant.rerunMayRepeatSideEffects`; `permissionRequest<workflow>.args`; `promptRequest<commands>.readOnly`, `.sandboxPathGrant.rerunMayRepeatSideEffects`; `promptRequest<extension-launch\|extension-permission-access>.rememberedConsent`; `promptRequest<path>.fullCommandText`, `.intention`; `promptRequest<workflow>.args` |
| `program.permission_requested` | no | same 12 as `permission.requested` |
| `program.tool_execution_complete` | no | `result.sensitivityLabel {id, name, color?, isEncrypted?, tooltip?}` |
| `session.compaction_complete` | yes | `reasoningPruned`; `attemptMetrics.{admissionInputTokens, admissionLimitTokens, admissionOutputReserveTokens, contextLimitOmittedToolOutputs, contextLimitShrinkCount}` |
| `session.error` | yes | `retryAfterSeconds` |
| `session.fusion_resolved` | yes | `routerArm` |
| `session.info` | yes | `reasoningReplayRemovals` |
| `session.managed_settings_resolved` | yes | `policyHelperCapabilities.diagnostics`; `policyHelperDiagnostics[] {code, message, severity?, remediation?, helpLink? {url, label?}}` |
| `session.model_change` | yes | `serviceTier {tier, timeoutSeconds?}` |
| `session.permission_recovery` | no | `runState.recentOutcomes` |
| `session.resume` | yes | `serviceTier` |
| `session.sandbox_state_changed` | yes | `choiceRevision` |
| `session.skills_loaded` | yes | `truncation {charBudget, totalChars, truncatedCount}`; `skills[].truncated` |
| `session.start` | yes | `serviceTier` |
| `session.task_complete` | no | `blocker.permissionRecovery.runState.recentOutcomes` |
| `session.usage_record` | no | `usage.routedAutoTier` |
| `tool.execution_complete` | no | `result.sensitivityLabel {id, name, color?, isEncrypted?, tooltip?}` |
| `user.message` | yes | `hostInstructionsBefore[]`, `hostInstructionsAfter[]` (`{content, messageId, role: developer\|system}`) |

## Appendix B: all 112 added RPC methods

(i) = `visibility: internal`; (t) = `access: trusted-cli-host`; no mark = public.

**server** (43): `account.authProvider.list`, `account.authenticate.advance`, `account.authenticate.begin`, `account.authenticate.cancel`, `account.list`, `account.resolveCurrentState` (i), `account.webReauthorize.advance` (i), `account.webReauthorize.begin` (i), `account.webReauthorize.cancel` (i), `account.webReauthorize.openBrowser` (i), `agents.parseMarkdown` (i), `catalog.releaseHandles` (i), `cloudTasks.assembleSessionEvents` (i), `cloudTasks.buildSessionMetadata` (i), `cloudTasks.lookupCloudHistoryId` (i), `cloudTasks.planSessionLogs` (i), `cloudTasks.replaySessionEvents` (i), `cloudTasks.resolveResumeTarget` (i), `cloudTasks.resolveSessionFacets` (i), `debug.collectLogsForHost` (i), `extensions.beginProcessShutdown` (i), `feedback.upload.getConfiguration` (i), `feedback.upload.startForAccount` (i), `hooks.listResources` (i), `host.events.flush` (i), `logging.file.ahpPath` (i), `logging.runtime.forward` (i) (t), `mcp.registry.filterConfig` (i), `mcp.registry.resolvePolicy` (i), `models.hostAutoAvailability` (i) (t), `models.resolveHeadlessConfiguration` (i) (t), `models.resolveSelection` (i) (t), `models.resolveStartupConfiguration` (i), `providers.resolveContext` (i) (t), `sandbox.checkRequirements`, `sandbox.verifyRequirements`, `sessions.forgeProposals.begin` (i), `sessions.forgeProposals.binaryBefore` (i), `sessions.forgeProposals.list` (i), `sessions.forgeProposals.transition` (i), `sessions.reserveNew` (i), `user.settings.loadForConfigDirJson` (i), `user.settings.writeAllIfUnchanged` (i)

**session** (67): `session.account.getActive`, `session.account.lastErrors`, `session.account.logout`, `session.account.setActive`, `session.agent.cancelMetadataGeneration` (i), `session.agent.getAvailableSnapshot` (i), `session.agent.getMetadataGenerationResult` (i), `session.agent.startMetadataGeneration` (i), `session.capabilities.getLocal` (i), `session.connectors.gitHubCliAuthorization.abandon` (i), `.apply` (i), `.begin` (i), `.cancel` (i), `.complete` (i), `.readOutput` (i), `session.customizations.getPolicy` (i), `session.eventLog.evict`, `session.gitHubAuth.applyCurrentState` (i), `session.gitHubAuth.applySelection` (i), `session.gitHubAuth.clearCredentials` (i), `session.gitHubAuth.waitForStaffModeActivation` (i), `session.history.disableFileChangeTracking` (i), `session.history.enableFileChangeTracking` (i), `session.history.getChatMessages` (i), `session.history.wasFileChangeTrackingActive` (i), `session.host.getCallbackFileSinks` (i), `session.managedSettings.emitResolvedSnapshot` (i), `session.mcp.getConfigState` (i), `session.mcp.getThirdPartyPolicy`, `session.memoryPressure.finishCompaction` (i) (t), `session.memoryPressure.reportRelief` (i) (t), `session.memoryPressure.respond` (i) (t), `session.metadata.getLiveMetadata` (i), `session.model.applyRequestedSessionLimits` (i), `session.model.claimStartupDeprecationWarnings` (i), `session.model.enablePolicy` (i), `session.model.getComplementaryCritic` (i), `session.model.getProviderReasoningDefault` (i), `session.model.getRepositoryPolicy` (i), `session.model.initializeReasoningSummaries` (i), `session.model.isAutoAvailableForPicker` (i), `session.model.listWatch.close` (i), `.nextActivationStatus` (i), `.nextOutcome` (i), `.open` (i), `.refresh` (i), `.startCopilotFreeActivation` (i), `.updateContext` (i), `session.model.resolveSelection` (i), `session.model.setServiceTier`, `session.nextActionPrediction.reportInteraction`, `session.nextActionPrediction.reportSessions`, `session.nextActionPrediction.suggest`, `session.nextActionPrediction.updateInput`, `session.permissions.checkSamplingApproval`, `session.permissions.evaluateManagedDenial` (i), `session.permissions.locations.checkSamplingApproval` (i), `session.permissions.recordPreServiceDecision` (i), `session.permissions.setRuntimeOwnedCustomTools` (i), `session.prAuto.start` (i), `session.prAuto.status` (i), `session.prAuto.stop` (i), `session.provider.getSelectedModelUsageStatus` (i), `session.providers.models.listDiscovered`, `session.sandbox.grantPathWithoutRerunForRequest`, `session.skills.getLoadedSnapshot` (i), `session.taskAnalytics.flushBeforeExit` (i) (t)

**clientGlobal** (2): `account.authChanged` (i, notification), `runtimeHost.drainSessionTelemetry` (i)

**clientSession**: none.

## Appendix C: the 124 methods changed only in nested fields

Grouped where the change is identical. "+" means an added optional field unless marked.

| Methods | Visibility | Change |
| --- | --- | --- |
| `account.getAllUsers`, `account.getCurrentAuth` | server/public | result `authInfo`: `AuthInfo` (token-bearing union) → `AuthIdentity` (credential-free) |
| `account.getQuota` | server/public | params + `accountId` |
| `account.getWebUrl`, `featureFlags.resolveStartupGates`, `gitHubFetch.request`, `gitHubFetch.executeOperation`, `mcp.resolveGitHubConfig` | server/internal | params - `authOwnerId` |
| `azureMl.registration` | server/public | + `entries.provider.allowRequestRewrites` |
| `catalog.getGeneratedFeed`, `catalog.getSavedFeed`, `catalog.recommend`, `catalog.search`, `mcp.planInstall` | server/public | result enums + `catalog-reference-mcp-installation`, + `policy-unavailable` |
| `catalog.select` | server/public | result enum + `policy-unavailable` |
| `catalog.planInstallFromReference` | server/public | result + outcome kind `mcp-install-planned {plan, source}`; refusal reasons + `invalid-mcp-server`, `planning-unavailable`, `unsupported-choice`; capability enum + 1 |
| `mcp.applyInstall`, `mcp.applyUninstall`, `mcp.installations.{cancel,list,recover,status}`, `mcp.planUninstall`, `mcp.prepareInstall`, `plugins.applyInstall`, `plugins.planInstall`, `skills.applyInstall`, `skills.applyUninstall`, `skills.installations.{cancel,list,recover,setEnabled,status}`, `skills.planInstall`, `skills.planUninstall` (21) | server/public | result `negotiated.grantedCapabilities[]` enum + `catalog-reference-mcp-installation` |
| `connectors.list`, `connectors.refresh`, `session.connectors.{connect,continueConnection,disconnect,getStatus,list,reconcile,reconnect,refresh}` (public), `session.connectors.{reconcileForStartup,withdrawProjection}` (internal) | mixed | result connector entries + `documentation`, `endpoints` |
| `decisions.ask` | server/public | params `options[].description` and `levels[].description` now optional; result + required `answers[<score>].tied` |
| `extensions.discover` | server/public | result + `extensions[].declaredCanvases` |
| `gitHubRelease.downloadAsset`, `gitHubRelease.lookup` | server/internal | + `connectionAccount` |
| `hooks.discover` | server/public | result + `hooks[].managedDesiredEnabled` |
| `host.configureTelemetry` | server/internal | + `nativeErrorBacktraces` |
| `managedSettings.compose`, `managedSettings.resolve`, `session.managedSettings.{get,getCurrentSnapshot,recheckPolicyHelper,refresh}` | public | result + `policyHelperCapabilities.diagnostics`, `policyHelperDiagnostics[]` |
| `managedSettings.ingest`, `managedSettings.ingestAndRetain`, `managedSettings.resolveStartupPolicy` | server/internal | result + `policyHelperDiagnostics`, (`serverSandboxFloorAdvisory`) |
| `mcp.config.add`, `mcp.config.update`, `mcp.config.list`, `mcp.discover`, `mcp.discoverPluginServers`, `session.mcp.startServer`, `session.mcp.restartServer` (public); `mcp.config.composeAdditional`, `mcp.oauth.staticClientConfig`, `session.mcp.reloadWithConfig` (internal) | mixed | server config + `workspaceIndependent` |
| `mcp.config.mergeSources`, `session.mcp.inspectConfiguration` | internal | result + `pluginConfigErrors` |
| `models.list` | server/public | params + `includeUtilityModels`; result + `customModel`, `issues`, `supportedServiceTiers`, `utility` |
| `models.listTokenPriceUnits` | server/public | + `includeUtilityModels` |
| `permissions.evaluateManagedPolicy` | server/internal | params + `settings`; result + `assistedPermissionsDisabled` |
| `plugins.update`, `plugins.updateAll`, `session.plugins.update` | public | result + `changed` |
| `sandbox.proxyCa.{checkRelevance,create,createForConfigDir,getStatus,getStatusForConfigDir,removeForConfigDir,rotate,rotateForConfigDir,rotateIfUntrusted,trust,trustForConfigDir}` (11) | server/public | `sandboxConfig.userPolicy` + `filesystem.platforms`, `seatbelt.extraMachRegisters` |
| `sandbox.settings.load` | server/internal | result + `authoredFilesystem`, `executionTarget` |
| `sandbox.settings.persistPathGrant` | server/internal | + `grant.rerunMayRepeatSideEffects` |
| `session.commands.invoke` | session/public | result + `<text>.directoryGranted` |
| `session.extensions.getHostState` | session/internal | result + `reconciliation` |
| `session.gitHubAuth.getStatus` (public), `session.gitHubAuth.getAllAuthAvailable` (internal) | session | result + `copilotUser` |
| `session.github.createSecretGist` | session/internal | `useCase` enum + `export` |
| `session.mcp.listTools` | session/public | result `tools[]` + `_meta`, `annotations`, `icons`, `inputSchema`, `outputSchema`, `title`, `additionalProperties` |
| `session.metadata.activity` | session/public | result + `needsCompute` |
| `session.metadata.snapshot` | session/public | result + `authoritativeWorkspaceTrust`, `enableConfigDiscovery`, `executionWorkingDirectory`, `mcp3pEnabled` |
| `session.mode.set` | session/public | result + `confirmation.historyConversionModelDisplayName` |
| `session.model.switchTo` (public), `session.model.applyStartupOverlay` (internal) | session | result + `confirmation.historyConversionModelDisplayName`, `modelState.serviceTier` |
| `session.options.update` | session/public | + `execution.nextActionPrediction`, `inference.serviceTier`, `tools.programmaticToolCalling`, two sandbox `userPolicy` fields |
| `session.permissions.getAllowAll` | session/public | result + `approveAllTools` |
| `session.permissions.getCapabilities` | session/public | result + `boundTargets`, `delegatedUserMessages` |
| `session.permissions.paths.add` | session/public | result + `directoryGranted` |
| `session.provider.add`, `session.provider.sync`, `session.providers.models.prepareConfiguration` | session/public | provider + `allowRequestRewrites` |
| `session.sandbox.getState` | session/public | result + `choiceRevision` |
| `session.settings.snapshot` | session/internal | result + `copilotUrl`, `eventsLogIncludesSubagents` |
| `session.skills.list` | session/public | result + `skills[].isCommand` |
| `session.tools.execute` | session/public | result + `sensitivityLabel` |
| `session.tools.set` | session/public | + `tools[].targetBinding` |
| `session.tools.taskCompleteEventData` | session/public | + `finalResult.sensitivityLabel`; result + `blocker.permissionRecovery.runState.recentOutcomes` |
| `session.ui.snapshot` | session/public | result + `metadata`, `repoHookRoots` |
| `session.workflow.agent` | session/public | + `opts.serviceTier` |
| `sessions.listActive` | server/internal | params none → optional object; + `includeActivity`; result + `activity` |
| `sessions.listRemotePage` | server/internal | result + `sessions[].hasSession` |
| `sessions.open` | server/public | per kind: + `inference.providers[].allowRequestRewrites`, sandbox `userPolicy` fields, `policy.managedSettings.sandbox`; `disableBypassPermissionsMode` string → `boolean\|string` |
| `skills.removeSource` | server/public | + `inventory.projectSkillsDirs` |
| `user.settings.mergeRepoValue` | server/internal | + `repoRoot` |

---

## Not determined

- **Omitting `onRequest`.** Whether the 1.0.127 runtime now denies approval-requiring requests with `user-not-available` when no client registered for permissions, rather than leaving them pending. Only the SDK documentation says so; no turn was recorded.
- **When `account.authChanged` is sent.** Whether it arrives right after `connect` on a machine with a signed-in account. The recording ran offline with `--no-auto-login` and has none.
- **The `host.event` notification.** `host.events.flush` and `runtime-contracts.schema.json` (`HostEvent`) name it, but it is not an `api.schema.json` method and the literal `"host.event"` was not found in `runtime.node`.
- **The new schema's status.** Whether `runtime-contracts.schema.json` is meant as a stable public contract for `session.create` / `session.resume`. It carries no `visibility` or `stability` on the top-level request definitions.
- **What replaces built-in agent overrides.** What a host should use now that `session.tools.getBuiltinAgentFlagOverrides` is gone; the only visible consumer, the TUI, falls back to `{}`.
- **Session-level ACP and real turns.** Only ACP `initialize` was compared. No real turn was recorded, so the event order in spec section 3.4 is still not recorded.
- **Outside my sections.** In passing: `prebuilds/darwin-arm64/copilot-launcher` is new in 1.0.127.

## Evidence

- Schemas: old and new `api.schema.json`, `session-events.schema.json`, and new `runtime-contracts.schema.json` (`shasum` and `ls` listed above).
- SDK: `client.js`, `session.js`, `types.js`, `ffiRuntimeHost.js`, `index.js`, `extension.js`, `*.d.ts`, `generated/rpc.js` in both SDKs; bundled `app/package/copilot-sdk/index.js`.
- CLI bundle literals: `app/package/cli-main.js` and `prebuilds/darwin-arm64/runtime.node` in both versions (byte search only).
- Diff and manifests: `verification/diff-copilot-1.0.118-1.0.127.{md,json}`; `verification/manifests/copilot-1.0.{118,127}.json`.
- Recordings: `verification/runs/copilot-1.0.{118,127}/handshake/transcript.jsonl` and `acp-initialize.jsonl`. Both are scrubbed: the home path shows as `/Users/user/`.
- Scripts: the session scratchpad (`flat.py`, `rpc.py`, `ev.py`, `perm.py`, `wire.py`, `wire2.py`, `acp.py`, `counts.py`).