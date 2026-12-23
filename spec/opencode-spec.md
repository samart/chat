# OpenCode: surface and driver specification

This document specifies the surface of **OpenCode** (`opencode`, npm `@opencode/cli`) at **version 2.6.3** (released 2026-12-17) on macOS arm64, for people writing a program that drives it as a chat backend. It covers:

- how to start it, talk to it and stop it;
- the chat loop, event by event;
- permissions, questions, subagents and host-supplied tools;
- the command line, configuration and environment;
- how it maps onto the Claude Code and Copilot CLI drivers described elsewhere in this repo.

**You can build a driver from these files and the `opencode` binary alone,** without OpenCode's source or a network connection:

| File | Use it for |
| --- | --- |
| This document | What to call, when, and what to expect back |
| [opencode-api-reference.md](opencode-api-reference.md) | Exact request, response, event, error and configuration shapes |
| [opencode-driver-example](opencode-driver-example/main.go) | A small working driver in Go, standard library only |
| The binary itself | `GET /openapi.json` on a running server returns its full API description (OpenAPI 3.1, needs the password). `opencode <command> --help` works offline |

If your binary is not 2.6.3, compare its `/openapi.json` first: the reference is generated from that file, so it can be [regenerated for another version](../tools/opencode-reference.py).

It is the first OpenCode version tracked here, so there is no differential spec yet. On 2026-12-22 npm's `latest` was already 2.6.7, which has not been analyzed.

This is independent analysis, not a document from the OpenCode project. OpenCode is open source (MIT), so most statements come from reading the tagged source. Statements marked **recorded** were also seen in a live run, against a scripted mock model unless the text says otherwise. Statements marked **tried** were seen when the document was tested (see below), but those logs are not in this repo.

## Verdict and key points

**Suitable for a chat wrapper. Drive it with `opencode serve --stdio` over HTTP and server-sent events (SSE).** It is the best documented of the three harnesses in this repo: the binary serves an OpenAPI 3.1 description of all 217 operations.

It can run in several modes:

| Mode | What it is | For a driver |
| --- | --- | --- |
| `opencode serve --stdio` | A private HTTP server that lives as long as its parent keeps stdin open | **Use this** (§2) |
| `opencode serve` | The same server, standing alone | For a server you manage yourself, for example on another machine |
| `opencode serve --service` | The user's shared background server | Avoid (§2.2) |
| `opencode acp` | Agent Client Protocol over stdio | If the host already speaks ACP (§8.2) |
| `opencode run --format json` | One process per turn, JSON lines | Scripts and CI (§8.1) |
| `opencode` | The terminal UI | For people |

The points most likely to catch out a driver:

1. **The live event stream has no replay, and the "log" route doesn't provide one.** `GET /api/experimental/session/{id}/log` is documented as a durable replay, but the shipped CLI never stores the events. It returned only its end marker in every recording. After a disconnect, re-read state over HTTP (§3.5).
2. **A turn ends only at `session.execution.succeeded`, `.failed` or `.interrupted`.** `session.idle` and `session.status` are in the schema, but nothing in the source publishes them.
3. **Almost nothing asks for permission by default,** and there is no OS sandbox. Shell commands and edits run at once (recorded). A wrapper that wants approvals must set rules, and must set them on the agents: a session-wide rule weakens plan mode (recorded, §5).
4. **Rejecting a permission without a message stops the whole turn.** Rejecting with a message lets the model carry on (both recorded).
5. **Don't share the user's background service.** Opening the terminal UI at a different version kills and replaces it. Start a private server instead (§2).
6. **Don't share the user's database either.** A background service that starts while your turn is running runs that turn a second time (recorded, §2.2).
7. **Stopping a chat does not stop its subagents,** and stopping a subagent can start the parent again. Stop needs a fixed order (recorded, §3.4).
8. **The model can read the server's environment,** including keys in `OPENCODE_CONFIG_CONTENT`. Set each session's environment yourself (recorded, §5.1).
9. **Switching to an agent or model that doesn't exist reports success,** and the next turn fails (recorded, §3.9).
10. **It looks for model servers on the machine.** With no configuration it queries a local Ollama and offers OpenCode's hosted free models (from source). Restrict providers explicitly (§8.3).

## How this was measured

| Signal | Result |
| --- | --- |
| Source | `github.com/anomalyco/opencode`, tag `v2.6.3`, commit `af61279c` |
| Integrity | The GitHub darwin-arm64 zip matches the vendor's `SHA256SUMS`. The npm tarballs for `@opencode/cli`, `cli-darwin-arm64`, `client`, `protocol` and `sdk` match `dist.integrity`. The npm and GitHub binaries are byte-identical (SHA-256 `99a61f3d…`) |
| Manifest | [opencode-2.6.3.json](../verification/manifests/opencode-2.6.3.json): 217 HTTP operations, 110 public event types, 525 schemas, 76 flags, 52 subcommands, 32 config keys. Two builds give identical bytes |
| Recordings | [67 scenarios](../verification/runs/opencode-2.6.3/server/), all passing: 48 over HTTP, 12 with `run --format json`, 4 that start extra servers, 2 with a client-hosted tool and one ACP session. Two runs gave the same event sequences, apart from the number of text deltas before an interrupt |
| Real model | [7 scenarios](../verification/runs/opencode-2.6.3/live/) with `muse-glimmer-1.5:1m`, served by Ollama on the same machine, all passing (§3.8) |
| Help | [54 pages](../verification/runs/opencode-2.6.3/help/) |
| Analysts | Four source-reading reports (transport, sessions, command line, runtime), with key claims re-checked by the lead |
| Review | An independent reviewer checked the draft against the source and raised 13 points, among them wrong permission, database-sharing and configuration advice. All were checked and corrected, and the main ones were then recorded |
| Completeness test | Two agents each built half of a driver from this document, the API reference and the binary alone. All 15 tasks worked, some only after guessing. The errors and gaps they reported were checked and are corrected here |

No hosted provider was called, and only macOS arm64 was run.

The recordings are free and offline: a model on loopback, a throwaway home folder, and a sandbox profile that blocks every non-loopback connection.

## 1. Packages and versions

| Package (npm) | What it is |
| --- | --- |
| `@opencode/cli` | The CLI. Installs `opencode` and `opencode2`; the binary comes from `@opencode/cli-<os>-<arch>` |
| `@opencode/client` | TypeScript network client (Promise, Effect and Solid versions) |
| `@opencode/sdk` | Runs OpenCode **inside** a Node or Bun process, with no network hop. Not a network client |
| `@opencode/protocol`, `@opencode/schema` | API and event definitions |

- **The scope was renamed.** `opencode-ai` and `@opencode-ai/sdk` are the 1.x line and stop at 1.19.6. Installing them gets the old product.
- **There is no protocol version number.** `/api/info` returns the CLI version, and the OpenAPI file always says `0.0.1`. Check `version` at start-up and pin the CLI you tested.
- **Stability.** Routes under `/api/experimental` "may change without compatibility guarantees" (`AGENTS.md`). They are 101 of the 217 operations. This document marks each one it relies on as *experimental*.
- **For Go or another language,** generate types from `packages/protocol/openapi.json` at the matching tag, or from the running server's `/openapi.json`. Write the SSE reader by hand. The npm `@opencode/protocol` package does not include the JSON file.

## 2. Starting and stopping

### 2.1 Launch

```sh
OPENCODE_PASSWORD=<random> OPENCODE_CLIENT=<your-app> \
  opencode serve --stdio --port 0
```

| Step | Detail |
| --- | --- |
| Ready | One line on stdout: `{"url":"http://127.0.0.1:<port>"}`. Took 0.11 s (recorded). Keep draining stdout afterwards |
| Password | Set it yourself. In `--stdio` mode a generated one is never printed. The server removes the variable so tools don't inherit it |
| Auth | HTTP Basic on every `/api` call. The username is always `opencode` |
| Port | Without `--port 0` it scans upwards from 4096 |
| Lifetime | The server lives as long as its stdin is open. If the host dies, the OS closes the pipe and the server exits |
| Stop | Interrupt running sessions, wait for them to end, then close stdin. Exit code 0 (recorded). Follow with SIGTERM, then SIGKILL, if it hangs. Close any host-tool socket first (§4.1) |
| Turn cut off by the stop | No terminal event arrives, so mark every session on that server idle yourself. The stored message keeps its partial text with the error `aborted`, and the session has no `outcome` (tried) |

`--stdio` appears in `--help` with no description, but it is what OpenCode's own `--standalone` mode uses.

One server handles many sessions in many directories. Pass the directory in `location.directory` when creating a session. Other location-scoped routes take `?location[directory]=…` or an `x-opencode-directory` header (URI-encoded); without either, they use the server's working directory.

### 2.2 Why not the background service

By default the terminal UI and most subcommands share one background server per user, registered in `~/.local/state/opencode/service.json`.

