# OpenCode 2.6.3: transport, service, auth and ACP

> **Note added by the lead after verification.** The empty experimental log is now confirmed at run time: in every recorded server scenario `GET /api/experimental/session/{id}/log` returned only `log.synced` (`verification/runs/opencode-2.6.3/server/*/log.jsonl`). `serve --stdio` exits 0 when stdin closes (`server.json`).

1. Best transport: spawn `opencode serve --stdio --port 0` with `OPENCODE_PASSWORD` set, read one JSON line `{"url":...}`, hold stdin open as a lifetime lease, then use HTTP plus SSE.
2. Avoid attaching to the shared background service. Launching the TUI at a different version SIGTERMs and replaces it.
3. `/api/event` has no replay. The experimental log route exists, but the shipped CLI never enables event retention, so it should return only a `log.synced` marker. Recover by re-reading REST state.
4. Auth is always on: HTTP Basic, fixed username `opencode`. The server refuses to start without a password.
5. ACP (protocol 1) works and is simpler, but it wraps a private HTTP server and drops the inbox, several question forms and most administration.

Everything here is from reading source; nothing was run. Tags: **V** = Verified (read in source), **I** = Inferred. Path prefixes: `CLI/`=`packages/cli/src/`, `SRV/`=`packages/server/src/`, `CLT/`=`packages/client/src/`, `PRO/`=`packages/protocol/src/`, `COR/`=`packages/core/src/`.

## 1. Launching a private server

| Item | Finding | Evidence |
|---|---|---|
| Flags | `--hostname`, `--port` (0-65535), `--cors` (repeatable), `--service`, `--stdio`. The last two have no description | V `CLI/commands/commands.ts:634-648` |
| Exclusive | `--service and --stdio cannot be combined` | V `CLI/commands/handlers/serve.ts:9` |
| Ready line, `--stdio` | stdout, one line: `{"url":"http://127.0.0.1:PORT"}` | V `CLI/server-process.ts:228` |
| Ready line, plain/service | `server listening on <url>`. Plain mode adds `server password <pw>` only if no env password was set | V `CLI/server-process.ts:228-229` |
| When printed | After routes are built, so the API is ready | V `CLI/server-process.ts:178,228`; `SRV/process.ts:122-176` |
| Port | No `--port`: scans up from 4096. The official launcher passes `--port 0` | V `SRV/process.ts:180-187`; `CLI/services/standalone.ts:20` |
| Host default | `127.0.0.1` | V `CLI/server-process.ts:72` |
| Password | Env value, else a random 32-byte base64url. In `--stdio` a random one is **never printed**, so the host must set it | V `CLI/server-process.ts:92-97,229` |
| Env hygiene | `--stdio` deletes both password variables so tools do not inherit them. Plain `serve` does not | V `CLI/server-process.ts:87-91` |
| Shutdown, `--stdio` | Ends on stdin `end` or `close` | V `CLI/server-process.ts:253-266` |
| Shutdown, plain | Runs forever (`Effect.never`); only signals stop it | V `CLI/server-process.ts:234` |
| Signals | SIGINT exits 130, SIGTERM 143. A second signal exits 1 at once | V `CLI/index.ts:122-126,193`; `CLI/shutdown-deadline.ts:35-39` |
| Stuck teardown | After a signal: 10 s deadline plus 1.5 s log flush, then exit 1 | V `CLT/service.ts:38,41`; `CLI/shutdown-deadline.ts:22-34` |
| Stdin EOF | The deadline is armed only by signals, so EOF teardown is unbounded. Follow with SIGTERM, then SIGKILL | V arming, `CLI/shutdown-deadline.ts:35-42`; consequence I |
| Official launcher | `killSignal: "SIGTERM"`, `forceKillAfter: "3 seconds"` | V `CLI/services/standalone.ts:30-31` |
| Dies with parent? | `--stdio`: yes, the OS closes the pipe; a test SIGKILLs the owner. Plain and `--service`: no | V `CLI/services/standalone.ts:26-28`; `packages/cli/test/standalone.test.ts:6-29` |
| Server logs | On stderr only when `OPENCODE_PRINT_LOGS=1` | V `packages/util/src/observability/logging.ts:160` |

`--standalone` is a client-side global flag ("Run with a private server instead of the background service"), not a server mode; it uses the `--stdio` spawn above (V `CLI/commands/commands.ts:15-20`, `CLI/services/server-connection.ts:51-52`). Keep draining stdout after readiness (V `CLI/services/standalone.ts:41`).

## 2. Background service

