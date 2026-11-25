# Extended thinking in the official VS Code extension: UI presentation and controls

Scope: how the official Claude Code VS Code extension (webview + host) renders thinking blocks and exposes thinking, effort and ultrathink controls. Protocol and SDK semantics are covered elsewhere. This document covers only the parts the extension's UI consumes.

Sources (static reads only):
- 2.1.311: `reference/vsix-2.1.311/x/extension/{webview/index.js, webview/index.css, extension.js, package.json}`
- 2.1.326: `reference/vsix-2.1.326/x/extension/...` (2.1.325 at `reference/vsix-2.1.325/extension/` matches 326 on all the counts checked here)
- CLI output: `verification/runs/v2.1.311/mock/thinking/transcript.ndjson`
- Changelogs: `reference/changelogs/CHANGELOG.md`, `SDK-CHANGELOG.md`

Offsets are character offsets into the named minified file. "W311" means the 2.1.311 webview `index.js`, "H311" the 2.1.311 host `extension.js`, and likewise W326 and H326. The 326 bundle uses different minified names; the logic is the same unless a difference is noted.

---

## Summary

- **Block:** each `thinking` content block becomes a `<details>` disclosure, **collapsed by default**. While the block is streaming the header reads `Thinking...` (three ASCII dots), followed by ` · N tokens` when a live estimate exists. Once the block is complete the header reads `Thought for Ns`. If no timing exists (history or resume, non-streamed, or a stall of more than 30 s) it reads plain `Thinking`. The body is the full thinking text rendered as **markdown**. It streams live, including the unfinished trailing paragraph. A block whose thinking text is empty renders as a static header with no chevron.
- **Duration:** measured with the webview's `Date.now()`. It starts when `content_block_start` creates the partial block and ends at `content_block_stop`. When the final `assistant` message arrives first, which the CLI does, the end is the time of the last delta. The value is shown with `Math.round(ms/1000)`.
- **Expansion state:** one boolean shared by every block in a session view. Clicking any block, or pressing **Ctrl+O** with focus inside the chat, opens or closes all of them.
- **Token count:** comes from `system/thinking_tokens.estimated_tokens`, falling back to `thinking_delta.estimated_tokens`. It appears only inside the header of the block that is currently streaming, never next to the spinner, and the number tweens smoothly.
- **`redacted_thinking`:** no renderer. It falls through to `Unsupported content type: redacted_thinking` (INFERRED). It does count as thinking in folds, aria labels and the spinner mode.
- **"Narration" thinking:** detected by decoding the signature. It renders inline as plain markdown plus ` · summarized` or ` · summary`.
- **Thinking control:** two levels, `"off"` and `"default_on"`. The control is a switch named **"Thinking"** in the chat input's command menu, Model section. It is **hidden when the model reports `supportsThinkingOff:false`**, which is true of every model in the 311 capture. The default is `default_on`, persisted in VS Code `globalState["thinkingLevel"]`. At launch the level maps to `thinking:{type:"enabled",budgetTokens:31999,display}` (CLI flag `--max-thinking-tokens 31999`) or `{type:"disabled"}`. `display` is `"summarized"` only when the Claude setting `showThinkingSummaries` is true; otherwise it is undefined. Mid-session changes use `set_max_thinking_tokens` (31999 or 0); there is no restart.
- **Effort:** shown only when the model has `supportsEffort`. Levels come from `models[].supportedEffortLevels` (default low/medium/high). Labels are Low, Medium, High, Extra high, Max, with "Auto" when unset. The control appears in three places: the Modes popup, the model picker and the command menu. A change is saved to user settings and applied live through `apply_flag_settings`; no `--effort` flag is passed at launch. The UI does not couple effort to the thinking switch.
- **Ultrathink:** absent in 311. In 325/326 the composer paints the word `ultrathink` with an animated rainbow gradient when `ultrathinkAvailable` is true. That flag comes from `system/init.ultrathink_available` or `getSettings().applied.ultrathinkAvailable` and is cleared by `system/per_turn_effort_changed` or a model switch. Nothing in the extension reads `ultrathink_typed_raises`.
- **311 vs 326:** the block, duration, token-count and thinking-control logic is identical. 326 adds the ultrathink highlight, unused `effort-auto` scaffolding, and an `unmarked` effort-slider state. It also removes the unused effort legend glyph.

---

## 1. Thinking block rendering

