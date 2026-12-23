# OpenCode 2.6.3: sessions, events, permissions and forms

> **Note added by the lead after verification.** Section 3 and summary line 3 describe the experimental log route as a working durable replay. On the shipped CLI it is not: event payloads are stored only when `persist` is set (`packages/core/src/bus.ts:247`), the CLI never sets it, and every recording returned only the `log.synced` marker. Recover by re-reading messages, inbox, permissions and forms.

1. Loop: subscribe to `GET /api/event`, `POST /api/session`, `POST …/prompt`, render deltas. The turn is over only at one `session.execution.succeeded|failed|interrupted`.
2. The public feed declares 110 event types, 58 of them `session.*`: 47 durable and 11 live-only. `session.status` and `session.idle` are declared but nothing publishes them.
3. Deltas are batched at about 100 ms. Each `*.ended` event carries the full, authoritative text. The feed has no replay; durable replay is a separate experimental log endpoint.
4. Steered and queued prompts sent during a run are drained inside the same execution, so there may be one terminal event for several prompts. `session.inbox.delivered` marks each prompt's start.
5. Permissions and forms wait forever, live in memory, and carry the child's sessionID (subagents) or `"global"` (MCP elicitations).

**Evidence.** Everything comes from reading source; nothing was run. [V] = Verified (read in source), [I] = Inferred. Paths are relative to SRC, with these aliases:

| Alias | Path | Alias | Path |
|---|---|---|---|
| SE | packages/schema/src/session-event.ts | GS | packages/protocol/src/groups/session.ts |
| EX | packages/core/src/session/execution.ts | RC | packages/core/src/session/run-coordinator.ts |
| LLM | packages/core/src/session/runner/llm.ts | STEP | packages/core/src/session/runner/step.ts |
| PUB | packages/core/src/session/runner/publish-stream-event.ts | SS | packages/core/src/session/session.ts |
| INB | packages/core/src/session/inbox.ts | MU | packages/core/src/session/message-updater.ts |
| PERM | packages/core/src/permission.ts | FORM | packages/schema/src/form.ts |
| MSG | packages/schema/src/session-message.ts | CLI | packages/cli/src/run/noninteractive.ts |

## 1. Minimum chat loop

| Step | Request | Response and notes |
|---|---|---|
| Subscribe first | `GET /api/event` (optional repeatable `types`) | The first frame is `server.connected`. The official CLI awaits it before prompting: "Event stream disconnected before prompt admission" (CLI:68-69) [V] |
| Create | `POST /api/session`. All fields optional: `id, parentID, title, agent, model{id,providerID,variant?}, location{directory}, metadata, permissions[]` | `{data: Session.Info}`. A repeated `id` is "returned unchanged, so retries are safe"; location "Defaults to the server's working directory" (GS:196-219) [V] |
| Prompt | `POST /api/session/:id/prompt`. **Required: `text`.** Optional: `id, files, agents, skills, metadata, delivery, resume` | `{data: Session.Inbox.User}`. "Returns once the message is queued, not when the agent finishes" (GS:384-412) [V] |
| Interrupt | `POST /api/session/:id/interrupt?resume=true\|false` | `{interrupted: boolean}`; "false means nothing was running" (GS:850-869) [V] |
| Wait (optional) | `POST /api/experimental/session/:id/wait` | 204; "Returns at once when idle" (GS:532-541) [V] |
| Who is running | `GET /api/session/active` | `{data:{[sessionID]:{type:"running"}}}` (packages/server/src/handlers/session.ts:218-225) [V] |

### End-of-turn rules