| Item | Finding | Evidence |
|---|---|---|
| Registration | `${XDG_STATE_HOME:-~/.local/state}/opencode/service.json`, mode 0600, holding `id, version, url, pid, password` | V `CLT/service-probe.ts:43-45`; `CLI/services/service-registration.ts:25-41` |
| Channel name | `latest/dev/beta/next` share `service.json`; others use `service-<channel>.json` | V `CLI/services/service-config.ts:51-54` |
| Settings | Same filename in the config directory: `disabled, remote, hostname, port, password, cors, env` | V `CLI/services/service-config.ts:16-29,145` |
| Default port | `0xc0de` (49374); Windows `0x70de` (28894) | V `CLI/services/service-config.ts:69-83` |
| Election | Binding the port, then atomically renaming the registration file. A loser that finds a compatible incumbent returns without starting; otherwise it retries for 15 s, then fails with "already in use". I saw no lock file in `CLI/server-process.ts` or `CLI/services/service-registration.ts` (both read in full) | V `CLI/server-process.ts:74-78,178-205` |
| Self-eviction | Re-reads the file every 5 s; shuts down if missing or not its own | V `CLI/services/service-registration.ts:48-75` |
| Readiness | Registers before boot finishes. `/api/info` returns 503 while starting, 500 if boot failed; a failed service stays alive | V `SRV/process.ts:103-109,161-173,265-279` |
| Ensure | Polls every 25 ms for up to 120 s, spawning a detached `opencode serve --service`. Three consecutive 2 s timeouts kill the owner | V `CLT/service-timing.ts:19-28`; `CLT/effect/service.ts:75-88`; `CLT/service-contender.ts:29-34` |
| Idle shutdown | None found for the server. Search: `idle.?(shutdown\|exit\|timeout)`, `shutdown.?when.?idle`, `no clients` over cli/server/client/core. Only per-directory services expire (60 min default) | V `COR/location-activity.ts:30` |
| `service get password` | Prints the configured password, **creating and saving one** if absent. Bare `service get` omits it | V `CLI/services/service-config.ts:235-244,266-290` |
| `service set` / `unset` | Stops the running service for every key except `disabled=false` and `unset disabled` | V `CLI/services/service-config.ts:301-412` |

**Version mismatch.** It depends on the client:

| Client | Behaviour | Evidence |
|---|---|---|
| TUI (default command), `mini` | `mismatch: "replace"`: SIGTERM, wait up to 11.5 s, SIGKILL, respawn | V `CLI/commands/handlers/default.ts:52`, `mini.ts:14`; `CLT/service-probe.ts:22-24`; `CLT/effect/service.ts:181-196` |
| Other commands via `ServerConnection.resolve` | `"ignore"`: reuse any version | V `CLI/services/server-connection.ts:55-56,91` |
| `run` | Uses a running service of any version, otherwise a private server; never leaves one running | V `CLI/commands/handlers/run.ts:9-10` |
| `--server <url>` | Warns on stderr and continues | V `CLI/services/server-connection.ts:45-48` |
| `@opencode/client` `ensure({version})` | Replaces when a version is given and unmet | V `CLT/service-probe.ts:22-24` |

So a host attached to the shared service can be cut off when the user updates and opens the TUI (I). A host that calls `ensure` with a version can likewise kill the user's service (V).

**Shared database hazard.** Private and managed servers use the same `opencode.db` unless `OPENCODE_DB` is set; `:memory:` is accepted (V `CLI/database-path.ts`). Turns write a durable claim, and graceful shutdown preserves it (V `COR/session/execution.ts:100-106,220`). When the managed service boots, it resumes every claimed session not active *in its own process* (V `SRV/process.ts:133-135`; `COR/session/execution/restart.ts:1145,1165-1167`). The code comments that the sweep "assumes every orphaned claim's owner is dead" (V same file:106). Therefore (I):
- closing a private server mid-turn can cause the user's service to resume that turn later;
- a service booting while a private server is mid-turn could run the turn twice.

Interrupt and wait for idle before closing, or isolate with `OPENCODE_DB`. Scheduled automations also run from any server process, under a leader lease (V `SRV/process.ts:136-137`; `COR/automation.ts:160,1038`).

## 3. Auth

