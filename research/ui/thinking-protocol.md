# Thinking: protocol, SDK and CLI side

Scope: how a stream-json host configures extended thinking and what it receives while the model
thinks. Baseline is Agent SDK 0.3.311 with CLI 2.1.311; deltas for 0.3.325/0.3.326 and
2.1.325/2.1.326 are at the end. How the official extension's webview draws thinking is covered
elsewhere.

Evidence conventions:
- **CONFIRMED** claims cite a file and a byte offset (binaries) or line (text files), with a short
  excerpt. Binary offsets are into `reference/cli-bins/<ver>/x/package/claude`. The embedded JS
  sometimes appears twice; the offset given is the one that was read.
- **INFERRED** claims say why.
- `sdk.d.ts` line numbers refer to `reference/sdk-pkgs/v0.3.311/package/sdk.d.ts` unless noted.
- Recordings: `verification/runs/v2.1.311/mock/thinking/transcript.ndjson` (spawned with
  `--include-partial-messages --model haiku --effort low`, see `verification/run-scenario.mjs:56`
  and `:204-211`) and the 2.1.325 counterpart. Request bodies the CLI sent to the mock API are in
  `verification/runs/v2.1.311/mock-bodies-scenarios2*.ndjson`.

---

## 1. Summary

- **Knobs.** SDK `thinking` (`adaptive` / `enabled{budgetTokens}` / `disabled`, each with optional
  `display: summarized|omitted`), deprecated `maxThinkingTokens`, and `effort`. The SDK turns them into
  `--thinking=adaptive|disabled`, `--max-thinking-tokens N`, `--thinking-display X` and `--effort L`.
  Mid-session you use the `set_max_thinking_tokens` control request for thinking and `apply_flag_settings {effortLevel}`
  for effort. Settings and env: `alwaysThinkingEnabled`, `showThinkingSummaries`, `effortLevel`,
  `maxEffortLevel`, `MAX_THINKING_TOKENS`, `CLAUDE_CODE_DISABLE_THINKING`, `CLAUDE_CODE_EFFORT_LEVEL`,
  `CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING`, `CLAUDE_CODE_THINKING_DISPLAY_UPDATES`,
  `CLAUDE_CODE_DISABLE_ULTRATHINK` (2.1.316+).
- **Budget is ignored on current models.** On any model that supports adaptive thinking, every
  model in the 2.1.311 list does, the API request carries `{type:"adaptive"}` whatever budget was
  given. "Off" is also ignored on models that reject disabled thinking: every listed model reports
  `supportsThinkingOff:false`.
- **Default display in stream-json.** If the host sends no `--thinking-display`, 2.1.311 sends
  `thinking: {type:"adaptive", display:"updates"}` with beta `thinking-display-updates-2026-08-18`.
  This is in the recorded request bodies, and `thinking_display:"updates"` appears on the recorded
  stream events.
- **Wire sequence for one thinking block** (recorded):
  1. `stream_event content_block_start{type:"thinking"}`
  2. `system/thinking_tokens`, then `stream_event thinking_delta`; this pair repeats per delta
  3. `stream_event signature_delta`
  4. `assistant` frame with one `thinking` block, plus `thinking_duration_ms` and `thinking_display`
  5. `stream_event content_block_stop`
- **`system/thinking_tokens`** carries `{estimated_tokens, estimated_tokens_delta,
  user_message_uuid?, uuid, session_id}`. The CLI emits one per `thinking_delta`, with no throttle,
  just before that delta's stream_event. The count is a per-block client-side estimate: `ceil(chars/4)`,
  or the API's `estimated_tokens` when text is withheld. It is not billed usage. The exact figure is
  `result.usage.output_tokens_details.thinking_tokens` / `modelUsage[m].thinkingTokens`.
- **Ultrathink.** In headless mode, typing `ultrathink` only injects a meta reminder. An effort raise to
  `xhigh` needs the 2.1.325+ handshake (`ultrathink_typed_raises` in init, `ultrathink_typed:true` on
  the user message), and that handshake is effectively limited to Anthropic's own clients.
- **Duration.** The CLI already sends it: `thinking_duration_ms` on the thinking assistant frame,
  measured from block start to block stop.

---

## 2. Configuration

### 2.1 SDK options (0.3.311)

| Option | Type | Notes | Evidence |
|---|---|---|---|
| `thinking` | `ThinkingAdaptive \| ThinkingEnabled \| ThinkingDisabled` | `{type:'adaptive', display?}`, `{type:'enabled', budgetTokens?, display?}`, `{type:'disabled'}`. `display?: 'summarized' \| 'omitted'` only. Takes precedence over `maxThinkingTokens`. | CONFIRMED `sdk.d.ts:1940-1952`, `:10081-10108` |
| `effort` | `'low'\|'medium'\|'high'\|'xhigh'\|'max'` | "Works with adaptive thinking to guide thinking depth" | CONFIRMED `sdk.d.ts:1953-1959`, `:709` |
| `maxThinkingTokens` | number, deprecated | "On Opus 4.6, this is treated as on/off (0 = disabled, any other value = adaptive)" | CONFIRMED `sdk.d.ts:1960-1968` |
| `forwardSubagentText` | boolean | Forwards subagent thinking blocks. Without it, subagent requests use `display:"omitted"`. | CONFIRMED `sdk.d.ts:1910`; subagent bodies, §2.4 |
| `Query.setMaxThinkingTokens(n\|null, display?)` | deprecated | Sends `set_max_thinking_tokens`. Accepts `'highlights'`. | CONFIRMED `sdk.d.ts:2975-3000` |
| `Query.applyFlagSettings({effortLevel})` | | Changes effort mid-session. `'max'` is session-only and runs as `high` where unsupported. | CONFIRMED `sdk.d.ts:3001-3030` |
| `Query.updateSettings('userSettings', {effortLevel})` | | Persists effort for the current model without changing the live session | CONFIRMED `sdk.d.ts:3031-3043` |