### 1.1 Component and header text — CONFIRMED
W311 @5185138, component `O_0` (W326 @5208816, `pLt`, identical):
```js
H = Y ? "Thinking..." : Q!==null ? `Thought for ${Math.round(Q/1000)}s` : "Thinking",
W = Y && z ? F(rL5,{estimate:z}) : null;
if(!$.thinking || !$.thinking.trim())
  return <div class="thinking thinkingV2"><div class="thinkingSummary thinkingStatic"><span>{H}</span>{W}</div></div>;
return <details class="thinking thinkingV2" open={V} onToggle={B=>U(B.target.open)}>
         <summary class="thinkingSummary"><span>{H}</span>{W}<Chevron class="thinkingToggle {V?thinkingToggleOpen:''}"/></summary>
         <div class="thinkingContent"><w3 content={$.thinking} streaming={Y?"allText":undefined}/></div>
       </details>
```
- `Y` = `isCurrentlyThinking` = `$.isPartial`, meaning the block is still being streamed. `Q` = `durationMillis`. `z` = `liveThinkingTokenEstimate`. Caller: W311 @5239765, `F(O_0,{…isCurrentlyThinking:$.isPartial,durationMillis:$.durationMillis,liveThinkingTokenEstimate:Q})`.
- While streaming, the header is always `Thinking...`. There is **no live seconds counter**: elapsed time is not shown until the block completes.
- `Thought for 0s` is possible in the block header because it uses `Math.round`. The focus-view fold row clamps to at least 1 s (see 1.6).
- Empty or whitespace-only thinking text gives a static, non-clickable header (`thinkingStatic`, `cursor:default`, no chevron).

### 1.2 Visual style — CONFIRMED (W311 css @277997–278866)
- `.thinkingSummary`: `cursor:pointer; color:var(--app-secondary-foreground); opacity:.8; user-select:none; list-style:none`, native marker hidden. Opacity goes to 1 on hover or when open.
- V2 overrides: `display:inline-flex; align-items:center; gap:4px; font-style:normal`. The chevron is 16×16 with `transition:transform .15s` and rotates 90° when open (`.thinkingToggleOpen{transform:rotate(90deg)}`). The chevron sits **after** the label, and the token count sits between the two.
- `.thinkingContent`: `color:var(--app-secondary-foreground); margin-top:4px; font-weight:400`. The body is dimmed but not italic.
- `.thinkingTokenCount`: `white-space:nowrap; font-variant-numeric:tabular-nums`.

### 1.3 Default collapsed, one expansion state for all blocks, Ctrl+O — CONFIRMED
- The state lives in the chat view: `[q2,f5]=S(!1)` (W311 @5895097). It is passed down to every message as `areThinkingBlocksExpanded:q2, setAreThinkingBlocksExpanded:f5` (callers of `uk(...)` @5918053 and others). It starts as `false`, so blocks are **collapsed**.
- `O_0` uses the prop whenever it is defined (`V=Z!==void 0?Z:G`). Its `onToggle` writes the shared setter, so **toggling one block toggles all of them** in that session view.
- Keyboard: `function S6(K1){if(K1.ctrlKey&&K1.key==="o")K1.preventDefault(),f5((U0)=>!U0)}` (W311 @5895206), attached as `onKeyDown:S6` on the session layout `div` (@5920328). It checks `ctrlKey`, so on macOS too the key is Ctrl+O, not Cmd+O. It is not a VS Code keybinding and does not appear in `package.json`. W326: `Ro` @5935245, `onKeyDown:Ro` @5960257.
- The state is plain React state, not persisted. It resets when the webview reloads.

### 1.4 Duration: events and timestamps — CONFIRMED
Content-block wrapper class `X8` (W311 @3604500–3606100; W326 @3603595):
```js
constructor($,J=!1,...){...; if(this.partial) this.startTime=Date.now()}
updated(){ if(this.lastModifiedTime && Date.now()-this.lastModifiedTime>30000) this.startTime=null;
           this.lastModifiedTime=Date.now(); this.revision++ }
complete(){ this.partial=!1; ...; this.endTime=Date.now() }
adoptTimingFrom($){ this.startTime=$.startTime; this.endTime=$.endTime??($.startTime!==null?$.lastModifiedTime:null) }
get durationMillis(){ if(!this.startTime) return null; if(this.endTime) return this.endTime-this.startTime; return Date.now()-this.startTime }
```
Stream assembler `Yl1.processStreamEvent` (W311 @3671256–3672300):
- `content_block_start` → `new X8(block, true)`. This marks the block partial and sets `startTime = now`.
- `content_block_delta` → applies the delta, then calls `X8.updated()`.
- `content_block_stop` → `X8.complete()`, which sets `endTime = now`.

