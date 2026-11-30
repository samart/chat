# GitHub Copilot CLI 1.0.117: how a program drives it

Research note for comparison with Claude Code's stream-json and control protocol (spec, sections "Wire protocol" and "Control protocol"). Package: npm `@github/copilot` 1.0.117, macOS arm64.

## Summary

1. A program drives Copilot CLI through **JSON-RPC 2.0 with LSP-style `Content-Length` framing**. It works over stdio (`--headless --stdio`), TCP (`--headless --port N`), or in-process through a C ABI that `runtime.node` exports and the SDK loads with `koffi`. The default SDK transport is the in-process one.
2. The handshake is a `connect` request (falling back to `ping` on older runtimes). It returns `protocolVersion` (4 in this release), and the SDK rejects any value outside its range: `@microsoft/copilot-sdk` 2.0.4 accepts 4–4, `@github/copilot-sdk` 1.0.34 accepts 3–3. A live, model-free run confirmed `{"ok":true,"protocolVersion":4,"version":"1.0.117"}`.
3. The surface is very large: `schemas/api.schema.json` lists **1,004 RPC methods**, all tagged `experimental`. 937 run client → CLI (568 public, 369 internal) and 67 run CLI → client. 22 core methods (`session.create`, `session.resume`, `session.event`, `userInput.request` and others) sit outside the schema and are hand-written in the SDK.
4. Output is a stream of **typed session events** (185 types in `session-events.schema.json`), delivered as `session.event` notifications. There are no Messages-API blocks. Approvals and tool calls also arrive as events (`permission.requested`, `external_tool.requested`), and the host answers with an RPC (`session.permissions.handlePendingPermissionRequest`, `session.tools.handlePendingToolCall`), not with a JSON-RPC response.
5. The same binary also speaks **ACP** (`--acp`, newline-delimited JSON-RPC, ACP protocol version 1; confirmed live) and an experimental **AHP** (Agent Host Protocol, `--host-ahp` / `--ahp`). It has a one-shot `-p … --output-format json` JSONL mode. There is **no MCP-server mode**: `copilot mcp` only manages client configuration.

Evidence legend: **Verified** means a quoted literal in a named file or a recorded run. **Inferred** means read from code paths or descriptions, not exercised. Paths below are relative to `reference/copilot-1.0.117/`. `app/` = `app/package/`. "Bundled SDK" = `app/copilot-sdk/`, "SDK 2.0.4" = `sdk-microsoft_copilot-sdk_2.0.4/package/dist/`, "SDK 1.0.34" = `sdk-github_copilot-sdk_1.0.34/package/dist/`. Recordings are in `verification/runs/copilot-1.0.117/handshake/`.

---

## 1. Transports, framing, handshake, shutdown

### 1.1 How the SDK reaches the runtime

`RuntimeConnection` (SDK 2.0.4 `types.d.ts`, README "RuntimeConnection") has five kinds:

| Kind (`conn.kind`) | Factory | What the SDK does | CLI argv / entry | Evidence |
| --- | --- | --- | --- | --- |
| `inprocess` (default) | `RuntimeConnection.forInProcess()`; `forDefault()` picks this unless `COPILOT_SDK_DEFAULT_CONNECTION=stdio` | Loads `runtime.node` with **koffi** and calls `copilot_runtime_host_start`, `copilot_runtime_connection_open`, `copilot_runtime_connection_write` and `copilot_runtime_connection_close`. Frames pass through an outbound C callback. | argv JSON passed to `host_start`: `[cli, "--embedded-host", "--no-auto-update", …]` | Verified: bundled SDK `index.js` (`SYMBOL_PREFIX = "copilot_runtime_"`, `buildArgvJson`); `dyld_info -exports runtime.node` lists `_copilot_runtime_host_start`, `_copilot_runtime_connection_write` and others; JSDoc "Default: loads the native runtime in this process" |
| `spawned-stdio` | `forSpawnedStdio({path?, args?, env?, …})` | Spawns the runtime with stdin, stdout and stderr all piped. | `--headless --no-auto-update [--log-level L] --stdio [--auth-token-env COPILOT_SDK_AUTH_TOKEN] [--no-auto-login] [--session-idle-timeout N]` | Verified: bundled SDK `startCLIServer()` |
| `spawned-tcp` | `forSpawnedTcp({port?, connectionToken?, …})` | Spawns without `--stdio` (adds `--port N` if N > 0), reads stdout for `/listening on port (\d+)/i` (30 s timeout), then connects over TCP (10 s timeout). It sets a random UUID token in `COPILOT_CONNECTION_TOKEN` if none is given. | Same, with `--port N` | Verified: `startCLIServer()`, `connectViaTcp()`, `this.effectiveConnectionToken = conn.connectionToken ?? randomUUID()` |
| `tcp` | `forTcp(host, port, {connectionToken?})` | Connects to a runtime that is already running. | n/a | Verified: `connectToServer()` |
| `parent-process` | internal (extensions, `joinSession()` in `/extension`) | Uses the SDK's own stdin and stdout as the transport. The CLI spawned the extension. | n/a | Verified: `connectToParentProcessViaStdio()` |

The bundled runtime is resolved from an npm platform package: `@microsoft/copilot-sdk-<platform>` (`prebuilds/<platform>/copilot-runtime` wrapper plus `runtime.node`). `COPILOT_CLI_PATH` overrides it. (Verified: `ensureRuntimeBundle()`; README "Prerequisites".)

### 1.2 CLI flags for programmatic use

These flags are hidden from `copilot --help` but defined in the clap tables inside `prebuilds/darwin-arm64/cli-native.node`.

| Flag | Help text (literal) | Evidence |
| --- | --- | --- |
| `--server` | "Enable headless JSON-RPC server mode" | Verified: `cli-native.node` |
| `--headless` | "Enable headless JSON-RPC server mode (alias for --server)" | Verified: same |
| `--stdio` | "Use stdio transport for server mode (instead of TCP)" | Verified: same |
| `--port <n>` | "Port to listen on when in server mode (default: random available port)" | Verified: same |
| `--host <addr>` | "Host address to bind server to (default: 127.0.0.1). With --acp, only a loopback host is accepted, because ACP over TCP has no peer authentication. Otherwise a non-loopback host (for example 0.0.0.0) requires COPILOT_CONNECTION_TOKEN to be set to a non-empty value, or the server refuses to start." | Verified: same |
| `--ui-server` | "Enable TUI with embedded JSON-RPC server". Enables `session.getForeground` / `session.setForeground` | Verified: same; SDK `getForegroundSessionId()` JSDoc |
| `--managed-server` | "Bootstrap a managed-server session under headless --server …". TCP only | Verified: same; `cli-main.js` "--managed-server is not compatible with --stdio" |
| `--acp` | "Start as Agent Client Protocol server" (shown in `--help`) | Verified: `help.txt` from a hermetic `copilot --help` |
| `--auth-token-env <var>` | "Read auth token from specified environment variable (for SDK use)" | Verified: `cli-native.node` |
| `--no-auto-login` | "Disable automatic login detection (stored OAuth tokens and gh CLI)" | Verified: same |
| `--session-idle-timeout <s>` | "Session idle timeout in seconds (0 = disabled)" | Verified: same |
| `--new-session-id <uuid>` | "Create a new local session with the supplied UUID". In server mode it needs `--stdio` | Verified: same; `cli-main.js` "--new-session-id requires --stdio in server mode" |
| `--embedded-host` | "Run as an in-process FFI embedded host (Rust engine driven over the C ABI; no stdio/TCP transport)". `cli-main.js` rejects it on the JS path: "option '--embedded-host' is no longer supported; native hosts must load runtime.node through its C ABI" | Verified: both literals |
| `-p/--prompt`, `--output-format json`, `--stream on\|off`, `-s/--silent` | One-shot mode. `json` = "JSONL, one JSON object per line" | Verified: `help.txt` |

Mutual exclusions in `cli-main.js` (Verified literals): "Cannot specify both --stdio and --port", "Cannot use --server/--headless with --ui-server", "Cannot use --stdio with --ui-server", "--resume without a session ID is not supported in server mode".

### 1.3 Environment variables

| Variable | Set by | Purpose | Evidence |
| --- | --- | --- | --- |
| `COPILOT_SDK_AUTH_TOKEN` | SDK (when `gitHubToken` is given) | Token, named to the CLI with `--auth-token-env` | Verified: `buildRuntimeEnv()` |
| `COPILOT_CONNECTION_TOKEN` | SDK (TCP) / operator | Shared secret for TCP connections. It is also sent as `connect.params.token`. Without it the server prints "Warning: No COPILOT_CONNECTION_TOKEN was set, so connections will be accepted from any client" | Verified: `cli-main.js` (`WVe="COPILOT_CONNECTION_TOKEN"`) |
| `COPILOT_HOME`, `COPILOT_CACHE_HOME` | SDK `baseDirectory` | State and config directory (default `~/.copilot`) | Verified: `buildRuntimeEnv()`; `copilot help environment` |
| `COPILOT_CLI_PATH` | user | Runtime path override | Verified: SDK `startCLIServer()` error text |
| `COPILOT_SDK_DEFAULT_CONNECTION` | user | `inprocess` or `stdio` for `forDefault()` | Verified: SDK 2.0.4 README; SDK 1.0.34 `client.js` |
| `COPILOT_DISABLE_KEYTAR=1` | SDK in `mode: "empty"` | No OS keychain | Verified: `buildRuntimeEnv()` |
| `COPILOT_RUNTIME_PROCESS_FILE_LOGGING=1` | SDK unless `mode: "empty"` | Process log file | Verified: same |
| `COPILOT_OTEL_*`, `OTEL_EXPORTER_OTLP_*` | SDK `telemetry` | OpenTelemetry | Verified: same |
| `COPILOT_OFFLINE`, `COPILOT_PROVIDER_*`, `COPILOT_MODEL`, `COPILOT_GITHUB_TOKEN`/`GH_TOKEN`/`GITHUB_TOKEN` | user | Offline / BYOK / auth | Verified: `copilot help environment` |

### 1.4 Framing