| Case | Signal |
|---|---|
| Success | `session.execution.succeeded`. "One terminal observation per busy period, covering every coalesced drain" (EX:212) [V] |
| Failure | `session.execution.failed {error}` (EX:75; SE:251) [V]. Usually follows `session.step.failed` [I] |
| User stop | `session.execution.interrupted {reason:"user"}`. The schema allows user, shutdown, superseded and inactivity (SE:258), but this code only uses `"user" \| "shutdown"` (EX:70) [V] |
| Declined permission or dismissed question, no message | Also ends as interrupted/user: `input.stopReason("user")` then `Effect.interrupt` (STEP:418-423) [V] |
| Server shutdown | `interrupted {reason:"shutdown"}`: "Shutdown keeps the claim … for restart continuity" (EX:218-222). No idle message is stored (MU:148-150) [V]. Not a final outcome [I] |
| Steer sent mid-run | Taken at the next step boundary of the same execution (`return entering ? "control" : "steer"`, packages/core/src/session/runner/index.ts:42-45) [V] |
| Queued prompts remain | After a turn the loop is `BetweenTurns` (LLM:264). The queue head is promoted alone (INB:560-562) and starts "a fresh one, with a fresh step allowance" (LLM:142-150), in the same drain. **No execution terminal event between queued prompts** [V] |
| Queued prompts after a user stop | They "stay parked" (EX:269-271). `resume=true` restarts steers and next-in-line controls only (EX:277-278) [V]. A later normal prompt wakes with scope `"input"` (RC:148), so the parked queue then drains too [I] |
| Prompt admitted mid-run, then the run fails or it arrives during cleanup | A surviving wake "starts a fresh execution" after the terminal event (RC:124-128) [V] |

- `session.step.ended` is not end of turn, even when `finish` is not `tool-calls`: length continuation, steers and queued prompts can follow (LLM:258-264, 480-510) [V].
- Interrupt returns before cleanup: it "must acknowledge immediately even when finalizers are slow" (RC:175-178) [V]. Wait for the terminal event.
- Stored equivalent: an `idle` message with `outcome` and `error?`, whose id derives from the event id (MU:79-95) [V]. The official CLI takes its exit code from "the first stored idle marker after this run's prompt" (CLI:329) [V].

## 2. Session events

**How counted.** A `python3 -I` script parsed SE and `packages/protocol/openapi.json`. SE defines 55 events (49 durable, 6 ephemeral); its `Definitions` inventory (SE:681-735) has 53 entries. The OpenAPI `V2Event` union has 110 members, 48 with a `durable` field: 47 `session.*` plus `worktree.resolved`. [V]

| Set | Count |
|---|---|
| Public `session.*` | **58** |
| Public durable `session.*` | **47** |
| Public live-only `session.*` | **11**: `usage.updated`, `text.delta`, `reasoning.delta`, `tool.input.delta`, `tool.progress`, `compaction.delta`, `asset.added/updated/removed`, `status`, `idle` |
| Durable but not in the feed | 2: `session.usage.recorded`, `session.message.content.updated` |
| Permission / form (all live-only) | 2 / 3 |

All payloads below include `sessionID`. "L" = live-only; everything else is durable. Line numbers are in SE; rows are [V] and the UI column is [I].

