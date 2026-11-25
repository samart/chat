# Official VS Code extension: the "working" spinner (webview + host)

Checked 2026-11-25 against `anthropic.claude-code` **2.1.311** (`reference/vsix-2.1.311/x/extension/`) and **2.1.326** (`reference/vsix-2.1.326/x/extension/`), with 2.1.325 (`reference/vsix-2.1.325/extension/`) spot-checked on the host side. Static reads only; nothing under `reference/` was executed. Offsets are character offsets (re-find them with `tools/ctx.py`). Unless marked "326", offsets are into the 2.1.311 files:

- Webview: `webview/index.js` (W311 / W326), `webview/index.css` (C311 / C326)
- Host: `extension.js` (E311 / E326)

**CONFIRMED** = read in code (offset + excerpt). **INFERRED** = deduced; the reason is given.

Scope: the extension's own spinner. The CLI-side spinner verbs and the thinking display are covered by other researchers. Thinking-related findings noticed along the way are listed in section E8.

---

## Summary (answers to questions 1-9)

1. **Component.** One React component draws the indicator (minified `uE1` in 311, `OTe` in 326). Two wrappers mount it: `N81` (plain) and `fk0` (used when the CLI "engine surface"/mods layer exists, which lets a plugin redraw the label). It shows **only** three things: an animated glyph (12 frames at 120 ms, coloured by permission mode), the verb with `"..."` appended and a left-to-right "decode" text effect (40 ms per character), and a visually hidden screen-reader label. It shows **no** elapsed time, token counts or arrows, "esc to interrupt", tips or shimmer (CONFIRMED by reading the component; the strings do not exist in the webview). Interrupting is done with the composer's Send button, which becomes "Stop" while busy.
2. **Default verbs.** There are **82** verbs, hard-coded in the **webview** bundle (`SE1` @W311 5404258). They are not read from the CLI or the host. The list is identical in 311 and 326 (CONFIRMED, same array).
3. **`claudeCode.spinnerVerbs`.** The host reads it with `workspace.getConfiguration("claudeCode").get("spinnerVerbs")` and validates it with zod `{mode: enum["append","replace"], verbs: string[].min(1)}`. An invalid value or an empty `verbs` gives `undefined`. The host sends the result as `spinnerVerbsConfig` in the init/`update_state` payload and pushes it again on `onDidChangeConfiguration`. The webview merges it: no config → defaults; `replace` → user verbs (defaults if empty); otherwise → `[...defaults, ...verbs]`. **The CLI's own `spinnerVerbs` (from settings.json / `get_settings`) is not honoured.** The webview never reads `claudeSettings.effective.spinnerVerbs`; the only `spinnerVerbs` strings in the webview are the `spinnerVerbsConfig` prop. The webview does read `claudeSettings.effective.prefersReducedMotion` (CONFIRMED).
4. **Rotation.** Uniform `Math.random()` pick from the merged list. One word is picked when the component mounts, then it is replaced after **2 s, then +3 s, then every 5 s** (changes at about t = 2, 5, 10, 15, 20 s …). There is no seed and no repeat avoidance, so the same word can be picked twice in a row. The schedule restarts whenever the spinner remounts, which happens each time `busy` becomes true and after each permission prompt is answered (the spinner unmounts while a prompt is pending) (CONFIRMED).
5. **States.** Only four things change the indicator: (a) `busy`, which shows or hides it: set true on local send and on `system/init`, set false on `result`; (b) a pending permission request, which **hides** it; (c) `system/status` with `status:"compacting"`, which sets the label to "Compacting"; (d) hook counters carried on `system/status` (`startupHooksRunning`, `userPromptSubmitHooksRunning`), which set the label to "Running start-up hooks" / "Running UserPromptSubmit hooks". Model streaming, thinking, tool running, `tool_progress`, `system/api_retry` and queued messages do **not** change the spinner. `api_retry` is not referenced anywhere in the webview or host; `tool_progress` is dropped. Only the mods path computes a `mode` (requesting / thinking / responding / tool-input / tool-use) from the last message, and it passes that only to a plugin. The live region announces "Claude is working." / "Ready for your input." / "Compacting conversation." / "Message queued." and similar.
6. **Completion text.** **None.** The spinner simply unmounts on `result`. There is no past-tense list and no "Worked for 12s" line; the only "… for Ns" strings are the thinking block's "Thought for Ns" (CONFIRMED absence).
7. **Tips.** **None in the extension.** `spinnerTipsEnabled` / `spinnerTipsOverride` appear only in the host's bundled copy of the CLI settings schema (E311 2543575). The webview never reads them (CONFIRMED absence in the webview).
8. **Reduced motion.** Motion is reduced if any of these is true: the OS media query `(prefers-reduced-motion: reduce)`, the webview body class `vscode-reduce-motion` (watched with a MutationObserver), or the CLI setting `prefersReducedMotion === true` (from `get_settings`). Reduced motion gives a static glyph `✻` and the label shown instantly (no decode effect). Accessibility: the glyph and the visible label are `aria-hidden`; a visually hidden span says "Claude is working" / "Compacting conversation" / the hook text; a separate polite live region announces state transitions.
9. **311 vs 326.** **Functionally identical.** The spinner, verb list, merge, rotation, decode effect, label overrides, mount gate, `system/status` handling and announcer strings normalise to the same code. The differences are cosmetic or structural: CSS `.icon_hc5dvw` dropped `font-size:1.5em` (the inline `font-size:16px` already won, so no visual change); `@keyframes fadeIn` is now module-scoped (`fadeIn_07S1Yg`); the host builds the init payload from a shared `getCurrentState()`, so `getSpinnerVerbsConfig` has 2 call sites instead of 3. The `package.json` schema for `claudeCode.spinnerVerbs` is unchanged.