- **Content-Length framing, as in LSP.** The SDK uses `vscode-jsonrpc` (`StreamMessageReader` / `StreamMessageWriter`) on every transport, including the FFI streams ("reusing the same `vscode-jsonrpc` framing as the stdio transport"). Verified: bundled SDK `connectViaFfi()` JSDoc; `package.json` dependency `vscode-jsonrpc: 10.0.0`.
- Live: every frame was `Content-Length: N\r\n\r\n{json}`, and no other bytes appeared on stdout. Verified: `handshake/transcript.jsonl` (`stdout_nonframed_prefix` starts with `Content-Length: 124`).
- The CLI-side JSON-RPC engine is native code. The log literal is "Starting CLI in stdio mode (Rust JSON-RPC engine)". Verified: `cli-main.js`; also seen in the hermetic run's process log.
- The SDK uses a custom JSON codec (`createLocalModelJsonCodec`, `lossless-json`) for some methods (`localModels.*`, settings writes). The codec is Verified in bundled SDK `index.js`; that its purpose is to keep large integers intact is Inferred.
- Cancellation uses standard JSON-RPC request cancellation (vscode-jsonrpc's `$/cancelRequest`). Verified: `rpcCancellation.d.ts` "Bridges a caller's abort signal to standard JSON-RPC request cancellation". The `$/cancelRequest` name is Inferred from vscode-jsonrpc.
- An unknown method returns `{"code":-32601,"message":"Unhandled method <name>"}`. Verified: live transcript, id 5.

### 1.5 Handshake and version negotiation

1. The client sends `connect` with params `{token?, githubClientId?, githubClientSecret?, entra?, entraTokenProvider?, enableGitHubTelemetryForwarding?, clientInfo?, supportedTaskKinds: ["agent","client","shell"]}`.
2. The CLI replies `{ok, protocolVersion, version, taskKinds, runtimeHostConfiguration?, entraTokenProvider?}`.
3. If `connect` fails with MethodNotFound (or "Unhandled method connect"), the SDK falls back to `ping` and reads `protocolVersion` from the reply.
4. It accepts only `MIN_PROTOCOL_VERSION ≤ v ≤ SDK_PROTOCOL_VERSION`. Otherwise it throws "SDK protocol version mismatch: SDK supports versions 4-4, but server reports version …".

Verified: bundled SDK `verifyProtocolVersion()`; `api.schema.json` `server.connect` (visibility `internal`) params and result.

| Live request (stdio, offline, no auth) | Response | Evidence |
| --- | --- | --- |
| `connect {supportedTaskKinds:[…]}` | `{"ok":true,"protocolVersion":4,"version":"1.0.117","taskKinds":["agent","shell","client"]}` | Verified: `transcript.jsonl` id 1 |
| `ping {message:"handshake-check"}` | `{"message":"pong: handshake-check","timestamp":"…","protocolVersion":4}` | Verified: id 2 |
| `status.get {}` | `{"version":"1.0.117","protocolVersion":4,"hostDiagnostics":{"errorReporting":"disabled"}}` | Verified: id 3 |
| `session.list {}` | `{"sessions":[]}` | Verified: id 4 |
| `runtime.shutdown {}` | `null`; the process then exited with code 0 after stdin closed | Verified: id 6, `meta.exit: 0` |

The CLI sent no unsolicited notifications before the first session existed. Verified: same transcript.

### 1.6 Shutdown

`CopilotClient.stop()` does the following:

1. Sends `session.detach` for each open session (data on disk is kept for resume).
2. Sends `runtime.shutdown` to SDK-owned runtimes.
3. Disposes the connection.
4. Sends EOF to stdio children and waits.
5. Kills a child that does not exit in time. Each step uses `RUNTIME_SHUTDOWN_TIMEOUT_MS = 1e4`.

`forceStop()` sends SIGKILL. FFI hosts call `copilot_runtime_host_shutdown`.

Verified: `client.d.ts` JSDoc for `stop()`; bundled SDK `doStop()`; `RUNTIME_SHUTDOWN_TIMEOUT_MS = 1e4`. `session.shutdown {type, reason}` and `session.suspend` exist as separate session RPCs. Verified: schema.

---

## 2. JSON-RPC method catalogue

`api.schema.json` has four blocks. Each method carries `rpcMethod`, `params`, `result`, `stability` (always `"experimental"`) and an optional `visibility: "internal"` (396 methods). 48 methods are `access: "trusted-cli-host"`; 8 CLI → client methods are `notification: true`.

| Block | Direction | Methods (public + internal) | Notes |
| --- | --- | --- | --- |
| `server` | client → CLI | 487 (218 + 269) | Process-wide: auth, models, MCP config, plugins, skills, sessions store, git, sandbox, settings |
| `session` | client → CLI | 450 (350 + 100) | Every method takes `sessionId`; names are `session.<area>.<verb>` |
| `clientSession` | CLI → client | 30 (23 + 7) | Per-session callbacks the host implements (filesystem, canvas, workflow, provider tokens) |
| `clientGlobal` | CLI → client | 37 (17 + 20) | Connection-wide callbacks (hooks, network proxy/auth, token providers, installation confirmation) |

Verified: generated from `api.schema.json`. The full namespace list is in Appendix A.

### 2.1 Core methods outside the schema (hand-written in the SDK)

These are the methods a minimal driver actually needs. Some do not appear in `api.schema.json`.

| Method | Dir | Params (brief) | Result | Evidence |
| --- | --- | --- | --- | --- |
| `session.create` | → CLI | `sessionId?`, `model`, `workingDirectory`, `tools.definitions[]` (`name`, `description`, JSON-Schema `parameters`, `hasHandler`, `skipPermission`, `overridesBuiltInTool`, …), `permissions {request: bool, mode, sandbox}`, `interaction {requestUserInput, requestElicitation, requestExitPlanMode, requestAutoModeSwitch, commands[]}`, `hooks {hasHandlers}`, `events {streaming, includeSubAgentStreamingEvents}`, `systemMessage`, `agents`, `mcp.servers`, `inference`, `policy`, `github`, `filesystem`, `execution {maxToolTurns, autopilot, limits}`, `state`, `instructions` | session info (`sessionId`, capabilities, …; Inferred, see open question 3) | Verified: bundled SDK `index.js` `sendRequest("session.create", …)` |
| `session.resume` | → CLI | `sessionId`, `allowTranscriptRecovery`, plus mostly the same groups as create | session info and `transcriptRecovery` | Verified: same, `sendRequest("session.resume", …)` |
| `session.detach` | → CLI | `sessionId` | `{success}` | Verified: `CopilotSession.disconnect()` |
| `session.getMessages` | → CLI | `sessionId` | history events | Verified: `getEvents()` path |
| `session.list` / `session.getMetadata` / `session.getLastId` / `session.delete` | → CLI | filter / `sessionId` | metadata | Verified: SDK; `session.list` live |
| `session.getForeground` / `session.setForeground` | → CLI | `sessionId` | — | Verified: SDK (TUI with `--ui-server` only) |
| `status.get`, `auth.getStatus` | → CLI | `{}` | version and protocol / auth state | Verified: SDK; `status.get` live |
| `session.event` | CLI → (notification) | `{sessionId, event}` | — | Verified: `attachConnectionHandlers()` |
| `session.lifecycle` | CLI → (notification) | `{type: session.created\|deleted\|updated\|foreground\|background, sessionId, metadata?}` | — | Verified: same; `types.d.ts` `SessionLifecycleEventType` |
| `userInput.request` | CLI → request | `{sessionId, requestId, question, choices?, allowFreeform?, imageAttachmentConstraints?}` | `{answer, wasFreeform, …}` | Verified: `handleUserInputRequest()` |
| `exitPlanMode.request` | CLI → request | `{sessionId, summary, planContent, actions[], recommendedAction, requestId}` | `{approved, selectedAction?, feedback?, …}` | Verified: `handleExitPlanModeRequest()`; `ExitPlanModeResult` |
| `autoModeSwitch.request` | CLI → request | `{sessionId, errorCode, retryAfterSeconds, autoModeRecovery?}` | `{response: "yes"\|"yes_always"\|"no"}` | Verified: same; `AutoModeSwitchResponse` |
| `shellAuthentication.request` / `.cancel` | CLI → request | `{sessionId, requestId, program, prompt, inputKind: secret\|text\|confirm}` | `{action:"accept", value}` / `{action:"cancel"}` | Verified: same |
| `systemMessage.transform` | CLI → request | `{sessionId, sections}` | transformed sections | Verified: same |
| `extension.initialized` | → CLI (notification) | — | — | Verified: `sendNotification("extension.initialized")` |

### 2.2 Key schema methods by area (client → CLI unless noted)

| Area | Methods (selection) | Params → result (brief) | Evidence |
| --- | --- | --- | --- |
| Handshake / health | `connect` (internal), `ping`, `runtime.shutdown` | see section 1.5 | Verified: schema + live |
| Session lifecycle | `sessions.open` (create / resume / attach / remote / handoff), `sessions.fork`, `sessions.list`, `sessions.close`, `sessions.delete`, `sessions.import`, `session.suspend`, `session.shutdown` | `sessions.open {kind, options, sessionId, resume, …}` → `{status, sessionId, sessionApi, startupPrompts, metadata}` | Verified: schema |
| Send message | `session.send`, `session.sendAndWait` (internal), `session.sendMessages`, `session.queue.*` (20) | `session.send {sessionId, prompt, displayPrompt?, attachments?, mode: "enqueue"\|"immediate", prepend?, source?, maxToolTurns?, requiredTool?, billable?, agentMode?}` → `{messageId}` | Verified: schema `SendMode` |
| Abort / interrupt | `session.abort`, `session.interruptMainTurn`, `session.cancelAllBackgroundAgents` | `abort {reason: user_initiated\|remote_command\|user_abort\|autopilot_credit_limit}` → `{success, error?}`; `interruptMainTurn {flushQueued}` → `{interrupted}` | Verified: schema `AbortReason` |
| Permissions | `session.permissions.handlePendingPermissionRequest`, `.pendingRequests`, `.setMode` (`manual\|assisted\|allow-all`), `.setApproveAll`, `.modifyRules`, `.resetSessionApprovals`, `.paths.*`, `.urls.*`, `.folderTrust.*` (30) | answer: `{requestId, result: {kind: …}, decisionContext?}` → `{success}` | Verified: schema |
| Tools | `session.tools.handlePendingToolCall`, `.set`, `.reportProgress`, `.listPendingRequests`, `.execute`, `.getCurrentMetadata`; server `tools.list` | `handlePendingToolCall {requestId, result: string \| {textResultForLlm, …}, error?}` | Verified: schema `ExternalToolResult` |
| Agent mode | `session.mode.get` / `.set` (`interactive\|plan\|autopilot`), `session.plan.*`, `session.autopilotObjective.*` | — | Verified: schema |
| Models | `models.list`, `models.getBuiltInCatalog`, `session.model.getCurrent`, `.switchTo {modelId, reasoningEffort, contextTier, …}`, `.setReasoningEffort`, `.list` | — | Verified: schema |
| Auth / accounts | `account.login`, `.logout`, `.getCurrentAuth`, `.getQuota`, `.deviceCodeLogin.*` (internal); `session.gitHubAuth.*`, `session.accounts.*` | — | Verified: schema |
| MCP | server `mcp.config.*`, `mcp.discover`, `mcp.planInstall`/`applyInstall`; `session.mcp.list`, `.listTools`, `.callTool`, `.enable`/`.disable`, `.reload`, `.startServer`/`.stopServer`, `.oauth.*` (56 session methods) | — | Verified: schema |
| History / rewind | `session.history.compact`, `.truncate`, `.listRewindPoints`, `.previewRewind`, `.rewind {eventId, mode: conversation\|conversation-and-files}`, `.clearContext` | — | Verified: schema |
| Event log | `session.eventLog.read {cursor, view: history\|replay, types, includeEphemeral, direction, waitMs}`, `.tail`, `.registerInterest` | — | Verified: schema |
| Commands / skills / agents | `session.commands.list` / `.invoke`; `commands.list`; `session.skills.*`; `session.agent.*`; `agents.*` | — | Verified: schema |
| UI prompts (pull model) | `session.ui.handlePendingUserInput`, `.handlePendingElicitation`, `.handlePendingExitPlanMode`, `.handlePendingAutoModeSwitch`, `.handlePendingSampling`, `.elicitation`, `.ephemeralQuery` | answer by `requestId` | Verified: schema |
| Files / workspace | `session.workspaces.*` (`listFiles`, `readFile`, `diff`, checkpoints), `session.shell.exec` / `.kill` | — | Verified: schema |
| CLI → client (session) | `sessionFs.*` (16: `readFile`, `writeFile`, `stat`, `readdir`, `rm`, `sqliteQuery`, …), `canvas.open`/`close`/`action.invoke`, `workflow.execute`/`abort`, `tasks.cancel`, `providerToken.getToken` | host implements them when it registers a provider | Verified: schema `clientSession` |
| CLI → client (global) | `hooks.invoke` (internal), `network.resolveProxy`/`authenticateNegotiate`/`authenticateBasic`, `gitHubToken.getToken`, `entraToken.getToken`, `installations.confirm`, `extensionLaunchProvider.resolve`, `llmInference.httpRequestStart`/`Chunk`, `uiThread.run`, `host.*`; notifications `host.exited`, `gitHubTelemetry.event`, `sessionHandoff.progress`, `remoteHosts.*Changed`, `embedder.managedIdle` | — | Verified: schema `clientGlobal` |

---

## 3. Session events

### 3.1 Envelope

Every event has `{id, timestamp, parentId, ephemeral?, agentId?, checkpoint?, occurredAt?, type, data}`.

- `id` is a UUID v4.
- `parentId` is the "ID of the chronologically preceding event in the session, forming a linked chain".
- `ephemeral` is "Always true for events that are transient and not persisted to the session event log on disk".
- `agentId` is "absent for events from the root/main agent".

Events arrive as `session.event {sessionId, event}` notifications. Verified: `session-events.schema.json` (`AssistantMessageDeltaEvent.properties`); SDK `handleSessionEventNotification()`.

The schema defines **185 event types**. 96 are always ephemeral and 26 are marked `visibility: internal`. Appendix B lists every one with its key fields.

### 3.2 Events in a typical turn

The order below is **Inferred**. It is built from schema descriptions, SDK completion logic and SDK docs, not from a recorded model turn (none was made: model calls were out of scope).

| # | Event | Key fields | Notes / evidence |
| --- | --- | --- | --- |
| 0 | `session.start` (or `session.resume`) | `sessionId`, `copilotVersion`, `selectedModel`, `context`, `reasoningEffort` | Once per session. Verified: schema |
| 1 | `user.message` | `content`, `messageId`, `attachments`, `source`, `agentMode`, `interactionId` | `session.send` returns `messageId`. Events "may arrive before that acknowledgement". Verified: README `send` section |
| 2 | `assistant.turn_start` | `turnId`, `model`, `interactionId` | One per model/tool iteration. "`turnId` identifies an individual model/tool iteration, not the whole run". Verified: README |
| 3 | `assistant.intent` *(eph)*, `assistant.message_start` *(eph)* | `intent`; `messageId`, `phase` | Verified: schema |
| 4 | `assistant.reasoning_delta` / `assistant.message_delta` / `assistant.tool_call_delta` *(eph)* | `deltaContent`; `toolCallId`, `inputDelta` | Only with `events.streaming: true`. Verified: README "Streaming" |
| 5 | `assistant.reasoning`, `assistant.message` | `content`, `toolRequests[]`, `reasoningText`, `originatingMessageId`, `outputTokens` | Always sent, whether or not streaming is on. Verified: README |
| 6 | `assistant.usage` *(eph)* | `model`, `inputTokens`, `outputTokens`, `cacheReadTokens`, `cost`, `duration`, `quotaSnapshots` | Per model call. Verified: schema |
| 7 | `tool.execution_start` | `toolCallId`, `toolName`, `arguments`, `mcpServerName` | "A tool call was requested (may await permission)". Verified: `docs/examples.md` |
| 8 | `permission.requested` → `permission.completed` | `requestId`, `permissionRequest.kind`, `promptRequest` → `result`, `decisionSource` | Only when approval is needed. Verified: schema |
| 9 | `external_tool.requested` → `external_tool.completed` *(eph)* | `requestId`, `toolName`, `arguments`, `hasHandler` | Only for host-defined tools. Verified: schema; SDK `_handleBroadcastEvent()` |
| 10 | `tool.execution_progress` / `tool.shell_output` *(eph)* | `progressMessage` / `stream`, `text` | Verified: schema |
| 11 | `tool.execution_complete` | `toolCallId`, `success`, `result`, `error`, `fileEdits` | Verified: schema |
| 12 | `assistant.turn_end` | `turnId` | Steps 2–12 repeat per tool round. Verified: schema |
| 13 | `assistant.idle` *(eph)* | `aborted` | Foreground work has settled; background work may continue. Verified: `copilot help acp` |
| 14 | `session.idle` *(eph)* | `aborted`, `mode` | "the whole session is quiescent". `sendAndWait` completes on a non-autopilot `session.idle` or the matching `session.autopilot_stopped`. Verified: `help acp`; SDK `sendAndWait()` |
| err | `session.error` | `errorType`, `errorCode`, `statusCode`, `message`, `originatingMessageId` | Ends `sendAndWait` with an error. Verified: SDK |
| abort | `abort` | `reason` | After `session.abort`. Verified: schema |

---

## 4. Permissions, custom tools, user input, hooks

### 4.1 Permission flow

The CLI emits `permission.requested`. Its fields are:

- `requestId`.
- `permissionRequest`, one of 13 kinds: `shell`, `write`, `read`, `mcp`, `url`, `memory`, `custom-tool`, `hook`, `extension-management`, `workflow`, `extension-permission-access`, `extension-launch`, `extension-env-access`.
- `promptRequest`, the UI-ready form, with 14 kinds including `commands` and `path`.
- `assistedApprovalAssessment`, `permissionMode`, `riskAssessment` and `resolvedByHook`.

Verified: `session-events.schema.json` `PermissionRequestedData`.

The host answers with `session.permissions.handlePendingPermissionRequest {requestId, result, decisionContext?}`. `result.kind` is one of:

- approvals: `approve-once` (with `selectedOptionId`, `approvedInteractively`), `approve-for-session` (`approval`, `domain`), `approve-read-only-for-session`, `approve-for-location`, `approve-permanently`, `approved`, `approved-for-session`, `approved-for-location`;
- refusals: `reject` (`feedback`), `denied-by-rules`, `denied-no-approval-rule-and-could-not-request-from-user`, `denied-interactively-by-user` (`feedback`, `forceReject`), `denied-by-content-exclusion-policy`, `denied-by-permission-request-hook`;
- other: `user-not-available`, `cancelled`.

Verified: `api.schema.json`.

The SDK only answers when `create` was sent with `permissions.request: true`, which a registered `permissions.onRequest` sets. On a handler error it sends `{kind: "user-not-available"}`. `approveAll` returns `{kind: "approve-once"}` and throws when managed settings are on. If no handler is given, "permission requests are emitted as events and left pending for manual resolution". The CLI closes the UI with `permission.completed`. Verified: SDK `_executePermissionAndRespond()`, `approveAll`; README `permissions.onRequest`.

Modes: `session.permissions.setMode` (`manual`, `assisted`, `allow-all`) is separate from the agent mode `session.mode.set` (`interactive`, `plan`, `autopilot`). Verified: schema.

### 4.2 Custom tools

1. The host declares tools in `session.create.tools.definitions` with JSON Schema `parameters` and `hasHandler: true`. They can be replaced later with `session.tools.set`.
2. When the model calls one, the CLI emits `external_tool.requested {requestId, toolCallId, toolName, arguments, hasHandler}`.
3. The host replies with `session.tools.handlePendingToolCall {requestId, result}`, where `result` is a string or a `ToolResultObject`. On failure it sends `{requestId, error}`. It can stream progress with `session.tools.reportProgress`.
4. `external_tool.completed` cancels the host's work.

`skipPermission` skips the `custom-tool` permission prompt, and `overridesBuiltInTool` replaces a built-in tool. Verified: SDK `_executeToolAndRespond()`; `session.create` params.

### 4.3 User input, elicitation, plan exit, shell passwords

- `ask_user`-style questions arrive as a direct JSON-RPC **request** `userInput.request`. This happens only when `interaction.requestUserInput: true`.
- MCP or agent forms arrive as the event `elicitation.requested`, answered with `session.ui.handlePendingElicitation`. The result is `{action: accept|decline|cancel, content?}`.
- Plan approval uses the request `exitPlanMode.request`.
- Password prompts from shell commands (sudo, ssh, git) use `shellAuthentication.request`. The model never sees the answer.
- Slash commands the host registers arrive as `command.execute` events.

Verified: SDK `attachConnectionHandlers()`, `_handleBroadcastEvent()`; README `interaction.*`.

### 4.4 Hooks

- **Host hooks.** `session.create.hooks.hasHandlers: true` makes the CLI call the request `hooks.invoke {sessionId, hookType, input}` (clientGlobal, internal) → `{output}`. `hookType` is one of `preToolUse`, `preMcpToolCall`, `postToolUse`, `postToolUseFailure`, `userPromptSubmitted`, `userPromptTransformed`, `sessionStart`, `sessionEnd`, `errorOccurred`, `agentStop`, `subagentStart`, `subagentStop`. Verified: SDK `_handleHooksInvoke()` handler map.
- **File hooks.** These live in `~/.copilot/hooks/*.json`, `.github/hooks/`, or the `hooks` key in settings, **including Claude Code's `.claude/settings.json`**. Claude event names (`PreToolUse`, `Stop`, …) work and receive Claude's snake_case field names. A `preToolUse` hook returns `{"permissionDecision": "deny"|"ask", "permissionDecisionReason": …}`. Verified: `copilot help hooks`.
- Hook runs show up as `hook.start` / `hook.end` / `hook.progress` events. Verified: schema.

---

## 5. Which SDK pairs with CLI 1.0.117

| Item | Bundled `app/copilot-sdk/` | `@microsoft/copilot-sdk` 2.0.4 | `@github/copilot-sdk` 1.0.34 | Evidence |
| --- | --- | --- | --- | --- |
| `COPILOT_CLI_VERSION` | `"0.0.0-dev"` | `"1.0.117"` | `"1.0.112"` | Verified: `cliVersion.d.ts` / `cliVersion.js` |
| `package.json` `copilotCliVersion` | — | `1.0.117` | `1.0.112` | Verified |
| `SDK_PROTOCOL_VERSION` / `MIN_PROTOCOL_VERSION` | 4 / 4 | 4 / 4 | 3 / 3 | Verified: `sdkProtocolVersion.js`, `client.js` |
| `.d.ts` content | identical to 2.0.4 except `cliVersion.d.ts` | — | differs: `client.d.ts` (259 diff lines), `types.d.ts` (3,392), `generated/rpc.d.ts` (63,721) | Verified: `cmp` / `diff` |
| Typed RPC methods in `generated/rpc.js` | = 2.0.4 | 932 | 709 (226 added and 3 removed in 2.0.4: `session.accounts.enumerate`, `.get`, `.set`) | Verified: regex count |
| Event types | = 2.0.4 | adds `session.sandbox_state_changed`, `session.sensitivity_label_observation` | has `tool.execution_partial_result` (deprecated, gone in 1.0.117) | Verified: `generated/session-events.d.ts` |
| Options shape | grouped | grouped: `CreateSessionOptions` with `permissions.onRequest`, `tools.definitions`, `events.streaming`, `interaction.*`, `runtime: RuntimeConnection` | flat: `SessionConfig` with `onPermissionRequest`, `tools`, `streaming`; `cliUrl` string; `new CopilotClient()` with no args | Verified: `client.d.ts`, `types.d.ts`, `index.d.ts` diffs |
| Runtime package | — | `@microsoft/copilot-sdk-<platform>` | `@github/copilot-sdk-<platform>` | Verified: `optionalDependencies` |
| Upstream repo | — | `github/copilot-agent-runtime` `src/sdk/nodejs` | same | Verified: `repository` field |

**Conclusion.** `@microsoft/copilot-sdk` 2.0.4 is the SDK for CLI 1.0.117, and the CLI ships that same SDK inside itself.

`@github/copilot-sdk` 1.0.34 targets CLI 1.0.112 and protocol 3. Pointed at CLI 1.0.117, which reports `protocolVersion: 4`, its check `serverVersion > maxVersion` throws "SDK protocol version mismatch". That outcome is Inferred from code; it was not run. The `@github/` name appears to be the older line, with `@microsoft/` the newer one.

---

## 6. Other protocol modes

| Mode | Flag | Transport / framing | What it is | Evidence |
| --- | --- | --- | --- | --- |
| **ACP** (Agent Client Protocol) | `copilot --acp` (stdio); `--acp --port N` (TCP, loopback only) | Newline-delimited JSON-RPC 2.0 (no Content-Length) | For editors such as Zed and JetBrains. `initialize` takes `protocolVersion: 1`. Live result: `agentCapabilities {loadSession:true, mcpCapabilities {http, sse}, promptCapabilities {image:true, audio:false, embeddedContext:true}, sessionCapabilities {close, list}, auth {logout}}`, `agentInfo {name:"Copilot", version:"1.0.117"}`, and `authMethods [{id:"copilot-login", _meta.terminal-auth {command:<binary>, args:["login"]}}]`. Copilot extensions: `clientCapabilities._meta["github.com/copilot"].interactive`, opt-in runtime events (`events: ["assistant.turn_start","assistant.idle","session.idle"]`) delivered as `github.com/copilot/sessionEvent` notifications, `session/set_config_option` (context tier), `elicitation/create` (form mode only), `session/update` kinds such as `agent_message_chunk`, `agent_thought_chunk`, `tool_call_update`, `usage_update`, `session_info_update`, `current_mode_update`, `config_option_update`, `available_commands_update`, and `session/request_permission`. | Verified: `handshake/acp-initialize.jsonl`; `copilot help acp`; literals in `runtime.node` (ACP lives in the Rust runtime); `cli-main.js` "Starting ACP server", "Either --stdio or --port must be specified for ACP mode." (the CLI appears to default to stdio for bare `--acp`, per the help text and the live run) |
| **AHP** (Agent Host Protocol), experimental | `--host-ahp` (serve "AHP 1.0 with copilotd's in-process backend"), `--ahp <url>` (attach, default `ws://127.0.0.1:8765`), `--host-ahp-token`, `--host-environment` | WebSocket (Inferred from the `ws://` default) | Multi-client agent hosting with `session/*` and `terminal/*` notifications; `startAhpHost()` in the SDK | Verified: `cli-native.node` help literals; `client.d.ts` `startAhpHost`; `cli-main.js` `"session/chatAdded"` and similar |
| TUI + server | `--ui-server [--port] [--host]` | Content-Length JSON-RPC over TCP | Interactive TUI that SDK clients can also drive (foreground session APIs) | Verified: `cli-native.node`; `client.d.ts` |
| One-shot JSONL | `-p "<prompt>" --output-format json` | stdout JSONL | Writes each session event as one line, except a filter set (`session.idle`, `assistant.usage`, `assistant.streaming_delta`, `permission.*`, `user_input.*`, `elicitation.*`, `hook.*`, `system.message`, `skill.*`, …). It replays the last `session.start`/`resume`/`model_change` first and ends with `{"type":"result","sessionId","exitCode","usage":{premiumRequests,totalApiDurationMs,sessionDurationMs,codeChanges}}`. Secret values are masked. Output only, with no input channel. | Verified: `cli-main.js` (`kr=pe==="json"`, `Rno=new Set([...])`, `function XTe`) |
| MCP server | none | — | Not offered. `copilot mcp` has only `list`, `get`, `add`, `remove`, `enable`, `disable` (client configuration). | Verified: `copilot mcp --help` |

---

## 7. Comparison with Claude Code (stream-json and control protocol)

Claude column: the spec, sections "Wire protocol", "Control protocol", "Permissions and tool approval", "Sessions" and "CLI process lifecycle".

| Aspect | Claude Code 2.1.x | Copilot CLI 1.0.117 | Copilot evidence |
| --- | --- | --- | --- |
| Launch | `claude --output-format stream-json --input-format stream-json --verbose [--permission-prompt-tool stdio] [--include-partial-messages]`, one process per session | `copilot --headless --stdio --no-auto-update [--auth-token-env V] [--no-auto-login]`; one process hosts **many sessions**; or in-process FFI; or TCP | Verified: SDK `startCLIServer()` |
| Framing | NDJSON (one JSON object per line) | JSON-RPC 2.0 with `Content-Length` headers (LSP style); ACP mode uses NDJSON JSON-RPC | Verified: live transcripts |
| Envelope / correlation | `type`-tagged messages plus `control_request` / `control_response` paired by `request_id` | Standard JSON-RPC `id`, `method`, `result`/`error`; notifications have no `id`; error `-32601` for unknown methods | Verified: live |
| Handshake | `initialize` control request (hooks, MCP servers, agents, system prompt) → commands, models, account | `connect` → `{protocolVersion, version}`, then `session.create` with the whole session config (tools, hooks flag, permission flag, system message, agents, MCP) | Verified: SDK |
| Versioning | No protocol number; features detected from the initialize response | Integer `protocolVersion` (4); the SDK hard-fails outside `[MIN, MAX]` | Verified: SDK |
| Message model | Anthropic Messages API shapes: `assistant` with content blocks (`text`, `thinking`, `tool_use`), `user` with `tool_result`, `result` at turn end | 185 flat typed events: `assistant.message {content, toolRequests[]}`, `tool.execution_start` / `complete`, `assistant.usage`, `session.idle`; no content-block model | Verified: schema |
| Streaming deltas | `stream_event` wrapping raw SSE (`content_block_delta` `text_delta` / `thinking_delta` / `input_json_delta`), opt-in with `--include-partial-messages` | `assistant.message_delta {messageId, deltaContent}`, `assistant.reasoning_delta`, `assistant.tool_call_delta {inputDelta}`, opt-in with `events.streaming: true`; final `assistant.message` is always sent | Verified: README "Streaming"; schema |
| Turn end | `result` message (`is_error`, `subtype`, cost, `modelUsage`) | No single result object: `assistant.idle` (foreground done) and `session.idle` (fully quiescent), plus `session.error` / `abort`; usage per call in `assistant.usage`; totals in `session.shutdown` / `session.usage_checkpoint`. `-p --output-format json` adds a final `{"type":"result"}` line | Verified: schema; `cli-main.js` `XTe` |
| Sending input | Write a `user` line on stdin; queued if a turn is running | `session.send {prompt, attachments, mode: enqueue\|immediate, prepend}` → `{messageId}`; queue management with `session.queue.*` | Verified: schema |
| Permission flow | CLI → host `control_request` `can_use_tool`; host replies `{behavior: allow\|deny, updatedInput, updatedPermissions}` on the same `request_id` | CLI emits **event** `permission.requested` (13 request kinds, plus a UI-ready `promptRequest`); host calls **RPC** `session.permissions.handlePendingPermissionRequest {requestId, result:{kind}}` (16 result kinds); `permission.completed` closes the UI. Any connected client may answer (Inferred from the event broadcast) | Verified: schema; SDK |
| Permission modes | `default` / `acceptEdits` / `plan` / `bypassPermissions` via `set_permission_mode` | Two axes: `session.permissions.setMode` `manual\|assisted\|allow-all`; `session.mode.set` `interactive\|plan\|autopilot` | Verified: schema |
| Host-defined tools | In-process SDK MCP servers through `mcp_message` control requests | First-class: `tools.definitions` at create; `external_tool.requested` event → `session.tools.handlePendingToolCall`. MCP servers configured with `mcp.servers` | Verified: SDK |
| Questions / dialogs | `AskUserQuestion` tool via `can_use_tool`; `elicitation`; `request_user_dialog` | Direct requests `userInput.request`, `exitPlanMode.request`, `autoModeSwitch.request`, `shellAuthentication.request`; events `elicitation.requested`, `sampling.requested`, `mcp.oauth_required` | Verified: SDK |
| Hooks | `initialize.hooks` → `hook_callback` control requests | `hooks.hasHandlers` → `hooks.invoke {hookType, input}` requests; file hooks also accept Claude event names and `.claude/settings.json` | Verified: SDK; `help hooks` |
| Interrupt | `control_request` `interrupt` (optional `cancel_queued`) | `session.abort {reason}` → `abort` event and `session.idle {aborted:true}`; `session.interruptMainTurn {flushQueued}`; JSON-RPC request cancellation for individual calls | Verified: schema |
| Session resume | Respawn with `--resume <id>` / `--continue` / `--fork-session`; history read from JSONL on disk | In-protocol: `session.resume {sessionId}` (or `sessions.open`) on the running server; `sessions.fork`, `session.history.rewind {eventId, mode}`, `session.getMessages` / `session.eventLog.read` for history; `session.detach` keeps the data | Verified: SDK; schema |
| Multiple sessions / clients | One process = one session | One runtime hosts many sessions; events carry `sessionId`; `session.lifecycle` notifications; several clients can share a session (`capabilities.changed`, `--ui-server` foreground) | Verified: SDK |
| Subagents | `parent_tool_use_id` on messages; `task_*` system messages | `agentId` on the event envelope; `subagent.started` / `completed` / `failed`; `parentToolCallId` on turn events | Verified: schema |
| Shutdown | Close stdin → wait → SIGTERM → SIGKILL | `session.detach` per session → `runtime.shutdown` → close stdin → kill after 10 s | Verified: SDK; live |
| Schema availability | No published JSON Schema; SDK `.d.ts` plus observed shapes | Published JSON Schemas (`api.schema.json`, `session-events.schema.json`, `lifecycle-diagnostics.schema.json`) shipped in the package; everything marked `experimental` | Verified: files |

---

## Open questions

1. **Real event order in a turn.** Section 3.2 is inferred. A recorded turn would need either a model call (out of scope here) or a local fake provider: `COPILOT_PROVIDER_BASE_URL` pointed at a mock OpenAI-compatible server, much like the repo's `verification/mock-api.mjs`. That would make a free, hermetic turn recording possible.
2. **Does the server accept an older client?** The SDK checks the version on the client side. Nothing was found showing the CLI refuses a protocol-3 client, so `@github/copilot-sdk` 1.0.34 fails only because of its own check (Inferred).
3. **Result shape of `session.create` / `session.resume`.** These are hand-written and not in `api.schema.json`. Their responses are only typed indirectly (`SessionCapabilities`, `transcriptRecovery`).
4. **Bare `--acp` defaulting to stdio.** The live run shows it works without `--stdio`, but the JS path demands `--stdio` or `--port`. The native argument layer presumably supplies stdio; this was not confirmed in code.
5. **Connection token checking.** For `--port` with `COPILOT_CONNECTION_TOKEN`, it is not confirmed whether the token is checked at TCP accept time or in `connect.params.token`. The check sits in the native host (`startTcpListener({connectionToken})`); the JS `connect` handler ignores it.
6. **Stability.** All 1,004 methods are `experimental`, and 396 are `internal`. A tracker of this surface should diff `api.schema.json` and `session-events.schema.json` between versions; they are the natural manifests.

## Recordings

- `verification/runs/copilot-1.0.117/handshake/transcript.jsonl` is the stdio JSON-RPC session: `connect`, `ping`, `status.get`, `session.list`, an unknown method, then `runtime.shutdown`. Driver: `handshake.py`.
- `verification/runs/copilot-1.0.117/handshake/acp-initialize.jsonl` is the ACP `initialize` only. Driver: `acp_init.py`.
- Both ran with `env -i` and a throwaway `HOME`, plus `COPILOT_OFFLINE=true`, `COPILOT_PROVIDER_BASE_URL=http://127.0.0.1:9/v1`, a placeholder `COPILOT_MODEL`, `COPILOT_DISABLE_KEYTAR=1` and `--no-auto-login`. There was no login, no prompt and no model call; the CLI logged "Running in offline mode". Both were scrubbed with `tools/scrub-run.py`, and `--check` reports 0 hits.

---

## Appendix A: RPC namespaces in `api.schema.json`

Counts are public and internal methods. Only public method names are listed; `(notification)` marks a CLI → client notification. Generated from `app/schemas/api.schema.json`.


| Block | Namespace | Direction | Public | Internal | Public methods |
| --- | --- | --- | --- | --- | --- |
| server | `host` | client → CLI | 10 | 10 | `publishSession`, `unpublishSession`, `listSessions`, `start`, `transports.start`, `transports.stop`, `transports.wait`, `dispose`, `callbacks.register`, `setSessionCreationPolicy` |
| server | `remoteHosts` | client → CLI | 0 | 12 | — |
| server | `plugins` | client → CLI | 18 | 5 | `planInstall`, `applyInstall`, `list`, `install`, `uninstall`, `update`, `updateAll`, `enable`, `disable`, `builtin.set`, `activate`, `marketplaces.list`, `marketplaces.migrateRetiredDefault`, `marketplaces.add`, `marketplaces.remove`, `marketplaces.browse`, `marketplaces.refresh`, `scanDirectories` |
| server | `skills` | client → CLI | 18 | 4 | `planInstall`, `applyInstall`, `installations.list`, `installations.recover`, `installations.status`, `installations.cancel`, `installations.setEnabled`, `planUninstall`, `applyUninstall`, `config.setDisabledSkills`, `config.setSkillDisabled`, `load`, `invalidate`, `getCacheGeneration`, `discover`, `getDiscoveryPaths`, `installSource`, `removeSource` |
| server | `account` | client → CLI | 6 | 13 | `getQuota`, `getCurrentAuth`, `getAllUsers`, `login`, `logout`, `logoutCurrent` |
| server | `sessions` | client → CLI | 28 | 19 | `import`, `open`, `fork`, `connect`, `list`, `getClientMetadata`, `readPersistedEvents`, `findByTaskId`, `findByPrefix`, `findByName`, `getLastForContext`, `hasEvents`, `getSizes`, `checkInUse`, `close`, `bulkDelete`, `pruneOld`, `save`, `releaseLock`, `enrichMetadata`, `reloadPluginHooks`, `loadDeferredRepoHooks`, `setAdditionalPlugins`, `startRemoteControl`, `transferRemoteControl`, `setRemoteControlSteering`, `stopRemoteControl`, `getRemoteControlStatus` |
| server | `memories` | client → CLI | 1 | 1 | `import` |
| server | `secrets` | client → CLI | 3 | 1 | `addFilterValues`, `removeFilterValues`, `filter` |
| server | `git` | client → CLI | 0 | 30 | — |
| server | `providers` | client → CLI | 5 | 0 | `config.read`, `config.updateProvider`, `config.updateModel`, `config.removeModel`, `config.addModel` |
| server | `localModels` | client → CLI | 11 | 0 | `configure`, `inspect`, `watch`, `refresh`, `prefetch`, `prepare`, `setup`, `deleteModel`, `cancel`, `cancelAll`, `dismissNotice` |
| server | `logging` | client → CLI | 4 | 0 | `file.open`, `file.write`, `file.flush`, `file.close` |
| server | `ahp` | client → CLI | 0 | 16 | — |
| server | `sandbox` | client → CLI | 17 | 27 | `proxyCa.rotateIfUntrusted`, `proxyCa.removeForConfigDir`, `proxyCa.getDeclined`, `proxyCa.decline`, `proxyCa.checkInstallationSupport`, `proxyCa.checkRelevance`, `proxyCa.getStatus`, `proxyCa.create`, `proxyCa.rotate`, `proxyCa.trust`, `proxyCa.getStatusForConfigDir`, `proxyCa.createForConfigDir`, `proxyCa.rotateForConfigDir`, `proxyCa.trustForConfigDir`, `proxyCa.trustCertificate`, `proxyCa.remove`, `getHostSupport` |
| server | `permissions` | client → CLI | 4 | 3 | `extensionApprovals.grant`, `extensionApprovals.list`, `extensionApprovals.revoke`, `folderTrust.addTrusted` |
| server | `feedback` | client → CLI | 0 | 3 | — |
| server | `persistence` | client → CLI | 0 | 1 | — |
| server | `user` | client → CLI | 2 | 29 | `settings.get`, `settings.set` |
| server | `repo` | client → CLI | 0 | 4 | — |
| server | `featureFlags` | client → CLI | 0 | 3 | — |
| server | `managedSettings` | client → CLI | 7 | 11 | `read`, `clearCache`, `resolve`, `permissions.evaluate`, `schema`, `validate`, `compose` |
| server | `environments` | client → CLI | 3 | 0 | `list`, `get`, `delete` |
| server | `ping` | client → CLI | 1 | 0 | `(itself)` |
| server | `telemetry` | client → CLI | 0 | 1 | — |
| server | `connect` | client → CLI | 0 | 1 | — |
| server | `hooks` | client → CLI | 1 | 0 | `discover` |
| server | `models` | client → CLI | 3 | 0 | `list`, `getBuiltInCatalog`, `listTokenPriceUnits` |
| server | `azureMl` | client → CLI | 11 | 0 | `registration`, `hardware`, `catalog`, `latest`, `resolve`, `download`, `acquireFamily`, `releaseFamily`, `status`, `cancel`, `discard` |
| server | `decisions` | client → CLI | 1 | 0 | `ask` |
| server | `providersSource` | client → CLI | 0 | 1 | — |
| server | `contentExclusion` | client → CLI | 1 | 0 | `validatePolicies` |
| server | `tools` | client → CLI | 1 | 1 | `list` |
| server | `mcp` | client → CLI | 21 | 18 | `config.list`, `config.add`, `config.update`, `config.remove`, `config.enable`, `config.disable`, `config.reload`, `secrets.save`, `secrets.delete`, `secrets.deleteServer`, `discover`, `planInstall`, `prepareInstall`, `applyInstall`, `planUninstall`, `applyUninstall`, `installations.list`, `installations.recover`, `installations.status`, `installations.cancel`, `discoverPluginServers` |
| server | `extensions` | client → CLI | 3 | 0 | `discover`, `enable`, `disable` |
| server | `instructions` | client → CLI | 2 | 3 | `discover`, `getDiscoveryPaths` |
| server | `registerExtensionLaunchProvider` | client → CLI | 1 | 0 | `(itself)` |
| server | `catalog` | client → CLI | 6 | 0 | `search`, `recommend`, `getSavedFeed`, `getGeneratedFeed`, `select`, `planInstallFromReference` |
| server | `agents` | client → CLI | 8 | 5 | `validateSpawnAgentName`, `validateName`, `validateSpawnCwd`, `listToolCategories`, `generateFileContent`, `createFile`, `discover`, `getDiscoveryPaths` |
| server | `globalState` | client → CLI | 0 | 4 | — |
| server | `commands` | client → CLI | 1 | 0 | `list` |
| server | `contextBoard` | client → CLI | 1 | 0 | `getConsolidationPrompt` |
| server | `settings` | client → CLI | 0 | 2 | — |
| server | `gitHubRepository` | client → CLI | 0 | 3 | — |
| server | `gitHubOwners` | client → CLI | 0 | 3 | — |
| server | `runtime` | client → CLI | 1 | 2 | `shutdown` |
| server | `sessionFs` | client → CLI | 1 | 0 | `setProvider` |
| server | `llmInference` | client → CLI | 3 | 0 | `setProvider`, `httpResponseStart`, `httpResponseChunk` |
| server | `fetch` | client → CLI | 5 | 0 | `create`, `send`, `read`, `cancel`, `resolveProxy` |
| server | `network` | client → CLI | 1 | 0 | `setProvider` |
| server | `shell` | client → CLI | 1 | 0 | `buildInteractiveEnvironment` |
| server | `agentRegistry` | client → CLI | 1 | 3 | `spawn` |
| server | `connectors` | client → CLI | 4 | 0 | `getCapabilities`, `getAccounts`, `list`, `refresh` |
| server | `lsp` | client → CLI | 1 | 0 | `list` |
| server | `taskAnalytics` | client → CLI | 1 | 0 | `classifyTrajectory` |
| server | `gitHubFetch` | client → CLI | 0 | 4 | — |
| server | `gitHubRelease` | client → CLI | 0 | 7 | — |
| server | `cloudTasks` | client → CLI | 0 | 10 | — |
| server | `cafeMetrics` | client → CLI | 0 | 5 | — |
| server | `acp` | client → CLI | 0 | 3 | — |
| server | `mcpSource` | client → CLI | 0 | 1 | — |
| session | `session.persistence` | client → CLI | 0 | 1 | — |
| session | `session.extensions` | client → CLI | 7 | 3 | `getPolicy`, `list`, `enable`, `disable`, `reload`, `reconcile`, `sendAttachmentsToMessage` |
| session | `session.plugins` | client → CLI | 17 | 3 | `list`, `install`, `uninstall`, `update`, `enable`, `disable`, `marketplaces.list`, `marketplaces.add`, `marketplaces.remove`, `marketplaces.browse`, `marketplaces.refresh`, `marketplaces.search`, `marketplaces.checkUpdate`, `getDefaults`, `checkUpdate`, `reload`, `retryManaged` |
| session | `session.name` | client → CLI | 3 | 1 | `get`, `set`, `setAuto` |
| session | `session.model` | client → CLI | 10 | 6 | `getCurrent`, `startupAdmission`, `switchTo`, `switchAutoTier`, `switchFusionTier`, `setAllowedModels`, `setReasoningEffort`, `getSelectionPolicy`, `getReasoningSummaries`, `list` |
| session | `session.mcp` | client → CLI | 38 | 18 | `ide.state`, `callTool`, `list`, `listConfigured`, `listTools`, `enable`, `disable`, `reload`, `moveLoadingToBackground`, `executeSampling`, `cancelSamplingExecution`, `setEnvValueMode`, `removeGitHub`, `startServer`, `restartServer`, `stopServer`, `isServerRunning`, `getToolTokenBreakdown`, `oauth.handlePendingRequest`, `oauth.authenticationStateChanged`, `oauth.prepareLogin`, `oauth.login`, `oauth.complete`, `oauth.probe`, `oauth.cancelLogin`, `oauth.respond`, `headers.handlePendingHeadersRefreshRequest`, `apps.readResource`, `apps.listTools`, `apps.callTool`, `apps.setHostContext`, `apps.getHostContext`, `apps.diagnose`, `resources.read`, `resources.list`, `resources.listTemplates`, `prompts.list`, `prompts.get` |
| session | `session.eventLog` | client → CLI | 4 | 1 | `read`, `tail`, `registerInterest`, `releaseInterest` |
| session | `session.remote` | client → CLI | 3 | 6 | `enable`, `disable`, `notifySteerableChanged` |
| session | `session.management` | client → CLI | 5 | 0 | `configure`, `list`, `message`, `create`, `close` |
| session | `session.providers` | client → CLI | 6 | 0 | `getCatalog`, `discover`, `getStatus`, `models.list`, `models.prepareConfiguration`, `models.diagnose` |
| session | `session` | client → CLI | 8 | 4 | `suspend`, `send`, `sendMessages`, `abort`, `interruptMainTurn`, `cancelAllBackgroundAgents`, `shutdown`, `log` |
| session | `session.sandbox` | client → CLI | 8 | 3 | `getEnforcementStatus`, `getState`, `resetSessionChoices`, `getCredentialSuggestions`, `disableForSession`, `grantPathForRequest`, `ensureEnforcementAvailable`, `getRemoteMcpEgress` |
| session | `session.gitHubAuth` | client → CLI | 2 | 9 | `getStatus`, `setCredentials` |
| session | `session.accounts` | client → CLI | 9 | 0 | `list`, `getActive`, `lastErrors`, `switchActive`, `logout`, `setCredentials`, `login.begin`, `login.advance`, `login.cancel` |
| session | `session.authProviders` | client → CLI | 1 | 0 | `list` |
| session | `session.debug` | client → CLI | 1 | 0 | `collectLogs` |
| session | `session.canvas` | client → CLI | 5 | 2 | `list`, `listOpen`, `open`, `close`, `action.invoke` |
| session | `session.canvasSource` | client → CLI | 0 | 1 | — |
| session | `session.workflow` | client → CLI | 12 | 3 | `run`, `resume`, `getRun`, `listRuns`, `getRunDetail`, `getRunProgress`, `cancel`, `pause`, `log`, `agent`, `journal.get`, `journal.put` |
| session | `session.featureFlags` | client → CLI | 3 | 0 | `configure`, `read`, `update` |
| session | `session.dynamicContext` | client → CLI | 2 | 0 | `getConfig`, `setConfig` |
| session | `session.mode` | client → CLI | 2 | 0 | `get`, `set` |
| session | `session.plan` | client → CLI | 5 | 0 | `read`, `update`, `delete`, `readSqlTodos`, `readSqlTodosWithDependencies` |
| session | `session.workspaces` | client → CLI | 20 | 0 | `getWorkspace`, `updateMetadata`, `ensure`, `listFiles`, `readFile`, `createFile`, `statFile`, `createDirectory`, `removePath`, `renamePath`, `listCheckpoints`, `readCheckpoint`, `addSummary`, `truncateSummaries`, `readAutopilotObjective`, `writeAutopilotObjective`, `deleteAutopilotObjective`, `autopilotObjectiveExists`, `saveLargePaste`, `diff` |
| session | `session.autopilotObjective` | client → CLI | 2 | 0 | `getState`, `setStayInAutopilot` |
| session | `session.autopilot` | client → CLI | 0 | 1 | — |
| session | `session.completions` | client → CLI | 2 | 0 | `getTriggerCharacters`, `request` |
| session | `session.instructions` | client → CLI | 2 | 0 | `getSources`, `reload` |
| session | `session.customizations` | client → CLI | 1 | 0 | `reload` |
| session | `session.fleet` | client → CLI | 1 | 0 | `start` |
| session | `session.agent` | client → CLI | 6 | 0 | `list`, `setPrompt`, `getCurrent`, `select`, `deselect`, `reload` |
| session | `session.tasks` | client → CLI | 14 | 0 | `startAgent`, `list`, `register`, `update`, `refresh`, `waitForPending`, `getProgress`, `readOutput`, `getCurrentPromotable`, `promoteToBackground`, `promoteCurrentToBackground`, `cancel`, `remove`, `sendMessage` |
| session | `session.skills` | client → CLI | 8 | 3 | `list`, `getDefinitions`, `getInvoked`, `enable`, `disable`, `reload`, `getDiagnostics`, `ensureLoaded` |
| session | `session.skillsSource` | client → CLI | 0 | 1 | — |
| session | `session.diagnostics` | client → CLI | 2 | 1 | `configure`, `read` |
| session | `session.connectors` | client → CLI | 10 | 2 | `getCapabilities`, `getAccount`, `getStatus`, `list`, `refresh`, `connect`, `reconnect`, `continueConnection`, `disconnect`, `reconcile` |
| session | `session.managedSettings` | client → CLI | 6 | 0 | `getCurrentSnapshot`, `awaitApplied`, `awaitPublished`, `get`, `refresh`, `recheckPolicyHelper` |
| session | `session.provider` | client → CLI | 7 | 0 | `getEndpoint`, `add`, `updateProvider`, `updateModel`, `sync`, `getStatus`, `withdraw` |
| session | `session.options` | client → CLI | 1 | 0 | `update` |
| session | `session.host` | client → CLI | 0 | 2 | — |
| session | `session.lsp` | client → CLI | 6 | 0 | `initialize`, `list`, `start`, `stop`, `diagnose`, `set` |
| session | `session.tools` | client → CLI | 12 | 0 | `execute`, `getBuiltinDescriptors`, `getBuiltinAgentFlagOverrides`, `taskCompleteEventData`, `handlePendingToolCall`, `reportProgress`, `listPendingRequests`, `initializeAndValidate`, `getCurrentMetadata`, `set`, `getSubagentSettings`, `updateSubagentSettings` |
| session | `session.memory` | client → CLI | 1 | 0 | `importRecord` |
| session | `session.commands` | client → CLI | 6 | 2 | `list`, `invoke`, `handlePendingCommand`, `execute`, `enqueue`, `respondToQueuedCommand` |
| session | `session.telemetry` | client → CLI | 3 | 0 | `getEngagementId`, `reload`, `setFeatureOverrides` |
| session | `session.ui` | client → CLI | 11 | 3 | `snapshot`, `ephemeralQuery`, `elicitation`, `handlePendingElicitation`, `handlePendingUserInput`, `handlePendingSampling`, `handlePendingAutoModeSwitch`, `handlePendingSessionLimitsExhausted`, `handlePendingExitPlanMode`, `registerDirectAutoModeSwitchHandler`, `unregisterDirectAutoModeSwitchHandler` |
| session | `session.permissions` | client → CLI | 29 | 1 | `configure`, `handlePendingPermissionRequest`, `pendingRequests`, `setApproveAll`, `setMode`, `getMode`, `getCapabilities`, `modifyRules`, `getAllowAll`, `managedReviewRequired`, `getRequired`, `setRequired`, `resetSessionApprovals`, `clearResumeEscalation`, `notifyPromptShown`, `notifyPendingPromptShown`, `additionalDirectories.list`, `paths.list`, `paths.add`, `paths.updatePrimary`, `paths.isPathWithinAllowedDirectories`, `paths.isPathWithinWorkspace`, `locations.resolve`, `locations.apply`, `locations.addToolApproval`, `folderTrust.isTrusted`, `folderTrust.addSessionTrusted`, `folderTrust.addTrusted`, `urls.setUnrestrictedMode` |
| session | `session.metadata` | client → CLI | 12 | 0 | `getWorkingDirectoryContext`, `snapshot`, `getClientMetadata`, `updateClientMetadata`, `isProcessing`, `activity`, `contextInfo`, `getContextAttribution`, `getContextHeaviestMessages`, `recordContextChange`, `setWorkingDirectory`, `recomputeContextTokens` |
| session | `session.settings` | client → CLI | 0 | 2 | — |
| session | `session.contentExclusion` | client → CLI | 1 | 0 | `checkPaths` |
| session | `session.shell` | client → CLI | 4 | 0 | `exec`, `kill`, `executeUserRequested`, `cancelUserRequested` |
| session | `session.history` | client → CLI | 11 | 0 | `importConversation`, `compact`, `truncate`, `listRewindPoints`, `previewRewind`, `rewind`, `cancelBackgroundCompaction`, `setCompactionConfig`, `abortManualCompaction`, `summarizeForHandoff`, `clearContext` |
| session | `session.queue` | client → CLI | 12 | 8 | `pendingItems`, `moveItem`, `insertAt`, `removeAt`, `updateText`, `withdrawMessage`, `appendSteering`, `duplicateAt`, `setDrainPaused`, `sendNow`, `removeMostRecent`, `clear` |
| session | `session.usage` | client → CLI | 1 | 1 | `getMetrics` |
| session | `session.quota` | client → CLI | 3 | 0 | `get`, `refresh`, `takeWarnings` |
| session | `session.limitPrediction` | client → CLI | 1 | 0 | `predict` |
| session | `session.visibility` | client → CLI | 2 | 0 | `get`, `set` |
| session | `session.schedule` | client → CLI | 2 | 7 | `list`, `stop` |
| session | `session.cafeMetrics` | client → CLI | 0 | 2 | — |
| session | `session.mcpSource` | client → CLI | 0 | 1 | — |
| session | `session.research` | client → CLI | 0 | 1 | — |
| session | `session.github` | client → CLI | 0 | 1 | — |
| clientSession | `persistence` | CLI → client | 0 | 1 | — |
| clientSession | `remote` | CLI → client | 0 | 1 | — |
| clientSession | `skillProvider` | CLI → client | 0 | 2 | — |
| clientSession | `sessionManagement` | CLI → client | 0 | 1 | — |
| clientSession | `memoryStore` | CLI → client | 0 | 1 | — |
| clientSession | `hostPolicy` | CLI → client | 0 | 1 | — |
| clientSession | `providerToken` | CLI → client | 1 | 0 | `getToken` |
| clientSession | `workflow` | CLI → client | 2 | 0 | `execute`, `abort` |
| clientSession | `tasks` | CLI → client | 1 | 0 | `cancel` |
| clientSession | `sessionFs` | CLI → client | 16 | 0 | `readFile`, `readFileBytes`, `readFileRange`, `writeFile`, `writeFileBytes`, `appendFile`, `exists`, `stat`, `mkdir`, `readdir`, `readdirWithTypes`, `rm`, `rename`, `sqliteQuery`, `sqliteTransaction`, `sqliteExists` |
| clientSession | `canvas` | CLI → client | 3 | 0 | `open`, `close`, `action.invoke` |
| clientGlobal | `mcp` | CLI → client | 0 | 2 | — |
| clientGlobal | `embedder` | CLI → client | 0 | 7 | — |
| clientGlobal | `remoteHosts` | CLI → client | 0 | 2 | — |
| clientGlobal | `host` | CLI → client | 1 | 7 | `exited (notification)` |
| clientGlobal | `hooks` | CLI → client | 0 | 1 | — |
| clientGlobal | `extensionLaunchProvider` | CLI → client | 1 | 0 | `resolve` |
| clientGlobal | `network` | CLI → client | 3 | 0 | `resolveProxy`, `authenticateNegotiate`, `authenticateBasic` |
| clientGlobal | `llmInference` | CLI → client | 2 | 0 | `httpRequestStart`, `httpRequestChunk` |
| clientGlobal | `gitHubTelemetry` | CLI → client | 1 | 0 | `event (notification)` |
| clientGlobal | `gitHubToken` | CLI → client | 1 | 0 | `getToken` |
| clientGlobal | `entraToken` | CLI → client | 1 | 0 | `getToken` |
| clientGlobal | `uiThread` | CLI → client | 1 | 0 | `run` |
| clientGlobal | `installations` | CLI → client | 1 | 0 | `confirm` |
| clientGlobal | `runtimeHost` | CLI → client | 3 | 0 | `foregroundSessionChange`, `agentRegistryPrepareSpawn`, `agentRegistrySpawn` |
| clientGlobal | `sessionHandoff` | CLI → client | 2 | 0 | `progress (notification)`, `confirm` |
| clientGlobal | `acp` | CLI → client | 0 | 1 | — |

## Appendix B: every session event type

Generated from `app/schemas/session-events.schema.json` (185 types). "Ephemeral: always" means the schema fixes `ephemeral: true`, so the event is never persisted. "(internal)" means `visibility: internal`. At most the first six `data` fields are shown.

#### Session state and notices (75)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `session.sandbox_state_changed` | always | `incarnation`, `revision`, `config`, `configSource`, `disabledForSession`, `autoApproveBypass` … | Read-only sandbox state after a live session policy transition. |
| `session.journal_link` | no | `version`, `sessionId`, `previousFile` | Links a standalone replay head to its complete preceding numbered journal archive. |
| `session.start` | no | `maxToolTurns`, `providerRouting`, `sessionId`, `version`, `producer`, `copilotVersion` … | Session initialization metadata including context and configuration |
| `session.resume` | no | `maxToolTurns`, `providerRouting`, `resumeTime`, `eventCount`, `eventsFileSizeBytes`, `selectedModel` … | Session resume metadata including current context and event count |
| `session.remote_steerable_changed` | no | `remoteSteerable` | Notifies that the session's remote steering capability has changed |
| `session.error` | no | `originatingMessageId`, `errorType`, `errorCode`, `providerErrorCode`, `providerErrorType`, `providerErrorParam` … | Session error details for timeline display. Request-correlated completion RPC failures carry the terminal… |
| `session.idle` | always | `aborted`, `mode` | Payload indicating the session is idle with no background agents or attached shell commands in flight |
| `session.autopilot_stopped` | always | `reason`, `requestId` | The runtime has stopped continuing one Autopilot request. Attached background work may remain active; this… |
| `session.title_changed` | always | `title` | Session title change payload containing the new display title |
| `session.schedule_created` | no | `id`, `intervalMs`, `cron`, `tz`, `at`, `prompt` … | Scheduled prompt registered via /every or /after |
| `session.schedule_cancelled` | no | `id` | Scheduled prompt cancelled from the schedule manager dialog |
| `session.schedule_rearmed` | no | `id`, `nextRunAt` | Self-paced schedule re-armed for its next run |
| `session.autopilot_objective_changed` | no | `operation`, `id`, `status` | Autopilot objective state file operation details indicating what changed |
| `session.info` | no | `providerRouting`, `infoType`, `message`, `url`, `tip`, `responsesReasoning` | Informational message for timeline display with categorization |
| `session.indexed_search` | always | — | Transient indexed-search status and diagnostics from the live runtime service. Never persisted or used to… |
| `session.warning` | no | `warningType`, `message`, `originatingMessageId`, `url`, `remediation` | Warning message for timeline display with categorization |
| `session.model_change` | no | `providerRouting`, `previousModel`, `newModel`, `providerId`, `previousProviderId`, `reasoningInvalidated` … | Model change details including previous and new model identifiers |
| `session.model_deselected` | no | `previousModel`, `reason` | The model the user had explicitly selected is no longer available, because the host that published it… |
| `session.auto_tier_recommendation` | always | `recommendedAutoTier` | Live-only Auto preference recommendation from Copilot API after a successful Auto model call. |
| `session.auto_tier_switch_failed` | always | `effectiveAutoTier`, `requestedAutoTier`, `reason` | A transient Auto preference failure emitted when the runtime cannot mint or accept a usable model and… |
| `session.mode_changed` | no | `previousMode`, `newMode` | Agent mode change details including previous and new modes |
| `session.mode_notice_delivered` | no | `mode`, `content`, `instructionUpdatePersisted` | Records that a mode transition notice reached the model so cache-stable mode tools can remain offered… |
| `session.session_limits_changed` | no | `sessionLimits` | Session limits update details. Null clears the limits. |
| `session.permissions_changed` | no | `previousMode`, `mode`, `assistedApprovalModel` | Permission-mode transition details. |
| `session.plan_changed` | no | `operation` | Plan file operation details indicating what changed |
| `session.todos_changed` | always | — | Signal-only event: the agent's todos or todo_deps table was written to. No payload — clients should call… |
| `session.memory_changed` (internal) | always | — | Signal-only event: the agent successfully stored a memory (store_memory) or voted on one (vote_memory). No… |
| `session.workspace_file_changed` | no | `path`, `operation` | Workspace file change details including path and operation type |
| `session.handoff` | no | `handoffTime`, `sourceType`, `repository`, `context`, `summary`, `remoteSessionId` … | Session handoff metadata including source, context, and repository information |
| `session.truncation` | no | `tokenLimit`, `preTruncationTokensInMessages`, `preTruncationMessagesLength`, `postTruncationTokensInMessages`, `postTruncationMessagesLength`, `tokensRemovedDuringTruncation` … | Conversation truncation statistics including token counts and removed content metrics |
| `session.snapshot_rewind` | always | `upToEventId`, `eventsRemoved`, `eventIds` | Session rewind details including target event and count of removed events |
| `session.shutdown` | no | `toolUsageRequestIds`, `agentInvocationCounts`, `accountingSnapshot`, `providerModelMetrics`, `usageAccountingWatermarks`, `shutdownType` … | Session termination metrics including usage statistics, code changes, and shutdown reason |
| `session.usage_checkpoint` | no | `toolUsageRequestIds`, `agentInvocationCounts`, `totalNanoAiu`, `accountingSnapshot`, `providerModelMetrics`, `usageAccountingWatermarks` … | Durable session usage checkpoint for reconstructing aggregate accounting on resume |
| `session.quota_observation` | always | `observation` | A provider-owned quota observation, distinct from per-call usage and charge accounting. |
| `session.sensitivity_label_observation` | always | `provider`, `turnId`, `interactionId`, `requestId`, `outcome`, `label` … | A provider-reported sensitivity label observation for one model request. Each observation describes only… |
| `session.usage_record` (internal) | no | `usage`, `apiCallIdFromUsageId` | Internal durable accounting receipt; the live usage event shares its accounting identity. |
| `session.fusion_change_checkpoint` (internal) | no | `codeChanges` | Internal durable editing-tool totals after a Fusion turn, including edits from discarded phases. |
| `session.request_body_compression_disabled` (internal) | no | `encoding` | Internal durable marker that the server rejected a compressed model request body, so the session sends… |
| `session.context_changed` | no | `cwd`, `gitRoot`, `repository`, `hostType`, `repositoryHost`, `branch` … | Updated working directory and git context after the change |
| `session.usage_info` | always | `tokenLimit`, `currentTokens`, `messagesLength`, `systemTokens`, `conversationTokens`, `toolDefinitionsTokens` … | Current context window usage statistics including token and message counts |
| `session.context_cleared` | no | `initialMessage`, `messagesCleared` | Context-cleared details emitted when the conversation is cleared (the session.history.clearContext RPC, or… |
| `session.compaction_start` | no | `compactionAttemptId`, `model`, `systemTokens`, `conversationTokens`, `toolDefinitionsTokens`, `currentTokens` … | Context window breakdown at the start of LLM-powered conversation compaction |
| `session.compaction_summarized` | always | `compactionAttemptId`, `success`, `outcome`, `failureReason`, `error`, `execution` … | A background compaction's summarizer settled; its summary is not applied to the conversation yet. The… |
| `session.compaction_complete` | no | `success`, `outcome`, `outcomeReason`, `failureReason`, `compactionAttemptId`, `model` … | Conversation compaction results including success status, metrics, and optional error details |
| `session.task_complete` | no | `summary`, `success`, `outcome`, `reason`, `objectiveId`, `blockedActions` … | Task completion notification with summary from the agent |
| `session.completion_receipt` | no | `schemaVersion`, `attempt`, `sourceEventId`, `eventRange`, `stopReason`, `finalTool` … | Behavior-neutral record of structured runtime facts present when an agent completion decision is accepted. |
| `session.fusion_route_started` | always | `attemptId`, `turnKind`, `syntheticModel`, `policy` | Experimental transient signal that HydraFusion routing has started for an eligible turn. |
| `session.fusion_route_failed` | no | `attemptId`, `fusionId`, `syntheticModel`, `policy`, `reason`, `errorMessage` … | Experimental durable HydraFusion routing failure and the deterministic concrete fallback selected for the… |
| `session.fusion_resolved` | no | `fusionId`, `turnId`, `contractVersion`, `syntheticModel`, `policy`, `routeSource` … | Experimental durable validated HydraFusion route and turn policy. An empty phase plan with pattern single… |
| `session.fusion_handoff` (internal) | no | `fusionId`, `sourcePhaseId`, `targetPhaseId`, `targetModel`, `message` | Exact durable model-visible repair or revision handoff between HydraFusion phases. |
| `session.fusion_commit_started` (internal) | no | `fusionId`, `commitId`, `sourcePhaseId`, `sourceModel`, `kind`, `toolCallId` | Stable durable idempotency boundary for a HydraFusion final text or terminal commit. |
| `session.tool_outcomes_recorded` (internal) | no | `toolCalls`, `fusion` | Internal durable record of tool calls that ran without their own tool events being recorded, such as the… |
| `session.fusion_completed` | no | `fusionId`, `commitId`, `turnId`, `syntheticModel`, `pattern`, `outcome` … | Experimental durable aggregate outcome of a HydraFusion turn. Phase-free Single reports completed, failed,… |
| `session.permission_recovery` | no | `episodeId`, `ownerSessionId`, `ownerAgentId`, `status`, `onBlocked`, `reason` … | Authoritative snapshot of an Autopilot permission-recovery episode |
| `session.tool_baseline` (internal) | no | `model`, `surface`, `tools`, `withDefinitions`, `baselineId`, `updateServers` … | The order in which the last request sent its top-level tool definitions, recorded when it changes so a… |
| `session.tool_update` (internal) | no | `baselineId`, `blocks` | Exact provider-native tool updates admitted at this position in model history. Definitions are… |
| `session.binary_asset` | no | `assetId`, `type`, `mimeType`, `byteLength`, `data`, `description` … | Canonical bytes for a content-addressed binary asset shared by reference across events |
| `session.permission_grants_recorded` (internal) | no | `reset`, `urlsRevoked`, `removedApprovals`, `approvals`, `denials`, `mcpApprovals` … | Internal durable record of one change to the grants that answers to permission prompts made for the rest… |
| `session.custom_notification` | always | `source`, `name`, `version`, `subject`, `payload` | Opaque custom notification data. Consumers may branch on source and name, but payload semantics are… |
| `session.auto_mode_resolved` | no | `chosenModel`, `autoTier`, `reasoningBucket`, `categoryScores`, `predictedLabel`, `confidence` … | Auto or Fusion Single resolution: the concrete model the session settled on, with an optional explanation.… |
| `session.managed_plugin_progress` | always | `phase`, `pluginSpecs` | Experimental transient presentation-neutral progress for organization-required plugin preparation. Clients… |
| `session.managed_settings_resolved` | always | `permissionsContext`, `source`, `serverManaged`, `deviceManaged`, `clientManaged`, `policyHelperManaged` … | Effective enterprise managed settings applied to the session and their contributing channels. Emitted… |
| `session.managed_settings_enforced` | always | `action`, `escalation`, `setting`, `failClosed`, `message` | Runtime enforcement of enterprise managed settings: fires when the session blocks or caps a runtime action… |
| `session.tools_updated` | always | `model` | Payload of session.tools_updated identifying the model whose resolved tools were updated. |
| `session.background_tasks_changed` | always | — | Empty payload for session.background_tasks_changed, indicating background task state changed. |
| `session.skills_loaded` | always | `skills`, `warnings`, `errors` | Payload of session.skills_loaded listing resolved skill metadata. |
| `session.custom_agents_updated` | always | `agents`, `warnings`, `errors` | Payload of session.custom_agents_updated with loaded custom agents plus non-fatal warnings and fatal errors. |
| `session.extensions_loaded` | always | `extensions` | Payload of session.extensions_loaded listing discovered extensions and their statuses. |
| `session.canvas.opened` | always | `instanceId`, `extensionId`, `extensionName`, `canvasId`, `icon`, `title` … | Payload of session.canvas.opened with canvas instance and provider IDs plus optional icon, title, status,… |
| `session.canvas.registry_changed` | always | `canvases` | Payload of session.canvas.registry_changed listing the canvas declarations currently available. |
| `session.canvas.closed` | always | `instanceId`, `extensionId`, `canvasId` | Payload of session.canvas.closed with the closed canvas instance ID, provider ID, and canvas ID. |
| `session.canvas.unavailable` | always | `instanceId`, `extensionId`, `canvasId` | Transient signal that an open canvas instance's provider has dropped (for example the extension is… |
| `session.canvas.recorded` | no | `instanceId`, `extensionId`, `canvasId`, `title`, `input` | Durable record that a canvas instance is open, used to restore open canvases on cold session resume.… |
| `session.canvas.removed` | no | `instanceId`, `extensionId`, `canvasId` | Durable record that a canvas instance was closed, superseding a prior instance_recorded during resume replay. |
| `session.extensions.attachments_pushed` | always | `attachments` | Payload of session.extensions.attachments_pushed with extension-contributed attachments for the next send. |

#### Other (IDE, system, instructions) (8)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `ide.connection_changed` | always | `connectedIde`, `retainedIde`, `selection` | Live IDE state. This state never restores a connection from session history. |
| `ide.selection_changed` | always | `selection` | A validated selection from the live IDE, or an explicit clear. |
| `ide.add_file_reference` | always | `reference` | An IDE request to attach a file or selection to the composer. |
| `ide.elicitation_complete` | always | `elicitationId` | An IDE elicitation completion notification. |
| `system.message` | no | `content`, `contentBlocks`, `interactionId`, `role`, `name`, `metadata` | System/developer instruction content with role and optional template metadata |
| `instruction.update` | no | `content`, `authority`, `lifetime`, `boundary`, `fallback`, `name` … | An authoritative developer-instruction update. Event order defines instruction order. Persistent updates… |
| `instruction.update_delivery` (internal) | no | `deliveryId`, `firstUpdateEventId`, `latestUpdateEventId`, `updateCount`, `requestGeneration`, `outcome` … | No longer emitted. Older session logs may still contain this internal content-free receipt for the first… |
| `system.notification` | no | `content`, `kind`, `causalDependencies`, `responsesReasoning` | System-generated notification for runtime events like background task completion |

#### Turn, assistant and model (29)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `user.message` | no | `causalDependencies`, `content`, `responsesReasoning`, `messageId`, `clientTurnId`, `transformedContent` … | Payload of user.message with displayed and model-transformed content, attachments, source/delivery… |
| `pending_messages.modified` | always | — | Empty payload; the event signals that the pending message queue has changed |
| `assistant.turn_start` | no | `toolTurnBudget`, `turnId`, `model`, `interactionId`, `parentToolCallId`, `agentMode` | Turn initialization metadata including identifier and interaction tracking |
| `assistant.turn_retry` (internal) | always | `turnId`, `model`, `reason` | Metadata for an additional model inference attempt within an existing assistant turn |
| `agent.interrupted` (internal) | always | `activity`, `elapsedMs`, `turn`, `model`, `apiEndpoint`, `transport` … | Metadata for work the user interrupted while the agent was running |
| `assistant.intent` | always | `intent` | Agent intent description for current activity or plan |
| `assistant.fusion_phase_started` | always | `fusionId`, `phaseId`, `phaseKind`, `pattern`, `role`, `conversationScope` … | Experimental transient HydraFusion phase/model/role signal. |
| `assistant.fusion_phase_activity` | always | `fusionId`, `phaseId`, `phaseKind`, `pattern`, `role`, `conversationScope` … | Experimental content-safe activity signal for a running HydraFusion phase. |
| `assistant.fusion_phase_completed` | no | `fusionId`, `phaseId`, `phaseKind`, `role`, `conversationScope`, `model` … | Experimental durable HydraFusion phase output and lossless replay checkpoint. |
| `assistant.fusion_phase_failed` | no | `fusionId`, `phaseId`, `phaseKind`, `role`, `conversationScope`, `model` … | Experimental durable typed HydraFusion phase failure and degradation transition. |
| `assistant.server_tool_progress` | always | `outputIndex`, `kind`, `status` | Live progress signal for a provider-hosted server tool (e.g. hosted web search) while it runs, before the… |
| `assistant.reasoning` | no | `reasoningId`, `content`, `rte`, `turnId`, `apiCallId`, `model` … | Assistant reasoning content for timeline display with complete thinking text |
| `assistant.reasoning_delta` | always | `reasoningId`, `deltaContent`, `fusion` | Streaming reasoning delta for incremental extended thinking updates |
| `assistant.tool_call_delta` | always | `toolCallId`, `toolName`, `toolType`, `inputDelta`, `fusion` | Streaming tool-call input delta for incremental tool-call updates |
| `assistant.streaming_delta` | always | `totalResponseSizeBytes` | Streaming response progress with cumulative byte count |
| `assistant.message` | no | `messageId`, `originatingMessageId`, `model`, `providerId`, `content`, `toolRequests` … | Assistant response containing text content, optional tool requests, and interaction metadata |
| `assistant.message_start` | always | `messageId`, `phase`, `fusion` | Streaming assistant message start metadata |
| `assistant.message_delta` | always | `messageId`, `deltaContent`, `fusion` | Streaming assistant message delta for incremental response updates |
| `assistant.turn_end` | no | `turnId`, `model`, `parentToolCallId` | Turn completion metadata including the turn identifier |
| `assistant.idle` | always | `aborted` | Payload emitted whenever the main agent's processing loop goes idle, including while related background… |
| `assistant.usage` | always | `aiCreditsStatus`, `model`, `provider`, `modelDisplayName`, `accounting`, `inputTokens` … | LLM API call usage metrics including tokens, costs, quotas, and billing information |
| `prompt_cache_break` (internal) | always | `primaryReason`, `contributingReasons`, `beforeRequest`, `afterRequest`, `survivedTokens`, `frontierTokens` … | A detected loss of a previously cached prompt prefix |
| `prompt_cache_prefix_change` (internal) | always | `model`, `requestId`, `declared`, `reasons`, `changes`, `undeclaredCount` … | Content-free comparison of consecutive logical request prefixes before transport. |
| `prompt_cache_tool_update` (internal) | always | `admittedBytes`, `additionalBytes`, `budgetRebase`, `rebase` | Admission outcome for a newly prepared tool update, not its later replay. |
| `model.call_failure` | always | `model`, `parentToolCallId`, `initiator`, `apiCallId`, `providerCallId`, `serviceRequestId` … | Failed LLM API call metadata for telemetry |
| `model.call_final_result` (internal) | always | `model`, `isByok`, `result` | Internal telemetry result for one logical model operation after all orchestrator-owned retries settle |
| `model.call_finished` | always | `turnId`, `interactionId`, `dispatchDurationMs`, `outcome`, `containsBuiltInFileEditRequest`, `editClassifierVersion` | Final lifecycle outcome for one logical model dispatch. A logical dispatch may include internal reconnect… |
| `model.call_start` (internal) | always | `turnId`, `model`, `previousResponseId`, `fusion`, `parentToolCallId` | Model API dispatch metadata for internal telemetry |
| `abort` | no | `reason` | Turn abort information including the reason for termination |

#### Tools, skills, hooks, subagents, commands (33)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `tool.user_requested` | no | `toolCallId`, `toolName`, `arguments` | User-initiated tool invocation request with tool name and arguments |
| `tool.execution_start` | no | `programToolCallId`, `toolCallId`, `toolName`, `toolTitle`, `readOnly`, `arguments` … | Tool execution startup details including MCP server information when applicable |
| `program.tool_execution_start` (internal) | no | `programToolCallId`, `toolCallId`, `toolName`, `toolTitle`, `readOnly`, `arguments` … | Tool execution startup details including MCP server information when applicable |
| `program.execution` (internal) | no | `toolCallId`, `entry` | Internal, versioned write-ahead record for a durable client-side program. Not a public notification or… |
| `program.tool_execution_complete` (internal) | no | `causalDependencies`, `programToolCallId`, `toolCallId`, `success`, `model`, `toolUsage` … | Tool execution completion results including success status, detailed output, and error information |
| `program.permission_requested` (internal) | no | `programToolCallId`, `requestId`, `permissionRequest`, `promptRequest`, `assistedApprovalAssessment`, `permissionMode` … | Permission request notification requiring client approval with request details |
| `tool.shell_output` | always | `toolCallId`, `stream`, `text`, `sequence`, `fusion` | Live, append-only shell output. Not persisted or replayed to late subscribers. Text is decoded and… |
| `tool.execution_progress` | always | `toolCallId`, `progressMessage`, `structuredContent` | Tool execution progress notification with status message |
| `tool.execution_complete` | no | `causalDependencies`, `programToolCallId`, `toolCallId`, `success`, `model`, `toolUsage` … | Tool execution completion results including success status, detailed output, and error information |
| `tool_search.activated` | no | `strategy`, `toolNames` | Persisted generic client-side tool activations restored when a session resumes. |
| `skill.invoked` | no | `name`, `invokedAtTurn`, `model`, `path`, `content`, `arguments` … | Skill invocation details including content, allowed tools, and plugin metadata |
| `skill.invoked_ref` (internal) | no | `name`, `invokedAtTurn`, `model`, `path`, `contentId`, `contentLength` … | Internal durable skill invocation receipt whose content resolves from an earlier inline skill event in the… |
| `skill.context_delivered` (internal) | no | `content`, `source`, `interactionId` | Exact skill context delivered to the model during a tool phase. This is not a user submission or another… |
| `skill.context_delivered_ref` (internal) | no | `contentId`, `prefix`, `suffix`, `source`, `interactionId` | Internal durable receipt that reconstructs exact model-visible skill context from earlier session content. |
| `sandbox.decision` (internal) | always | — | Payload of sandbox.decision, a bounded governance record of what the process sandbox was configured to do… |
| `subagent.started` | no | `toolCallId`, `agentName`, `agentDisplayName`, `agentDescription`, `model`, `taskModelSource` … | Sub-agent startup details including parent tool call and agent information |
| `subagent.configured` | no | `model`, `reasoningEffort`, `contextTier`, `multiTurn` | Resolved runtime configuration for a configured sub-agent |
| `subagent.completed` | no | `toolCallId`, `agentName`, `agentDisplayName`, `model`, `firstDispatchedModel`, `configuredModelPreference` … | Sub-agent completion details for successful execution |
| `subagent.failed` | no | `toolCallId`, `agentName`, `agentDisplayName`, `error`, `model`, `firstDispatchedModel` … | Sub-agent failure details including error message and agent information |
| `subagent.selected` | no | `agentName`, `agentDisplayName`, `tools` | Custom agent selection details including name and available tools |
| `subagent.deselected` | no | — | Empty payload; the event signals that the custom agent was deselected, returning to the default agent |
| `hook.start` | no | `hookInvocationId`, `hookType`, `input`, `parentToolCallId` | Hook invocation start details including type and input data |
| `hook.end` | no | `hookInvocationId`, `hookType`, `output`, `success`, `error`, `parentToolCallId` | Hook invocation completion details including output, success status, and error information |
| `hook.progress` | always | `message`, `temporary` | Ephemeral progress update from a running hook process |
| `external_tool.requested` | no | `hasHandler`, `requestId`, `sessionId`, `toolCallId`, `toolName`, `providerId` … | External tool invocation request for client-side tool execution |
| `external_tool.completed` | always | `requestId` | External tool completion notification signaling UI dismissal |
| `command.queued` | always | `requestId`, `command`, `scheduled` | Queued slash command dispatch request for client execution |
| `command.execute` | always | `requestId`, `command`, `commandName`, `args` | Registered command dispatch request routed to the owning client |
| `command.completed` | always | `requestId` | Queued command completion notification signaling UI dismissal |
| `commands.changed` | always | `commands` | Session command list change notification, for SDK command registration or built-in command availability;… |
| `workflow.run_updated` | always | `runId`, `revision` | Ephemeral invalidation signal for a changed workflow run. |
| `workflow.run_started` | always | `runId`, `workflowName`, `attempt` | Ephemeral signal that a workflow run attempt began executing. |
| `workflow.run_settled` | always | `runId`, `status`, `consumedSubagents`, `consumedNanoAiu`, `elapsedMs`, `failureType` | Ephemeral signal that a workflow run reached a terminal status. |

#### Requests to the host (prompts) and their completions (26)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `permission.requested` | no | `programToolCallId`, `requestId`, `permissionRequest`, `promptRequest`, `assistedApprovalAssessment`, `permissionMode` … | Permission request notification requiring client approval with request details |
| `permission.completed` | no | `requestId`, `toolCallId`, `recoveryEpisodeId`, `blocker`, `result`, `decisionSource` | Permission request completion notification signaling UI dismissal |
| `permission.carriedForward` | no | `requestId`, `toolCallId`, `recordId`, `decisionSource` | Historical decode-only receipt from the retired Assisted Permissions authorization extractor. Current… |
| `permission.messageAuthorization` | no | `recordId`, `turnIndex`, `polarity`, `actionClass`, `spanStart`, `spanEnd` … | Historical decode-only claim from the retired Assisted Permissions authorization extractor. Current… |
| `permission.messageAuthorizationRead` | no | `turnIndex`, `activatesExtraction` | Historical decode-only extractor progress marker. Current runtimes do not run or resume extraction from it. |
| `permission.messageAuthorizationDegraded` | no | `turnIndex` | Historical decode-only degradation marker from the retired extractor. Current runtimes ignore it for… |
| `permission.assentDetected` | no | `requestId`, `turnIndex` | Historical decode-only contextual-assent marker. Current runtimes do not project it into the conversation… |
| `permission.contextualAuthorization` | no | `recordId`, `requestId`, `turnIndex`, `polarity`, `spanStart`, `spanEnd` | Historical decode-only contextual authorization claim. Current runtimes preserve the payload but do not… |
| `user_input.requested` | always | `requestId`, `question`, `choices`, `allowFreeform`, `toolCallId`, `imageAttachmentConstraints` | User input request notification with question and optional predefined choices |
| `user_input.completed` | always | `requestId`, `answer`, `wasFreeform`, `attachments` | User input request completion with the user's response |
| `elicitation.requested` | always | `requestId`, `toolCallId`, `elicitationSource`, `elicitationSourceDisplayName`, `message`, `mode` … | Elicitation request; may be form-based (structured input) or URL-based (browser redirect) |
| `elicitation.completed` | always | `requestId`, `action`, `content`, `_meta` | Elicitation request completion with the user's response |
| `sampling.requested` | always | `requestId`, `serverName`, `serverDisplayName`, `mcpRequestId` | Sampling request from an MCP server; contains the server name and a requestId for correlation |
| `sampling.completed` | always | `requestId` | Sampling request completion notification signaling UI dismissal |
| `ui.ephemeral_query` | always | `requestId`, `phase`, `chunk`, `answer`, `error` | Ordered output and terminal state for a transient query that does not modify conversation history. |
| `auto_mode_switch.requested` | always | `requestId`, `errorCode`, `retryAfterSeconds` | Auto mode switch request notification requiring user approval |
| `auto_mode_switch.completed` | always | `requestId`, `response` | Auto mode switch completion notification |
| `auto_mode_recovery_consent.requested` | always | `requestId`, `originalModel`, `allowAlways`, `interactionId`, `originatingMessageId`, `errorCode` … | Recovery consent for a still-active request. Respond using session.ui.handlePendingAutoModeSwitch. The… |
| `auto_mode_recovery_consent.completed` | always | `requestId`, `reason`, `response` | Recovery consent offer closed; clients must dismiss its UI. Completion does not imply consent or recovery… |
| `auto_mode_recovery.outcome` | always | `requestId`, `errorCode`, `originalModel`, `status`, `autoModeRecoveryAdmitted` | Authoritative final outcome of an active-request Auto recovery episode, not a retry-start notification or… |
| `session_limits_exhausted.requested` | always | `requestId`, `usedAiCredits`, `maxAiCredits` | Session limit exhaustion notification requiring user action. |
| `session_limits_exhausted.completed` | always | `requestId`, `response` | Session limit exhaustion prompt completion notification. |
| `capabilities.changed` | always | `ui` | Session capability change notification |
| `exit_plan_mode.requested` | always | `requestId`, `summary`, `planContent`, `actions`, `recommendedAction`, `model` | Plan approval request with plan content and available user actions |
| `exit_plan_mode.completed` | always | `requestId`, `approved`, `selectedAction`, `autoApproveEdits`, `feedback` | Plan mode exit completion with the user's approval decision and optional feedback |
| `human_response.recorded` | no | `requestId`, `toolCallId`, `actor`, `response` | Durable request-correlated evidence for a typed response to a runtime-owned question or plan review. |

#### MCP (14)

| Event `type` | Ephemeral | Key `data` fields | Schema description (shortened) |
| --- | --- | --- | --- |
| `mcp.oauth_required` | always | `requestId`, `serverName`, `serverUrl`, `staticClientConfig`, `wwwAuthenticateParams`, `httpResponse` … | OAuth authentication request for an MCP server |
| `mcp.oauth_completed` | always | `requestId`, `outcome` | MCP OAuth request completion notification |
| `mcp.oauth_recovery_completed` | no | `requestId`, `serverName`, `outcome` | Terminal outcome of a runtime-owned MCP OAuth recovery accepted through a runtimeRefresh handoff |
| `mcp.headers_refresh_required` | always | `requestId`, `serverName`, `serverUrl`, `reason` | Dynamic headers refresh request for a remote MCP server |
| `mcp.headers_refresh_completed` | always | `requestId`, `outcome` | MCP headers refresh request completion notification |
| `session.mcp_servers_loaded` | always | `servers` | Payload of session.mcp_servers_loaded listing MCP server status summaries. |
| `session.mcp_server_status_changed` | always | `serverName`, `status`, `error`, `errorClassification`, `configSource` | Payload of session.mcp_server_status_changed for one MCP server's status and optional failure error. |
| `session.mcp_server_tools_loaded` | always | `serverName`, `toolCount` | Payload of session.mcp_server_tools_loaded, emitted once per connection when an MCP server's tools first… |
| `session.mcp_server_removed` | always | `serverName` | Payload of session.mcp_server_removed identifying an MCP server the graph no longer runs. |
| `session.mcp_server_needs_reconnect` | always | `serverName` | Payload of session.mcp_server_needs_reconnect identifying an MCP server whose connection must be… |
| `mcp.tools.list_changed` | always | `serverName` | Payload identifying the MCP server associated with a list change. |
| `mcp.resources.list_changed` | always | `serverName` | Payload identifying the MCP server associated with a list change. |
| `mcp.prompts.list_changed` | always | `serverName` | Payload identifying the MCP server associated with a list change. |
| `mcp_app.tool_call_complete` | always | `serverName`, `toolName`, `arguments`, `success`, `durationMs`, `result` … | MCP App view called a tool on a connected MCP server (SEP-1865) |
