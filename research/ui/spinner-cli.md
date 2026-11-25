# Spinner verbs and the working indicator: the CLI side

Scope: the `claude` CLI binary (TUI spinner, settings, tips, end-of-turn line) and what it emits over stream-json. The extension webview spinner and the thinking display are covered in other documents.

Sources: Bun-compiled binaries `reference/cli-bins/2.1.{311,325,326}/x/package/claude`, read as bytes with `python3 -I`. Offsets below are byte offsets into that version's binary, pointing at the readable JS source copy. Each string also appears once more, earlier in the file, in the compiled bytecode table; for example the verb list's bytecode copy in 2.1.311 is at 96835764. Minified identifiers differ between versions. Also used: the settings schemas, `sdk.d.ts` 0.3.311 and 0.3.326, `reference/changelogs/*.md`, and the 2.1.311 mock recordings in `verification/runs/v2.1.311/mock/*/transcript.ndjson`.

Labels: **CONFIRMED** means the claim was read from bytes or files (offset and excerpt given). **INFERRED** means it was reasoned from surrounding code, and the reason is given.

---

## Summary

- **Verb list.** There are 187 present-participle verbs, from "Accomplishing" to "Zigzagging". The list is byte-identical in 2.1.311, 2.1.325 and 2.1.326. It is a module-level array next to a getter that applies the `spinnerVerbs` setting. If no verb can be produced, the fallback is `"Working"`.
- **Completion verbs.** A separate list of 8 past-tense verbs is used for the end-of-turn line `✻ <Verb> for <duration>[ · done <time>]`: Baked, Brewed, Churned, Cogitated, Cooked, Crunched, Sautéed, Worked. The default is "Worked". The verb is picked deterministically: a 31-multiplier string hash of the `turn_duration` message uuid, modulo 8. `spinnerVerbs` does not affect it. The `showTurnDuration` setting (default true) turns the line on or off.
- **`spinnerVerbs` setting.** Shape is `{mode: "append"|"replace", verbs: string[]}`, and both keys are required.
  - `append` puts the user's verbs after the 187 defaults, with no de-duplication, so the user's verbs are diluted by the defaults.
  - `replace` uses only the user's verbs. If the array is empty, it falls back to the defaults.
  - The schema and description are identical in 311 and 326.
  - Related settings: `spinnerTipsEnabled` (boolean, treated as true when unset), `spinnerTipsOverride` (`{excludeDefault?, tips?, tipsFile?, label?}`), `showTurnDuration`, and `prefersReducedMotion`.
- **How a verb is chosen.** The pick is uniform random (a lodash-style `sample` over `Math.random`). It happens once per turn, not per API request and not on a timer. The verb is re-rolled in `resetLoadingState()` when a turn ends, is cancelled, or the session switches, so it holds for the whole turn, across tool calls and repeated requests.
- **What overrides the verb.** In priority order:
  1. An override message (hooks, compaction).
  2. The in-progress task's `activeForm`, or its `subject` if there is no `activeForm`.
  3. The store's per-turn verb.
  4. A random verb chosen when the spinner mounts.
  5. `"Working"`.

  A `…` is appended unless the message already ends in an ellipsis.
- **What appears next to the verb.** A parenthetical, `(12s · ↓ 1.2k tokens · thinking with high effort)`, with these parts:
  - **Elapsed time.** It appears once tokens are greater than 0, or after 16 s, or while there is thinking text or compaction.
  - **Token estimate.** Streamed characters divided by 4, plus estimated thinking tokens, shown with a ↓ arrow. While waiting on a request the arrow is ↑.
  - **Thinking status.** This walks a ladder: `thinking` → `still thinking` (10 s) → `thinking more` (20 s) → `thinking some more` (30 s) → `deep in thought` (45 s). When thinking ends, `thought for Ns` is shown for 2 s.

  "esc to interrupt" is not part of the spinner row. It lives in the prompt footer, and it also appears inside the low-priority retry banner.
- **What the protocol carries.** None of the spinner text crosses stream-json: no verb, no tip, no thinking-ladder text. A host gets the raw signals and must render the spinner itself:
  - `system/status` (`requesting` before every API request, `compacting`, `null`)
  - `system/thinking_tokens`
  - `system/api_retry`
  - `tool_progress`
  - `stream_event` deltas
  - `result.duration_ms`

  The user's own `spinnerVerbs`, `spinnerTipsEnabled`, `spinnerTipsOverride` and `showTurnDuration` can be read with the `get_settings` control request (`response.effective`).
- **Differences between 311 and 326.** The verb list, completion verbs, settings schema and protocol are unchanged. What changed:
  - Built-in tips went from 72 to 77 ids.
  - A new VS Code notebook tip and six `content-link-*` tips were added.
  - The 30-minute "/clear" time-based tip was removed, and the "/btw" tip was reworded.
  - The tip line is hidden once reply text starts streaming (`afterReplyText`).
  - The retry row reads "retrying…" when its countdown reaches 0.
  - The effort suffix can use the effort that was actually sent (`sentEffort`).
  - The settings schema gained an internal `clawdFileProgressEnabled`.

---