---

## Evidence

### E1. The spinner component (question 1)

**CONFIRMED**, W311 @5403376 (`uE1`):

```js
function uE1({size:$=16,permissionMode:J,status:Z,startupHooksRunning:X=0,userPromptSubmitHooksRunning:Y=!1,
  prefersReducedMotionSetting:Q,word:z,maxLen:G,label:q}){
  let V=hE1()||Q===!0,[U,H]=S(0);
  i(()=>{if(V)return;let D=setInterval(()=>{H((M)=>(M+1)%eI0.length)},120);return()=>clearInterval(D)},[V]);
  let W=z;
  if(Z==="compacting")W="Compacting";else if(X>0)W=tI0;else if(Y)W=vu;
  let B=W+"...",K=Gb5(B,Math.max(G+3,B.length),V||W===vu);
  return R("div",{className:P81.container,"data-permission-mode":J,children:[
    F("span",{"aria-hidden":"true",className:P81.icon,style:{fontSize:`${$}px`},children:V?zb5:eI0[U]}),
    F("span",{"aria-hidden":"true",className:P81.text,children:q??K}),
    F("span",{className:cG.visuallyHidden,children:Z==="compacting"?"Compacting conversation":X>0?tI0:Y?vu:"Claude is working"})]})}
var gE1=["·","✢","*","✶","✻","✽"],zb5=gE1[4],eI0=[...gE1,...[...gE1].reverse()]
```

- Glyph frames: `· ✢ * ✶ ✻ ✽ ✽ ✻ ✶ * ✢ ·` (12 frames, ping-pong). The frame advances every **120 ms** (one cycle about 1.44 s). Reduced-motion glyph: `✻` (W311 @5404182).
- Constants: `tI0="Running start-up hooks"`, `vu="Running UserPromptSubmit hooks"` (W311 @5403320).
- The visible label is always `<word>...` (three ASCII dots). The plugin path uses `…` (see E6).
- `label` (a plugin override) replaces the decoded text if one is given.

**Decode/typewriter effect.** `Gb5`, **CONFIRMED** at W311 @5405287:

```js
function Gb5($,J,Z){let[X,Y]=S(()=>Z?j81($,J):" ".repeat(J)),Q=r({index:0,targetText:j81($,J)});
 return i(()=>{ ... if(Z){Y(Q.current.targetText);return}
   Y((U)=>j81(U,J).slice(0,J));
   let z=null,G=0,q=40,V=(U)=>{if(U-G<q){z=requestAnimationFrame(V);return}G=U;let H=Q.current.index;
     if(H-3>=Q.current.targetText.length){z=null;return}Q.current.index++,
     Y((W)=>{let B=W;for(let K=0;K<=3;K++){let D=H-K;if(D>=0&&D<Q.current.targetText.length)
        B=qb5(B,D,Vb5(W[D],Q.current.targetText[D],K))}return B}),z=requestAnimationFrame(V)};
   ...},[$,J,Z]),X}
function Vb5($,J,Z){if(J===" ")return" ";switch(Z){case 3:return J;case 2:return M81([".","_",J]);
  case 1:return M81([".","_",J]);case 0:return"▌"}}
function M81($){return $[Math.floor(Math.random()*$.length)]}
```

The target text is padded with spaces to `max(maxVerbLen+3, label.length)`. Every **40 ms** (driven by rAF) a 4-character "wave" moves one position right. The leading cell is `▌`, the next two cells are each a random choice of `.`, `_` or the real character, and the trailing cell is the real character. The old word stays visible ahead of the wave. The effect is skipped (text set immediately) when motion is reduced or when the label is "Running UserPromptSubmit hooks".

**INFERRED:** `.text_hc5dvw` has no `white-space:pre` (C311 @339530, `{font-weight:500}`), so the padding spaces collapse and the width is not actually stabilised. The reason is that HTML whitespace collapsing applies.

**CSS.** **CONFIRMED** at C311 ~@338884:

```css
.container_hc5dvw{display:inline-flex;color:var(--app-primary-foreground);flex-direction:row;align-items:center;gap:4px}
.container_hc5dvw .icon_hc5dvw{color:var(--app-spinner-foreground)}
.container_hc5dvw[data-permission-mode=acceptEdits] .icon_hc5dvw{color:var(--app-primary-foreground)}
.container_hc5dvw[data-permission-mode=plan] .icon_hc5dvw{color:var(--app-plan-mode-color)}
.container_hc5dvw[data-permission-mode=bypassPermissions] .icon_hc5dvw,
.container_hc5dvw[data-permission-mode=auto] .icon_hc5dvw{color:var(--app-error-foreground)}
.icon_hc5dvw{display:inline-block;text-align:center;width:1.5em;font-family:monospace;font-size:1.5em}
.text_hc5dvw{font-weight:500}
.spinnerRow_07S1Yg{display:flex;animation:fadeIn .3s ease-in-out;align-items:center;height:1.85em;margin-top:4px;margin-left:0}
```

`--app-spinner-foreground` resolves to `var(--app-claude-orange)` in dark themes and `var(--app-claude-clay-button-orange)` under `.vscode-light` (C311 @3924, @6070).

**Absent elements.** In W311 these substrings are absent: "to interrupt", "spinnerTip", "Worked for", "Brewed", "api_retry". The `↑`/`↓` characters occur only in "to navigate" key hints (@5551534, @5882104). The spinner gets no elapsed-time or token props.

**Interrupt affordance.** **CONFIRMED** at W311 @5727347: `if($.busy.value&&!Y)T=F(GL1,{className:r7.stopIcon}),E="Stop";else ... E="Send message"`. The composer button becomes Stop and sends `interrupt_claude` (W311 @3451228).

### E2. Default verb list (question 2)

**CONFIRMED**, W311 @5404258 (`SE1`); W326 @5429465 (`DTe`), identical array, **82 entries**, all unique, alphabetical:

```
Accomplishing, Actioning, Actualizing, Baking, Booping, Brewing, Calculating, Cerebrating, Channeling, Churning,
Clauding, Coalescing, Cogitating, Computing, Combobulating, Concocting, Considering, Contemplating, Cooking, Crafting,
Creating, Crunching, Deciphering, Deliberating, Determining, Discombobulating, Doing, Effecting, Elucidating, Enchanting,
Envisioning, Finagling, Flibbertigibbeting, Forging, Forming, Frolicking, Generating, Germinating, Hatching, Herding,
Honking, Ideating, Imagining, Incubating, Inferring, Manifesting, Marinating, Meandering, Moseying, Mulling,
Mustering, Noodling, Percolating, Perusing, Philosophizing, Pontificating, Pondering, Processing, Puttering, Puzzling,
Reticulating, Ruminating, Schlepping, Shimmying, Simmering, Smooshing, Spelunking, Spinning, Stewing, Sussing,
Synthesizing, Thinking, Tinkering, Transmuting, Unfurling, Unraveling, Vibing, Wandering, Whirring, Wibbling,
Working, Wrangling
```

(The array places "Computing" before "Combobulating"; the order above is the array order.) The longest entry is "Flibbertigibbeting" (18 characters), so the default pad width is 21. The list lives in the webview only; the host has no copy (E311 has 0 hits for "Clauding").

### E3. `claudeCode.spinnerVerbs`: reading, validating, sending, merging (question 3)

- **package.json (311 = 326, diffed):** an object `{mode: "append"|"replace", verbs: string[]}`, `additionalProperties:false`, default `{"mode":"append","verbs":[]}`. Its description says: "With no verbs listed, Claude shows the built-in verbs."
- **Host read.** **CONFIRMED** at E311 @1491313: `getSpinnerVerbsConfig(){return zO1(m4("spinnerVerbs"))}` with `function m4($){return P5.workspace.getConfiguration("claudeCode").get($)}` (@1498752).
- **Host validation.** **CONFIRMED** at E311 @1427520:
  ```js
  pc4=O1(()=>n({mode:D4(["append","replace"]),verbs:A1(E()).min(1)}));
  function zO1($){let J=pc4().safeParse($);return J.success?J.data:void 0}
  ```
  So the default `{"mode":"append","verbs":[]}` fails `.min(1)` and becomes `undefined`. Any malformed value also becomes `undefined`, and the webview then uses the defaults. 326: E326 @1291623 (`w0e`), same; 325: E325 @1283177, same.
- **Host send.** **CONFIRMED.** 311 sends `spinnerVerbsConfig:this.settings.getSpinnerVerbsConfig()` both in the `init` response (E311 @3183744) and in `pushStateUpdate()` → `update_state` (E311 @3245910). 326 has one builder used by both (E326 @3157877; `init_response` spreads `this.getCurrentState()`, E326 ~@3091001).
- **Live reload.** **CONFIRMED** at E311 @3450799: `onDidChangeConfiguration` … `||S.affectsConfiguration("claudeCode.spinnerVerbs"))this.pushStateUpdate()`.
- **Webview storage.** **CONFIRMED** at W311 @3470301: `case"update_state":if(this.config.value=$.request.state,...`. Call sites read `$.config.value?.spinnerVerbsConfig`.
- **Webview merge.** **CONFIRMED** at W311 @5402871:
  ```js
  function Qb5($){if(!$)return SE1;if($.mode==="replace")return $.verbs.length>0?$.verbs:SE1;return[...SE1,...$.verbs]}
  ```
  Append does not de-duplicate, so a user verb that matches a default doubles its odds (INFERRED from the plain spread).
- **The CLI `spinnerVerbs` is not honoured.** **CONFIRMED.** The host fetches CLI settings via the SDK `getSettings()` control request (`get_settings`) into `cachedClaudeSettings` (E311 @3135110, @3164496) and sends it as `claudeSettings`. The webview reads `claudeSettings.effective.prefersReducedMotion` (W311 @5412206 and others) but nothing named `spinnerVerbs` except `spinnerVerbsConfig`. All 8 hits are listed: @5403002, 5412152, 5412187, 5450301, 5914135, 5914170, 5914488, 5914523. The host does contain the CLI schema entry `spinnerVerbs:()=>r({mode:g1(["append","replace"]),verbs:U1(T())})` (E311 @2543662), but that is the bundled CLI settings schema, not a reader. INFERRED: it is used for settings validation or writing, because no consumer passes it to the webview.