Final message merge `mR` (W311 @3869981). When an `assistant` message with a `uuid` arrives, it replaces the streamed row that has the same `message.id` and calls `z.content[W].adoptTimingFrom(oldBlock)` for each block index. The new blocks are not partial, so the header switches to `Thought for Ns` as soon as the final message lands.

Ordering in real CLI output: in `transcript.ndjson` the `assistant` message (line 10) arrives **before** `content_block_stop` (line 11). When the timing is adopted, `endTime` is therefore still null and falls back to `lastModifiedTime`, the time of the last delta. In practice: **duration = time of last thinking/signature delta − time of `content_block_start`**, using webview wall-clock time. No CLI timestamps are used.

Cases with no duration, where the header reads plain `Thinking`:
- Messages loaded from history, resume or replay. `uW` builds `new X8(T0(B),!1,H)`, a block that is not partial, so `startTime` is never set (W311 @3600578).
- Remote sessions. The host launches with `includePartialMessages:!M1.env.remoteName` (H311 @3460463; H326 @3419720), so a remote session receives no stream events and no timing.
- A gap of more than 30 s between deltas, which nulls `startTime`.

### 1.5 Live streaming and markdown — CONFIRMED
- The body is the same markdown renderer used for assistant text (`w3`), called with `streaming:"allText"` while partial (W311 @5185782).
- For text blocks, `"settledBlocks"` mode drops everything after the last `\n\n` (`g_1`, W311 @5172338). Thinking uses `"allText"`, which renders the whole buffer including the unfinished trailing paragraph. Thinking text therefore streams token by token, while assistant text appears paragraph by paragraph.
- A collapsed block still streams, but only its header is visible.
- 2.1.311-era changelog line (CHANGELOG.md:1616): "Fixed the chat panel slowing down during long thinking: it no longer re-parses the whole thinking text on every update". This is the block-split incremental parse.

### 1.6 Focus view folding — CONFIRMED
- Applies only when the `claudeCode.focusView` setting is on (`gJ=SJ?pX1(...):null`, W311 @5916435). Runs of hidden steps fold into a single row.
- The fold label comes from `Jb1` (W311 @5482697; W326 `gRe` @5539255). For a thinking-only fold:
  - while thinking streams: `Thinking…` (Unicode ellipsis)
  - after: `` `Thought for ${Math.max(1,Math.round(thinkingMillis/1000))}s` ``
  - with no timing: `Thinking`
- `thinkingMillis` is the **sum** of `durationMillis` over the completed `thinking` and `redacted_thinking` blocks in the fold (`la0`, W311 @3644167).
- The live fold indicator `qf0` returns `Thinking…` when `thinkingStreaming` is set, and the fold dot shows progress (`fI5`).
- Changelog (CHANGELOG.md:5319): "thinking-only folds show 'Thought for Ns' and re-collapse when their turn completes".

### 1.7 `redacted_thinking` — mix of CONFIRMED and INFERRED
- CONFIRMED: the stream assembler ignores `thinking_delta` for `redacted_thinking` blocks (W311 @3673515).
- CONFIRMED: `redacted_thinking` counts as thinking in four places: fold timing (@3644167), the aria label `"Claude, thinking"` (`VT0`, @5256043/5256321; W326 @5278586), the spinner mode `"thinking"` (@5450066), and the "hidden step" classification (@5408634).
- INFERRED: the per-block renderer `aw5` (W311 @5238037–5240000) has branches for text, image, document, tool_use, tool_result, fallback and thinking, but none for `redacted_thinking`. Nothing upstream filters it out: `uW` filters only `fallback`. A redacted block would therefore render as `<div class="unknownContent">Unsupported content type: <code>redacted_thinking</code></div>` in secondary color. In 311 the string `redacted_thinking` appears exactly 7 times and none of them is in `aw5`.

### 1.8 "Narration" thinking and `display:"summarized"` — CONFIRMED mechanics, partly INFERRED meaning
- `hP(block)` (W311 @5181493) base64-decodes `block.signature`, walks protobuf field 2 → 1 → 8, and returns true if that string equals `"narration"`. Such blocks skip the disclosure and render via `K_0` as inline markdown, followed by a hint from `narration_hint` on the assistant message (`uW` reads `"narration_hint"in $`):
  - `hidden` → no hint
  - `faint` → ` · summary`
  - otherwise → ` · summarized`
  Hint style: `.hint{color:var(--app-secondary-foreground);user-select:none}`. Narration blocks count as visible text: they are not folded and the aria label is "Claude".