**Option → ThinkingConfig (SDK side).** CONFIRMED `reference/sdk-pkgs/v0.3.311/package/sdk.mjs` @1298282:
```js
if(fs)switch(fs.type){case"adaptive":ru={type:"adaptive",display:fs.display};break;
case"enabled":ru={type:"enabled",budgetTokens:fs.budgetTokens,display:fs.display};break;
case"disabled":ru={type:"disabled"};break}
else if(Hr!==void 0)ru=Hr===0?{type:"disabled"}:{type:"enabled",budgetTokens:Hr};
```
**ThinkingConfig → argv.** CONFIRMED `sdk.mjs` @1222297:
```js
case"enabled":if(d.budgetTokens===void 0)W.push("--thinking=adaptive");
              else W.push(We("--max-thinking-tokens",d.budgetTokens));break;
case"disabled":W.push("--thinking=disabled");break;
case"adaptive":W.push("--thinking=adaptive");break}
if(d.type!=="disabled"&&d.display)W.push(We("--thinking-display",d.display))}
if(this.options.effort)W.push(We("--effort",this.options.effort));
```
So the argv mapping is:
- `{enabled, budgetTokens:N}` → `--max-thinking-tokens N`
- `{enabled}` with no budget → `--thinking=adaptive`
- `display` → `--thinking-display`, but never for `disabled`
- `effort` → `--effort`

Spare-process claim: a `maxThinkingTokens` passed at claim time becomes `setMaxThinkingTokens` instead
(`research/parity/sdk-0.3.311.pretty.js:38374`).

The official VS Code extension passes `{type:"enabled", budgetTokens:31999, display:"summarized"|undefined}`
or `{type:"disabled"}` (`research/extension-2.1.311.md` §b), so it sends
`--max-thinking-tokens 31999 [--thinking-display summarized]`.

### 2.2 CLI flags and resolution order (2.1.311)

The flags are hidden from `--help`. CONFIRMED @237274416:
```js
new hs("--thinking <mode>","Thinking mode: enabled (equivalent to adaptive), disabled").choices(["enabled","adaptive","disabled"]).hideHelp()
new hs("--thinking-display <display>","How thinking content appears in the response").choices(Cst).hideHelp()
new hs("--max-thinking-tokens <tokens>","[DEPRECATED. Use --thinking instead for newer models] ...").hideHelp()
```
`Cst=["summarized","omitted","highlights"]` (CONFIRMED @219327183).

`--effort <level>` parses through `Pvt`. An unknown value prints a warning and the session uses the default
(CONFIRMED @237283491, @221626310).

**Startup thinking config.** CONFIRMED @237061177:
```js
if(o.thinking==="adaptive"||o.thinking==="enabled")Le={type:"adaptive"}
else if(o.thinking==="disabled")Le={type:"disabled"}
else{let s=process.env.MAX_THINKING_TOKENS?Nu(process.env.MAX_THINKING_TOKENS):o.maxThinkingTokens;
     if(s!==void 0){if(s>0)Le={type:"enabled",budgetTokens:s} else if(s===0)Le={type:"disabled"}}}
Le??=DX()?{type:"adaptive"}:{type:"disabled"};
... let A=MXo({explicitDisplay:gr,isNonInteractive:s,outputFormat:b,verbose:ye}); if(A)Le.display=A;
```
Precedence, highest first:
1. `--thinking`. Note that `enabled` maps to adaptive, so no budget is set.
2. env `MAX_THINKING_TOKENS`. It overrides `--max-thinking-tokens`, so it also overrides what the SDK
   sends for `budgetTokens`.
3. `--max-thinking-tokens`
4. default `DX()`: thinking is on unless `MAX_THINKING_TOKENS=0` or `alwaysThinkingEnabled:false`
   (CONFIRMED `DXo` @220597107).

**Default display (`MXo`).** CONFIRMED @220593740:
- An explicit `--thinking-display` wins.
- Interactive sessions use `summarized` when `showThinkingSummaries` is set, otherwise nothing.
- Non-interactive sessions with `--output-format text`, or `json` without `--verbose`, use `omitted`.
- Otherwise there is no display. This is the case for stream-json.

### 2.3 What actually reaches the API (request builder)

CONFIRMED @229224666 to @229225900:
```js
xk=i.CLAUDE_CODE_DISABLE_THINKING, zu=Qt.type!=="disabled"&&!xk,
tw=zu&&N3n(ht)&&!tm(dt,eQo)&&(Kb==="idle"||Kb==="withoutUpdates"),
vS=!tw?void 0:Qt.display==="highlights"&&LPn()?"omitted":Qt.display;
if(zu&&Pt.thinking.supported)
  if(xot({...})==="adaptive") mp={type:"adaptive",display:vS};
  else{let qa=vui(ht); if(Qt.type==="enabled"&&Qt.budgetTokens!==void 0)qa=Qt.budgetTokens;
       qa=Math.max(1024,Math.min(sT-1,qa)); mp={budget_tokens:qa,type:"enabled",display:vS}}
else if(Qt.type==="disabled"&&Ce()==="firstParty"&&!xk&&Pt.thinking.supported&&!Ih()) mp={type:"disabled"};
... yA=Zon(wO, displayExplicit) ... case"connector_text": mp={...mp,display:"updates"}; push beta thinking-display-updates-2026-08-18
```
What this means:
- **Adaptive models ignore the budget.** `xot` returns `"adaptive"` whenever `HXo(model)` is true.
  `CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING` exempts only the 4.6 models. `HXo` is false only for claude-3,
  opus-4-0/4-1/4-5, sonnet-4-0/4-5 and haiku-4-5 (CONFIRMED `function HXo` @220596584). So
  `budgetTokens` and `--max-thinking-tokens` affect only those older models, where the budget is
  clamped to `[1024, max_tokens-1]`.