## 1. Verb lists

### 1.1 The spinner verb array (187 entries)

**CONFIRMED.** In 2.1.311 the array starts at 237572010 and ends at 237574447. The getter starts at 237571870:

```js
function tJt(){let n=ft().spinnerVerbs;if(!n)return E;
  if(n.mode==="replace")return n.verbs.length>0?n.verbs:E;
  return[...E,...n.verbs]}
var E=["Accomplishing","Actioning", … ,"Zesting","Zigzagging"];
```

The same code is at 2.1.325 offset 300972134 and at 2.1.326 offset 305518614. In 2.1.326 the getter is `function DHn(){let r=yt().spinnerVerbs…` at 305518474. Parsing all three arrays gives 187 entries each, in the same order, with no set difference. **CONFIRMED.**

Full list, in source order. `\xE9` is decoded as "é".

Accomplishing, Actioning, Actualizing, Architecting, Baking, Beaming, Beboppin', Befuddling, Billowing, Blanching, Bloviating, Boogieing, Boondoggling, Booping, Bootstrapping, Brewing, Bunning, Burrowing, Calculating, Caramelizing, Cascading, Catapulting, Cerebrating, Channeling, Choreographing, Churning, Clauding, Coalescing, Cogitating, Combobulating, Composing, Computing, Concocting, Considering, Contemplating, Cooking, Crafting, Creating, Crunching, Crystallizing, Cultivating, Deciphering, Deliberating, Determining, Dilly-dallying, Discombobulating, Doing, Doodling, Drizzling, Ebbing, Effecting, Elucidating, Embellishing, Enchanting, Envisioning, Fermenting, Fiddle-faddling, Finagling, Flambéing, Flibbertigibbeting, Flowing, Flummoxing, Fluttering, Forging, Forming, Frolicking, Frosting, Gallivanting, Galloping, Garnishing, Generating, Gesticulating, Germinating, Gitifying, Grooving, Gusting, Harmonizing, Hashing, Hatching, Herding, Honking, Hullaballooing, Hyperspacing, Ideating, Imagining, Improvising, Incubating, Inferring, Infusing, Ionizing, Jitterbugging, Julienning, Kerfuffling, Kneading, Leavening, Levitating, Lollygagging, Manifesting, Marinating, Meandering, Metamorphosing, Misting, Moonwalking, Moseying, Mulling, Mustering, Nebulizing, Nesting, Newspapering, Noodling, Nucleating, Onioning, Orbiting, Orchestrating, Osmosing, Perambulating, Percolating, Perusing, Philosophizing, Photosynthesizing, Polishing, Pollinating, Pondering, Pontificating, Pouncing, Precipitating, Prestidigitating, Processing, Proofing, Propagating, Puttering, Puzzling, Quantumizing, Razzle-dazzling, Razzmatazzing, Recombobulating, Reticulating, Roosting, Ruminating, Sautéing, Scampering, Schlepping, Scurrying, Seasoning, Shenaniganing, Shimmying, Simmering, Skedaddling, Sketching, Slithering, Smooshing, Sock-hopping, Spelunking, Spinning, Sprouting, Stewing, Sublimating, Swirling, Swooping, Symbioting, Synthesizing, Tempering, Thinking, Thundering, Tinkering, Tomfoolering, Topsy-turvying, Transfiguring, Transmogrifying, Transmuting, Twisting, Undulating, Unfurling, Unraveling, Vibing, Waddling, Wandering, Warping, Whatchamacalliting, Whirlpooling, Whirring, Whisking, Wibbling, Working, Wrangling, Zesting, Zigzagging

The picker is in the same chunk, just before the array. **CONFIRMED** at 2.1.311 around 237571500:

```js
var{floor:I,random:N}=Math;function D(e,n){return e+I(N()*(n-e+1))}
function F(e){var n=e.length;return n?e[T(0,n-1)]:void 0}  … var f2=W;   // lodash `sample`
```

The fallback when nothing is picked is `f2(tJt())??"Working"`. **CONFIRMED** at 245359075 (311) and 306033075 (326).

### 1.2 Completion (past-tense) verbs: 8 entries

**CONFIRMED** at 2.1.311 offset 251936720:

```js
var cg=["Baked","Brewed","Churned","Cogitated","Cooked","Crunched","Saut\xE9ed","Worked"];
var RO="Worked";function gg(m){let d=(Ome(m)>>>0)%cg.length;return cg[d]??RO}
```

The hash is at 217248640: `function Ome(t){let e=0;for(…)e=(e<<5)-e+t.charCodeAt(n)|0;return e}`. This is the Java `String.hashCode`. The caller passes the uuid of the `turn_duration` system message: `g=X$(d)?d.uuid:"" … M=gg(g)` at about 251945750. So the verb for a given turn is stable across re-renders and resumes. **CONFIRMED.** In 2.1.326 the same code is `var iy=[…same 8…];var MG="Worked";function ly(p){let d=($Q(p)>>>0)%iy.length…}` at 317107404. **CONFIRMED.**

The rendered line is at 251949208: ``children:`${c} for ${B}${v?` · done ${v}`:""}` `` where `c` is the verb and `B=an(durationMs)`. Variants of the line:

- `Waiting for N background agent(s) and N dynamic workflow(s) to finish`
- token-budget text: `X / Y (Z%)`, `· N nudges`
- `N messages hidden (/focus to show)`
- `· N still running`

The glyph is `VR="✻"` (✻), at 217884379. **CONFIRMED.**

Custom `spinnerVerbs` do not feed this line. The CLI changelog for 2.1.144 says: "Fixed custom `spinnerVerbs` applying to the post-turn duration message — past-tense built-ins like 'Worked for 5s' are restored there". The code confirms there is no settings read in `gg`. **CONFIRMED.**

### 1.3 Spinner glyph frames

**CONFIRMED** at 237635018 (311):

```js
var l=["·","✢","✳","✶","✻","✻"],p=["·","✢","✳","✶","✻","✽"]  // ping-pong: [...p,...p.toReversed()]
function BHn(){if(i.TERM==="xterm-ghostty")return l;return p}
```

---

## 2. Settings

### 2.1 Schema in the binary (zod) and the shipped JSON schema

**CONFIRMED** at 311 offsets 217969979 to 217970248, and 326 offsets 282882806 to 282883265:

```js
spinnerTipsEnabled:()=>M().optional().describe("Whether to show tips in the spinner"),
spinnerVerbs:()=>u({mode:B(["append","replace"]),verbs:C(o())}).optional()
   .describe('Customize spinner verbs. mode: "append" adds verbs to defaults, "replace" uses only your verbs.'),
spinnerTipsOverride:()=>u({excludeDefault:M().optional().catch(void 0),tips:zns().optional(),
   tipsFile:o().optional().catch(void 0).describe("Absolute or ~/ local path to a JSON file holding an array of tips (same shapes as `tips`); honored from user, --settings and on-disk managed settings only. Read once per CLI process (restart to pick up edits)."),
   label:o().optional().catch(void 0).describe('Prefix shown before your tips in the spinner (default "Tip")')})
   .passthrough().optional().catch(void 0).describe("Add your organization's own tips to the spinner tip rotation. …")
showTurnDuration:()=>M().optional().describe('Show "Cooked for Nm Ns" after each assistant turn')   // 217990851 / 282905453
```

2.1.326 adds `clawdFileProgressEnabled:()=>I().optional().describe("@internal Whether to show Clawd … on the progress line when a file goes to or from a connector")` between the two spinner keys, at 282882892. Because it is internal, it is absent from the shipped JSON schema. **CONFIRMED.**

The extension's `claude-code-settings.schema.json` is identical in 311 and 326 for `spinnerTipsEnabled`, `spinnerVerbs` (`required: ["mode","verbs"]`), `spinnerTipsOverride`, `showTurnDuration`, `prefersReducedMotion` and `showThinkingSummaries`. The flattened manifests `verification/manifests/settings-schema-2.1.{311,326}.json` list the same key paths. **CONFIRMED.** The SDK `Settings` interface (`sdk.d.ts` 0.3.326, around line 9692) carries the same fields. **CONFIRMED.**

### 2.2 Semantics

**`spinnerVerbs`**
- Read from the merged settings `ft()` each time a verb is picked. **CONFIRMED** by the getter shown in 1.1.
- `append` produces `[...187 defaults, ...user]`, with no de-duplication or trimming. With a uniform pick, each user verb has probability 1/(187+n). **CONFIRMED** from the code; the probability is arithmetic.
- `replace` with an empty array falls back to the defaults. **CONFIRMED.**
- Validation: `mode` must be one of the two values and `verbs` must be a string array. Unlike the `spinnerTipsOverride` sub-fields, it has no `.catch(void 0)`. **INFERRED:** a malformed value is reported as a settings validation error rather than silently ignored. The changelog for 2.1.296 notes that a malformed `claudeCode.spinnerVerbs` once broke the VS Code chat panel.
- The setting also applies to teammate and subagent spinners, because each agent's store entry gets `defaultVerb:f2(tJt())`, at 237578012. **CONFIRMED.** The changelog for 2.1.47 says "Fixed teammate spinners not respecting custom spinnerVerbs".

**`spinnerTipsEnabled`**
- Treated as true when unset (`!==!1`). The `/config` row is `{id:"tips",label:"Show tips",value:r?.spinnerTipsEnabled??!0}` at 241732236. **CONFIRMED.**
- It gates the built-in tip picker (`async function GAs(e){if(yr().spinnerTipsEnabled===!1)return…` at 252822906) and the time-based tips (section 4). **CONFIRMED.**
- It is in the list of settings `/config` can write (`var _p=["model",…,"spinnerTipsEnabled",…]` at about 237012380). **CONFIRMED.**