- `display:"summarized"` adds no UI branch. A summarized thinking block is an ordinary `thinking` block and renders through `O_0` exactly as in 1.1.
- INFERRED: when `display` is undefined, the CLI or API default applies. On models whose default omits thinking text, the block arrives with an empty `thinking` field, and the webview shows the static non-expandable header (`Thought for Ns` with no chevron). That would explain why the `!$.thinking.trim()` branch exists.

### 1.9 Aria and spinner side notes (for the spinner researchers)
- `WR5="Claude, thinking"` is used as the assistant row's `aria-label` when the row contains only thinking (W311 @5256043; W326 @5278586).
- Spinner mode `QI5` (W311 @5450066; W326 @5473214) returns `"thinking"` when the last partial block is `thinking` or `redacted_thinking`. Other values: `"tool-input"`, `"responding"`, `"tool-use"`, `"requesting"`. The value goes only to the plugin-drawn Spinner (`mode:W` in `fk0`). The built-in spinner word/verb is not changed by thinking.

---

## 2. Thinking token count — CONFIRMED

Sources of the estimate:
1. **Typed message**: `ea1($)` checks for `type==="system" && subtype==="thinking_tokens" && typeof estimated_tokens==="number"` (W311 @3721399). In `processMessage` (W311 @3848538) it sets `this.hasTypedThinkingTokens=!0; this.thinkingTokenEstimate.value=J.estimated_tokens; return`. The value is **absolute**: `estimated_tokens` is used and `estimated_tokens_delta` is ignored.
2. **Fallback**: if a `thinking_delta` carries `estimated_tokens`, the assembler sums them (W311 @3671658). The session callback drops these once a typed message has been seen: `(Q)=>{if(Q!==void 0&&this.hasTypedThinkingTokens)return;this.thinkingTokenEstimate.value=Q}` (W311 @3764246; W326 @3779260).

When it resets to `undefined`: on `message_start`, on **every** `content_block_start` (including the following text block), on `message_stop` (all in the assembler), and when `busy` goes false (`w5(()=>{if(!this.busy.value)this.thinkingTokenEstimate.value=void 0})`, @3764924). Resets pass the typed-message guard because they are `undefined`. Only the main agent's assembler reports; subagent streams (`parent_tool_use_id` set) pass no callback.

Display:
- The value goes only to `SL → aw5 → O_0` as `liveThinkingTokenEstimate` (W311 @5931328). It renders only when `isCurrentlyThinking && estimate` (`W=Y&&z?…`). **It never appears next to the spinner, in the footer, or in completed blocks.** In 311 `thinkingTokenEstimate` is referenced only at @3758408 (decl), @3764246, @3764924, @3848582 and @5931356.
- Format `$r1` (W311 @3721582): `n<1000 ? "N tokens" : (n/1000).toFixed(1)+"k tokens"`; `≤0` or undefined renders nothing. It is prefixed with ` · `, for example `Thinking... · 1.2k tokens`.
- Smoothing `Lt0`/`Jr1` (W311 @3721700–3722500; W326 `Nen` @3734639): the first value animates up from 0 over 1200 ms. Each later increase interpolates linearly from the currently displayed value to the new value over a duration equal to the time since the previous update, clamped to 300–3000 ms. A decrease jumps immediately. A 100 ms `setInterval` re-renders, and the displayed value is floored.
- Real CLI frame (transcript line 7), emitted right after `content_block_start` of the thinking block: `{"type":"system","subtype":"thinking_tokens","estimated_tokens":4,"estimated_tokens_delta":4,...}`.

Other thinking indicators: the fold `Thinking…` and progress dot (1.6), and the aria label (1.9). There is no thinking badge in the composer or footer.

---

## 3. Thinking control