- **Off is impossible on always-thinking models.** `Qt=xui(r, Pt.thinking.alwaysOn||…)` (CONFIRMED @229191890)
  rewrites `{type:"disabled"}` into `{type:"adaptive", display: summarized-if-showThinkingSummaries}`
  (CONFIRMED `function xui` @220596044). Even without that rewrite, `{type:"disabled"}` is sent only on
  firstParty and only when the model does not reject disabled thinking (`!Ih()`). SDK changelog 0.3.300 says
  the same: "Changed `thinking: { type: 'disabled' }` and `maxThinkingTokens: 0` to run as adaptive thinking on
  models that can't turn thinking off".
- **`CLAUDE_CODE_DISABLE_THINKING`** removes the thinking param.
- **Display value sent.** `display` is sent only when the model and provider support it (`N3n`: no
  experimental-betas kill switch, and firstParty or a capable model). `Zon` decides the mode
  (CONFIRMED @229009913):
  ```js
  function Zon(e,n){if(e==="summarized"||e==="highlights")return"thinking_and_connector_text";
   if(e==="omitted"&&!n)return"none"; if(e!=="omitted"&&LEn())return"thinking_and_connector_text";
   return Sir()?"connector_text":"none"}   // Sir = CLAUDE_CODE_THINKING_DISPLAY_UPDATES ?? true
  ```
  With no display, or an implicit `omitted`, in a session where `showThinkingSummaries` is unset, the
  request gets `display:"updates"` and the `thinking-display-updates-2026-08-18` beta. A 400/422 that
  rejects this falls back to the session display, then to sending no display field (`Kb` state machine
  @229214330).
- **Token count beta.** `thinking-token-count-2026-05-13` is added whenever the display is supported
  (CONFIRMED @229191890: `if(N3n(ht)&&Pt.thinking.supported&&!wt.includes(d$))wt.push(d$)`).
- **Effort** goes into `output_config.effort`.

**Recorded request bodies** (2.1.311, no `--thinking*` flags, CONFIRMED
`verification/runs/v2.1.311/mock-bodies-scenarios2.ndjson`):
```
subagent        claude-haiku-5-5 thinking={'type':'adaptive','display':'updates'} output_config={'effort':'medium'} max_tokens=128000
subagent_child  claude-haiku-5-5 thinking={'type':'adaptive','display':'omitted'} output_config={'effort':'medium'}
```
Beta header on the same requests (CONFIRMED `mock-requests-scenarios2.ndjson`):
`interleaved-thinking-2025-05-14,…,thinking-token-count-2026-05-13,…,effort-2025-11-24,thinking-display-updates-2026-08-18`.

**Meaning of the display values**:
- `summarized`: summarized reasoning text arrives in `thinking_delta`.
- `omitted`: no thinking text arrives. The API sends `thinking_delta.estimated_tokens` instead. The SDK
  doc says this is "the redacted-thinking phase (where the API otherwise streams only pings)"
  (`sdk.d.ts:6432`).
- `highlights`: one short title per stretch of thinking. Only Anthropic-hosted sessions can use it
  (`sdk.d.ts:5317`).