| Item | Finding | Evidence |
|---|---|---|
| Header | `Authorization: Basic base64(opencode:<password>)` | V `SRV/middleware/authorization.ts:56-62`; `CLT/service-probe.ts:97-101` |
| Query alternative | `?auth_token=<base64 user:pass>`; takes priority over the header | V `SRV/middleware/authorization.ts:20,57-58` |
| Env | `OPENCODE_PASSWORD`, legacy `OPENCODE_SERVER_PASSWORD`. `OPENCODE_SERVER_USERNAME` "is no longer supported" | V `CLI/env.ts:10-13`; `services/site/src/docs/content/migrate-v1.mdx:622-623` |
| Unsecured server | Not possible through the CLI: `Missing server password`. Searching `unsecured` over packages and current docs found no warning | V `SRV/process.ts:62-63` |
| Needs auth | `/api/*` including `/api/info`, and `/openapi.json` | V `SRV/process.ts:228-248` |
| No password needed | Web UI assets (any path outside `/api`, `/auth/`, `/openapi.json`); `/auth/connect/:code`; ticketed PTY, MCP-client and machine-file URLs; browser-tunnel and machine-link upgrades | V `CLI/services/web-ui.ts:25-41`; `SRV/process.ts:232-246`; `SRV/middleware/authorization.ts:106-137` |
| CORS | Allows `http://localhost:*`, `http://127.0.0.1:*`, `oc://renderer`, Tauri origins, `*.opencode.ai`, plus `--cors` | V `SRV/cors.ts:3-20` |
| Cross-site | Browser `Sec-Fetch-Site` cross/same-site API calls from disallowed origins get 403. Native clients pass | V `SRV/request-site.ts:15-24` |
| Pairing | `POST /api/pair` returns a single-use code (5 min). `GET /auth/connect/:code` returns `{token}`, usable as the password. The signing format has no enforced expiry; changing the password revokes tokens | V `SRV/pairing.ts:7,22-31`; `SRV/handlers/server.ts:37-57`; `SRV/auth.ts:43-65` |

## 4. SSE

| Item | Finding | Evidence |
|---|---|---|
| Route | `GET /api/event`, optional `types` filter. Covers all directories in that process | V `PRO/groups/event.ts:69-77` |
| Frame | `data: <json>\n\n` only; no `event:`, `id:` or `retry:` | V `SRV/event-feed.ts:43-45` |
| First event | `{"id","type":"server.connected","data":{"stream":"<uuid>"}}` | V `SRV/handlers/event.ts:18-23` |
| Heartbeat | Comment `: heartbeat` every 15 s | V `SRV/handlers/event.ts:28` |
| Overflow | 4096 queued frames per subscriber, then that stream fails. The handler sends no error frame, so the client sees the body end or break | V `SRV/event-feed.ts:8,66-70`; client view I |
| Encoding failure | One unencodable event fails **every** subscriber | V `SRV/event-feed.ts:59-64,81-87` |
| Contract | "Volatile by contract ... events during disconnection are missed" | V `PRO/groups/event.ts:77` |

**Log route.** `GET /api/experimental/session/:id/log?after=<seq>&follow=true` is documented to replay durable events, emit `log.synced`, then follow (V `PRO/groups/session.ts:826-846`; `COR/bus.ts:856-899`). However, event rows are written only when `persist` is true, and the default is false (V `COR/bus.ts:247,409,445,609,658`). The CLI passes no `events` option (V `CLI/server-process.ts:102-152`). Only the Workers build sets it (V `SRV/workerd.ts:164`; search `persist: (true|false)`, `events: \{` in cli/server/sdk/core). So on a stock binary it should yield only `log.synced`, even with `follow=true` (I; confirm by recording). Token deltas are ephemeral and would never be in it anyway (V `packages/schema/src/session-event.ts:421,460`).

| Client | Gap recovery | Evidence |
|---|---|---|
| Promise client | No retry; the stream ends or throws. One upstream is shared, with a 4096-event cap per subscriber and a 16 MiB event cap | V `CLT/shared-events.ts:33,113-116`; `CLT/promise/generated/client.ts:439,504-560` |
| TUI | 2 s connect timeout, 45 s silence watchdog, 1 s delay, re-ensures the managed service. Cached reads are invalidated on disconnect and re-read on `server.connected` | V `CLT/solid/connection.ts:33-36,149-184`; `CLT/solid/data.ts:851-900,2591-2594` |
| Mini | Subscribe, buffer live events, hydrate over REST, apply the buffer; retry after 250 ms | V `packages/tui/src/mini/stream-v2.transport.ts:1547-1612` |
| `run` | Fails: `Event stream disconnected during prompt execution` | V `CLI/run/noninteractive.ts:149-151` |
| VS Code | Has no stream | V section 9 |

Copy the Mini pattern. Durable events also carry `durable.{aggregateID,seq}`, which helps ordering and de-duplication (V `CLT/solid/connection.ts:129-134`).