### E4. Selection and rotation (question 4)

**CONFIRMED** at W311 @5403095 (`pE1`) and @5399191 (`fu`):

```js
function pE1($){let J=b0(()=>Qb5($),[$]),Z=b0(()=>Math.max(...J.map((z)=>z.length)),[J]),
  [X,Y]=S(()=>M81(J));
  return fu(()=>{Y(M81(J))},(z)=>{let G=[2000,3000,5000];return z<G.length?G[z]:5000}),{word:X,maxLen:Z}}
function fu($,J){ ... i(()=>{Y.current=0;function z(){Z.current();let q=X.current(Y.current);
  if(Y.current++,q!==null)Q.current=setTimeout(z,q)}let G=X.current(0);if(Y.current=1,G!==null)Q.current=setTimeout(z,G);
  return()=>{if(Q.current!==void 0)clearTimeout(Q.current)}},[])}
```

- The first word is a random pick in the `useState` initialiser, so it is picked at mount.
- The first timeout is `delay(0)=2000`. After each tick the next delay is `delay(1)=3000`, then `delay(2)=5000`, then `5000` forever. Swaps therefore happen at +2 s, +5 s, +10 s, then every 5 s.
- Each pick is `Math.floor(Math.random()*len)`: unseeded, with no check against the previous word.
- The effect has deps `[]`, so the schedule lives as long as the component instance. **Mount gate**, **CONFIRMED** at W311 @5913748:
  `let L9=$.visiblyBusy.value&&!$.permissionRequests.value.length, J8=F("div",{className:x0.spinnerRow,children:F("div",{className:x0.spinner,children:L9&&(...)})})`.
  The spinner (and its timer) is created when the session becomes visibly busy, destroyed while a permission request is pending, and recreated afterwards with a new random word.
- A config change during a turn changes the list (`b0` memo); the callback ref picks up the new list on the next tick.

### E5. State machine and the wire messages that drive it (question 5)

| UI effect | Driver (webview) | Wire / host message | Evidence |
| --- | --- | --- | --- |
| Spinner appears | `busy=true` | local send (before the CLI replies) | W311 @3786592 `this.lastModifiedTime.value=Date.now(),this.busy.value=!0` |
| | | `system/init` (each turn) | W311 @3847456 `if($.subtype==="init")this.busy.value=!0` |
| | | background-session state `"running"`/`"waiting_input"` from the host session list | W311 @3775148 `this.busy.value=$!=="idle"` |
| Spinner disappears | `busy=false` via `endTurn()` | `result` | W311 @3753238 `endTurn(){this.busy.value=!1,...}`; @3847456 `else if($.type==="result")this.endTurn()` |
| Spinner hidden (not idle) | `visiblyBusy` false | host unresponsive, or session held in another window | W311 @3754283 `visiblyBusy=y5(()=>this.busy.value&&!this.context.hostUnresponsive.value&&!this.heldElsewhere.value)` |
| Spinner hidden during permission prompt | `permissionRequests.length>0` | host `can_use_tool` permission request | W311 @5913748 |
| Label becomes "Compacting..." | `status.value==="compacting"` | `{"type":"system","subtype":"status","status":"compacting"}`; cleared by `status:null` | W311 @3852729 `if(!("userPromptSubmitHooksRunning"in $))this.status.value=$.status\|\|void 0`; recorded in `verification/runs/v2.1.311/mock/compact/transcript.ndjson` |
| Label "Running start-up hooks..." | `startupHooksRunning>0` | `system/status` carrying `startupHooksRunning: n`; reset to 0 on `launchTiming` | W311 @3853032 |
| Label "Running UserPromptSubmit hooks..." | `userPromptSubmitHooksRunning` | `system/status` carrying `userPromptSubmitHooksRunning: n`. Shown only after **1000 ms** (`Ae0`), then kept for at least **1000 ms** (`Pe0`) | W311 @3770848 `noteUserPromptSubmitHooks`; constants @3746284 `Ae0=1000,Pe0=1000` |
| Nothing | `status:"requesting"` is stored but not special-cased | `system/status` `status:"requesting"` (seen at each request in recordings) | the component checks only `"compacting"` |
| Nothing | `system/api_retry` | not referenced anywhere (0 hits in W311, E311, W326, E326) | recording `error_529/transcript.ndjson` has `{"subtype":"api_retry","attempt":1,"retry_delay_ms":575,...}` |
| Nothing | `tool_progress`, `stream_event` | the message converter returns `undefined` for these types | W311 @3601907 `if($.type==="stream_event"\|\|$.type==="tool_progress"\|\|...\|\|$.type==="result")return` |
| Nothing (spinner keeps rotating) | streaming text, thinking, tool running | assistant partials / `content_block_*` | the default component receives no message-derived props |
| Nothing on the spinner; live region says "Message queued." | held prompts | queued `user` sends | W311 @5257213 `FR5="Message queued."`; `observeHeldPrompts` |