**`spinnerTipsOverride`** is handled in the loader chunk at 245308142 (311). **CONFIRMED.**
- Constants: `x=500` (maximum characters per tip), `B=200` (maximum tips), `h=262144` (maximum `tipsFile` size in bytes), `R="Tip"` (default label), id regex `/^[A-Za-z0-9._-]{1,64}$/`, maximum label length `X=40`.
- Trusted sources are `["policySettings","flagSettings","userSettings"]`. Project and local settings may contribute only plain-string tips. Object tips, `tipsFile` and `label` from those sources are dropped with a warning.
- A `tipsFile` set in remote managed settings is ignored.
- Tip text is sanitized: control characters are stripped and newlines are collapsed.
- `cooldownSessions` is clamped to 0–1000 and `priority` to −10–10.
- Ids are prefixed `org-tip:`, `custom-tip-` or `org-tip:file:`.
- `excludeDefault:true`, together with at least one custom tip, suppresses the built-in tips and the time-based tips (`SMe()`).

**`showTurnDuration`** is read as `Vs("showTurnDuration",!0).value` at 251946094, so it defaults to true. **CONFIRMED.**

**`prefersReducedMotion`** turns off the shimmer, glimmer and flash effects. With it on, the brief-mode spinner shows a static `…` instead of animated dots (`iy(tt.prefersReducedMotion)` in the spinner). **CONFIRMED.**

No other spinner-specific setting exists. The binary's identifiers containing "spinner" are: `spinnerVerbs`, `spinnerTipsEnabled`, `spinnerTipsOverride`, `spinnerTip`, `spinnerTipLabel`, `spinnerStore`, `spinnerSuffix`, `spinnerHintText`, `spinnerMode`, `spinner_mode`, `setSpinnerMessage`, `setSpinnerColors`, `showSpinner`, `showSpinnerTree`, plus `previewReplacesSpinner` and `spinner_tip` new in 326. The ones that are not settings are app state or internal events. **CONFIRMED** by a regex inventory of both binaries.

Hooks also have a per-hook `statusMessage`, documented in `sdk.d.ts` as "Custom status message to display in spinner while hook runs". **CONFIRMED.**

---

## 3. How the TUI picks and decorates the verb

### 3.1 When the verb changes

- **Per-agent spinner store.** The default state is `{mode:"responding",overrideMessage:null,…,defaultVerb:""}`. When an entry is first created it gets `defaultVerb:f2(tJt())` (237578012). `resetOverrides()` re-rolls it: `function z(){let r=f2(tJt())??"";… defaultVerb:r}` (237579423). **CONFIRMED.**
- **When `resetOverrides()` runs.** It is called from `resetLoadingState` at 254395317: `h.main.resetOverrides(),h.main.setMode("responding"),… this._pickNewSpinnerTip()`. `resetLoadingState()` is in turn called at turn end (`query_end`), on user or remote cancel, on an early return, and on session switch or resume (offsets 254428845, 254403862, 254424456, 253271653). **CONFIRMED.** The verb is therefore chosen once per turn, at the end of the previous turn, and stays fixed during the turn. **INFERRED:** there is no interval timer re-rolling the verb, because no other caller of `tJt` exists besides the store and the mount-time `useState` initializer.
- **Mount-time fallback.** `[gt]=y(()=>f2(tJt())??"Working")` is a React `useState` initializer, so it runs once per spinner mount. **CONFIRMED.**

### 3.2 Which text is shown

At 2.1.311 around 245359075:

```js
dt = currentInProgressTask ? [activeForm, subject].find(Boolean) : undefined
ht = overrideMessage ?? truncate(dt) ?? (defaultVerb || gt)
Ot = suffix==="…" && /(…|\.\.\.)$/.test(ht) ? ht : ht + "…"
```

**CONFIRMED.** The override messages include:
- `"Compacting conversation"` (`compact_start`, at 237579971)
- `"Running PreCompact hooks…"` and `"Running PostCompact hooks…"`
- hook status lines, which use the system-blue spinner colours

### 3.3 The status line beside the verb

The line is built by `Fe` and `nn` in chunk 245337066–245365274 (311). **CONFIRMED** unless marked otherwise.