## 5. Location routing

- Precedence: query `location[directory]`, then header `x-opencode-directory` (URI-encoded), then the server's cwd (V `SRV/location.ts:73-86`).
- `serve --service` changes cwd to the home directory, so omitting a location there means home (V `CLI/server-process.ts:63-66`).
- There is no public workspace selector: `workspaceID` is omitted from public types and `requestRef` reads only a directory (V `packages/schema/src/location.ts:14-16`).
- The committed OpenAPI file declares the `location` query on 76 of 217 operations: agent, plugin, model, provider, integration, MCP, form list, permission request list, fs, command, skill, rpc, pty, artifacts, shell, reference, vcs, websearch, usage, flag, config, location (V `packages/protocol/openapi.json`, counted by script).
- `/api/session/:sessionID/...` routes use the session's stored location. `session.create` takes `location` in the body; `session.list` filters by `directory` (V `SRV/middleware/session-location.ts:22-27`; `PRO/groups/session.ts:208`).
- Exception: forms with `sessionID` `global` (some MCP elicitations) need the directory header or query (V `SRV/middleware/form-location.ts:27-33`).

## 6. Errors

| Source | Status | Body | Evidence |
|---|---|---|---|
| Declared errors (43 classes) | 400, 401, 403, 404, 409, 422, 500, 501, 502, 503 | `{"_tag":"SessionNotFoundError","message":...,<fields>}` | V `PRO/errors.ts` |
| Schema rejection | 400 | `InvalidRequestError` with `kind` | V `SRV/middleware/schema-error.ts:44-46` |
| Unexpected failure | 500 | `UnknownError` with `ref` matching the server log | V `SRV/middleware/defect-response.ts:18-31` |
| Starting / stopping | 503, `retry-after: 1` | `{"code":"service_starting"}` or `service_stopping`; **no `_tag`** | V `SRV/process.ts:291-294` |
| Boot failed | 503 | `{"code":"service_failed","message","action"}` | V `SRV/process.ts:282-290` |
| Unknown route | 404 | Empty | V `CLI/services/web-ui.ts:35` |

Handle bodies with `_tag`, with `code`, and with nothing.

## 7. Packages and versioning

| Package | Role | Evidence |
|---|---|---|
| `@opencode/client` 2.6.3 | Network client. Exports Promise, Effect, Solid and `/service` lifecycle helpers | V `packages/client/package.json` |
| `@opencode/sdk` 2.6.3 | **In-process** host: "opening no listener and adding no network hop" | V `packages/sdk/README.md` |
| `@opencode-ai/sdk` 1.x | Referenced only in V1 docs (and one translator prompt); not in this release's publish list. V1 integrations "must migrate" | V `.github/release/publish-npm.sh:10-16`; `migrate-v1.mdx:612-616` |

- **Publishing:** the release script publishes `client`, `sdk`, `protocol`, `schema`, `server` and others at the CLI's version (V `.github/release/publish-npm.sh:10-16,68`). The client README still says "Private generation target", which contradicts `publishConfig.access: public` and the migration guide (V).
- **Stability:** routes under `/api/experimental` "may change without compatibility guarantees" and change without aliases. SDK breaks keep deprecated aliases until the next minor (V `AGENTS.md`, "Experimental API").
- **Spec metadata:** OpenAPI still says `version: "0.0.1"` and "Experimental HttpApi surface", so do not gate on it (V `PRO/api.ts:205-207`).
- **Handshake:** no protocol number was seen in `/api/info`, which returns `version, pid, hostname, urls, paths, capabilities.persistentPty` (V `PRO/groups/server.ts:5-21`). Gate on `version`.
- **Go:** no `go.mod` in the tree (`find -name go.mod`). Generate from `packages/protocol/openapi.json` or the authenticated `/openapi.json`; hand-write SSE.

## 8. ACP

`opencode acp` speaks NDJSON JSON-RPC on stdio using `@agentclientprotocol/sdk` 1.6.0. It starts its own private HTTP server, so a user TUI on the shared service gets no live events from it (V `CLI/commands/handlers/acp.ts:25,35`; `packages/cli/package.json:29`; isolation I). It exits 0 when the connection closes, or 1 if the server dies or a message is too large (V `acp.ts:36-56`).