**Live-region announcer.** **CONFIRMED** at W311 @5257213 and @5271701 (`observeActivity`). It is fed `busy, status, isLoading, startupHooksRunning, userPromptSubmitHooksRunning` (W311 @5331859):

```js
KR5="Claude is working.",FR5="Message queued.",DR5="Ready for your input.",AR5="Compacting conversation.",
PR5="Running start-up hooks.",jR5="Running UserPromptSubmit hooks.",MR5="Claude is waiting for your decision."
function O(_,T,E,I=0,C=!1){let g=_!==H,t=T==="compacting"&&W!=="compacting",p=!_?void 0:I>0?PR5:C?jR5:void 0;
  ... if(g)$(_?KR5:DR5);if(t)$(AR5);if(x!==void 0)$(x)}
```

The first observation is swallowed, so nothing is announced at load. The region is a polite live region with `aria-atomic` (`jL1`, W311 @4989843: `F("div",{className:cG.visuallyHidden,"aria-live":"polite","aria-atomic":"true",...})`).

### E6. Mods / engine-surface variant (part of question 1)

**CONFIRMED** at W311 @5449861 (`QI5`) and @5450184 (`fk0`). When `$.engineSurface` exists (created only when `host==="vscode"`, W311 @3769857) and a plugin hooks the `"Spinner"` component, the extension sends the plugin `{word, message, suffix:"…", mode}`. `message` is `"Compacting"`, `"Running UserPromptSubmit hooks"` or `null`. `mode` comes from the last message:

```js
function QI5($){let J=$.at(-1),Z=J?.type==="assistant"?J.content.at(-1):void 0;if(Z===void 0)return"requesting";
 let{type:X}=Z.content;if(Z.isPartial)return X==="tool_use"?"tool-input":X==="thinking"||X==="redacted_thinking"?"thinking":"responding";
 return X==="tool_use"&&Z.toolResult.value===void 0?"tool-use":"requesting"}
```

The plugin's returned label is passed through `YI5` (W311 @5449630): it appends `…` unless the label already ends in `…` or `...`, and truncates to 200 characters. Without a plugin, the default component renders exactly as in E1, so `mode` has no built-in visual effect.

The subagent transcript view also renders `N81` while the subagent runs, without the hook props (`zk0` @5409112, spinner at @5412026).

### E7. Completion text and tips (questions 6 and 7)

- **No completion line.** **CONFIRMED** absence: no "Worked for", "Cooked", "Brewed", "Churned" and so on in W311/W326, and no past-tense verb array. The only `for ${…}s` strings are the thinking labels (E8). `result.duration_ms` appears only in the `/cost`-style account panel ("Total duration (API)/(wall)", W311 @5634482) and in subagent usage.
- **No tips.** **CONFIRMED** absence in the webview (0 hits for `spinnerTip`). The host knows `spinnerTipsEnabled` / `spinnerTipsOverride` only as part of the bundled CLI settings schema (E311 @2543575; E326 @2472534).