| Group | Event: extra fields | UI use |
|---|---|---|
| Session record | `created`:39 projectID, location, parentID?, title?, agent?, model?, permissions?…; `renamed`:92 title; `metadata.updated`:102; `permissions`:112; `viewed`:122 idle; `archived`:133; `unarchived`:140; `deleted`:182; `forked`:192 parentID, boundary; `moved`:82 location | Session list |
| Selection | `agent.selected`:60 agent, previous?; `model.selected`:71 model, previous? | Status bar |
| Turn lifecycle | `execution.started`:245; `succeeded`:248; `failed`:251 error; `interrupted`:258 reason | Busy/idle |
| Inbox | `inbox.enqueued`:220 inboxID, item{type user\|synthetic\|compaction\|move, payload, delivery}; `delivered`:213 inboxID; `cancelled`:230; `delivery.changed`:237 delivery | Pending list. `delivered` has **no content**, so keep the enqueued payload |
| Step | `step.started`:334 assistantMessageID, agent, model, started; `first-token`:351; `streamed`:362; `ended`:372 finish, cost, tokens, files?; `failed`:389 error, finish?, cost?, tokens? | One assistant message per model call |
| Text | `text.started`:409 assistantMessageID, ordinal; `delta`:421 delta **L**; `ended`:432 full text | Append, then overwrite |
| Reasoning | `reasoning.started`:447; `delta`:460 **L**; `ended`:471 | Same, collapsible |
| Tool | `input.started`:493 **name**; `input.delta`:504 **L**; `input.ended`:513 raw text; `called`:524 input, executed; `durable`:540 data; `progress`:551 metadata **L**; `success`:561 content, metadata?; `failed`:582 error, content?, metadata? | Tool card keyed by assistantMessageID + id |
| Shell (`!`) | `shell.started`:311 shell; `shell.ended`:321 shell, output | Terminal block |
| Retry | `retry.scheduled`:600 attempt, at (epoch ms), error | Countdown |
| Compaction | `started`:614 reason auto\|manual, inputID?; `delta`:625 **L**; `ended`:634 text; `failed`:652 error | Progress row |
| Revert | `revert.staged`:668 revert; `cleared`:673; `committed`:674 to | Dim, then remove messages |
| Context | `synthetic`:284 text, description?; `skill.activated`:297; `instructions.updated`:266 | Notices |
| Usage | `usage.updated`:172 cost, tokens (session totals) **L** | Cost meter |
| Assets | `asset.added/updated` asset; `asset.removed` assetID (packages/schema/src/session-asset.ts:96-98) **L** | Gallery |
| Status | `session.status`, `session.idle` (packages/schema/src/session-status-event.ts:35,46 "// deprecated") **L** | **Do not use**: a search of packages/ finds no publisher |

**Correlation**
- Text and reasoning: `assistantMessageID` + kind + `ordinal`. Each kind has its own counter (PUB:186-191) [V].
- Tools: "A tool-call `id` is unique only within that Step, so durable tool events also carry `assistantMessageID`" (specs/v2/session.md:76) [V].
- The tool name appears only on `input.started`.
- Prompt: the prompt `id` is the `inboxID` and becomes the user message id (packages/core/src/session/projector.ts:1099-1108) [V].
- Fold "by id/ordinal rather than global position" (PUB:107-109) [V].

**Streaming facts**
- `deltaBatchInterval = 100` ms (PUB:112). The end event sends `value ?? current.values.join("")`, so the provider's final text can differ from the streamed text (PUB:230-241) [V].
- **`session.tool.input.delta` is in the schema but core never publishes it**; the tool-input fragment helper has only an end callback (PUB:288-301) [V]. Tool arguments arrive whole.
- `tool.progress` is "Live replacement metadata", not a delta (SE:550) [V].

## 3. Envelope

| Field | Notes |
|---|---|
| `id` | `evt_…` (packages/schema/src/event.ts:9) |
| `created` | Epoch ms |
| `type`, `data` | The payload key is **`data`**, not `properties` (same file, 108-116, 133-140) |
| `durable?` | `{aggregateID, seq, version}`, only on durable events. `seq` is per session |
| `location?`, `metadata?` | `location` can be absent |

Version 2 events: `session.deleted`, `session.forked`, `session.instructions.updated`, `session.tool.success`, `session.tool.failed`. Other durable session events are version 1. [V, script]

- Frames are `data: ${JSON}\n\n` only, with no SSE `event:` or `id:` (packages/server/src/event-feed.ts:43-45) [V]. `Last-Event-ID` therefore cannot work [I].
- A slow reader is dropped with `SubscriberOverflowError` (same file, 66-70); capacity is 4096 (line 8) [V].
- The feed is "Volatile by contract" (packages/protocol/src/groups/event.ts:77) and spans all locations [V].
- Durable replay: `GET /api/experimental/session/:id/log?after=<seq>&follow=true` (GS:826-848). It adds a `log.synced` marker (packages/schema/src/event-log.ts:12-16). Deltas are "intentionally absent from replay" (specs/v2/session.md:110) [V].