### 3.1 Levels and where the control lives — CONFIRMED
- The level is a string with two values in use: `"off"` and `"default_on"`. No others are produced anywhere in the bundles.
- UI: `Wb0` (W311 @5338611; W326 `PRt` @5363070), registered in a `w5` effect (W311 @5909918):
```js
if(!J.currentModelSupportsThinkingOff.value){ $.unregisterAction("toggle-thinking"); return }
let Z=J.thinkingLevel.value!=="off";
$.registerAction({id:"toggle-thinking",label:"Thinking",description:"Toggle extended thinking mode",
  trailingComponent:F(jZ,{isOn:Z}),keepMenuOpen:!0},"Model",()=>{J.setThinkingLevel(Z?"off":"default_on")})
```
- It is an item in the chat input's **command menu**, section **"Model"**, with an on/off switch and `keepMenuOpen`. Section order (W311 @4941399): `model, effort-level, ultracode, toggle-thinking, switch-models-on-flag, account-usage`. W326 inserts `effort-auto` after `effort-level`.
- There is no footer button, no slash-command alias in the webview's local list `_T5`, and no keybinding.
- **Hidden** when the current model's `supportsThinkingOff===false`. The value comes from `models[]` in the CLI `initialize` response, and the default when the field is absent is `true` (`currentModelSupportsThinkingOff=…supportsThinkingOff??!0`, W311 @3760405). In the 311 capture every model (default, opus, fable, sonnet, …) reports `"supportsThinkingOff": false`, so **the switch is not shown for current models**. Changelog CHANGELOG.md:1690: "[VSCode] Fixed the Thinking toggle switching to Off on models that always think; the toggle is no longer shown for those models."

### 3.2 Default and persistence — CONFIRMED
- Host: `getThinkingLevel(){let $=this.context.globalState.get("thinkingLevel");return $?$:"default_on"}` and `setThinkingLevel($){this.context.globalState.update("thinkingLevel",$)}` (H311 @1490028; H326 @1383434). The value lives in VS Code **globalState**, so it applies to every workspace on the machine. It is not written to the CLI `settings.json`.
- The host sends it to the webview as `init_response.state.thinkingLevel` and in pushed state (H311 @3182580, @3244850).
- Webview: `thinkingLevel = thinkingLevelOverride ?? connection.config.thinkingLevel ?? "off"` (W311 @3761338). The override is seeded from config (@3766544). `"off"` applies only if config is missing.
- The webview passes the level into `launch_claude` (`thinkingLevel:Y`, W311 @3451305 and @3792371).

### 3.3 Mapping to SDK options and CLI flags — CONFIRMED
H311 @3091147 (H326 `Pte` @2989970):
```js
var $51=31999;
function J51(level, showThinkingSummaries, defaultOn){
  if(level==="off") return {type:"disabled"};
  return {type:"enabled", budgetTokens:$51, display:(showThinkingSummaries ?? defaultOn) ? "summarized" : undefined};
}
```
- `showThinkingSummaries` = `cachedClaudeSettings.effective.showThinkingSummaries ?? cachedUserSettings.showThinkingSummaries`, used only if it is a boolean (H311 @3243271). This is the Claude Code `settings.json` key `showThinkingSummaries`. Its schema text (H311 @2558668) reads: "Request API-side thinking summaries and show them in the conversation and in the transcript view (ctrl+o)."
- `thinkingSummariesDefaultOn(){return!1}` in VS Code. As a result **`display` is `"summarized"` only when the user set `showThinkingSummaries:true`, and is otherwise undefined**. `false` and unset behave the same.
- Launch: `spawnClaude(..., J51(Y, getShowThinkingSummariesSetting(), thinkingSummariesDefaultOn()), ...)` (H311 @3130269) ends up as `thinking:G` in the query options (@3460463).
- Embedded SDK, options to flags (H311 @2686600):
  - `enabled` with a budget → `--max-thinking-tokens 31999`
  - `enabled` without a budget, or `adaptive` → `--thinking=adaptive`
  - `disabled` → `--thinking=disabled`
  - when the type is not disabled and `display` is set → `--thinking-display summarized`
- The extension always sends the fixed budget of 31999 when thinking is on; it never sends `adaptive`. SDK-CHANGELOG 0.3.300: "`thinking:{type:'disabled'}` and `maxThinkingTokens:0` run as adaptive thinking on models that can't turn thinking off."

### 3.4 Mid-session change — CONFIRMED
- Webview `setThinkingLevel` sets the override, then sends request `{type:"set_thinking_level",thinkingLevel}` (W311 @3825045 and @3465839). Connection-level config is updated optimistically.
- Host handler (H311 @3226926; H326 @3138657):
```js
let Q=J51(J, getShowThinkingSummariesSetting(), thinkingSummariesDefaultOn());
if(Q.type==="enabled") await X.query.setMaxThinkingTokens(Q.budgetTokens??31999, Q.display??null);
else await X.query.setMaxThinkingTokens(0);
await this.settings.setThinkingLevel(J);
```
- On the wire: control request `{subtype:"set_max_thinking_tokens", max_thinking_tokens:31999|0, thinking_display:"summarized"|null}` (H311 @2721562). **There is no process restart.** The globalState write happens after the control request succeeds.