| Area | Finding | Evidence |
|---|---|---|
| Version | `protocolVersion: 1` | V `CLI/acp/service.ts:144` |
| Requests | `initialize`, `authenticate`, `session/{new,load,list,delete,resume,close,fork,set_config_option,set_mode,prompt}` | V `CLI/acp/agent.ts:68-115` |
| Other | Notification `session/cancel`; extension request `_session/steering` | V `CLI/acp/agent.ts:116-127` |
| Capabilities | `loadSession`; MCP http yes, sse no; prompt image and embedded context; session additionalDirectories, close, delete, fork, list, resume | V `CLI/acp/service.ts:145-151` |
| Config options | `model`, `effort` (if the model has variants), `mode` (agents) | V `CLI/acp/config-option.ts:25-70` |
| Permissions | `once`, `always` (only when savable), `reject`. Anything else counts as reject; no rejection message is sent | V `CLI/acp/permission.ts:39-43,65-76` |
| Questions | Sent as form elicitation only if the client supports it and the form is `question` or `websearch.provider` | V `CLI/acp/elicitation.ts:19-22,50-66` |
| Refused forms | Conditional, external or credential-like fields, and some custom answers. These are **auto-cancelled**; for questions the model is told to continue without an answer | V `CLI/acp/elicitation.ts:35-36,53-60,69-73` |
| `_meta` | `opencode/retry`, `opencode/goal`, `opencode/compaction`, `opencode/child-session`, opt-in `opencode/child-session-updates` with notification `opencode/session/child_update` | V `CLI/acp/{translate,sessions,compaction,child,capabilities}.ts` |
| Stream loss | A lost event stream fails the prompt with `OpenCode server is unavailable` | V `CLI/acp/turn.ts:121-126`; `error.ts:131-132` |

Lost compared with HTTP: inbox and queue control (steering is injected directly), REST resync, saved permissions, provider login (`authenticate` only returns `{}`), revert, vcs, pty and job APIs, and rejection feedback (I, from the method list above). An unprompted session is deleted on `session/close` (V `CLI/acp/service.ts:116-127,249-253`).

## 9. VS Code extension

It is a terminal launcher with no protocol use (V `sdks/vscode/src/extension.ts`, read in full).
- Commands: `opencode.openTerminal`, `openNewTerminal`, `addFilepathToTerminal`.
- It opens a terminal with env `OPENCODE_CALLER=vscode` and types `opencode` (55-61). It inserts `@path#start-end` as text (24-39, 78-97).
- `OPENCODE_CALLER` appears nowhere else in `packages` or `sdks` `.ts`/`.tsx`/`.rs` files.

It is no model for a wrapper; the TUI and Mini clients are.

## Recommendation

Use **HTTP plus SSE over a private `serve --stdio --port 0`**. It gives the full API, a pinned version, a known password and automatic cleanup. Choose ACP only for a generic multi-agent host that accepts the losses above.

1. Generate a password; pass it as `OPENCODE_PASSWORD`; hold stdin open.
2. Parse the first stdout line; keep draining stdout.
3. Check `/api/info` `version`.
4. Subscribe to `/api/event` and wait for `server.connected` before prompting.
5. Send `location[directory]` on location-scoped calls.
6. Treat 45 s without bytes as dead. On reconnect: subscribe, buffer, re-read sessions, messages, pending permissions and forms, then apply the buffer.
7. Read SSE continuously on its own goroutine to avoid overflow.
8. To close: interrupt, wait for idle, close stdin, then SIGTERM and SIGKILL on timeouts.

| Hazard | Mitigation |
|---|---|
| TUI replaces the shared service | Use a private server |
| Interrupted turns resumed by the user's service | Interrupt first, or set `OPENCODE_DB` |
| Live events are per process | Do not expect to see the TUI's activity |
| Log route appears empty | Recover through REST |
| Experimental routes, including `session.wait`, change without aliases | Pin the CLI version |

## Not determined

- Runtime confirmation that the log route yields only `log.synced`, and whether old databases still hold event rows.
- The exact wire symptom of an SSE overflow, and whether compression applies to SSE when a client sends `Accept-Encoding`.
- **Answered later by recording: exit code 0, and the turn is resumed by the next managed service** (`…/server/shared_db_stdin_closed/`). The original question was the exit code after stdin EOF, and how a mid-turn private server behaves on EOF.
- **Answered later by recording: yes** (`verification/runs/opencode-2.6.3/server/shared_db_two_servers/`). The original question was whether double execution really occurs when a managed service boots during a private server's turn; I found no cross-process owner check in the sweep lines I read, but did not trace all of `restart.ts`.
- What is actually on npm today, including the state of `@opencode-ai/sdk` (no network used).
- The ACP message size limit, which comes from the ACP SDK.