### E8. Thinking display (out of scope; noted for the thinking researcher)

- The thinking block component `O_0` (W311 @5185138; W326 @5208816) shows the label `"Thinking..."` while the block is partial, `` `Thought for ${Math.round(ms/1000)}s` `` when finished, and `"Thinking"` otherwise. While live it appends `" · 1.2k tokens"` (`rL5` @5185806).
- The token estimate comes from a **`system` message with `subtype:"thinking_tokens"` and `estimated_tokens:number`** (W311 @3721492; W326 @3734410). The formatter is `$r1`: `<1000 → "N tokens"`, otherwise `"(N/1000).toFixed(1)k tokens"`.
- Focus-view fold rows (`qf0`, W311 @5482858) show "Waiting for permission…", "Waiting for your answer…", `Running <Tool>…`, "Thinking…" and `Thought for Ns` (minimum 1 s). This is a separate per-turn status line, not the spinner. It is gated by the `claudeCode.focusView` setting (E311 @1491352 `getFocusView`).

### E9. Reduced motion and accessibility (question 8)

**CONFIRMED** at W311 @5402173:

```js
var Zb5="(prefers-reduced-motion: reduce)",Xb5="vscode-reduce-motion";
function hE1(){ ...matchMedia(Zb5) change listener...; ...MutationObserver(document.body,{attributeFilter:["class"]}) → body.classList.contains(Xb5)...; return $||Z}
```

Call sites pass `prefersReducedMotionSetting:$.config.value?.claudeSettings?.effective.prefersReducedMotion===!0` (W311 @5913748). The CLI setting description reads "Reduce or disable animations for accessibility (spinner shimmer, flash effects, etc.)" (E311 @2555442).

When motion is reduced:
- No glyph interval; the glyph is the static `✻`.
- No decode effect; the label is shown at once.
- The row's `fadeIn .3s` CSS animation is **not** disabled (INFERRED: no `prefers-reduced-motion` rule targets `.spinnerRow_07S1Yg`; the only such rule in C311 is for `.pendingGlyph_UCAeZQ`, @354588).

INFERRED: VS Code sets the `vscode-reduce-motion` body class from `workbench.reduceMotion`. The class name matches VS Code's webview body classes, but the VS Code side was not read here.

Accessibility markup is quoted in E1 (aria-hidden glyph and text, visually hidden status text) and E5 (polite live region).

### E10. 2.1.311 vs 2.1.326 (question 9)

Method: identifier-normalised comparison (every identifier replaced by a placeholder) of these regions:

| Region | Result |
| --- | --- |
| From `"(prefers-reduced-motion: reduce)"` through the decode helpers (4,132 characters: reduced-motion hook, merge, `pE1`, component, glyphs, verbs, decode) | identical |
| Plugin label helper (`="main",…="…"`) | identical |
| `mode` function | identical |
| Mount gate (`visiblyBusy.value&&!permissionRequests`) | identical |
| `noteUserPromptSubmitHooks` | identical |
| Announcer strings | identical |
| `system/status` handler | identical |
| `endTurn` | identical |
| `Ae0` / `Pe0` timers | identical |
| `visiblyBusy` definition, `system/init` → busy | identical |

326 offsets for the same code: merge `mAn` @5428073, rotation delays @5428438, 120 ms glyph @5428827, glyphs @5429384, verbs @5429465, decode `bAn` @5430489, interval hook `XW` @5423686, mount gate @5953729, `system/status` @3872292, announcer @5279756, `endTurn` @3766990, init→busy @3867200, `mode` fn @5473009, Stop @5791390.

Differences found:
- CSS: `.icon_hc5dvw` dropped `font-size:1.5em` in 326 (C326). There is no visual change because the inline `style.fontSize="16px"` overrides it in both versions.
- CSS: the row animation is now written `animation:.3s ease-in-out fadeIn_07S1Yg` (keyframes scoped per module).
- Host: `spinnerVerbsConfig` is built in one `getCurrentState()` used by both `init_response` and `update_state`; 311 had two copies.
- The `package.json` `claudeCode.spinnerVerbs` schema is identical. 2.1.325 has the same host validator.