## 4. Message model

`GET /api/session/:id/message` accepts `limit` 1-200 (default 50), `order` (default **desc**), `cursor` ("Do not combine with order") and `type`. It returns `{data, cursor{previous?,next?}}` (packages/protocol/src/groups/message.ts:25-42; packages/server/src/handlers/message.ts:12,44) [V]. Cursors are present on any non-empty page, so stop on an empty page or a missing cursor.

| Type (11, MSG:318-330) | Notes |
|---|---|
| `user` | text, files?, agents?, skills?, metadata? |
| `assistant` | One per step: agent, model, content[], finish, cost, tokens, error, retry, time |
| `synthetic`, `system`, `skill`, `shell` | Injected or auxiliary |
| `agent-switched`, `model-switched`, `location-switched` | Markers |
| `compaction` | running, completed or failed |
| `idle` | Turn outcome |

- Assistant parts: `text`, `reasoning`, `tool` (MSG:208). Tool state: `streaming{input: string}`, `running{input,metadata}`, `completed{content,metadata?}`, `error{error,content?,metadata?}` (MSG:137-171) [V].
- Tool content: `text` or `file{uri,mime,name?}` (packages/schema/src/tool.ts:122-138) [V].
- `GET …/context` returns oldest first, from the latest compaction onward (packages/core/src/session/history.ts:249-259) [V].
- Mid-stream reads of `/message` overlay live text, "keeps clients that load a session mid-stream from seeing an empty part" (packages/core/src/session/runner/live-text.ts:5-10). `/context` has no overlay (packages/core/src/session/store.ts:225-235) [V]. Live reasoning is not overlaid [I].
- **Reconcile:** if you attached mid-stream, ignore deltas for parts whose `started` you missed and wait for `ended`. The official reducer does this (packages/client/src/solid/data.ts:1240-1245) [V].
- Pending prompts are not messages; read `GET …/inbox`.

## 5. Prompt inputs

| Field | Shape and behaviour |
|---|---|
| `files[]` | `{uri, source?, name?, description?, mention?}`. `uri` is "A file: URL on the server (a file, a directory, or ?start=N&end=M…), a data: URL, or a media: ref… Up to 20 MB" (packages/schema/src/prompt-input.ts:9-19) [V]. Inline content means a `data:` URL |
| `agents[]` | `{name, mention?}`: a hint, does not switch agent (packages/schema/src/prompt.ts:87) [V] |
| `skills[]` | `{id, mention?}` (prompt-input.ts:23-26) [V] |
| References | No separate field (prompt-input.ts:28-33) [V] |
| `delivery` | "steer delivers before the agent's next model call, even mid-work. queue waits until the agent finishes… one queued item at a time. Sending defaults to steer" (packages/schema/src/session-inbox.ts:14) [V] |
| `resume:false` | Added to the inbox without starting the agent (GS:398-400) [V] |
| `id` | Repeats return the original item. Reuse elsewhere "fails with 409" (GS:387-390) [V] |

- Inbox: `GET …/inbox`, `DELETE …/inbox/:inboxID`, `PATCH …/inbox/:inboxID {delivery}` (GS:708-735). PATCH conflicts if the item is gone or already has that delivery (INB:427-440) [V]. **There is no text edit**: cancel and resend.
- Prompting while a revert is staged commits the revert first (SS:189-190) [V].

## 6. Other operations