---

## 4. Effort picker — CONFIRMED

### 4.1 Levels and labels
- Levels come from `models[i].supportedEffortLevels` in the `initialize` response, defaulting to `["low","medium","high"]`. Current models list `low, medium, high, xhigh, max`.
- Shown only if `supportsEffort` (W311 @5727554: `if(H1?.supportsEffort) I=$.effortLevel.value, C=H1.supportedEffortLevels??["low","medium","high"] …`).
- Labels (W311 @5455090): `{low:"Low",medium:"Medium",high:"High",xhigh:"Extra high",max:"Max"}`; `sP(undefined)` → `"Auto"`.
- Optional warning when `experimentGates.tengu_proud_clover && level==="max"`: "May use excessive tokens resulting in long response times or overthinking. Use sparingly for the hardest tasks." It is shown as `⚠ …` (`E81`).

### 4.2 Where the control appears
1. **Modes popup** (footer permission-mode button `wy0`, W311 @5717417). Below the mode list sits a divider and then an "Effort (Label)" row with a slider (`b81`). Clicking the row cycles to the next level (`title:"Click to cycle effort level"`), and the slider sets a level directly. An **Ultracode** switch row follows when available.
2. **Model picker popup**: an effort section that runs the `effort-level` command (W311 @5696044).
3. **Command menu**, Model section: action `{id:"effort-level",label:"Effort",labelSuffix:"(Label)",description:"Set how hard the model tries",trailingComponent:<slider>}`. Clicking it cycles `(i+1)%n` (W311 @5912117; W326 @5952041).
- The model pill shows `"<model> <EffortLabel>"` (`modelPillEffort`), only once a level is known (`uk0`, @5455167; `sb1`, @5696295).

### 4.3 Mapping and persistence
- `setEffortLevel(level)` calls `applySettings({effortLevel:level, ...(ultracode&&{ultracode:true})})` (W311 @3827211).
- Host `apply_settings` (H311 @3232115, with the writable-settings table `Uq` @3251846: `effortLevel` goes to the `userSettings` layer):
  1. Save through the CLI with `query.updateSettings("userSettings",{effortLevel})` (`saveEffortLevelThroughCli`, @3238178). SDK changelog: this "is saved for the session's current model as `/effort` saves it". If that call is unsupported, the host writes `~/.claude/settings.json` directly.
  2. Apply live with `query.applyFlagSettings({effortLevel})`, which sends the `apply_flag_settings` control request.
  3. Re-read with `getSettings().applied`.
- **No `--effort` flag** is set by the extension at launch: the `effort` option is absent from the query options at H311 @3460463. The initial level is seeded from `claudeSettings.applied.effort ?? settings.effortLevel` (W311 @3766544), and the CLI's `applied.effort` can override what is displayed (`adoptAppliedEffort`).
- Interaction with thinking: **none in the UI**. The two controls are independent. On models where `supportsThinkingOff` is false, effort is the only depth control the extension exposes (INFERRED from 3.1).

---

## 5. Ultrathink

### 5.1 2.1.311 — CONFIRMED absent
`ultrathink` has 0 occurrences in W311 and H311. Changelog: 2.1.316 "[VSCode] Changed `ultrathink` to run its turn at `xhigh` effort and show in a rainbow in the chat box, as in the terminal"; 2.1.317 "[VSCode] Fixed `ultrathink` not raising effort for its turn or showing its rainbow when telemetry is off".

### 5.2 2.1.325/326 composer highlight — CONFIRMED
- Availability signal `ultrathinkAvailable` (W326 @3775045, initially `false`) is set from these sources:
  - `system/init`: `if(e.subtype==="init"&&e.ultrathink_available!==void 0&&(currentResolvedModel===void 0||sameModel(currentResolvedModel,e.model))) this.ultrathinkAvailable.value=e.ultrathink_available` (W326 @3861750).
  - `getSettings().applied.ultrathinkAvailable===true` (`adoptAppliedEffort`, W326 @3842784).
  - Reset to `false` on `system` subtype `per_turn_effort_changed` (W326 @3861879) and on every model switch (`setModel`, W326 @3840627).