---

## What a third-party panel needs to implement

To match the official extension exactly (this is deliberately simpler than the CLI's terminal spinner):

**Visibility**
- `busy := true` when the user sends a prompt (optimistically) and on every `system/init`. `busy := false` on `result`, and when the process dies or restarts.
- Show the spinner row when `busy && !hostUnresponsive && pendingPermissionRequests == 0`. Hide it while a `can_use_tool` prompt (or AskUserQuestion dialog) is showing. Recreate it afterwards, which picks a new word and restarts the schedule.
- Place it as a row under the last message. Fade it in over 300 ms (`opacity 0 → 1`), row height 1.85em, margin-top 4px.

**Glyph**
- Frames `["·","✢","*","✶","✻","✽","✽","✻","✶","*","✢","·"]`, advanced every 120 ms. Monospace font, width 1.5em, 16px, centred.
- Colour by permission mode: default → Claude orange (`--app-spinner-foreground`, clay orange on light themes); `acceptEdits` → the foreground colour; `plan` → the plan-mode colour; `bypassPermissions` / `auto` → the error colour.
- Reduced motion: static `✻`.

**Label**
- `label = override ?? randomVerb`, rendered as `label + "..."` with font-weight 500.
- Overrides, in priority order:
  1. `system/status.status === "compacting"` → `"Compacting"` (until a `system/status` without `"compacting"`, typically `status:null`).
  2. `startupHooksRunning > 0` (from `system/status`) → `"Running start-up hooks"`.
  3. `userPromptSubmitHooksRunning > 0` (from `system/status`, debounced: shown only after it has been non-zero for 1 s, then shown for at least 1 s) → `"Running UserPromptSubmit hooks"`, with no decode effect.
- Do **not** change the label for `status:"requesting"`, streaming, thinking, tool use, `tool_progress`, `api_retry` or queued messages.

**Verbs**
- Use the 82-verb default list above.
- Setting shape `{mode:"append"|"replace", verbs:string[]}`. Treat an invalid value or empty `verbs` as "no config" → defaults. `replace` → user verbs only. Otherwise → defaults followed by user verbs (no de-duplication). Re-read the setting live.
- The official extension ignores the CLI's `spinnerVerbs` from `~/.claude/settings.json`. Honouring it is an optional improvement, not parity.

**Rotation**
- Pick uniformly at random on mount. Swap after 2000 ms, then 3000 ms, then every 5000 ms. No seed, no repeat avoidance.

**Text effect (optional polish)**
- On each word change, run a left-to-right wave every 40 ms over the padded target. Position i shows `▌` at step i, a random choice of `.`, `_` or the real character at steps i+1 and i+2, and the real character from step i+3. Characters not yet reached keep the old word.
- Skip the effect under reduced motion.

**Reduced motion**
- Reduce motion when any of these holds: `matchMedia("(prefers-reduced-motion: reduce)")`, the host's reduce-motion flag (VS Code: body class `vscode-reduce-motion`), or `get_settings` → `effective.prefersReducedMotion === true`.

**Accessibility**
- Mark the glyph and the visible text `aria-hidden`.
- Add a visually hidden text: "Claude is working", "Compacting conversation", "Running start-up hooks" or "Running UserPromptSubmit hooks".
- Add a polite, atomic live region that announces transitions:
  - busy → "Claude is working."
  - idle → "Ready for your input."
  - entering compacting → "Compacting conversation."
  - hooks → "Running start-up hooks." / "Running UserPromptSubmit hooks."
  - queued prompt → "Message queued."
  - dialog → "Claude is waiting for your decision."
- Do not announce on first load.

**Not present (do not add if aiming for parity)**
- Elapsed timer, token counter / arrows, "esc to interrupt" hint, spinner tips, shimmer, retry countdown, and a completion line ("<Verb> for Ns").
- Interrupting is done with the composer's Send button switching to "Stop" while busy.
- Thinking duration and tokens belong to the thinking block (E8), not the spinner.