| Element | Rule |
|---|---|
| Parenthetical | `"(" + [suffix, elapsed, "↓ N tokens", thinkingText].join(" · ") + ")"`. It is shown when `verbose \|\| thinkingText \|\| compacting \|\| tokens>0 \|\| elapsed>16000ms \|\| suffix`, with elements dropped if the terminal is too narrow. |
| Elapsed | `an(ms)`, giving `0s`, `12s`, `1m 5s`, `1h 2m 3s` (218337083). It excludes paused time. While compacting it is measured from the compaction start. |
| Tokens | `Math.round(responseLength/4)`, smoothed by easing 3–50 per 50 ms tick. Formatted by `Hi()`, which is `Intl.NumberFormat("en-US", …)` lowercased. **INFERRED:** the second argument is compact notation, giving output such as "1.2k". The arrow is ↓ for `tool-input`, `tool-use`, `responding` and `thinking`, and ↑ for `requesting`. Thinking deltas add to `responseLength` (`recordApiMetricsEvent`, 254385340). |
| Thinking text | Ladder `Fn(ms)`: `<10s "thinking"`, `≥10s "still thinking"`, `≥20s "thinking more"`, `≥30s "thinking some more"`, `≥45s "deep in thought"` (245346182; constants `Gn=1e4,$n=2e4,jn=3e4,Vn=45e3`). After thinking stops, `"thought for Ns"` (245345993). `Ye()` keeps the "thinking" state up for at least 2 s, then shows "thought for" for 2 s (245349372). The effort suffix is appended only to the live thinking text. |
| Effort suffix | `` ` with ${level} effort` `` (`ASn`, 221632702; `W5t` in 326, which takes an extra `sentEffort`). |
| Tool timer | `running tool for Xs` once tools have run for 2 s or more, and `ran tool for Xs` afterwards (245348800). Gated by `k("tengu_shining_fractals",!1)`, a feature flag that defaults to off. |
| Output-limit recovery | `picking the thought back up (n of m)`. |
| Colour | Thinking colour warms to amber (`warning`) from 10 s to 20 s of continuous thinking. A stall, meaning 10 s or more with no new tokens while not thinking or running tools, ramps the colour toward red over the following 10 s. Stall telemetry fires at thresholds `[1e4,45000,300000]` ms (245345835). |
| Glimmer | `requesting`: a shimmer moves left to right at 50 ms per column. Otherwise it moves right to left at 200 ms per column. `tool-use`: a 1 s sine-wave flash between message colour and shimmer colour. |
| Retry | When `retryStatus` is set, the whole row is replaced (`Q0n`): `API error · Retrying in 5s · attempt 2/10`. The real error text is used once `attempt ≥ min(3,max)`, or on network-down, SSL or rate-limit errors. Other forms: `<Limit> reached · Retrying in … (resets …)`; `No response from the API after Xs · retrying, waiting up to Ys · attempt n/m` plus a proxy hint; `Waiting for API response · will retry in X · check your network`; `Auto mode check unavailable · next try in … · esc to interrupt`; low-priority waiting `<banner> · next try in X · attempt n · esc to interrupt` (245353367). An overloaded error after 3 attempts puts a status-page hint where the tip line normally goes. In 326 the countdown text reads `retrying…` at 0 s. |
| "esc to interrupt" | Not on the spinner row (apart from the retry banner above). It is a footer hint, `Che({chord:_t,action:"interrupt",format:{keyCase:"lower"}})` at 253702551, shown while a turn runs. |

### 3.4 State transitions

The spinner mode is one of `requesting`, `thinking`, `responding`, `tool-input` or `tool-use`. It is driven by internal `spinner_mode` events from the query loop: `onSetStreamMode:(V)=>lo.push({type:"spinner_mode",mode:V})` (326, 302338946), consumed by `it.setMode(we.mode)`. **CONFIRMED.** These events are internal and are never written to stdout; subagent runners explicitly `continue` past them. **CONFIRMED** in 326 at 302582721, 302675016 and 318140400.

Compaction uses `setCompacting(true, hint)` plus the override message. Its timer starts when compaction starts; the changelog for 2.1.283 says so. **CONFIRMED.**

---

## 4. Spinner tips

- **Built-in tips.** Each is an object `{id, content: async()=>string, cooldownSessions, isRelevant, providerAgnostic?, maxLifetimeShows?, priority?}`. They live in one chunk: 311 at 256968293–257014865 with 72 ids, and 326 at 327206143–327263531 with 77 ids. **CONFIRMED.**
  - Added in 326 (all already present in 325): `vscode-notebook-rerun-edited-cell`, `content-link-hooks`, `content-link-mcp`, `content-link-mods`, `content-link-long-sessions`, `content-link-auto-mode`, `content-link-team-workflows`.
  - Removed: `console-api-key` (gone by 325) and the spinner tip `terminal-setup`. In 326 that id survives only as an onboarding step.
- **The notebook tip.** At 327243772 (326):

  ```js
  {id:"vscode-notebook-rerun-edited-cell",providerAgnostic:!0,maxLifetimeShows:5,
   content:async()=>"Claude edits notebook files, not your kernel. To get a cleared output back, re-run its cell and the cells that depend on it.",
   cooldownSessions:8,async isRelevant(e){if(!BD())return!1; … readFileState … endsWith(".ipynb")}}
  ```

  **CONFIRMED.** `BD()` at 300418289 is `isVscodeTerm || TERM_PROGRAM==="vscode" || xtversion startsWith("xterm.js")`. **INFERRED:** this is the `BD` the tips chunk imports, since a second `BD` exists at 326305811 that checks hook origins; the terminal one matches the changelog. This tip therefore belongs to the CLI TUI running inside the VS Code integrated terminal, not to the extension webview.
- **When a tip is picked.** `_pickNewSpinnerTip()` (254396253) runs from `resetLoadingState` and from `markRemoteTurnComplete`, at most once per submitted turn (`_tipPickedThisTurn`). It returns nothing when `spinnerTipsEnabled===false`. The chosen tip is published "between turns": while a turn is active it is held in `_tipHeldForTurnEnd`. So a tip is chosen at the end of one turn and displayed under the spinner during the next. **CONFIRMED.**
- **How the tip is shown.** On the line below the spinner. A next-task line `Next: <subject>` takes precedence; otherwise the line is `<label>: <tip>`, where the label is `spinnerTipLabel` or "Tip". **CONFIRMED.**
- **Time-based tips.**
  - 311 (245359579): `bt=spinnerTipsEnabled!==false; Rt=bt&&elapsed>1800000` gives "Use /clear to start fresh when switching topics and free up context". `Ct=bt&&elapsed>30000&&!btwUseCount` gives "Use /btw to ask a quick side question without interrupting Claude's current work". Both are skipped when `SMe()` is true (excludeDefault with custom tips). **CONFIRMED.**
  - 326 (306033590): only `/btw` remains, reworded to "Use /btw to ask a side question without interrupting Claude". The `/clear` string is absent from the 326 binary but still present in 325. 326 also hides the tip line once reply text has started while `responding` or `tool-use`: `pe=v&&!w&&(i==="responding"||i==="tool-use")` at 306033848. **CONFIRMED.**