- The terminal UI replaces a service of a different version: SIGTERM, up to 11.5 s, then SIGKILL. A user updating OpenCode would cut off an attached host.
- Subcommands such as `opencode models` or `opencode session list` **start** that service if it isn't running. Pass `--standalone` or `--server <url>`.

**A private server still shares the user's database** (`~/.local/share/opencode/opencode.db`) unless `OPENCODE_DB` points elsewhere.

- Sharing lets the user open a wrapper's sessions in the terminal UI. Live events don't cross between the two servers.
- **A turn can run twice** ([recorded](../verification/runs/opencode-2.6.3/server/shared_db_two_servers/timeline.jsonl)). When a background service starts, it takes over every unfinished turn in the database, without checking whether another server is still running it. In the recording, the service called the model again 0.3 s after it started, while the private server was still streaming the first reply. The first reply was then marked "Step interrupted", and a "The server restarted while you were working" note was added to the chat. Tools could run twice in the same way.
- **A turn cut off by closing stdin is resumed later** ([recorded](../verification/runs/opencode-2.6.3/server/shared_db_stdin_closed/timeline.jsonl)). The private server exits with code 0, and the next background service to start continues the turn, with nobody watching. Interrupting first avoids this case, but not the one above.

**Use a separate `OPENCODE_DB`** unless users must see the wrapper's sessions in their own terminal UI. The cost: saved sign-ins are stored in that database, so a new one has none from 2.x (it may import a 1.x `auth.json`). Sign in again against the new database, with `POST /api/credential` (§8.4).

### 2.3 Environment to set

Start from the user's environment, remove every `OPENCODE*` variable, then add:

| Variable | Value | Why |
| --- | --- | --- |
| `OPENCODE_PASSWORD` | Random, at least 24 bytes | Required. Removed before tools run |
| `OPENCODE_CLIENT` | Your app's name | Identifies the client |
| `OPENCODE_DB` | A file in your own state folder | §2.2 |
| `OPENCODE_CONFIG_DIR` | An empty folder of your own | Ignore the user's global config |
| `OPENCODE_CONFIG_CONTENT` | Your settings as JSON (§8.5) | No secrets here (§5.1) |
| `OPENCODE_DISABLE_PROJECT_CONFIG` | `1` until the user trusts the folder | §8.3 |
| `OPENCODE_DISABLE_AUTOUPDATE` | `1` | Keep the tested version |
| `OPENCODE_DISABLE_FREE_MODELS` | `1` | Hide hosted free models |
| `OPENCODE_DISABLE_MODELS_FETCH` | `1` if offline | Use the model list built into the binary |

Keep `HOME` and `PATH`: the model's shell commands need them for git, language tools and so on. Logs and file snapshots still go to `~/.local/share/opencode`; set `XDG_DATA_HOME` to move those too, but the model's commands will inherit it.

The server's working directory is only a fallback. Use your state folder, not the project.

### 2.4 HTTP conventions

- **Requests:** JSON body with `Content-Type: application/json`. HTTP Basic, user `opencode`.
- **Replies:** most wrap the result in `{"data": …}`; folder-scoped ones add `"location"`. `/api/info`, `/api/location`, `/api/config` and `…/interrupt` are not wrapped. `204` has no body.
- **Folder:** `?location%5Bdirectory%5D=<URL-encoded absolute path>`. Routes under `/api/session/{id}` use the session's own folder and don't need it.
- **Compare folders by the path the server returns.** `/tmp/x` and `/private/tmp/x` count as two folders, with separate lists, events and sessions (tried). Resolve symlinks before sending a path, then use the `location.directory` in the reply.
- **Ids** have fixed prefixes: `ses`, `msg_`, `per`, `frm_`, `evt_`, `sh_`. You may choose session and message ids yourself if they keep the prefix.
- **Paging:** lists return `cursor.next` and `cursor.previous`. Pass one back as `cursor`, without `order`. Stop at an empty page or a null cursor.

Errors (recorded in [http_errors](../verification/runs/opencode-2.6.3/server/http_errors/http.jsonl) and [bad_answers](../verification/runs/opencode-2.6.3/server/bad_answers/http.jsonl)):

| Status | Body | Meaning |
| --- | --- | --- |
| 400 | `{"_tag":"InvalidRequestError","message":"Missing key\n  at [\"text\"]","kind":"Payload"}` | Wrong request shape |
| 400 | `{"_tag":"FormInvalidAnswerError",…}` | Answer doesn't fit the form |
| 401 | `{"_tag":"UnauthorizedError",…}` | Password |
| 404 | `{"_tag":"SessionNotFoundError","sessionID":…}` and similar | No such item, or a permission that is already settled |
| 404 | `{"_tag":"LocationNotFoundError",…}` | The folder doesn't exist. **Creating a session there still returns 200;** the first prompt gets this error |
| 404 | empty | Unknown route under `/api`: probably another version. Outside `/api`, unknown paths return 200 and the web UI's HTML (tried) |
| 409 | `SessionBusyError`, `ConflictError`, `FormAlreadySettledError` | Busy, already used id, or answered elsewhere |
| 503 | `{"code":"service_starting"}` or `service_stopping`, header `retry-after: 1` | Retry |
| 503 | `{"code":"service_failed","message":…}` | Start-up failed; show the message |

### 2.5 When a folder is ready

A folder's agents, models, commands and skills load in the background the first time it is used. In the recording, a new folder listed **no agents and no models** at first and the full lists about 80 ms later ([readiness](../verification/runs/opencode-2.6.3/server/catalog/readiness.jsonl)). A driver that reads once can show an empty model picker for good.

1. Subscribe to events first.
2. Read the lists, then read a list again whenever its event arrives: `agent.updated`, `model.updated`, `provider.updated`, `command.updated`, `skill.updated`, `integration.updated`, `mcp.status.changed`. Filter on the event's `location.directory`. `credential.updated` and `credential.switched` have no location (tried): apply them to every folder.
3. Keep doing this while the folder is open. The same events report later changes, such as an edited config file or a new sign-in.

Prompts don't need this: they wait for loading by themselves.

## 3. The chat loop

### 3.1 Minimum sequence (recorded)

1. `GET /api/event` (SSE). Wait for the `server.connected` event before doing anything else.
2. `POST /api/session` with `{"location":{"directory":"/abs/path"}}`. Returns `{"data":{"id":"ses_…",…}}`. All fields are optional: `id`, `title`, `agent`, `model`, `permissions`, `metadata`, `parentID`.
3. `POST /api/session/{id}/prompt` with `{"text":"…"}`. It returns when the message is queued, not when the turn ends.
4. Render events for that `sessionID`.
5. The turn is over at `session.execution.succeeded`, `.failed` or `.interrupted`.

Creating a session or prompt with an `id` you choose makes retries safe: the same `id` returns the original item (recorded for prompts), even if the text is different. It also avoids a race, because events for a prompt can arrive before the HTTP reply that tells you its id. Use `msg_` or `ses_` plus random letters and digits.

### 3.2 Event envelope

Each frame is `data: <json>` followed by a blank line. There is no SSE `event:` or `id:` field. A `: heartbeat` comment arrives every 15 s.

```json
{"id":"evt_…","created":1797984358778,"type":"session.text.delta",
 "location":{"directory":"…"},"data":{"sessionID":"ses_…", …}}
```

- The payload is in `data`. Durable events also carry `durable: {aggregateID, seq, version}`, where `seq` orders events within one session.
- The stream covers every session in the server. Filter by `data.sessionID`; for `form.created` it is `data.form.sessionID`, and for `experimental.job.updated` it is `data.info.sessionID`.
- Of the 110 public event types, 58 are `session.*`: 47 durable and 11 live-only.

### 3.3 One turn (recorded)

Abridged. The recordings also contain `session.instructions.updated`, `session.step.first-token` and `session.step.streamed`, which a chat UI can ignore.

```
session.inbox.enqueued        the prompt is accepted
session.execution.started     busy
session.inbox.delivered       this prompt is now being worked on
session.step.started          one model call begins; gives assistantMessageID
  session.reasoning.started / .delta / .ended
  session.text.started / .delta / .ended
  session.tool.input.started  gives the tool name
  session.tool.input.ended    full arguments as raw text
  session.tool.called         parsed input
  session.tool.progress       live metadata (replaces the previous value)
  session.tool.success | .failed
session.step.ended | .failed  finish reason, tokens, cost
session.usage.updated         session totals
   … more steps while tools are being used …
session.execution.succeeded | .failed | .interrupted
```

| Rule | Why |
| --- | --- |
| Key text and reasoning by `assistantMessageID` + kind + `ordinal` | Blocks can overlap: `text.started` arrived before `reasoning.ended` (recorded) |
| Key tools by `assistantMessageID` + `id` | A tool-call id is unique only within its step |
| Keep the tool name from `tool.input.started` | Later tool events don't repeat it |
| Replace streamed text with the text in `*.ended` | The ended event is authoritative; deltas are batched |
| Don't expect tool arguments to stream | `session.tool.input.delta` is declared, but core never publishes it |
| Don't end the turn at `step.ended`, even with `finish: "stop"` | A steered or queued prompt can follow |
| On a second `step.started` with the same `assistantMessageID`, clear that message | It is a retry of a request that failed before streaming (recorded for a 429) |
| Expect a **new** `assistantMessageID` after a connection drops in mid-reply | Order: `step.failed`, `retry.scheduled` with the old id, `step.started` with a new id. The partial message stays in the history ([recorded](../verification/runs/opencode-2.6.3/server/stream_cut/events.jsonl)) |