| Operation | Call | Behaviour |
|---|---|---|
| Command | `POST …/command {name, text, files?, agents?, skills?, delivery?}` | 204, no inbox id. `text` is "The command's arguments" and is required (GS:417-428) [V] |
| Skill | `POST /api/experimental/session/:id/skill {id, resume?}` | 204 (GS:441-447) [V] |
| Shell | `POST …/shell {command, id?}` | **Blocks until the command exits** (`Fiber.join`), then adds a notice with `resume:false`; the model does not start (SS:211-258) [V] |
| Compact | `POST …/compact {id?, delivery?}` | "Steers by default: it runs before the next model call" (GS:514-527) [V]. Only one can be pending (INB:243-255) [V] |
| Fork | `POST …/fork {before?}` | Copies settled history under new message ids (projector.ts:220-239). `parent_id` is null (projector.ts:188-190), so it is not a child [V] |
| Revert | `POST …/revert/stage {messageID, files?}`; `DELETE …/revert`; `POST …/revert/commit` | SessionBusyError (409) while running (SS:324,340,349). Clear also wakes the session (SS:345). Commit deletes the boundary message and everything after it (projector.ts:1196-1213) [V] |
| Agent / model | `POST …/agent {agent}`; `POST …/model {model}` | `Model.Ref` = `{id, providerID, variant?}` (packages/schema/src/model.ts:20-24) [V]. `variant` is the reasoning-effort selector: "The provider's default effort, when it names one of this model's variants" (model.ts:187) [I]. Applies from the next model call [I] |
| Background | `POST …/background` | 204 (GS:874). Moves blocking work to the background and admits a notice (packages/core/src/session.ts:572-593) [V] |
| Synthetic | `POST …/synthetic {text, id?, description?, metadata?, delivery?, resume?}` | "the model reads as user input but the user didn't type" (GS:460-489) [V] |
| Generate | `POST …/generate {prompt, files?, skills?}` | `{text,tokens,cost}`, history untouched (GS:802) [V] |
| Update / delete | `PATCH`, `DELETE /api/session/:id` | `title, metadata, permissions, archived` (GS:348). Delete interrupts and removes children (packages/core/src/session.ts:440-454) [V] |
| Context usage | `GET /api/experimental/session/:id/context/usage` | `window{measured,limit,compactionTrigger?}`, cache, buckets, steps (packages/schema/src/session-context-usage.ts:145-157) [V] |

Tokens are `{input, output, reasoning, cache{read,write}}` (packages/schema/src/token-usage.ts:6-14). Per-step cost is on `step.ended`; session totals are on `usage.updated`, republished after step ended/failed and usage records (projector.ts:996-1003) [V].

## 7. Permissions

**Events** (packages/schema/src/permission.ts:26-53) [V]
- `permission.asked`: `{id "per…", sessionID, action, resources[], save?[], metadata?, source?{type:"tool",messageID,id}, message?}`
- `permission.replied`: `{sessionID, requestID, reply}`

**Reply:** `POST /api/session/:sessionID/permission/:requestID/reply` with **`{decision: "once"|"always"|"reject", message?}`** → 204 (packages/protocol/src/groups/permission.ts:146-152). The request field is `decision`; the event field is `reply`. An already-settled request returns 404 (PERM:398) [V].

| Reply | Effect |
|---|---|
| `once` | This call only |
| `always` | Saves the `save[]` patterns for the project, then settles other pending requests that now pass, emitting `replied` for each (PERM:429-452). Without `save` it acts like `once` (PERM:438) [V] |
| `reject` | `DeclinedError`: the turn ends as interrupted/user (PERM:406-409; STEP:445) [V] |
| `reject` + `message` | The model gets the feedback as a `permission.rejected` tool failure and continues (packages/core/src/session/to-session-error.ts:78) [V] |

Either reject also rejects every pending request from the same session and assistant message (PERM:411-424) [V].

**Evaluation**
- Rules are `{action, resource, effect: allow|deny|ask}` (permission.ts:60-64). Agent rules come first, then session rules (PERM:239), "last-match-wins" (packages/core/src/permission/policy.ts:71) [V].
- Saved approvals settle only `ask`: "never overrides `deny` or `allow`" (policy.ts:72) [V].
- Managed policy can deny or force an ask, and a plugin hook can change the result (PERM:259-272) [V].
- `artifact_publish` needs an allow rule naming it (policy.ts:58-62) [V].
- Rules are set in config `permissions` (packages/schema/src/config.ts:63), per agent (packages/schema/src/config/agent.ts:26), or on session create/update [V].
- Saved rules: `/api/permission/saved` list, PATCH and DELETE (groups/permission.ts:62-80) [V].