---

## 5. What crosses stream-json

### 5.1 Messages relevant to a working indicator

| Message | Emitted when | Evidence | Seen in 2.1.311 recordings |
|---|---|---|---|
| `system/status` `status:"requesting"` | Before each API request (`stream_request_start`). The SDK changelog for 0.2.108 says it requires partial messages (`includePartialMessages`). | 235977995 (311), 303574708 (326) | 68 frames, all scenarios |
| `system/status` `status:"compacting"` then `status:null` (+`compact_result`, `compact_error`, optional `compact_output_chars`) | Compaction start and end | 235977759 | `compact`: 1 `compacting`, 1 `null` with `compact_result:"success"` |
| `system/status` `status:null` + `permissionMode` | Permission-mode change | 255433279 | `plan_mode`: 1 |
| `system/thinking_tokens` `{estimated_tokens, estimated_tokens_delta, user_message_uuid?}` | During redacted or estimated thinking, from `thinking_delta.estimated_tokens` and thinking signatures | 235977140 (engine), 254385340 (REPL path, gated by `eu()`) | `thinking`: 1 frame (`estimated_tokens:4`) |
| `system/api_retry` `{attempt,max_retries,retry_delay_ms,error_status,error,no_response?}` | Retryable API error | api-surface.md; recordings | 3 frames (`error_429`, `error_500`, `error_529`; 529 gives `error:"overloaded"`) |
| `tool_progress` | Bash or PowerShell progress, tool heartbeat (`heartbeat:true`), subagent API retry (`subagent_type`, `subagent_retry`), and from 0.3.323 hook heartbeats with `tool_use_id` starting `hook-` | 234891274, 235980718. Emitter count rises from 5 to 9 between 311 and 326 | none (`scenarios-2.1.311.md` line 2085: "`tool_progress` and `keep_alive` did not appear in any recording") |
| `stream_event` (`content_block_*` deltas, `ttft_ms`) | Partial messages enabled | 236025262 | 681 frames |
| `result.duration_ms` | Turn end | sdk.d.ts | every run |

The internal `turn_duration` message (the source of "Cooked for") has a zod SDK schema marked `@internal` ("REPL renders the 'Done in Ns' / 'Waiting for N agents' line"), at 219559590. It is absent from the public `sdk.d.ts` 0.3.311 and 0.3.326 and was never observed. **INFERRED:** it is not sent to ordinary stream-json hosts. Use `result.duration_ms` instead.

**Not on the wire** (**CONFIRMED** by absence in `sdk.d.ts` and recordings, and by the internal-only `spinner_mode` event):
- the verb
- the completion verb
- tip text
- the thinking-ladder text
- the `spinner_mode` transitions (thinking / responding / tool-use)

The `system/init` message and the `initialize` control response contain no spinner fields; their key lists were checked in `thinking/transcript.ndjson`. **CONFIRMED.**

### 5.2 Getting the user's own verbs: `get_settings`

The handler is at 256117219 (311). **CONFIRMED.**

```js
else if(q.request.subtype==="get_settings"){if(Gp(e)){lt(q,"get_settings is not available on this connection");continue}
  … wt(q,{...Z7r(), remote_control_policy_lock_reason:…, applied:{model, effort, advisor, …}})
function Z7r(){… return{effective:ft(),sources:e}}   // 218587844
```

`ft()` is the same merged-settings object that `tJt()` reads `spinnerVerbs` from. So `response.effective.spinnerVerbs`, `.spinnerTipsEnabled`, `.spinnerTipsOverride`, `.showTurnDuration` and `.prefersReducedMotion` are exactly what the TUI would use, when the user has set them. `sources[]` gives the per-file values. **CONFIRMED.**

Caveats:
- The SDK hides the `getSettings()` method, although the `get_settings` subtype is in the request union (api-surface.md line 88).
- The handler refuses on some connections (`Gp(e)`).
- No `get_settings` call appears in the 2.1.311 recordings.
- Unset keys are simply absent, so the host must apply the defaults: the 187 verbs, tips on, turn duration on.

Hosts can also set these keys with `apply_flag_settings` or `--settings`. **INFERRED:** that has no visible effect in stream-json mode, because no TUI is rendered there; it only changes what `get_settings` returns.

---

## 6. Changelog history

All bullets in `reference/changelogs/CHANGELOG.md` (CLI, through 2.1.325) about spinner verbs, tips, the working indicator, the turn-duration line or the thinking indicator. Line numbers are in that file.