- `ultrathink_typed_raises` is **not referenced** in any bundle (0 hits in W/H 311/326). INFERRED: the CLI handles the raise itself.
- Detection, `vOt(text, pastes, 50000)` → `zOn(text,"ultrathink")` (W326 @5686582–5687500):
  - Skip if the trimmed input starts with `/` or is longer than 50 000 characters.
  - Pasted texts are masked out. Tags and `<system-reminder>` blocks are stripped before the "any match?" test.
  - Matches use `\bultrathink\b`, case-insensitive.
  - Skip matches inside paired delimiters: `` ` ``, `"`, `'` (when not an apostrophe), `<tag>`, `{}`, `[]`, `()`.
  - Skip when preceded by `/`, `\` or `-`, or followed by `/`, `\`, `-` or `?`, or followed by `.` and a word character (file names).
- Rendering (W326 @5822779–5823400): the composer has a mirror overlay. When `ultrathinkAvailable`, each match becomes a `<span class="ultrathinkWord">`. Overlap priority is `mention > ultrathink > misspelled` (`rOt`).
- CSS (W326 css):
```css
.ultrathinkWord{color:#0000;
  background-image:linear-gradient(100deg,transparent 40%,var(--app-ultrathink-shine) 50%,transparent 60%),var(--app-ultrathink-rainbow);
  background-size:300% 100%,100% 100%;background-repeat:no-repeat;
  -webkit-background-clip:text;background-clip:text;box-decoration-break:clone;
  animation:1.4s linear 2 ultrathinkShine}