**Nobody answers:** the tool waits on `Deferred.await` with no timeout (PERM:369). Closing the location rejects pending requests (PERM:208-219) [V].

**Subagents:** the request carries the child's `sessionID`. The TUI collects requests for the root and all descendants (packages/tui/src/routes/session/index.tsx:230-238) and replies with `request.sessionID` (line 335) [V].

**Auto-approve is client-side:** the TUI and CLI reply `once`, except when `metadata.required === true` (index.tsx:328-337; CLI:98) [V]. That flag marks asks forced by managed policy (PERM:274-276, 318).

## 8. Forms and questions

**Events** (FORM:173-175) [V]: `form.created {form: Info}`, `form.replied {id, sessionID, answer}`, `form.cancelled {id, sessionID}`. In `form.created` the session id is at `data.form.sessionID`.

`Info` = `{id "frm_…", sessionID, title, metadata?, fields[]}`.

| Field type (FORM:53-110) | Specific properties |
|---|---|
| `string` | format email\|uri\|date\|date-time, minLength, maxLength, pattern, placeholder, default, options, custom |
| `number`, `integer` | minimum, maximum, default |
| `boolean` | default |
| `multiselect` | options, minItems, maxItems, custom, default |
| `external` | url; the answer must be `true` |

All but `external` share key, title, description, required, hidden and `when[]` conditions.

- Reply: `POST /api/session/:id/form/:formID/reply {answer:{[key]: string|number|boolean|string[]}}`. Unknown keys, inactive fields and missing required fields are rejected (packages/core/src/form.ts:244-263) with 400; a settled form gives 409 (packages/protocol/src/errors.ts:253-268) [V].
- Cancel: `DELETE …/form/:formID?message=` (GS:963). List: `GET …/form`, or by location `GET /api/form` (packages/protocol/src/groups/form.ts:12) [V].
- **Question tool:** `metadata {kind:"question", tool:{messageID,id}}`, fields `q0…qN` (packages/core/src/tool/plugin/question.ts:74-133). Cancel without a message ends the turn; with a message "the model continues" (question.ts:91-98) [V].
- **MCP elicitation:** `sessionID:"global"`, `metadata.kind:"mcp-elicitation"`. URL mode is a single `external` field. The result is `accept` or `cancel`, never decline (packages/core/src/mcp/index.ts:843-889) [V].
- For `"global"` forms the location comes from `location[directory]` or the `x-opencode-directory` header, falling back to the server's cwd (packages/server/src/middleware/form-location.ts:27-32; packages/server/src/location.ts:73-82). The source calls this a "Temporary MCP elicitation escape hatch" [V].

## 9. Subagents

- The child is a separate session with `parentID`; its events carry its own sessionID. The parent's tool metadata gives `{sessionID, status:"running"}`, and the call returns without waiting (packages/core/src/tool/plugin/subagent.ts:187, 211-218) [V].
- The result returns to the parent as a synthetic item: `<background-result kind="subagent" sessionID=… state=…>` with metadata `{source:"subagent", childID, agent, state}` (packages/core/src/session/subagent-completion.ts:97-106) [V].
- It wakes the parent (GS:203) [V], so **a new parent execution can start after its terminal event** [I]. The CLI handles this by checking experimental jobs, then inboxes, then active sessions: "reading in that order can't miss it" (CLI:182-209) [V].
- API-created children with `parentID` report back the same way (GS:203) [V].

## 10. Errors

Shape: `{type (open string), message, status?, response?{body}, retryAfterMs?}` (packages/schema/src/session-error.ts) [V]. It appears on step, execution, tool, retry and compaction events and on stored messages. Mapping is in packages/core/src/session/to-session-error.ts:46-140 [V].