A title is generated by a separate model call on the first prompt and arrives as `session.renamed`.

### 3.4 Prompts sent while busy

| `delivery` | Behaviour (recorded) |
| --- | --- |
| `steer` (default) | Delivered at the next step, for example after the current tool finishes |
| `queue` | Delivered after the agent finishes its current work, one item at a time |

- Both are handled inside the same execution, so **several prompts can share one terminal event**. Use `session.inbox.delivered`, whose `inboxID` is the prompt's id, to see where each one starts. It carries no text, so keep the text from your request or from `session.inbox.enqueued`.
- Pending prompts are listed at `GET /api/session/{id}/inbox`. They can be cancelled or switched between steer and queue, but their text can't be edited.
- After an interrupt, steered and queued prompts both stay in the inbox, and nothing runs. **The next prompt releases them:** the steered one goes to the model together with the new prompt, then the queued one runs ([recorded](../verification/runs/opencode-2.6.3/server/interrupt_pending/events.jsonl)). Cancel them if "stop" should mean stop.
- `DELETE …/inbox/{id}` returns 204 even if the item was already delivered (tried). Only the `session.inbox.cancelled` event proves it was cancelled.
- `POST …/interrupt?resume=true` stops the current work and continues with pending steer items; queued ones keep waiting.

**Interrupt:** `POST /api/session/{id}/interrupt` returns `{"interrupted":true}` immediately, or `false` if nothing was running. Wait for `session.execution.interrupted`. Partial text is kept (recorded).

**It stops one session only.** Subagents in the background carry on, and when one finishes, its result starts the parent again ([recorded](../verification/runs/opencode-2.6.3/server/stop_parent/events.jsonl)). Stopping the subagent also sends the parent a notice (`state="cancelled"`), and **that notice starts the parent too** if it arrives while the parent is idle or still being interrupted.

A Stop button that stops everything therefore needs this order (recorded with a [busy](../verification/runs/opencode-2.6.3/server/stop_all_busy/events.jsonl) and an [idle](../verification/runs/opencode-2.6.3/server/stop_all_idle/events.jsonl) parent):

1. Mark the chat as stopping. Until step 5 is done, interrupt any session in its tree that emits `session.execution.started`.
2. Interrupt each running subagent, deepest first, and wait for its terminal event.
3. Wait up to a second for its notice to reach the parent: `session.inbox.enqueued` with `item.payload.metadata.childID`.
4. Interrupt the parent. If it was idle, the notice has just woken it; that execution is the one to interrupt. A model request may already have been sent.
5. Read the parent's inbox and `DELETE` what is left, or it goes out with the next prompt.

`GET /api/experimental/job` lists background work. Interrupting a subagent also ends its job (tried). Cancel background shell commands with `POST /api/experimental/job/{id}/cancel` (*experimental*, from source).

### 3.5 Recovering from a dropped stream

The stream is "volatile by contract", and a reader that falls 4,096 events behind is disconnected. Like the official clients, recover by reading the state again over HTTP:

1. Reconnect and wait for `server.connected`. Buffer new events.
2. Read the inbox **first**, then messages, `GET /api/session/active`, pending permissions and pending forms. In the other order, a prompt delivered between the two reads is in neither list.
3. Apply the buffered events, with two exceptions: skip `enqueued` for items you already show, and **drop deltas received before the messages reply**. The stored text already contains them, so appending them repeats words (tried).
4. Append deltas that arrive later. `….ended` then corrects the block.

Two things to know about a message that is still streaming ([recorded](../verification/runs/opencode-2.6.3/server/read_mid_turn/http.jsonl)):

- Its `text` is current, but a `reasoning` part is empty until that block ends. Show a placeholder.
- Stored parts have no `ordinal`. Count the parts of each kind from 0: `ordinal` counts text and reasoning separately.

Treat about 45 s without any bytes as a dead connection; that is the terminal UI's own limit.

### 3.6 Reading history

`GET /api/session/{id}/message` returns `{data, cursor}`. It defaults to newest first and 50 items; use `order=asc` for reading order.

- There are 11 message types. The main ones are `user`, `assistant` (one per model call, with `text`, `reasoning` and `tool` parts), `shell`, `synthetic` and `compaction`.
- An `idle` message records how each turn ended (`outcome: "succeeded"`, for example). It is the stored form of the terminal event, except after a server shutdown.

### 3.7 Errors

Session errors have the form `{type, message, status?, response?}`.

| `type` | Show the user | Evidence |
| --- | --- | --- |
| `provider.auth` | Sign in or fix the key | recorded |
| `provider.no-route` | No model is available: nothing is signed in, the policy hides it, or the model or variant name is unknown (`Model unavailable: …`, `Variant unavailable for …`). Show `message` | recorded |
| `provider.rate-limit` | Retry countdown, from `session.retry.scheduled`. Use `at`, not `retryAfterMs`. `attempt` is the coming attempt, so it starts at 2 | recorded |
| `provider.quota`, `provider.budget-limit`, `provider.model-budget-limit`, `provider.free-limit`, `provider.go-active`, `provider.go-limit`, `provider.go-access`, `provider.chatgpt-limit`, `provider.chatgpt-workspace-limit` | Plan or budget reached | source |
| `provider.invalid-request` | Request rejected. Context overflow and oversized input also use this type | recorded (plain 400) |
| `provider.content-filter` | Blocked by the provider | source |
| `provider.internal`, `provider.unknown`, `provider.invalid-output`, `provider.transport`, `provider.timeout`, `provider.unsupported-operation` | The provider failed; offer to retry | source |
| `output-limit` | The reply was cut off | source |
| `tool.execution`, `tool.input-json`, `tool.input-incomplete`, `tool.result-missing` | On the tool card. The model sees it and continues | recorded (first) |
| `permission.rejected` | On the tool card: "rejected" | recorded |
| `compaction.failed`, `compaction.interrupted`, `compaction.unavailable` (nothing to compact yet) | Notice; the chat goes on | recorded (first) |
| `aborted` | Interrupted, or a rejected tool call. An interrupted shell command has `tool.execution` instead, with "Command interrupted by the user …" | recorded |
| `unknown` | Show `message`, for example `Agent not found: "…"` | recorded |

Treat an unlisted type like `unknown`.

A rejection without a message and a cancelled question both end the turn as `session.execution.interrupted` with `reason: "user"`, exactly like Stop. Show the declined card, not an error.

HTTP errors are in §2.4.

### 3.8 What a real model adds

The mock sends tidy, scripted replies. Seven scenarios were repeated with a real local model ([recordings](../verification/runs/opencode-2.6.3/live/)): text, reading, an approved edit, a rejected command, a question, a subagent and an interrupt. The event types and their meaning were the same. The differences matter for rendering:

- **Blocks nearly always overlap.** Text started before `reasoning.ended`, and a tool call started before `text.ended`. A UI that keeps one "current block" will garble the output.
- **Parallel tool calls interleave.** The second call's `input.started` arrived before the first call's `input.ended`.
- **The title can arrive late.** `session.renamed` came during a later step, or not before the recording ended.
- **The model may work around a rejection.** After "Don't run commands", it answered from the date in its context and said so.
- **Subagents are chatty.** A request to list one folder made the `explore` subagent run several shell commands, none of which needed approval.
- **The first step used about 6,300 input tokens** for a one-line prompt; the rest is OpenCode's own instructions and tool definitions. Later steps mostly read from the cache.
- **`tokens.reasoning` was 0** although reasoning was streamed, so don't use it to decide whether to show a reasoning block.

### 3.9 Managing sessions

Recorded in [session_admin](../verification/runs/opencode-2.6.3/server/session_admin/http.jsonl), [switch_agent_model](../verification/runs/opencode-2.6.3/server/switch_agent_model/http.jsonl) and [inbox](../verification/runs/opencode-2.6.3/server/inbox/http.jsonl).

| Need | Call | Notes |
| --- | --- | --- |
| Session list | `GET /api/session?directory=…&parentID=null&archived=false&limit=50` | `parentID=null` hides subagents. Without `archived=false`, archived sessions are included. Newest first. Also `search` |
| Open an old session | `GET …/{id}`, then `…/message?order=asc` | No resume step: just prompt it |
| Rename, archive | `PATCH …/{id}` with `{"title":…}` or `{"archived":true}` | 204; then `session.renamed`, `session.archived` |
| Change rules in mid-chat | `PATCH …/{id}` with `{"permissions":[…]}` | Replaces the session's rules (§5). Applies within the running turn, but not to a request already waiting (tried) |
| Your own data | `metadata` on create or `PATCH` | Any JSON. Children inherit it. `PATCH` replaces the whole value |
| Delete | `DELETE …/{id}` | Also deletes its subagent sessions |
| What is running | `GET /api/session/active` | `{"data":{"ses_…":{"type":"running"}}}`; idle sessions are absent |
| Change agent | `POST …/{id}/agent` `{"agent":"plan"}` | Applies from the next model call |
| Change model or effort | `POST …/{id}/model` `{"model":{"id":…,"providerID":…,"variant":"high"}}` | Same |
| Pending prompts | `GET …/{id}/inbox`; `DELETE …/inbox/{inboxID}`; `PATCH …` `{"delivery":"steer"}` | `inboxID` is the prompt's id |