@keyframes ultrathinkShine{0%{background-position:100% 0,0 0}to{background-position:0 0,0 0}}
/* disabled under prefers-reduced-motion and .vscode-reduce-motion */
```
  - Dark: `--app-ultrathink-rainbow:linear-gradient(90deg,#eb5f57,#f58b57,#fac35f,#91c882,#82aadc,#9b82c8,#c882b4)` with shine `#ffffffb3`.
  - Light and high-contrast-light: `linear-gradient(90deg,#c8322d,#cd5f1e,#a57800,#2d823c,#2864b9,#5a41aa,#a53c82)` with shine `#ffffff73`.
- No other keyword (think, megathink, …) is highlighted. The webview does not rewrite the prompt; the word is sent as typed.

---

## 6. package.json settings and keybindings — CONFIRMED
- **No thinking, effort or ultrathink settings, commands or keybindings** in either version.
- The only related contribution is `claudeCode.focusView` (boolean, default false, scope application), with command `claude-vscode.toggleFocusView` on `ctrl+alt+f`. It controls whether thinking-only runs fold into "Thought for Ns" rows.
- 326 adds only `claudeCode.promptSuggestions` and drops the `claude-vscode.createWorktree` command; neither is related to thinking.
- Thinking-relevant configuration lives elsewhere:
  - VS Code globalState `thinkingLevel`
  - Claude `settings.json`: `showThinkingSummaries`, `effortLevel`
  - Env var `CLAUDE_CODE_DISABLE_ULTRATHINK`, read by the CLI (changelog 2.1.316)
- The hard-coded webview key Ctrl+O (1.3) is the only thinking keybinding.

---

## 7. 2.1.311 → 2.1.326 differences

| Area | 311 | 326 |
|---|---|---|
| Block component, labels, CSS | `O_0` | `pLt`, byte-identical logic and CSS classes `*_aHyQPQ` |
| Duration (`X8` timing, 30 s reset, `adoptTimingFrom`) | same | same (@3603595) |
| Fold label | `Jb1` | `gRe`, same strings |
| Token count source, format, tween | same | same (`zGe` @3734410, `HGe`, `Nen`) |
| Ctrl+O shared expansion | same | same |
| Thinking switch (`toggle-thinking`, hidden if `!supportsThinkingOff`) | same | same |
| Host mapping (31999, summarized iff `showThinkingSummaries`, `set_max_thinking_tokens`) | `J51` | `Pte`, same |
| globalState default `default_on` | same | same |
| Effort UI | Modes popup, model picker, command menu; unused 5-dot "effort legend" next to the input, gated off (`SJ=!0`, @5778730) | Same three surfaces. Adds `effortAutoControl` (stub returning undefined), an `unmarked` slider prop, `effort-auto` ids and CSS (`effortAutoLabel`, `effortRowMuted`), all inert. Legend removed. |
| Ultrathink | none | composer rainbow, `ultrathinkAvailable` from `system/init.ultrathink_available` / `applied.ultrathinkAvailable`, cleared on `per_turn_effort_changed` |
| Host CLI keybinding schema | n/a | lists `effortSlider:adaptive` (CLI TUI keybinding name embedded in host schema; not a VS Code UI) |

---

## What a third-party panel needs to implement

### States per thinking block
| State | Condition | Header | Body |
|---|---|---|---|
| streaming | `content_block_start{type:"thinking"}` seen, no final `assistant` yet | `Thinking...` + optional ` · {N tokens}` | collapsed by default; if expanded, live markdown of the full buffer including the partial last paragraph |
| done (timed) | final `assistant` message replaced the partial, or `content_block_stop` | `Thought for {round(ms/1000)}s` | markdown, collapsible |
| done (untimed) | loaded from history or resume, remote/no partials, or a delta gap of more than 30 s | `Thinking` | markdown, collapsible |
| empty text | `thinking.trim()===""` | same label rules, **static** (no chevron, not clickable) | none |
| narration | signature protobuf 2→1→8 == `"narration"` | none: render inline markdown + ` · summarized` (or ` · summary` if `narration_hint:"faint"`, nothing if `"hidden"`) | n/a |
| redacted | `redacted_thinking` | official build shows "Unsupported content type". A panel should instead show a static `Thinking` / `Thought for Ns` row (recommended deviation) | none |

### Timing algorithm
1. On `content_block_start`, record `start=now` for that index.
2. On each delta, if `now-lastDelta>30000` then `start=null`; set `lastDelta=now`.
3. On `content_block_stop`, set `end=now`.
4. When the full `assistant` message for the same `message.id` arrives, set `end ??= (start? lastDelta : null)`.
5. Duration is `end-start`.

### Token count
- Keep one per-session `estimate`.
- On `system/thinking_tokens`, set `estimate=estimated_tokens` (absolute) and mark it typed.
- Otherwise sum `thinking_delta.estimated_tokens`, if present, until a typed value is seen.
- Clear it on `message_start`, on every `content_block_start`, on `message_stop`, and when the turn ends.
- Show it only in the header of the block that is currently streaming, as ` · N tokens` or ` · X.Yk tokens`.
- Optionally tween linearly over the interval between updates, clamped to 300–3000 ms, starting from 0 over 1200 ms.
- Do not show it next to the spinner. The official extension never does.

### Expansion
- One boolean per chat view, default `false`, shared by all thinking blocks.
- Clicking any header flips it for all blocks.
- Ctrl+O, with focus inside the chat view, toggles it. It is not persisted.

### Thinking control
- Levels: `off` | `default_on`. Default `default_on`, persisted globally (per machine).
- Show a "Thinking" on/off switch only when the selected model's `supportsThinkingOff !== false`, using `models[]` from `initialize`. Hide it otherwise. The official extension places it in the command menu, Model section, after Model, Effort and Ultracode.
- Launch flags:
  - on: `--max-thinking-tokens 31999`, plus `--thinking-display summarized` only if the user's Claude settings have `showThinkingSummaries:true`
  - off: `--thinking=disabled`
- Mid-session change: control request `{subtype:"set_max_thinking_tokens", max_thinking_tokens: on?31999:0, thinking_display: summarized?"summarized":null}`. No restart. Persist the level after success.

### Effort control
- Show it only if `model.supportsEffort`. Levels come from `supportedEffortLevels` (fallback low/medium/high). Labels: Low, Medium, High, Extra high, Max; "Auto" when unset.
- Interaction: a click cycles to the next level and a slider picks one directly. Show the label in the model pill.
- On change, call `update_settings`/`updateSettings("userSettings",{effortLevel})` (fall back to writing `~/.claude/settings.json`), then `apply_flag_settings {effortLevel}`, then `get_settings` to read back `applied.effort`.
- Seed the initial value from `getSettings().applied.effort`.
- The official extension does not pass `--effort` at launch.
- Optional: show a ⚠ notice for `max`.

### Ultrathink (2.1.316+ behaviour)
- Track `ultrathinkAvailable`:
  - set from `system/init.ultrathink_available`, only if init's model matches the selected model
  - set from `getSettings().applied.ultrathinkAvailable`
  - clear on `system/per_turn_effort_changed` and on model switch
- While it is true, paint whole-word, case-insensitive `ultrathink` in the composer with the rainbow gradient text and a two-pass shine animation, using the exclusions in 5.2. Respect reduced motion.
- Send the prompt unchanged; the CLI does the effort raise.

### Focus view (optional)
- Fold runs of thinking-only steps into one row.
- Row label: `Thinking…` while streaming, `Thought for {max(1,round(sum/1000))}s` after (sum over the run's thinking blocks), `Thinking` with no timing.
- Re-collapse when the turn completes.