| User-visible case | `type` |
|---|---|
| Auth | `provider.auth` |
| Rate limit | `provider.rate-limit` |
| Quota or plan | `provider.quota`, `free-limit`, `go-active`, `go-limit`, `go-access`, `budget-limit`, `model-budget-limit`, `chatgpt-limit`, `chatgpt-workspace-limit` (all `provider.*`) |
| Content filter | `provider.content-filter`; `step.failed.finish` may be `content-filter` |
| Context overflow, payload or media too large | **`provider.invalid-request`**, no distinct type (lines 118-127) |
| Provider fault | `provider.internal`, `unknown`, `invalid-output`, `transport`, `timeout`, `unsupported-operation` |
| Missing model or variant | `provider.no-route` |
| Tools | `tool.execution`, `tool.input-json`, `tool.input-incomplete`, `tool.result-missing`, `permission.rejected` |
| Other | `output-limit`, `aborted`, `compaction.failed`, `compaction.interrupted`, `unknown` |

- **Overflow before output** triggers compaction and a retry (STEP:269-281), once (`recoverOverflow = false`, LLM:512) [V].
- **Retries:** code allows 10 (`Schedule.recurs(10)`), 3 for timeouts, and up to 1 hour when the network is unreachable (packages/core/src/model-retry.ts:22-28, 44, 73). **The spec disagrees**: "at most four retries" (specs/v2/session.md:84). `attempt` starts at 2 on the first retry (model-retry.ts:78, 90) [V].
- **Retry message id:** a retry before output reuses `assistantMessageID`; after output the step fails and a fresh id is used (STEP:355-359, 414-415; LLM:478) [V].
- **HTTP** (packages/protocol/src/errors.ts) [V]: InvalidRequest, InvalidCursor, FormInvalidAnswer 400; Unauthorized 401; Forbidden 403; not-found types 404; Conflict, SessionBusy, FormAlreadySettled 409; Unknown, CommandExecution 500; SkillLoad 502; ServiceUnavailable 503.

## Driver pitfalls

1. Do not wait for `session.idle` or `session.status`; use `session.execution.*`.
2. Do not end the turn on `step.ended`, `finish:"stop"` or the prompt's HTTP response.
3. Do not expect one terminal event per prompt. Track `inbox.delivered` for your prompt id, and ignore terminals seen before it.
4. Subscribe and see `server.connected` before prompting. After any reconnect, re-read messages, inbox, active sessions, permissions and forms.
5. Overwrite with `*.ended` text. Key tools by `(assistantMessageID, id)` and remember the name from `input.started`.
6. A repeated `step.started` with the same id means a retry: clear that message's partial content (MU:223-240).
7. Do not promise live tool-argument streaming in this version.
8. Send `decision`, not `reply`, when answering a permission.
9. A bare reject or form cancel stops the whole turn. Send a `message` to let the model continue.
10. Watch descendant sessions for permissions and forms, or a subagent hangs silently.
11. Handle `"global"` forms by location, or MCP tools hang (packages/core/src/mcp/client.ts:442).
12. Never auto-approve requests with `metadata.required`.
13. After a user stop, queued prompts remain and can run later. Cancel them if the user expects a clean stop.
14. Call `/shell` without a short HTTP timeout.
15. Treat `interrupted/shutdown` as paused, not finished.
16. The session can restart by itself after subagent or background work completes.
17. Treat unknown event, error and message types as ignorable.
18. Detect context overflow from the message text or context usage, not the error type.

## Not determined

- Nothing was run: timing, actual event order on the wire, and proxy behaviour are unconfirmed.
- Whether any plugin publishes `session.status`, `session.idle` or tool-input deltas; only `packages/` was searched for the first two, and core/server for the third.
- What emits `superseded` or `inactivity` interrupt reasons; not found in the execution code read.
- `session.asset.*` publishers and conditions; only the schema was read.
- The full list of built-in permission action names and default agent rules (tool catalogue, other analyst).
- How `tool.durable` calls recover after a server restart.