| Version | Line | Bullet (abridged) |
|---|---|---|
| 2.1.325 | L6 | Added a spinner tip in VS Code and similar integrated terminals about re-running a notebook cell, shown once Claude has read or edited a Jupyter notebook |
| 2.1.325 | L56 | Background MCP question waits for your draft; spinner and turn timer keep running |
| 2.1.314 | L1049 | [VSCode] Fixed missing spinner and Stop button while a queued message's hooks run |
| 2.1.312 | L1083 | Spinner/OTel/transcripts show the effort level in force, not a newly picked one |
| 2.1.311 | L1194 | [VSCode] "Running UserPromptSubmit hooks" spinner status |
| 2.1.305 | L1404–1405 | [VSCode] "Running start-up hooks" status; fixed spinner cutting off "Compacting..." when `spinnerVerbs` replaces built-ins with short verbs |
| 2.1.296 | L1968, L1971 | [VSCode] `claudeCode.spinnerVerbs` added to extension settings (malformed value no longer breaks panel); working indicator honours reduced motion |
| 2.1.290 | L2473 | [Cloud] working indicator stops with the reply |
| 2.1.287 | L2644, L2652 | Screen reader not re-sent each spinner frame; spinners respect "Reduce motion" |
| 2.1.283 | L3107 | Compaction spinner timer starts at compaction; counts streamed summary tokens |
| 2.1.282 | L3216 | Removed the dynamic-workflows spinner tip |
| 2.1.277 | L3564 | Fixed crash when the first spinner appeared on slow machines |
| 2.1.273 | L3866–3867 | Fixed doubled ellipsis on compaction status lines; false-positive frontend-design tip |
| 2.1.271 | L3924, L3958, L3967, L3968 | Desktop-app tip for 3P users; tips no longer suggest unavailable commands; hook status with elapsed time in spinner; "deep in thought" after 45 s and "picking the thought back up" |
| 2.1.269 | L4025 | Spinner tip suggesting `/focus` |
| 2.1.268 | L4152 | Spinner task label and "Next:" line stay on one row |
| 2.1.257 | L4533 | Working spinner no longer stops behind a slash-command panel |
| 2.1.247 | L4766 | `spinnerTipsOverride` gains `{id,text,cooldownSessions,priority}`, `tipsFile`, `label` |
| 2.1.246 | L4803 | End-of-turn line shows completion time: `✻ Sautéed for 23s · done 6:05 PM` |
| 2.1.236 | L5063 | Fixed tips never appearing with a malformed guest-pass cache |
| 2.1.222 | L5393 | Subagent transcript spinner shows the subagent's own effort |
| 2.1.218 | L5495 | Turn duration timed with a monotonic clock |
| 2.1.198 | L6045 | Retry UX: error reason after 2nd attempt; status-page link replaces tip when overloaded |
| 2.1.179 | L6272 | Spinner no longer stuck at "running tool" after a mid-stream drop |
| 2.1.169 | L6408, L6419 | Footer hints ("esc to interrupt") show with custom statusline; lower spinner CPU |
| 2.1.154 / 2.1.144 | L6659, L6853 | Fewer thinking-spinner colours in VS Code terminals |
| 2.1.152 | L6732 | No "still thinking" while a tool runs; thinking status resets after each tool |
| 2.1.149 | L6765 | Thinking spinner no longer stays amber across tool calls |
| 2.1.145 | L6831 | Spinner/elapsed time no longer freeze after resize/refocus |
| 2.1.144 | L6883 | Custom `spinnerVerbs` no longer applied to the post-turn line ("Worked for 5s" restored) |
| 2.1.141 | L6971, L6988 | Spinner warms to amber after 10 s thinking; (earlier) `spinnerVerbs` honoured in turn-completion messages, which 2.1.144 reverted |
| 2.1.129 | L7219 | 3P deployments don't see first-party-surface tips |
| 2.1.126 | L7288 | Auto mode: spinner turns red when a permission check stalls |
| 2.1.122 | L7332 | `excludeDefault` suppresses time-based tips |
| 2.1.120 | L7389 | Desktop/skills/agents tips hidden when already set up |
| 2.1.116 | L7535 | Thinking progress shown inline ("still thinking", "thinking more", "almost done thinking") |
| 2.1.109 | L7683 | Extended-thinking indicator with rotating progress hint |
| 2.1.92 | L7959 | Fixed "esc to interrupt" next to "esc to clear" with a selection |
| 2.1.83 | L8246 | [VSCode] Spinner turns red with "Not responding" after 60 s |
| 2.1.79 | L8304 | "Show turn duration" toggle in `/config` |
| 2.1.69 | L8631, L8703, L8725 | Effort label ("with low effort") in spinner; 50 ms animation loop isolated; spinner falls back to task subject when no `activeForm` |
| 2.1.47 | L8943, L8950 | Teammate spinners respect `spinnerVerbs`; no "0 tokens" before first token |
| 2.1.45 | L8967 | Added `spinnerTipsOverride` (`tips`, `excludeDefault`) |
| 2.1.31 | L9101 | Less layout jitter when the spinner appears/disappears |
| 2.1.23 | L9148 | **Added customizable spinner verbs setting (`spinnerVerbs`)** |
| 2.1.7 | L9301 | Added `showTurnDuration` ("Cooked for 1m 6s") |
| 2.1.0 | L9471, L9489–9490 | Token counter accumulates subagent and background-agent tokens; better first-token feedback |
| 1.0.112 | L10052 | Added `spinnerTipsEnabled` |
| 1.0.83 | L10123 | New shimmering spinner |