**Check names before switching.** Both switch calls answer 204 for an agent or model that doesn't exist. The next prompt then ends in `session.execution.failed` with `Agent not found: "…"` (recorded). An unknown variant is accepted in the same way (tried). Validate against `GET /api/agent` and `GET /api/model`, including `variants[].id`.

The two failures differ: with an unknown **agent** the prompt stays in the inbox and runs later, together with the next prompt, so cancel it. With an unknown **model** it has already been delivered (tried).

Offer agents whose `mode` is `primary` or `all` and whose `hidden` is false.

`Session.Info` carries what a list needs: `title`, `time.updated`, `outcome` of the last turn, `cost`, `tokens`, `agent`, `model` and `parentID`. `agent` and `model` appear only after they are set explicitly, not after a turn (tried); take the ones in use from `session.step.started`. Giving a `title` at creation skips the title request to the model (tried).

### 3.10 Attachments and mentions

`POST …/prompt` also takes `files`, `agents`, `skills` and `metadata` ([recorded](../verification/runs/opencode-2.6.3/server/attachments/http.jsonl)):

```json
{"text": "look at @hello.txt",
 "files": [{"uri": "data:image/png;base64,iVBORw0…", "name": "dot.png"},
           {"uri": "file:///abs/hello.txt?start=1&end=20", "name": "hello.txt",
            "mention": {"start": 8, "end": 18, "text": "@hello.txt"}}]}
```

- **`uri`:** a `data:` URL for pasted content, or a percent-encoded `file:` URL for a file or folder on the server's machine. `start` and `end` are line numbers from 1, inclusive. Up to 20 MB. A missing file gives a 400 (tried).
- **`mention`** marks the characters in `text` that stand for the file, so a UI can draw a chip there. The range is `[start, end)`. The server stores it unchecked, and the unit isn't documented; for plain ASCII text it makes no difference.
- The file is read when you send the prompt. The reply, `session.inbox.enqueued` and the stored message then carry its **content in base64**, so one event line can be many megabytes. Read lines without a size limit.
- `agents: [{"name":"explore"}]` only records which agent an `@explore` in the text means. The model sees the text alone, and the session's agent doesn't change.
- For an `@` menu, use `GET /api/fs/find?query=…` (ranked, fuzzy) with the folder parameter. Paths are relative, and folders end in `/`.
- Check `capabilities.input` of the model (`text`, `image`, `pdf`) before offering images. Otherwise the turn runs, and the model is only told that it can't read the file (tried).

### 3.11 Commands, compaction and side questions

- **Slash commands:** `GET /api/command` lists `{name, description}`. Run one with `POST …/command` `{"name":"greet","text":"Ada"}`, where `text` is the arguments and is required, even if empty. It returns 204, and the expanded prompt then arrives as an ordinary `session.inbox.enqueued` ([recorded](../verification/runs/opencode-2.6.3/server/command/)). An unknown name is a 404 `CommandNotFoundError`.
  - A command that sets `agent` or `model` **switches the chat for good** (tried).
  - Templates take `$ARGUMENTS`, `$1`, `$2` and so on. A `` !`command` `` in a template **runs in the shell without asking**, even when `shell` is set to `ask` ([recorded](../verification/runs/opencode-2.6.3/server/command_inline_shell/events.jsonl)). Commands from an untrusted project are another reason to leave project config off.
- **Compaction:** `POST …/compact` `{}` summarizes the history. Events: `session.compaction.started`, `.delta`, then `.ended` with the summary or `.failed`. It also runs by itself when the context fills up, with `reason: "auto"`. A small model can fail it: the summary must follow a fixed set of headings, and otherwise the error is `Compaction summary did not match the required template` (recorded for manual compaction). The turn itself still ends as `succeeded` (tried).
- **Context meter:** `GET /api/experimental/session/{id}/context/usage` returns `window: {measured, limit, compactionTrigger}` (recorded). `limit` is 0 before the first turn (tried), so don't divide by it blindly. Without this call, divide `input + cache.read + cache.write` of the latest `session.step.ended` by the model's `limit.context`.
- **Side question:** `POST …/generate` `{"prompt":…}` answers from the chat's context and leaves the history alone. It returns `{"data":{"text":…}}` when finished, with no streaming (recorded).
- **Tell the model something the user didn't type,** such as "build finished": `POST …/synthetic` `{"text":…,"description":…}`. It starts a turn unless you add `"resume": false` (recorded).
- **A command typed by the user** (`!ls`): `POST …/shell` `{"command":…}`. The call **blocks until the command exits**, so give it no short timeout. Output arrives in `session.shell.ended`, and the model sees it at the next prompt. It never asks for permission, and it also leaves a `synthetic` inbox item with `metadata.source: "shell"` and no `description`: don't draw that one (tried).

### 3.12 Undo and fork

**Undo** goes back to before a user message and restores files ([recorded](../verification/runs/opencode-2.6.3/server/revert/)):

1. `POST …/revert/stage` `{"messageID":"msg_…"}`. The files change on disk at once, and the reply lists the diffs of the undo itself. Send `"files": false` to leave files alone. Dim that message and everything after it: `GET …/message` still returns them, and `revert.messageID` on the session says where to start.
2. To cancel, `DELETE …/revert`: the files come back.
3. To keep it, `POST …/revert/commit`, or just send a new prompt. The message and everything after it are deleted.

All three return 409 `SessionBusyError` while a turn is running (recorded for staging). File restore needs a git project: OpenCode takes a snapshot of the folder around each step, and in a folder without git it takes none (source). Undo then changes only the chat, and the call still returns 200.

**Undo also discards the user's own later edits** to any file the turn changed (tried). Cancelling brings them back; committing doesn't. Show the diffs and ask first.

**Fork** copies a chat: `POST …/fork` `{}`, or `{"before":"msg_…"}` to copy only what came before a message. The new session has `fork.sessionID` instead of `parentID`, and new message ids ([recorded](../verification/runs/opencode-2.6.3/server/fork/http.jsonl)). It is announced by `session.forked` only, not `session.created`, and the `parentID` in that event is the source chat, not a parent agent (tried). It works while the source is busy.

### 3.13 A rendering state machine

This is enough to draw a chat correctly from events. Keep one state per `sessionID`.

| Event | Do |
| --- | --- |
| `session.execution.started` | Busy on |
| `session.inbox.enqueued` | If `item.type` is `user`: add a pending bubble keyed by `inboxID` with `item.payload.text`. If `synthetic`: a pending notice, using `description`; skip it if there is none |
| `session.inbox.delivered` | Move that item from pending into the chat |
| `session.inbox.cancelled` | Remove it |
| `session.step.started` | Add an assistant message keyed by `assistantMessageID`. **If it exists already, empty it** |
| `session.text.started`, `session.reasoning.started` | Add a block keyed by message + kind + `ordinal`, in arrival order |
| `….delta` | Append to that block. If the block is unknown, ignore it |
| `….ended` | Replace the block's text with `text` |
| `session.tool.input.started` | Add a card keyed by message + `id`, with `name` |
| `session.tool.called` | Show `input` |
| `session.tool.progress` | Replace the card's metadata |
| `session.tool.success`, `.failed` | Finish the card with `content` and `metadata`, or `error.message` |
| `session.step.ended` | Record `tokens` and `cost`. Not the end of the turn |
| `session.step.failed` | Mark the message with `error.message`, and copy `tokens` and `cost` if present. A `retry.scheduled` can still follow. The stored message also gets `finish: "error"` |
| `session.retry.scheduled` | Countdown to `at` (epoch milliseconds). Remove it at the next `step.started` or terminal event |
| `permission.asked`, `form.created` | Show the prompt, whichever session it is for. Remove it on `permission.replied`, `form.replied` or `form.cancelled`. **A permission can also end without an event:** remove its card when its tool call fails or its session's turn ends ([recorded](../verification/runs/opencode-2.6.3/server/interrupt_permission/events.jsonl)) |
| `session.execution.*` (terminal) | Busy off. On `failed`, show `error.message`. Close cards that are still running |
| `session.renamed`, `session.usage.updated` | Title, session totals |
| `session.created` with `parentID` | Track a subagent. The parent's `subagent` card has the same id in `metadata.sessionID`. The child's first user message starts with "You are a subagent spawned by another session." |
| `session.revert.*`, `session.compaction.*`, `session.shell.*` | §3.11, §3.12 |
| anything else | Ignore |