- `updates`: CLI-internal, not settable through the SDK or `set_max_thinking_tokens`. **INFERRED** from the
  `connector_text` naming and the `narration_block_indexes` doc (@219435413: thinking blocks "whose
  signature the server tagged block_kind 'narration' (server summaries of the prose between tool calls,
  not the model's own reasoning)"). Under `updates`, the visible thinking text is narration-style
  progress text rather than a reasoning summary. The mock cannot show what the real API returns.

### 2.4 Subagents

Headless subagent requests are forced to `display:"omitted"`. The exceptions are `forwardSubagentText`,
exact tools, and async non-cowork agents (CONFIRMED `function Tui` @220594963). The `subagent_child`
bodies above show it.

### 2.5 `set_max_thinking_tokens` (control request)

Wire shape (CONFIRMED `sdk.d.ts:5319-5323`; CLI schema @219694441):
```json
{"type":"control_request","request_id":"…","request":{"subtype":"set_max_thinking_tokens",
  "max_thinking_tokens": 0 | N | null | (absent), "thinking_display":"summarized"|"omitted"|"highlights"|null|(absent)}}
```
Semantics, CONFIRMED in the headless `eso.apply` and `LOn` @252718020:
```js
apply(e,n){if(n!==void 0)this.display=n??void 0,Ult(n!==null);
  if(e===void 0)this.config=LOn(null,this.display,this.config);
  else this.holdsDefault=e===null,this.config=LOn(e,this.display,this.resetAnchor)}
function LOn(e,n,r){if(e===null){if(r)return r.type!=="disabled"?{...r,display:n}:r;
  return n!==void 0&&DX()?{type:"adaptive",display:n}:void 0}
  if(e===0)return{type:"disabled"};return{type:"enabled",budgetTokens:e,display:n}}
```
| Field | Value | Effect |
|---|---|---|
| `max_thinking_tokens` | `0` | Thinking off. Ignored on always-thinking models, see §2.3. |
| `max_thinking_tokens` | `N` (> 0) | Thinking on. N is used as a budget only on non-adaptive models. |
| `max_thinking_tokens` | `null` | Back to the spawn-time config |
| `max_thinking_tokens` | absent | Budget unchanged |
| `thinking_display` | a value | Replaces the session display |
| `thinking_display` | `null` | Clears the override |
| `thinking_display` | absent | Display kept |

- A non-integer value is refused. The error text is `set_max_thinking_tokens: max_thinking_tokens must be
  an integer or null and thinking_display must be "summarized", "omitted", "highlights", or null`
  (@224650607).
- `highlights` errors unless the session is Anthropic-hosted. The budget part still applies
  (`Nl`/`$l` @252718020).
- The reply is an empty success.

### 2.6 Settings and env

| Key | Effect | Evidence |
|---|---|---|
| `alwaysThinkingEnabled` (settings) | `false` disables thinking. Absent or true leaves it on for supported models. | CONFIRMED schema @217973791; `DXo` @220597107 |
| `showThinkingSummaries` (settings) | Interactive default `summarized`. Also stops `updates` from being chosen (`Zon` → `LEn()`). | CONFIRMED @220593740, @229009913 |
| `effortLevel` (settings, `low..xhigh`; also `modelSettings.<model>.effortLevel`) | Persisted effort. `max` is never persisted. | CONFIRMED `sdk.d.ts:9326-9341` |
| `maxEffortLevel` (settings, also per model) | Clamps every effort source, lowest value wins | CONFIRMED `sdk.d.ts:9330-9345` |
| `MAX_THINKING_TOKENS` | `0` disables. `>0` sets a budget. Overrides `--max-thinking-tokens`. | CONFIRMED @237061177 |
| `CLAUDE_CODE_DISABLE_THINKING` | Drops the thinking param from requests | CONFIRMED @229224666 |
| `CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING` | Forces budget mode on opus-4-6 and sonnet-4-6 only | CONFIRMED `xot` @~220596300 (between `xui` and `HXo`) |
| `CLAUDE_CODE_THINKING_DISPLAY_UPDATES` | Default true. False stops `display:"updates"`. | CONFIRMED `Sir` @229009913 |
| `CLAUDE_CODE_EFFORT_LEVEL` | Overrides effort. `unset`/`auto` means no effort param. | CONFIRMED `uT` @221626310 |
| `CLAUDE_CODE_DISABLE_ULTRATHINK` | 2.1.316+. Turns the keyword off. | CONFIRMED 2.1.326 `d0t` @285854701; absent in 2.1.311 |

The interactive `/config` "Thinking mode" toggle writes `alwaysThinkingEnabled: false`, or removes the
key. It is locked on models that reject disabled thinking (CONFIRMED @241733286).

The error a user sees when effort requires thinking names the source to undo:
`unset MAX_THINKING_TOKENS=0`, `remove "alwaysThinkingEnabled": false from settings`, or `start the session
without thinking disabled` (CONFIRMED @228148781).

---

## 3. Model list (`initialize` response → `models[]`)

Recorded 2.1.311 row (CONFIRMED `verification/runs/v2.1.311/mock/thinking/transcript.ndjson` line 2):
```json
{"value":"haiku","resolvedModel":"claude-haiku-5-5","displayName":"Haiku","description":"Haiku 5.5 · …",
 "supportsEffort":true,"supportedEffortLevels":["low","medium","high","xhigh","max"],
 "supportsAdaptiveThinking":true,"supportsAutoMode":true,"supportsThinkingOff":false}
```
All five rows in that recording (default, opus, fable, sonnet, haiku) have `supportsAdaptiveThinking:true`
and `supportsThinkingOff:false`.

Builder, CONFIRMED `function Oue` @221989527:
```js
...h&&{supportsEffort:!0,supportedEffortLevels:ma.filter((E)=>{if(E==="max"&&!gse(s))return!1;if(E==="xhigh"&&!Rvt(s))return!1;return!0})},
...b&&{supportsAdaptiveThinking:!0}, ..., supportsThinkingOff:!Aot(s), ...n.disabled&&{disabled:!0}
```
- `supportsThinkingOff` is `@internal` in the CLI schema (@219380749) and missing from the public
  `ModelInfo` in `sdk.d.ts:1440-1462`. A Go client still receives it.
- There is **no** default-effort field and **no** "supports thinking" field. All non-claude-3 models
  support thinking (`Rui` @220594963).
- The effort the session will actually send is `get_settings` → `applied.effort`, after env, org caps
  and model downgrades (`sdk.d.ts:6271`; 2.1.326 schema @284974464). The recorded haiku default was
  `medium` (request bodies above).

**How a host should build its controls from this:**
- **Thinking toggle:** show it only when the selected row has `supportsThinkingOff === true`. Otherwise
  thinking is always on, and the extension also hides the toggle (CHANGELOG 2.1.300: "the toggle is no
  longer shown for those models"). Off is `thinking:{type:"disabled"}` at spawn, or
  `set_max_thinking_tokens {max_thinking_tokens:0}` mid-session. On again is
  `{max_thinking_tokens:null}`.
- **Effort picker:** show it when `supportsEffort`. Offer exactly `supportedEffortLevels`, which in
  0.3.325+ is already capped by the org limit and `maxEffortLevel`. Set it with `--effort` at spawn and
  `apply_flag_settings {settings:{effortLevel}}` mid-session. Read back `get_settings.applied.effort`.
  Watch for `system/per_turn_effort_changed` (§5.3).
- **Budget slider:** only meaningful when `supportsAdaptiveThinking` is false.
- **Summaries switch:** pass `thinking.display:"summarized"` (`--thinking-display summarized`) to get
  readable thinking text, or `"omitted"` for no text. With nothing set, a stream-json host gets the
  `updates` display.

---

## 4. Wire sequence

### 4.1 Real recording (2.1.311, mock API, `--include-partial-messages`)

From `verification/runs/v2.1.311/mock/thinking/transcript.ndjson`. Lines are trimmed with `…`; the
uuid and session fields are dropped where noted.
```json
{"type":"stream_event","event":{"type":"message_start","message":{"id":"msg_mock0004",…,"content":[],"usage":{"input_tokens":25,"output_tokens":1,…}}},…,"ttft_ms":3,"thinking_display":"updates","api_message_id":"msg_mock0004"}
{"type":"stream_event","event":{"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"","signature":""}},…,"thinking_display":"updates","api_message_id":"msg_mock0004"}
{"type":"system","subtype":"thinking_tokens","estimated_tokens":4,"estimated_tokens_delta":4,"session_id":"9db6…","uuid":"a000…"}
{"type":"stream_event","event":{"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"Mock reasoning."}},…,"thinking_display":"updates","api_message_id":"msg_mock0004"}
{"type":"stream_event","event":{"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"mocksig"}},…,"api_message_id":"msg_mock0004"}
{"type":"assistant","message":{"id":"msg_mock0004",…,"content":[{"type":"thinking","thinking":"Mock reasoning.","signature":"mocksig"}],"stop_reason":null,…},"parent_tool_use_id":null,…,"timestamp":"2026-11-15T18:34:21.146Z","request_id":"req_mock0003","thinking_duration_ms":1,"thinking_display":"updates"}
{"type":"stream_event","event":{"type":"content_block_stop","index":0},…}
{"type":"stream_event","event":{"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}},…}
… text_delta "Done thinkin", "g." …
{"type":"assistant","message":{…,"content":[{"type":"text","text":"Done thinking."}]…}}
{"type":"stream_event","event":{"type":"content_block_stop","index":1},…}
{"type":"stream_event","event":{"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":3}},…}
{"type":"stream_event","event":{"type":"message_stop"},…}
{"type":"result",…,"usage":{…,"output_tokens":3,"output_tokens_details":{"thinking_tokens":0},…},"modelUsage":{"claude-haiku-5-5":{…,"outputTokens":3,…,"thinkingTokens":0,…}},…}
```
The 2.1.325 recording has the identical shape (`verification/runs/v2.1.325/mock/thinking/transcript.ndjson`
lines 6-11). The mock streams one `thinking_delta` per block (`verification/mock-api.mjs:201-204`).
A real API streams many, and the thinking_tokens/thinking_delta pair repeats for each.

### 4.2 Rules for the sequence

1. **Ordering.** The `assistant` frame for a block comes **before** that block's `content_block_stop`
   stream_event. This is CONFIRMED by the recording: the frame is built at stop and yielded before the
   raw event is forwarded. Each content block gets its own `assistant` frame. Frames of one API response
   share `message.id`, and with interleaved thinking several thinking blocks can appear in one turn.
   Key them by `api_message_id` plus `event.index`.
2. **`thinking_display` on stream events.** It is "Set on `message_start`, on a thinking block's
   `content_block_start` and on `thinking_delta` events when the body had a display; absent on every
   other event" (CONFIRMED @219527435). It states what was requested, not how to render. The recording
   matches: `signature_delta` and `content_block_stop` lack it.
3. **Wrapper fields on the assistant frame.** `thinking_duration_ms` and `thinking_display` are sent
   only when the frame's single block is `type:"thinking"`. Redacted thinking does not get them.
   CONFIRMED `function Zn` @234881214:
   ```js
   if(!Array.isArray(n)||e.message.content.length!==1||n.length!==1||n[0]?.type!=="thinking")return{};
   ...r>=1&&{thinking_duration_ms:r},...typeof s==="string"&&{thinking_display:s}
   ```
   `narration_block_indexes` is attached to the same frames when the signature marks narration;
   `narration_hint` only for the `claude-vscode` entrypoint (CONFIRMED `function Ho` @234881214
   region). These keys are never inside `message.content`.
4. **`redacted_thinking`.** The final block is `{type:"redacted_thinking", data}` (api-surface.md
   §content blocks). The stream gives `content_block_start{type:"redacted_thinking"}`, which the CLI
   treats like thinking for spinner state (CONFIRMED @231431707:
   `case"thinking":case"redacted_thinking":s?.("thinking")`), and then no text deltas. **INFERRED** from
   the Messages API contract. No recording contains it.
5. **Summarized vs omitted.**
   - With `summarized`, `thinking_delta.thinking` carries the summary text and the final block's
     `thinking` holds it. **INFERRED**; the mock ignores the display value.
   - With `omitted`, deltas carry `estimated_tokens` instead of text. The final `thinking` string is
     empty and only the `signature` is meaningful. **INFERRED** from the SDK doc (`sdk.d.ts:6432`) and
     the CLI handling `"estimated_tokens"in delta` (@231431707, @235968306).
   - Either way, the `signature` must be kept untouched if a host ever replays history.
6. **Without `--include-partial-messages`** there are no `stream_event` lines. The output filter yields
   `stream_event` only when partial messages are on (CONFIRMED `function*ZR` @255587059:
   `case"stream_event":if(h)yield Up(e,e)`). `thinking_tokens` and the per-block `assistant` frames
   still come.

### 4.3 Thinking duration ("Thought for Ns")

- **Use `thinking_duration_ms` from the assistant frame** whenever it is present. The CLI measures it
  with a monotonic clock from `content_block_start` to `content_block_stop` of that block, at least 1 ms
  (CONFIRMED `Sfr`/`Tfr` @229323165 and `thinkingDurationMs:Sc` @229284949; schema doc @219437301:
  "from its content_block_start to its content_block_stop, so the wait for the response's first token is
  not counted").
- **Fallback** for older CLIs, history replay, and redacted blocks, all of which omit the field:
  record the receive time `t0` of `stream_event content_block_start{type:"thinking"|"redacted_thinking"}`
  and stop at the first of these for the same `api_message_id`/`index`:
  - the `content_block_stop` event,
  - the assistant frame carrying that block,
  - the next `content_block_start`.

  This adds pipe latency only. Without partial messages, the only fallback is the gap between the
  preceding frame and the thinking assistant frame, which is a poor estimate.
- **Do not use the `timestamp` field.** The assistant `timestamp` is when the block finished on the
  originating host and is "for display only; do not order messages by this field" (@219437301 region).
- Resumed or replayed history has no duration. Render the block without one.

---

## 5. `system/thinking_tokens`

### 5.1 Fields

CONFIRMED by the CLI schema @219591692 and `sdk.d.ts:6431-6448`:
```ts
{ type:'system'; subtype:'thinking_tokens'; estimated_tokens:int; estimated_tokens_delta:int;
  user_message_uuid?:string; uuid:UUID; session_id:string }
```
`user_message_uuid` is stamped when the user message that started the turn carried a `uuid`. CONFIRMED
@255800771:
```js
else if(vt.type==="system"&&vt.subtype==="thinking_tokens"){let Zo=Co.fields();yield Zo===void 0?vt:{...vt,user_message_uuid:Zo.user_message_uuid}}
```
The recording has no `user_message_uuid` because the harness sent its user message without a `uuid`.

### 5.2 When it is emitted and what the number means

The headless engine handles each internal `stream_event` like this (CONFIRMED @235977171):
```js
if(h.type==="stream_event"){let V=En(Ot,h.event);if(Ot=V.estimate,V.emission){yield D({type:"system",subtype:"thinking_tokens",
  estimated_tokens:V.emission.estimatedTokens,estimated_tokens_delta:V.emission.estimatedTokensDelta})…}}
```
`En`, CONFIRMED @235968306:
```js
function En(e,s){if(s.type==="content_block_start")return{estimate:0,emission:null};
 if(s.type!=="content_block_delta")return{estimate:e,emission:null};
 let{delta:n}=s;if(n.type==="thinking_delta"){let y;
   if("estimated_tokens"in n&&typeof n.estimated_tokens==="number")y=n.estimated_tokens;
   else if(typeof n.thinking==="string"&&n.thinking.length>0)y=DLo(n.thinking);
   if(y===void 0)return{estimate:e,emission:null};let r=e+y;return{estimate:r,emission:{estimatedTokens:r,estimatedTokensDelta:y}}}
 if(n.type==="signature_delta"&&e>0){let y=Math.ceil(o5n(n.signature.length)/4);
   if(y>e)return{estimate:y,emission:{estimatedTokens:y,estimatedTokensDelta:y-e}}}
 return{estimate:e,emission:null}}
function o5n(e){return Math.round(e*0.75)}  function DLo(e){return Math.ceil(e.length/4)}   // @231427852
```
- **Frequency.** One frame per `thinking_delta` that carries text or `estimated_tokens`. There is no
  throttle on this path. The frame is yielded **before** the stream_event it was derived from, and the
  recording shows that order.
- **Optional extra frame at signature time.** When the signature-derived size, `ceil(round(sigLen*0.75)/4)`,
  exceeds the running estimate, the CLI emits one catch-up frame at `signature_delta`. This matters for
  `omitted` display, where no text arrives.
- **Scope.** `estimated_tokens` is the running total **for the current content block**. It resets to 0
  on every `content_block_start` of any type. `estimated_tokens_delta` is this frame's increment. A host
  that wants a per-turn figure must sum the deltas across blocks.
- **Units.** It is an estimate. From text it is `ceil(chars/4)`: "Mock reasoning." is 15 chars, giving
  4, which matches the recorded `estimated_tokens:4`. From the API, when text is withheld, it is the
  API's own `estimated_tokens` increments, enabled by the `thinking-token-count-2026-05-13` beta
  (**INFERRED**: the CLI adds that beta exactly when it may request a display, see §2.3).
- **Display modes.** It is emitted in every display mode, not only for summarized or omitted. The
  recording shows it with `display:"updates"`.
- **Without partial messages.** The output filter passes `thinking_tokens` regardless of partial
  messages (CONFIRMED `ZR` @255587059: `case"thinking_tokens":…yield e`). That it is still produced
  without `--include-partial-messages` is **INFERRED**: the engine reads internal `stream_event`s
  unconditionally, including for `message_delta` stop_reason in the same loop. No recording runs without
  the flag.
- **Not authoritative.** The SDK doc says "Approximate progress for spinners/pills, not the authoritative
  billed output_tokens" (`sdk.d.ts:6432`). Exact thinking usage arrives only at the end, as
  `result.usage.output_tokens_details.thinking_tokens` and `modelUsage[model].thinkingTokens`, "already
  counted inside outputTokens" (`sdk.d.ts:1473`). Both are 0 in the mock recording because the mock API
  sends no `output_tokens_details`.
- **Not in history.** The CLI's own turn-reader skips these frames when rebuilding transcripts
  (@254375108). They are live-only, and are also forwarded to Remote Control (@255961012).
- **Remote Control path.** A second emitter in the REPL / Remote Control path (`recordApiMetricsEvent`
  @254385485) uses the same per-block estimate. It does not affect `claude -p`.

### 5.3 Related: `system/per_turn_effort_changed`

`{type:"system", subtype:"per_turn_effort_changed", per_turn_effort_active:false}`. It is sent when the
server refuses per-turn effort. From then on an effort change rewrites the prompt cache. CONFIRMED schema
@219620801. `system/init.per_turn_effort_active` carries the starting value, and the recording shows
`true`.

---

## 6. Ultrathink and keyword triggers

### 6.1 Detection

- **Plain test** used for the reminder attachment: `/\bultrathink\b/i`. It is gated by feature flag
  `tengu_turtle_carbon` (default on) in 2.1.311 (CONFIRMED `Aui`/`NCt` @220594963), and also by
  `!CLAUDE_CODE_DISABLE_ULTRATHINK` in 2.1.326 (CONFIRMED `d0t` @285854701).
- **Quote-aware matcher** `da(text, word)`, used for highlighting and the effort raise. CONFIRMED @225001407.
  It returns no match when:
  - the text starts with `/`;
  - the word is inside `` ` `` `"` `'` `<…>` `{}` `[]` `()` spans;
  - the word is preceded by `/`, `\` or `-`;
  - the word is followed by `/`, `\`, `-`, `?`, or a `.` plus a word character.
- **Other keywords** use the same matcher:
  - `ultracode` (`aSt`) opts the turn into the Workflow tool. Setting `workflowKeywordTrigger`.
  - `ultraplan` (`tu`) launches a cloud ultraplan in the interactive UI.
  - `ultrareview` (`X$o`) shows a hint.
- There are **no** older "think hard" / "megathink" triggers: those strings are absent from the 2.1.311
  binary (CONFIRMED by byte count = 0).

### 6.2 Effects

1. **Meta reminder.** Any prompt containing the word gets attachment `ultrathink_effort`. It is rendered
   to the model as a meta user message: `The user included the keyword "ultrathink", requesting deeper
   reasoning on this turn. Reason as thoroughly as the task warrants.` CONFIRMED `bwr` @229832046 and the
   text @231466154. **INFERRED** to apply to stream-json prompts too, since `bwr` is in the shared
   attachment pipeline with no interactivity check.
2. **Effort raise to `xhigh` for that turn** (`ultrathink_boost`). In 2.1.311 it requires a prompt that
   was typed in the terminal composer: `xd(origin)`, `!textNotTyped`, `rU(composerEnter)`, and a
   `preExpansionValue` containing the word. It also requires the model to support `xhigh` with current
   effort below it (`arr`). CONFIRMED `Al` @235670738 and @235965726.
   **INFERRED**: a stream-json message never meets the composer conditions, so 2.1.311 headless hosts
   get only the reminder. The CHANGELOG agrees: 2.1.311 says "Changed `ultrathink` in the interactive
   terminal to run its turn at xhigh effort …", and 2.1.316 says "[VSCode] Changed `ultrathink` to run
   its turn at `xhigh` effort".
3. **Terminal UI.** Rainbow colors, and the notification "Deeper reasoning requested for this turn"
   (@253772764). These are not on the wire.

### 6.3 2.1.325+ handshake

All of these are `@internal` and missing from SDK 0.3.326 `sdk.d.ts`.

- **`system/init.ultrathink_available`.** "True when typing `ultrathink` runs the turn at xhigh effort on
  this frame's `model` … a host colors it only while this is true … After system/per_turn_effort_changed,
  treat this as false until the next init. Absent means unknown". CONFIRMED 2.1.326 @284626246. It
  matches `get_settings.applied.ultrathinkAvailable` (2.1.326 @284974464).
- **`system/init.ultrathink_typed_raises`.** True when a user message carrying `ultrathink_typed:true`
  will raise effort. CONFIRMED same location.
- **User message `ultrathink_typed: true`.** It is "The sender's statement that the person typed
  `ultrathink` in this prompt and was shown the word colored before sending". The CLI raises only if all
  of these hold (CONFIRMED schema @284478352 and check `ZMn` @317584560):
  - the word is found in the text;
  - there are no paste blocks, no `inline_pastes`, no `pasted_content`;
  - `client_platform` is a keyboard or thin client;
  - the session takes the sender for a person.

  The raise itself is done by `Xu` @303264802: `(T.ultrathinkTyped||K_o({composerEnter…}))&&Z8r(n,r,T.ultrathinkTyped)`
  leads to `setTurnEffort("xhigh")`.
- **Gating.** CONFIRMED `IAe`/`Ioi` and the entrypoint helpers @287338995 and @282439128:
  ```js
  IAe = d0t() && (!ge() || hHt()) && ce(model, effort)        // ultrathink_available
  Ioi = d0t() && (!ge() || hHt() || hlo()&&platform∈["remote","remote_desktop","remote_mobile"] || u7()) && ce(…)
  hHt = yd() || xx();  yd = entrypoint==="claude-vscode" && !childSession && !claudecode
  ```
  In a headless session (`ge()`), both flags are true only for the VS Code extension entrypoint, for
  Anthropic's remote and hosted platforms, or under `xx()`. The 2.1.325 mock recording, using the plain
  CLI entrypoint, shows `"ultrathink_available":false,"ultrathink_typed_raises":false`
  (`verification/runs/v2.1.325/mock/thinking/transcript.ndjson` line 4).

### 6.4 What a third-party host should do

- Highlight `ultrathink` only when the newest init says `ultrathink_available:true` (or
  `ultrathink_typed_raises:true`). Treat absent as false.
- Use the same matching rules as `da()`, so quoted words and words in paths are not highlighted.
- Send `ultrathink_typed:true` only under those rules. Otherwise, sending the word just adds the
  "think harder" reminder.
- On `system/per_turn_effort_changed`, drop the highlight until the next init.

---

## 7. Version differences (0.3.311 / 2.1.311 → 0.3.326 / 2.1.326)

| Area | 311 | 325 / 326 | Evidence |
|---|---|---|---|
| SDK `thinking`/`effort`/`maxThinkingTokens` types, argv mapping, `setMaxThinkingTokens` | as §2.1 | **identical** | `sdk.mjs` 326 @1349084, @1392090, @1432817; d.ts diff shows no thinking change |
| CLI flag precedence, default display, request builder (`updates`) | as §2.2-2.3 | **identical** | 2.1.326 @304646549 (flag parse), @295904239 (`zqn`=`Zon`), @296162013 (`display:"updates"`) |
| `thinking_tokens` estimator | `En` | identical (`Mn`) | 2.1.326 @303564473, @303573873 |
| `thinking_duration_ms` / `thinking_display` / `narration_block_indexes` | present | same rules (`_s`) | 2.1.326 @302243262 |
| `supportedEffortLevels` | full `ma` list filtered by model | also capped by org effort cap / `maxEffortLevel` (`mpe(a)`) | 2.1.326 @289829564; SDK-CHANGELOG 0.3.325 |
| `CLAUDE_CODE_DISABLE_ULTRATHINK` | absent | present (2.1.316) | byte counts 0 vs 6; CHANGELOG 2.1.316 |
| init `ultrathink_available`, `ultrathink_typed_raises`; user `ultrathink_typed`; `get_settings.applied.ultrathinkAvailable` | absent | present (`applied.ultrathinkAvailable` only in 326) | §6.3; byte counts 311=0 |
| VS Code ultrathink raise | interactive terminal only | VS Code too (2.1.316, 2.1.317 fix) | CHANGELOG |
| `CLAUDE_CODE_SUBAGENT_EFFORT`; subagents on another model use that model's effort | absent | present (2.1.316/2.1.317) | byte counts; CHANGELOG |
| `set_has_subscribers` control request + `CLAUDE_CODE_STREAM_EVENT_HOLD_MS` (CLI may hold and join `content_block_delta` and `thinking_tokens` lines; none dropped) | absent | present (2.1.325 / SDK 0.3.325) | 0.3.326 `sdk.d.ts:5557-5566`; byte counts |
| Effort-cap retry ("Invalid effort level" → lowers and retries) | no | 2.1.314 | CHANGELOG |
| Wire shape of the thinking sequence | §4.1 | same (2.1.325 recording) | 2.1.325 transcript lines 5-11 |

---

## 8. What a third-party host needs to send and render

### Send

1. **At spawn**, mirroring `ProcessTransport`:
   - `--thinking=adaptive` (or omit it, since adaptive is the default), or `--thinking=disabled`.
   - `--thinking-display summarized` if the UI shows thinking text, or `omitted` for none. Leaving it out
     yields the CLI-chosen `updates` display.
   - `--effort <level>` from the selected model row's `supportedEffortLevels`.
   - Use `--max-thinking-tokens N` only for models with `supportsAdaptiveThinking` false. Remember that
     env `MAX_THINKING_TOKENS` beats it.
   - Add `--include-partial-messages` to get live `thinking_delta` events.
2. **Mid-session:**
   - Thinking on/off: `set_max_thinking_tokens {max_thinking_tokens: 0 | null}`. Only meaningful when
     `supportsThinkingOff`.
   - Display: `set_max_thinking_tokens {thinking_display:"summarized"|"omitted"|null}` with
     `max_thinking_tokens` omitted.
   - Effort: `apply_flag_settings {settings:{effortLevel}}`. To persist the user's choice:
     `update_settings userSettings {effortLevel}`.
3. **Ultrathink:** follow §6.4. Do not send `ultrathink_typed` unless init grants it.

### Render

- **Thinking block lifecycle:**
  - Open a block on `content_block_start{type:"thinking"|"redacted_thinking"}`, keyed by
    `api_message_id` and `index`.
  - Append `thinking_delta.thinking`. Ignore `signature_delta` for display.
  - Finalize from the `assistant` frame's `thinking` block, which carries `thinking` and `signature`.
    It arrives before `content_block_stop`.
  - Collapse on `content_block_stop` or on the first non-thinking block.
- **Empty text:** an empty final `thinking` (omitted display) or a `redacted_thinking` block shows as
  "Thinking…" / "Thought for Ns" with no body.
- **Live counter:** drive it from `system/thinking_tokens`. Show `estimated_tokens` for the open block,
  or sum `estimated_tokens_delta` for the turn, with a "~" prefix. Attribute frames to a send through
  `user_message_uuid` when your user messages carry `uuid`. Swap in the exact
  `usage.output_tokens_details.thinking_tokens` when the `result` arrives.
- **Duration:** `thinking_duration_ms` from the assistant frame, falling back to the timing in §4.3.
- **Summaries:** if `narration_block_indexes` lists a block, label it as a summary. If
  `thinking_display` is `"updates"`, expect narration-like progress text rather than reasoning.
- **Do not show** `thinking_display` as a user-facing mode name. Per the schema it "states which display
  the text was requested with, and nothing about how to show it" (@219527435).
- **Interleaved thinking:** expect several thinking blocks per turn, between tool calls. Each one gets
  its own assistant frame and duration.