Notes on the ladder text: "almost done thinking" (2.1.116, 2.1.152) is no longer in the 311 or 326 ladder, which ends at "deep in thought". The 326-only tip changes (the `/clear` tip removed, `/btw` reworded, tips hidden after reply text) are not in this changelog, which stops at 2.1.325.

Relevant `SDK-CHANGELOG.md` bullets:
- 0.2.108: `SDKStatus` adds `'requesting'`, emitted before each API request when `includePartialMessages` is enabled.
- 0.2.77: `api_retry` messages added.
- 0.3.150: 529 gives `error:'overloaded'`.
- 0.3.214: `tool_progress.subagent_type` and `subagent_retry`.
- 0.3.257: Agent tool emits `tool_progress` heartbeats; `thinkingTokens` added to `ModelUsage`.
- 0.3.260: `user_message_uuid` added to `thinking_tokens`.
- 0.3.280: `api_retry` heartbeats while sub-agent work waits.
- 0.3.323: `tool_progress` heartbeat while waiting on long-running hooks.
- 0.2.72 and 0.3.284: `getSettings()` `applied` section.

None mention spinner verbs or tips.

---

## 7. Thinking-related observations (for the thinking researchers)

- `system/thinking_tokens` is built in the engine at 235977140 (311): `En(Ot,h.event)` turns stream events into `{estimatedTokens, estimatedTokensDelta}`. In the REPL bridge path it is built at 254385340 from `thinking_progress` and `thinking_signature` metrics (signature characters / 4), gated by `eu()`. In 326 the subagent runner adds `thinking_progress.estimatedTokensDelta` into its response-length estimate (302338946).
- The TUI token counter includes these thinking estimates, so the ↓ count rises during redacted thinking.
- In the recorded `thinking` scenario, the result's `usage.output_tokens_details.thinking_tokens` is 0, while a `thinking_tokens` frame reported `estimated_tokens:4`. This is a mock run.

---

## What a third-party panel needs

**What it can get from the CLI**
- Turn activity: `system/status` `requesting` before each API call (needs partial messages), plus `stream_event` deltas for "responding" and "thinking" (content block type `thinking` versus `text` versus `tool_use`), and `result` for the end of the turn.
- Compaction: `system/status` `compacting` then `null` with `compact_result`.
- Retries: `system/api_retry`, with attempt, max, delay, status, error kind and `no_response`. Use it to render the "API error · Retrying in Ns · attempt n/m" row.
- Long tools, hooks and subagent retries: `tool_progress` (`elapsed_time_seconds`, `heartbeat`, `subagent_retry`).
- Thinking progress during redacted thinking: `system/thinking_tokens`.
- Turn duration: `result.duration_ms`.
- The user's preferences: the `get_settings` control request, reading `effective.spinnerVerbs`, `spinnerTipsEnabled`, `spinnerTipsOverride`, `showTurnDuration` and `prefersReducedMotion`. Be ready for an error on unsupported connections and for keys being absent.

**What it must implement itself** (none of this crosses the protocol)
1. Bundle the 187-verb list (section 1.1) and the 8 completion verbs (section 1.2), or treat them as optional flavour.
2. Apply `spinnerVerbs`: append means defaults plus the user's verbs; replace means the user's verbs only; an empty replace falls back to the defaults. Pick uniformly at random once per turn and keep the verb for the whole turn. Fall back to "Working". Append "…" unless the text already ends in an ellipsis.
3. Prefer, in order: hook or compaction text ("Compacting conversation"), then the current in-progress todo's `activeForm` or subject (from TodoWrite or Task tool input), then the verb.
4. Build the status parenthetical: elapsed time (format as in `an()`), output-token estimate (characters / 4, plus `thinking_tokens` estimates, in compact "1.2k" form, ↓ while streaming and ↑ while requesting), the thinking ladder (10 / 20 / 30 / 45 s thresholds, "thought for Ns" held for 2 s), and an optional " with <effort> effort" suffix taken from the turn's effort.
5. Completion line: `<past-tense verb> for <duration>`, with the verb picked by a stable hash of your own per-turn id modulo 8, hidden when `showTurnDuration === false`. `spinnerVerbs` must not apply here.
6. Tips are optional. The CLI's built-in tips are bound to the TUI (terminal checks, command availability, session counters) and are not reachable over the protocol. A panel could show `spinnerTipsOverride.tips` strings with `label` (default "Tip"), honouring `spinnerTipsEnabled` and `excludeDefault`.
7. Interrupt affordance: the CLI shows "esc to interrupt" in the footer, not in the spinner. A panel should map its own stop control to the `interrupt` control request.