Stored messages (`GET …/message`) hold the same data in finished form: an `assistant` message has `content[]` with `text`, `reasoning` and `tool` parts, and a tool part has `state.status` of `streaming`, `running`, `completed` or `error`. A message waiting for a retry has `retry: {attempt, at, error}`. Build the same view from both, so that reconnecting (§3.5) is just "load, then apply events".

## 4. Tools

A non-GPT model with default settings is offered 12 tools (recorded, [model-tools.json](../verification/runs/opencode-2.6.3/server/model-tools.json)):

`read` `glob` `grep` `edit` `write` `shell` `question` `skill` `subagent` `webfetch` `websearch` `execute`

- **GPT-5 and later** get `patch` instead of `edit` and `write`.
- **`execute` runs a small script that can call other tools.** By default, MCP tools and OpenCode's own management tools are only reachable through it. They don't appear as separate tool events; show them from `metadata.toolCalls` on the `execute` call (recorded).
- **`"codemode": false` on an MCP server** offers its tools to the model directly, as `<server>_<tool>`, with ordinary tool events and approvals ([recorded](../verification/runs/opencode-2.6.3/server/run_mcp_direct/stdout.jsonl)). That is simpler for a chat UI.
- **There is no todo tool by default.** It is behind a flag that is off in release builds.

Three events describe a call: `session.tool.called` has `input`, `session.tool.progress` has live `metadata`, and `session.tool.success` has the final `metadata` plus `content`, which is what the model sees.

| Tool | `input` (`?` optional) | Final `metadata` | Suggested card |
| --- | --- | --- | --- |
| `read` | `path`, `offset?`, `limit?` | `truncated` | Path and line range |
| `glob` | `pattern`, `path?`, `hidden?`, `limit?` | `count`, `truncated` | Pattern, number of files |
| `grep` | `pattern`, `path?`, `include?`, `literal?`, `caseSensitive?`, `limit?` | `matches`, `truncated` | Pattern, number of matches |
| `edit` | `path`, `oldString`, `newString`, `replaceAll?` | `files[]` | Diff |
| `write` | `path`, `content` | none useful | Path and content |
| `patch` (GPT-5 and later) | `patchText` | `files[]` | Diff per file |
| `shell` | `command`, `workdir?`, `timeout?` (ms), `background?` | `status`, `exit`, `truncated`, `shellID`, `signal`, `timeout`, `killed` | Command, output, exit code |
| `question` | `questions[]`: `question`, `header`, `options[]`, `multiple?` | `answers`: a list per question | The form (§6), then the answers |
| `subagent` | `agent`, `description`, `prompt`, `model?`, `sessionID?` | `sessionID`, `status` | Link to the child session |
| `skill` | `id` | `name`, `directory` | Skill name |
| `webfetch` | `url`, `format?`, `timeout?` (s) | `contentType` | URL |
| `websearch` | `query` | `provider` | Query |
| `execute` | `code` | `toolCalls[]`: `tool`, `status`, `input?`; `error?` | One row per inner call |

- `files[]` entries are `{file, patch, status, additions, deletions}`. `patch` is a unified diff and `status` is `added`, `modified` or `deleted`.
- **A failed `execute` still arrives as `session.tool.success`,** with `metadata.error: true` and the reason in `content` ([recorded](../verification/runs/opencode-2.6.3/server/run_mcp_execute_rejected/stdout.jsonl)). Check `error` and each `toolCalls[].status`.
- `content[]` entries are `{"type":"text","text":…}` or `{"type":"file","uri":…,"mime":…}`.
- Output is cut at 2,000 lines or 50 KB. `metadata` then has `truncated: true` and `outputPath`.
- A `shell` command that passes its time limit (2 minutes by default, 10 at most) moves to the background instead of being killed.
- Recorded for `read`, `glob`, `edit`, `shell`, `question`, `subagent` and `execute`; the others are from source. Show an unknown tool as its name plus `input`.

Examples from the recordings:

```json
{"type":"session.tool.success","data":{"id":"call_edit_0",
  "content":[{"type":"text","text":"Edited hello.txt (1 replacement)"}],
  "metadata":{"files":[{"file":"hello.txt","status":"modified","additions":1,"deletions":1,
     "patch":"Index: hello.txt\n====…\n--- hello.txt\n+++ hello.txt\n@@ -1,1 +1,1 @@\n-hello world\n+goodbye world\n"}],"truncated":false}}}
{"type":"session.tool.failed","data":{"id":"call_read_0","error":{"type":"tool.execution","message":"File not found: missing.txt"}}}
```

### 4.1 Host-supplied tools

A driver can offer its own tools by hosting an MCP server over a WebSocket (*experimental*, recorded in [client_mcp](../verification/runs/opencode-2.6.3/server/client_mcp/)):

`GET /api/experimental/client-mcp?name=<name>&location[directory]=<dir>`, upgraded to WebSocket, with one JSON-RPC message per text frame. OpenCode is the MCP client: it sends `initialize`, `tools/list` and `tools/call`.

- The tools exist while the socket is open. They are attached to a **directory**, not a session.
- Each call says which session it came from, in `params._meta["ai.opencode/sessionID"]`.
- The model reaches them inside `execute`, as `tools.<name>.<tool>(…)`.
- The attached server does not appear in `GET /api/mcp`.

This is the nearest equivalent to Claude Code's SDK MCP servers.

**The exchange, as recorded.** The upgrade request takes the same Basic header as other calls. After `101 Switching Protocols`:

```text
opencode → host  {"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{"elicitation":{"form":{},"url":{}},"roots":{}},"clientInfo":{"name":"opencode","version":"2.6.3"}}}
host → opencode  {"jsonrpc":"2.0","id":0,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"my-host","version":"1"}}}
opencode → host  {"jsonrpc":"2.0","method":"notifications/initialized"}
opencode → host  {"jsonrpc":"2.0","id":1,"method":"tools/list"}
host → opencode  {"jsonrpc":"2.0","id":1,"result":{"tools":[{"name":"lookup","description":"Look a word up","inputSchema":{"type":"object","properties":{"word":{"type":"string"}},"required":["word"]}}]}}
opencode → host  {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"lookup","arguments":{"word":"hi"},"_meta":{"ai.opencode/sessionID":"ses_…","progressToken":2}}}
host → opencode  {"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"looked up by the host"}]}}
```

- Copy the request's `id`, which can be `0`. Answer an unknown method with error `-32601`.
- Go's standard library has no WebSocket client. If you write the framing yourself: mask every frame you send (RFC 6455), answer ping with pong, and handle messages split into 16- and 64-bit lengths.
- Wait until you have answered `tools/list` before sending a prompt that needs the tool.
- **Close the socket before stopping the server, and answer its close frame.** Otherwise the server doesn't exit: it was still running 8 s after its stdin closed, and exited at once when the host answered the close ([recorded](../verification/runs/opencode-2.6.3/server/host_socket_exit/timeline.jsonl)).
- **On interrupt** the host gets `notifications/cancelled` with the call's `requestId`. If the host has an `elicitation/create` open, it must send `notifications/cancelled` for that too, or the form stays open (tried).
- **Names:** dots in a tool name become underscores for the model, and the approval action is `<server>_<tool>`. A server name with a hyphen needs `tools["my-host"].x` in scripts, so avoid hyphens.
- To change the tools, declare `tools.listChanged` in `initialize` and send `notifications/tools/list_changed` (tried).
- The host can ask the user something during a call by sending `elicitation/create`. OpenCode turns it into a `"global"` form (§6) and returns `{"action":"accept","content":{…}}` or `{"action":"cancel"}` ([recorded](../verification/runs/opencode-2.6.3/server/mcp_elicitation/)).

## 5. Permissions

**Default rules:** allow everything, except ask before reading `.env` files.

Rules are read in this order, and **the last match wins**: built-in defaults, the agent's own, top-level `permissions` in config, `agents.<name>.permissions` in config, then the session's.

**To get approvals, put the rules on the agents,** through `OPENCODE_CONFIG_CONTENT` (§8.3):

```json
"agents": {
  "build":   {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"},
                              {"action": "edit",  "resource": "*", "effect": "ask"}]},
  "general": {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"},
                              {"action": "edit",  "resource": "*", "effect": "ask"}]},
  "plan":    {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}]},
  "explore": {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}]}
}
```

With these rules, `build` asks before an edit ([recorded](../verification/runs/opencode-2.6.3/server/run_agent_rules_build/)), and `plan` still refuses edits ([recorded](../verification/runs/opencode-2.6.3/server/run_agent_rules_plan/)) and asks before a shell command ([recorded](../verification/runs/opencode-2.6.3/server/run_agent_rules_plan_shell/)). Agents the user defined need their own entries; `GET /api/agent` lists them.

**Don't use broad session or top-level rules for this.** They override the agents' own limits:

| `plan` agent, session rules | An edit is |
| --- | --- |
| none | refused ([recorded](../verification/runs/opencode-2.6.3/server/plan_edit/)) |
| `edit` → `ask` | **offered for approval** ([recorded](../verification/runs/opencode-2.6.3/server/plan_edit_session_ask/)) |
| `edit` → `ask`, then `edit` → `deny` | refused, and the `edit` tool is withdrawn ([recorded](../verification/runs/opencode-2.6.3/server/plan_edit_session_deny_last/)) |

The same applies to `explore`, which denies everything it doesn't need. A leading `* allow` is worse still: it also cancels the `.env` prompt.

**What these rules leave open** (from source):

- `webfetch`, `subagent`, `external_directory` and MCP tools stay allowed. Each MCP or client-hosted tool has its own action, `<server>_<tool>`.
- "Always" answers the user saved earlier settle an `ask` silently, and a wrapper's own "always" is saved to the same database.
- Child sessions copy the parent's session rules when they are created. If the user changes mode in mid-chat, update running children too.

`edit` covers the `edit`, `write` and `patch` tools. `external_directory` covers paths outside the project.

**Asking (recorded):** `permission.asked` carries `{id, sessionID, action, resources, save?, source?, metadata?, message?}`. `source` gives the message and tool call to attach the prompt to.

**Answering:** `POST /api/session/{sessionID}/permission/{id}/reply` with `{"decision": "once" | "always" | "reject", "message"?: "…"}`. The request field is `decision`, but the `permission.replied` event calls it `reply`.

| Reply | Result |
| --- | --- |
| `once` | This call runs (recorded) |
| `always` | Also saves the patterns in `save` for this project. Offer it only when `save` is present |
| `reject` | The turn ends as `interrupted` (recorded), except for a call made inside `execute`: there the script gets an error and the turn goes on (tried). Either kind of reject also rejects the other pending requests from the same assistant message (source) |
| `reject` with `message` | The model sees the message and continues (recorded) |

- **Requests wait forever.** There is no timeout.
- **Subagent requests carry the child's `sessionID`.** Watch **every** session on your private server, not only descendants: through `execute` the model can also create an independent session with no `parentID` (source). A request nobody answers hangs with nothing on screen.
- **"Auto-approve" is the client's job.** The official clients answer `once` themselves, except when `metadata.required` is true. Copy that exception: it marks requests forced by managed policy.

**Example (recorded):**

```json
{"type":"permission.asked","data":{"id":"per_…","sessionID":"ses_…","action":"shell","resources":["echo recorded"],
  "save":["echo *"],"source":{"type":"tool","messageID":"msg_…","id":"call_shell_0"}}}
```

- `resources` is what this call wants; `save` is what "always" would allow from now on. Show the `save` patterns on that button, because they are broader: here, any `echo` command ([recorded](../verification/runs/opencode-2.6.3/server/permission_always/http.jsonl)).
- For `edit`, `save` is `["*"]`, so "always" allows every edit in the project. The diff to show is in `metadata.files[]`. A shell line with several commands has one entry in `resources` for each (tried).
- "Always" answers are listed at `GET /api/permission/saved?projectID=…`, with the session's `projectID`. Without it you get those of the server's own folder, usually none. They are removed with `DELETE /api/permission/saved/{id}`.
- **If a subagent's request is rejected without a message,** the subagent stops, and its "cancelled" notice starts the parent again (tried).
- A second answer to the same request gets a 404. Treat that as "already answered".
- After a reconnect, list what is waiting with `GET /api/permission/request` and the folder parameter.

### 5.1 What the model's commands can see

There is no sandbox, and shell commands inherit the server's environment. In the recording the model could see **every variable the driver had set, including `OPENCODE_CONFIG_CONTENT`**, but not the password ([tool_env](../verification/runs/opencode-2.6.3/server/tool_env/events.jsonl)). An API key in either place can be printed by any allowed `env` command and sent to the model provider.

- **Replace the session's environment** right after creating it: `PUT /api/session/{id}/environment` with `{"variables":{"PATH":…,"HOME":…}}`. Shell commands then see only those, plus a few that OpenCode adds, such as `OPENCODE_SESSION_ID` (recorded).
- **Subagents do not inherit it** (tried), and it is kept in memory only (source): a session without an entry gets the server's whole environment. Repeat the call for every `session.created` that you didn't cause (subagents, and independent sessions the model starts), and for every session you open after a server restart. A subagent's first command could still run before your call arrives, so the firm protection is to start the server itself with an environment you are willing to show the model.
- **Local MCP servers get the server's environment too,** including `OPENCODE_CONFIG_CONTENT` (tried).
- **Prefer stored sign-ins** (§8.4) to keys in the environment or config.
- **Don't log `/api/credential`, `/api/provider`, `/api/model` or `/api/config` replies.** The first returned the stored key in plain text; the others returned the `apiKey` set in config (recorded).

## 6. Questions and forms

The `question` tool, MCP elicitation and web-search consent all use one mechanism: `form.created` with typed `fields`.

- **Field types:** `string` (optionally with choices), `number`, `integer`, `boolean`, `multiselect`, `external` (open a link, then confirm).
- **Answer:** `POST /api/session/{id}/form/{formID}/reply` with `{"answer":{"q0":"Red"}}`, keyed by each field's `key` (recorded).
- **Cancel:** `DELETE /api/session/{id}/form/{formID}`. For the `question` tool this ends the turn as interrupted (recorded), unless you add `?message=…`, which lets the model continue. Cancelling an MCP elicitation only tells the MCP server `{"action":"cancel"}`; the server decides what the tool returns (tried). Cancelling the web-search consent fails that call (source).
- **Example (recorded):** `form.created` puts the form in `data.form`:

  ```json
  {"id":"frm_…","sessionID":"ses_…","title":"Questions","metadata":{"kind":"question","tool":{"messageID":"msg_…","id":"call_question_0"}},
   "fields":[{"key":"q0","type":"string","title":"Colour","description":"Which colour?","custom":true,
     "options":[{"value":"Red","label":"Red","description":"Warm"},{"value":"Blue","label":"Blue","description":"Cool"}]}]}
  ```
- **`metadata.kind`** is `question`, `mcp-elicitation` or `websearch.provider`.
- **Answer values:** a string, number or boolean; a list of strings for `multiselect`; `true` for `external`, once the user has opened the link. With `custom: true`, any text is allowed as well as the options (recorded).
- **Leave out fields that don't apply.** A field with `when: [{key, op, value}]` is active only if those conditions on other answers hold. Unknown keys, inactive fields and missing `required` ones give a 400 that names the problem, and the form stays open (recorded for an unknown key).
- **Questions are optional.** `{"answer":{}}` is accepted, and the model is told "Unanswered" (tried). A prompt sent while a form is open waits; it doesn't close the form.
- **MCP elicitations use the session id `"global"`,** not the chat's. A UI that filters by session will miss them, and the tool will hang. The event's `location.directory` says which folder it is for. Answer at `POST /api/session/global/form/{formID}/reply` **with the folder parameter**, and list waiting ones at `GET /api/form` ([recorded](../verification/runs/opencode-2.6.3/server/mcp_elicitation/http.jsonl)). The question is in `metadata.message`, and `metadata.server` names the MCP server. Nothing links the form to a chat, so show it in every chat open on that folder, or, for your own host tools, in the chat named in the `tools/call`.
- **A link elicitation** has one field, `{"key":"elicitation","type":"external","url":…}`. Answer `{"elicitation":true}` (tried).

## 7. Subagents and background work

Recorded in [subagent](../verification/runs/opencode-2.6.3/server/subagent/):

1. The parent calls `subagent`. A child session appears (`session.created` with `parentID`), and the parent's tool call **succeeds at once** with "working in the background".
2. The child streams its own events under its own `sessionID`.
3. When the child finishes, its result enters the parent's inbox as a `synthetic` item containing `<background-result …>`. Show it as a notice, not a user message.
4. The parent continues with the result.

If the parent has already finished, the result wakes it, so **a session can start working again without a new prompt**. Drive the busy indicator from `execution.*`, never from your own prompts.

`experimental.job.updated` reports subagents and shell commands with a status, for a "2 running" indicator. Goals (`/goal`) and scheduled automations can also start turns; set `"automations": false` to turn the latter off.

## 8. Command line and configuration

### 8.1 `opencode run --format json`

One process per turn, with `--session <id>` to continue. It prints one JSON object per line (recorded): `step_start`, `text`, `reasoning` (with `--thinking`), `tool_use`, `step_finish` and `error`. The source also has `retry` and `background_wait`.

It works for scripts and CI, but not as a chat driver:

- text arrives per finished block, not as it streams;
- permission requests are rejected automatically, with a notice on stderr only; `--auto` approves them (both recorded);
- questions are cancelled (recorded);
- there is no steering, queueing or subagent output.

Exit codes: 0 on success and 1 on failure (both recorded); 130 on SIGINT and 143 on SIGTERM. Pass `--standalone`, or it uses the background service when one is running.

### 8.2 ACP

`opencode acp` speaks Agent Client Protocol version 1 over stdio and starts its own private server (recorded). It suits a host that already supports ACP.

- **Works:** streaming, tool calls, permissions, model, effort and mode selection, session list, load and fork, and steering through an extension.
- **Lost compared with HTTP:** inbox control, saved permissions, revert, rejection messages, some question forms, and recovery after a lost stream.

### 8.3 Configuration a host should set

`OPENCODE_CONFIG_CONTENT` takes inline JSON and overrides ordinary settings, without touching the user's files. Mistakes are only logged, so check the result with `GET /api/config`.

**Exceptions** (from source):

- Managed settings always win.
- **For `policies` the order is reversed:** the user's and the project's files beat inline content. The older `enabled_providers` and `disabled_providers` settings count as policies, so a user's file can hide the provider you chose. Check `GET /api/model` before the first prompt.
- Per-agent `permissions` in any file beat top-level inline `permissions`.

For full control, also set `OPENCODE_CONFIG_DIR` to a folder of your own and `OPENCODE_DISABLE_PROJECT_CONFIG=1`.

**Project folders can run code.** Plugins in a repository's `.opencode/plugin` or `.opencode/plugins` folder load automatically, and no workspace-trust check was found (source). Set `OPENCODE_DISABLE_PROJECT_CONFIG=1` until the user trusts the folder.

| Variable | Use |
| --- | --- |
| `OPENCODE_CONFIG_CONTENT`, `OPENCODE_CONFIG`, `OPENCODE_CONFIG_DIR` | Inline config, an extra file, or a replacement config folder |
| `OPENCODE_DB` | Separate session database (or `:memory:`) |
| `OPENCODE_DISABLE_MODELS_FETCH=1` | No model catalogue download |
| `OPENCODE_DISABLE_FREE_MODELS=1` | Hide OpenCode's hosted free models |
| `OPENCODE_DISABLE_PROJECT_CONFIG=1` | Ignore the project's `opencode.json` and `.opencode` folder, including its plugins |
| `OPENCODE_DISABLE_CLAUDE_CODE=1` | Ignore `.claude` skills and `CLAUDE.md` |

To allow only the providers you choose, use policies. This removed every other provider from the recorded model list:

```json
"policies": [
  {"action": "provider.use", "resource": "*",         "effect": "deny"},
  {"action": "provider.use", "resource": "anthropic", "effect": "allow"}
]
```

To stop the local probes as well, remove their plugins, as in §8.5.

- **Models** are written `provider/model#variant` on the command line and `{id, providerID, variant?}` in the API. The variant is the reasoning effort. Always set a model: the fallback is the one used most recently in *any* project.
- **Credentials** are in the SQLite database, not a file. `opencode auth login` manages them.
- **Telemetry:** none found in the source. OpenTelemetry is sent only if `OTEL_EXPORTER_OTLP_ENDPOINT` is set.

The full command tree, config keys and variables are in the [command-line report](../research/opencode/analysis-2.6.3-command-line.md).

### 8.4 Providers and sign-in

The binary contains a list of providers and models, so hosted models are listed without a network. A provider appears once it has a key. All of these were recorded, with a fake key, in [provider_setup](../verification/runs/opencode-2.6.3/server/provider_setup/setup.jsonl):

| Way | How | Exposure |
| --- | --- | --- |
| Stored sign-in (preferred) | `POST /api/credential` `{"integrationID":"anthropic","value":{"type":"key","key":"…"}}` | In the database file, unencrypted but readable only by its owner (checked). A new key for the same service is added and becomes active; the old one is kept |
| Environment | `ANTHROPIC_API_KEY` and so on; names are in `GET /api/integration` under `methods[].names` | Visible to the model's commands unless you replace the environment |
| Config | `"providers":{"anthropic":{"settings":{"apiKey":"…"}}}` | Same, and in API replies |

- **With no key and no policy,** the default model was one of OpenCode's hosted free models, so prompts would go to OpenCode's servers. With a policy and no key, the turn fails with `provider.no-route`.
- **Sign-in screen:** `GET /api/integration` lists each service with its `methods` (`key`, `oauth`, `env`, `command`, `external`) and existing `connections`. For a key you can also use `POST /api/integration/{id}/connect/key` `{"key":…}`.
- **OAuth (from source):** `POST /api/integration/{id}/connect/oauth` `{"methodID":…}` returns `attemptID`, `url`, `instructions` and `mode`. Open `url`. With mode `code`, send what the user pastes to `…/connect/oauth/{attemptID}/complete` `{"code":…}`. With either mode, poll `GET …/connect/oauth/{attemptID}` until `status` is `complete`, `failed` or `expired`. `DELETE` cancels.
- **To sign out, delete every stored key of that service.** Deleting the active one silently activates an older one (tried).
- `GET /api/integration` lists about 340 services whatever the policy says, so filter it yourself (tried).
- After any of these, `provider.updated` and `model.updated` arrive; read the lists again.

**Choosing a model.** `GET /api/model` returns only usable models. Useful fields: `providerID` + `id` (the pair to send), `name`, `variants[].id` (effort levels), `experimental.defaultVariant`, `limit.context`, `capabilities.input`, `capabilities.tools`, `cost[]` (USD per million tokens) and `status`. A driver needs `capabilities.tools: true`.

**A local or custom model server.** Any server with the OpenAI chat-completions API works. This is the shape used for every recording; the model id must match what the server calls it:

```json
"providers": {"local": {
  "name": "Local", "package": "@opencode/ai/providers/openai-compatible",
  "settings": {"baseURL": "http://127.0.0.1:11434/v1", "apiKey": "none"},
  "models": {"muse-glimmer-1.5:1m": {
    "name": "Muse Glimmer", "limit": {"context": 100000, "output": 8000},
    "capabilities": {"tools": true, "input": ["text"], "output": ["text"]}}}}}
```

Extra keys in `settings` and in a variant's `body` are passed through. For effort levels on a custom model, add `"variants": [{"id": "high", "body": {"reasoning_effort": "high"}}]`; without any, OpenCode offers `low`, `medium` and `high` anyway (tried).

Port 11434 is Ollama's. Set `limit.context` to what the server really allows: compaction depends on it.

### 8.5 A complete starting configuration

For one hosted provider with stored sign-in, approvals on, and nothing discovered from the machine:

```json
{
  "model": "anthropic/claude-fable-5-2",
  "update": "disable",
  "share": "disabled",
  "automations": false,
  "plugins": ["-opencode.provider.ollama", "-opencode.provider.lmstudio", "-opencode.provider.vllm",
              "-opencode.provider.litellm", "-opencode.provider.bifrost"],
  "policies": [
    {"action": "provider.use", "resource": "*", "effect": "deny"},
    {"action": "provider.use", "resource": "anthropic", "effect": "allow"}
  ],
  "agents": {
    "build":   {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "*", "effect": "ask"}]},
    "general": {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}, {"action": "edit", "resource": "*", "effect": "ask"}]},
    "plan":    {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}]},
    "explore": {"permissions": [{"action": "shell", "resource": "*", "effect": "ask"}]}
  }
}
```

Common additions, with full shapes in [section 4 of the reference](opencode-api-reference.md#4-configuration):

- **MCP servers:** `"mcp": {"servers": {"files": {"type": "local", "command": ["my-server", "--stdio"], "environment": {}}, "docs": {"type": "remote", "url": "https://…"}}}`. Status is at `GET /api/mcp`, which is empty until `mcp.status.changed` arrives. A server you write may first be sent `server/discover`: answer unknown methods with `-32601`, and `initialize` follows (tried).
- **Extra instructions:** `"instructions": ["/abs/path/rules.md"]`.
- **Skills:** `"skills": ["/abs/skills"]`, a folder holding `<id>/SKILL.md` files that start with a `name` and `description` header between `---` lines (tried). In a project: `.opencode/skills/<id>/SKILL.md` and `.opencode/commands/<name>.md`.
- **Custom commands:** `"commands": {"greet": {"description": "…", "template": "Say hello to $ARGUMENTS"}}`.

## 9. Agents, skills and the terminal UI

- **Agents:** `build` (default) and `plan` for the user to choose between; `general` and `explore` as subagents. `explore` can still run shell commands.
- **`plan` is weaker than Claude Code's plan mode.** It blocks only the edit tools. Shell commands run without asking ([recorded](../verification/runs/opencode-2.6.3/server/plan_shell/)), and it can start a `general` subagent, which may edit; only its prompt says not to (source). There is no exit-plan tool: the user switches agent. Add rules for `shell` and `subagent` if plan mode must be read-only.
- **Instructions:** `AGENTS.md`, or `CLAUDE.md` in a folder that has none. From `.claude` it reads only skills and `CLAUDE.md`, not agents, commands, hooks or settings.
- **Server commands:** `/init`, `/review`, `/goal`, `/automation`, custom commands and MCP prompts, listed by `GET /api/command` and run with `POST /api/session/{id}/command`. Everything else in the terminal UI's slash menu (`/new`, `/undo`, `/model` and so on) is client-side, and a wrapper must provide its own.
- **Claude models through Claude Code:** the `claude-agent` provider runs the user's installed `claude` as a model source, with Claude's own tools turned off. Costs may be missing.

The terminal UI's layout, glyphs, spinner and keys are in the [runtime report](../research/opencode/analysis-2.6.3-runtime.md#8-official-terminal-ui).

## 10. Building the third driver

How the operations a chat host needs map onto each harness. The Claude Code and Copilot columns summarize [the Claude spec](claude-chat-plugin-spec.md) and [the Copilot spec](copilot-cli-spec.md).

| Operation | Claude Code | Copilot CLI | OpenCode |
| --- | --- | --- | --- |
| Transport | NDJSON on stdio | JSON-RPC on stdio | HTTP + SSE |
| Processes | One per session | One for many sessions | One for many sessions and directories |
| Version check | `claude --version` before launch; features from `initialize` | `protocolVersion` | `/api/info` `version` |
| Start or resume | Spawn, or `--resume` | `session.create` / `session.resume` | `POST /api/session`; an existing id needs no resume step |
| Send | `user` message on stdin | `session.send` | `POST …/prompt` |
| Text stream | `stream_event` deltas | `*_delta` events | `session.text.delta`, then `.ended` |
| End of turn | `result` | `session.idle` | `session.execution.*` |
| Interrupt | `interrupt` control request | `session.abort` | `POST …/interrupt` |
| Approve a tool | `can_use_tool` request and response | `permission.requested`, then RPC | `permission.asked`, then `POST …/reply` |
| Deny but continue | `deny` with a message | See the Copilot spec | `reject` **with** a message |
| Approval modes | `permission_mode` | Permission and agent modes | None: agent (`build`/`plan`) + rules + client-side auto-approve |
| Host tools | SDK MCP over stdio | `tools.definitions` | Client-hosted MCP over WebSocket (*experimental*) |
| Missed events | Read the transcript | `session.getMessages` | Re-read over HTTP |

What this means for a shared driver interface and for [`chat.proto`](../proto/claudechat/v1/chat.proto):

1. **`SetPermissionMode` needs a translation.** Map `plan` to the `plan` agent, "ask" to rules on the agents (§5), and "bypass" to the driver answering `once` itself, except for `metadata.required`. Never auto-answer edits while the agent is `plan`.
2. **Separate the process from the conversation.** `ProcessExited` applies to one Claude session but to every OpenCode session on that server.
3. **`ElicitationRequest` needs an owner.** It already carries a schema, a URL and the raw JSON. To cover OpenCode forms it also needs the owning session (or `"global"` plus a directory), conditional fields (`when`) and the `external` acknowledgement.
4. **Turns can start on their own,** so `StateChanged` must come from the harness, not from the user's last message.
5. **Several prompts can share one turn end.** Don't pair them one to one.
6. **`Frame` stays harness-specific.** If one UI is to render all three, normalize to text, reasoning, tool (with metadata) and notice blocks.

### Driver checklist

- [ ] Private server: `serve --stdio --port 0`, own password, own `OPENCODE_DB`, stdin held open
- [ ] Check `/api/info` `version` against the tested versions
- [ ] Subscribe and see `server.connected` before the first prompt
- [ ] Read SSE on its own goroutine or thread; reconnect after 45 s of silence
- [ ] Set the model and provider policy explicitly, and put permission rules on the agents
- [ ] Replace each session's shell environment; keep keys out of config and logs
- [ ] Read folder lists again on every `*.updated` event
- [ ] Check agent and model names before switching
- [ ] Turn off project config until the user trusts the folder
- [ ] End turns only on `session.execution.*`
- [ ] Follow every session for permissions and forms, and handle `"global"` forms
- [ ] Send a message with every "deny but continue"
- [ ] On stop, follow the order in §3.4; on exit, interrupt, close host-tool sockets, then close stdin
- [ ] Remove a permission card when its tool call or turn ends, not only on `permission.replied`
- [ ] After a reconnect, drop the deltas buffered before the messages reply
- [ ] Ignore unknown event, message and error types

### Limits and timeouts

| Item | Value | Evidence |
| --- | --- | --- |
| Start-up to first line | about 0.1 s; allow 30 s | recorded |
| Heartbeat | 15 s; treat 45 s of silence as dead | recorded / source |
| Reconnect delay | 0.25 to 1 s | source (official clients) |
| Events a slow reader can fall behind | 4,096, then disconnected | source |
| Text delta batching | about 100 ms | source |
| Attachment size | 20 MB | API description |
| Tool output shown to the model | 2,000 lines or 50 KB | source |
| Shell command in the foreground | 2 min default, 10 min at most | tool description |
| Permission or form waiting | no limit | source |
| Provider retries | up to 10 | source |
| Background service taking over a database | at its start-up, within 0.3 s | recorded |

### Testing the driver without a model

Every scenario in this repo runs against a scripted model, and a driver's own tests can too. Serve `POST /v1/chat/completions` on loopback, point the custom provider in §8.4 at it, and answer with server-sent events:

```text
data: {"id":"m","object":"chat.completion.chunk","created":0,"model":"mock","choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}

data: {"id":"m","object":"chat.completion.chunk","created":0,"model":"mock","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: {"id":"m","object":"chat.completion.chunk","created":0,"model":"mock","choices":[],"usage":{"prompt_tokens":100,"completion_tokens":20,"total_tokens":120}}

data: [DONE]
```

- **Tool call:** a delta of `{"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"shell","arguments":"{\"command\":\"echo hi\"}"}}]}`, then `finish_reason: "tool_calls"`. The next request ends with a message of role `tool`: answer that one with text.
- **Reasoning:** a delta of `{"reasoning_content":"…"}`.
- **Title requests** have no `tools` in the body. Answer them with a short text.
- **Compaction requests** do have tools. Recognize them by `You MUST summarize` in the last message, and repeat every line of it that starts with `## ` as a heading in the answer.
- **A dropped connection:** send a `Content-Length` larger than the body, write a few chunks and close.
- **Errors:** status 401, 400 or 429 with `{"error":{"message":"…"}}`.

Cases worth covering, each with a recording to compare against: [text](../verification/runs/opencode-2.6.3/server/text/), [reasoning](../verification/runs/opencode-2.6.3/server/reasoning/), [tool_parallel](../verification/runs/opencode-2.6.3/server/tool_parallel/), [permission_once](../verification/runs/opencode-2.6.3/server/permission_once/), [permission_reject](../verification/runs/opencode-2.6.3/server/permission_reject/), [permission_reject_message](../verification/runs/opencode-2.6.3/server/permission_reject_message/), [question_answer](../verification/runs/opencode-2.6.3/server/question_answer/), [interrupt](../verification/runs/opencode-2.6.3/server/interrupt/), [steer](../verification/runs/opencode-2.6.3/server/steer/), [queue](../verification/runs/opencode-2.6.3/server/queue/), [subagent](../verification/runs/opencode-2.6.3/server/subagent/), [stop_all_busy](../verification/runs/opencode-2.6.3/server/stop_all_busy/), [stream_cut](../verification/runs/opencode-2.6.3/server/stream_cut/), [interrupt_pending](../verification/runs/opencode-2.6.3/server/interrupt_pending/), [retry_429](../verification/runs/opencode-2.6.3/server/retry_429/), [error_auth](../verification/runs/opencode-2.6.3/server/error_auth/) and [mcp_elicitation](../verification/runs/opencode-2.6.3/server/mcp_elicitation/).

## 11. Not determined

- **Hosted providers:** only a mock and one local model were used, so provider-specific behaviour (signed reasoning, hosted tools, real rate limits and quotas) is unseen.
- **Stream overflow:** what a client sees on the wire when it falls 4,096 events behind.
- **Retry limit:** the design note says at most four retries, but the code allows ten.
- **Automatic compaction, OAuth sign-in, remote MCP servers and conditional form fields** were read in source or the API description, but not run.
- **Limiting client-hosted tools to one session:** no way was found.
- **Windows and Linux** were not run.
- **2.6.4 to 2.6.7** have not been compared.

## 12. Evidence

- **Analyst reports:** [transport, service, auth and ACP](../research/opencode/analysis-2.6.3-transport.md) · [sessions, events, permissions and forms](../research/opencode/analysis-2.6.3-sessions.md) · [command line, configuration and environment](../research/opencode/analysis-2.6.3-command-line.md) · [tools, agents, plugins and terminal UI](../research/opencode/analysis-2.6.3-runtime.md). Source line references are there.
- **Manifest:** [verification/manifests/opencode-2.6.3.json](../verification/manifests/opencode-2.6.3.json)
- **Recordings and help pages:** [verification/runs/opencode-2.6.3/](../verification/runs/opencode-2.6.3/)
- **Tools:** [collect-opencode-help.sh](../tools/collect-opencode-help.sh), [extract-opencode.py](../tools/extract-opencode.py), [opencode-record.py](../tools/opencode-record.py), [opencode-reference.py](../tools/opencode-reference.py)
