# GitHub Copilot CLI 1.0.117: interactive terminal UI layout

**Summary**

1. The interactive UI is a React tree drawn by Copilot's own Ink-style renderer (`Box`/`Text` components with a Yoga layout) on the **alternate screen**, which is always on since 1.0.12. It turns on bracketed paste, focus reporting, colour-scheme notifications and **any-event mouse tracking** (`?1003h` + SGR `?1006h`).
2. The screen has five parts, top to bottom: an optional home **tab bar** (Current, Sessions, Issues, Pull requests, Gists); a scrolling **timeline** that starts with the banner or header card; a **footer project row** (cwd, branch, PR, CI, sandbox, YOLO, schedules); the **composer**, a shaded box with a coloured left rail; and a **hints row**. The hints row also carries the busy spinner on the left and `model · effort · (NN%)` on the right. An optional custom status line sits below it, and a Sessions sidebar can split off on the left.
3. Timeline rows are one-line `TimelineItem`s: a status glyph (`●` done, `○` running, `✗` failed, `!` rejected or warning, `$` shell), a bold title, a dim description and `└`-prefixed sub-items. Tool calls start collapsed: a click opens one row, `ctrl+o` cycles collapsed → groups → details, and `ctrl+t` shows reasoning ("Thinking…" / "Thought for Ns").
4. While a turn runs, a pulsing glyph (`●◉◎○◎◉`, one frame per 90 ms) and a shimmering label show "Working" or the current intent. After 15 s of quiet it changes to "Waiting for model response · 12s" or "Running <tool>". The row also shows "esc interrupt" / "ctrl+c …" and "ctrl+q enqueue". Permission prompts, questions and pickers take the composer's place at the bottom, in a rounded "Dialog" box.
5. Modes cycle with **shift+tab** (interactive → plan → autopilot). Five themes are offered (default, **github**, dim, high-contrast, colorblind). Screen-reader mode stops animation and swaps symbols for words. `webview/` is the `@webviewjs/webview` (Rust/wry) binding that the native addon uses to open **extension canvas windows**.

## Contents

- [Scope, method and conventions](#scope-method-and-conventions)
- [Screen sketch](#screen-sketch)
- [1. Screen layout](#1-screen-layout)
- [2. Timeline (transcript) rendering](#2-timeline-transcript-rendering)
- [3. Working indicator and cancel](#3-working-indicator-and-cancel)
- [4. Permission prompts and other bottom dialogs](#4-permission-prompts-and-other-bottom-dialogs)
- [5. Composer (input box)](#5-composer-input-box)
- [6. Slash commands](#6-slash-commands)
- [7. Keyboard shortcuts and modes](#7-keyboard-shortcuts-and-modes)
- [8. Themes, accessibility, title and notifications](#8-themes-accessibility-title-and-notifications)
- [9. What `webview/` is for](#9-what-webview-is-for)
- [Not determined](#not-determined)

## Scope, method and conventions

- **Source.** npm `@github/copilot` 1.0.117 for macOS arm64, extracted to `reference/copilot-1.0.117/app/package/` (gitignored). Paths below are relative to that folder.
  - `cli-main.js` holds the UI. It is about 8 MB of minified JS.
  - `prebuilds/darwin-arm64/cli-native.node` is the native CLI addon. Much of the slash-command logic lives in it, as do the runtime command catalogue, the settings catalogue and the long-form `copilot help <topic>` texts (embedded as JSON). Strings were read with `strings`.
  - `changelog.json` has 8,839 entries and is used as supporting evidence.
- **Method.** All reads were static. The CLI was not run, and no user data was read. Protocol and runtime details live in [protocol.md](protocol.md) and [runtime.md](runtime.md) and are not repeated here.
- **Verified** means the literal was seen in the shipped code or data. The file and the quoted literal are given. Minified identifiers (such as `uPe`) are given only to help the next reader find the spot, and they change between builds.
- **Inferred** means the claim was assembled from code structure or naming and was not seen rendered.
- **TUIkit gallery.** The bundle ships a component gallery (`/tuikit`, `/clikit`; ids such as `timeline-item`, `prompt-frame`, `text-spinner`, `goal-panel`). Its demo data, such as `title:"Grep",description:'"pattern" in *.ts',subItems:["5 files"]`, shows how components are meant to look. Claims drawn only from the gallery are marked as such.

## Screen sketch

Normal session, truecolor terminal, default settings, mid-turn. Widths are illustrative.

```
 Current   Sessions   Issues   Pull requests   Gists                        ← home tab bar (tabs.enabled)
╭─────────────────────────────────────────────────────────────────────────╮
│  ╭─╮╭─╮   Copilot v1.0.117 uses AI.  │ Getting started                  │ ← AppHeader / GetStartedHeader
│  ╰─╯╰─╯   Check for mistakes.        │ Use the tabs above to explore …  │   (first item of the timeline;
│  █ ▘▝ █                              │ /init — Initialize Copilot …     │    scrolls away)
│                                      │ /model — Switch models across …  │
╰─────────────────────────────────────────────────────────────────────────╯
❯ Fix the token refresh bug                                         13:25  ┃ ← user prompt (mode colour, HH:mm)
❯ Thought for 3s                                                           ┃ ← reasoning, collapsed (ctrl+t)
TS Read src/auth/session.ts 73 lines                                       ┃ ← tool rows, collapsed
/ Search "refreshToken" 2 files                                            ┃   (badge or status glyph)
$ Shell Run the test suite 128 lines                                       ┃
  └ pnpm test                                                              ┃
TS Edit src/auth/session.ts +12 -3                                         ┃
● Refreshed the token flow and added a regression test. …                  ┃ ← assistant reply (markdown)
                                                     [ Jump to latest ]      ← shown when scrolled up
~/workspace/demo-project [⎇ feature/footer-preview] [#1234] +128 -42   5 ✗ 2 • 10 ✓ · sandbox enabled · 2 scheduled
╻▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄
┃ Summarize the footer preview changes                                       ← composer, "rail" frame
╹▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀
◉ Working  esc interrupt · ctrl+q enqueue                Agent · GPT-5.4 · medium · (42%)   ← hints row
<output of statusLine.command, one row per printed line>                    ← optional custom row
```

Notes on the sketch:

- The right-hand `┃` is the timeline scrollbar (`scrollbar` setting).
- The footer sample values (`~/workspace/demo-project`, `feature/footer-preview`, `[#1234]`, `GPT-5.4`, `medium`, `42`, `Agent`, `+128 -42`, CI 5 failing / 2 pending / 17 total) are the `/statusline` preview fixtures in `cli-main.js`: `TEo="~/workspace/demo-project",IEo="feature/footer-preview",DRn="[#1234]",xEo="GPT-5.4",kEo="medium",REo=42,PEo="Agent"`.
- Without truecolor (or with `COPILOT_PROMPT_FRAME=0`), the composer falls back to plain single-line rules above and below, with a coloured `❯ ` prompt.

## 1. Screen layout

### 1.1 Terminal modes

| Item | Behaviour | Evidence |
|---|---|---|
| Alternate screen | Always used. The flag and setting were removed in 1.0.12. | Verified: `cli-main.js` `ALT_SCREEN_ON:"\x1B[?1049h"`, `enterAltScreen()`; `changelog.json` 1.0.12 "Remove --alt-screen flag and alt_screen setting; alt screen is now always enabled" |
| `/exit print` | Exits, then prints the session to normal scrollback. | Verified: help "Exit the CLI; use 'print' to print the session after exiting alt screen" |
| Mouse | Any-event tracking with SGR coordinates, on by default (`mouse` setting, `--mouse` / `--no-mouse`). The wheel scrolls the timeline. Drag selects, double-click selects a word and triple-click a line. Right-click copies or pastes. Clicks open timeline rows and drag the scrollbar and sidebar divider. | Verified: `enableMouse("any-event")`, `MOUSE_ANY:"\x1B[?1003h\x1B[?1006h"`; help topic `input` "Mouse, scrolling and copying" |
| Other modes | Bracketed paste `?2004`, focus `?1004`, colour-scheme notify `?2031` with query `?996n`, kitty keyboard (`\x1B[?u` probe) or modifyOtherKeys, alternate scroll `?1007`, synchronized output `?2026`, OSC 8 links, OSC 52 clipboard, Kitty or Sixel inline images | Verified: the `qi={…}` table in `cli-main.js` (`BPASTE_ON`, `FOCUS_ON`, `COLOR_SCHEME_NOTIFY_ON`, `KITTY_QUERY`, `MODIFY_OTHER_KEYS_ON`, `ALT_SCROLL_ON`, `\x1B]52;c;`) |
| Crash restore | On exit or crash it writes `"\x1B[<u\x1B[?1049h\x1B[?1049l"+…+"\x1B[?2004l\x1B[?1004l\x1B[?25h\x1B[?2026l"` and pops the title. | Verified: `cli-main.js` `gmo` |
| Suspend | On `ctrl+z` (not Windows) it prints "Copilot has been suspended. Use `fg` to resume." | Verified: `cli-main.js` |
| Pre-UI loader | Before the UI mounts (for example while resuming), a braille spinner `⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏` runs every 80 ms with "Resuming session…". After 4 s it appends " (Ctrl+C to cancel)". | Verified: `cli-main.js` `u9n=["⠋",…]`, `PBo=80`, `f9n=4e3` |

### 1.2 Regions

| Region | What it shows | Evidence |
|---|---|---|
| **Banner** (start) | **"mona"** style (the default): pixel-art Mona hi-five drawn with half blocks in truecolor. It is skipped when the terminal is too small, has no colour, or is in screen-reader mode. **"classic"** style: a 19-frame, 2.2 s animation from `animations/banner.json.gz` with frame text "Welcome to GitHub", the COPILOT block wordmark, the goggled mascot and "CLI Version x". The `banner` setting is `always`/`once`/`never` (default "once"). | Verified: `cli-native.node` config help "`bannerStyle` … defaults to \"mona\" … \"classic\" is the COPILOT wordmark with the goggled mascot"; `animations/banner.json.gz` elements `block_shadow, block_text, border, eyes, goggles, head, shine, stars, text`; `cli-main.js` `nr.bannerStyle!=="classic"?<cSn…>:<Zbn…>` |
| **Header card** | After the banner ends: mascot (goggles `╭─╮╭─╮` / `╰─╯╰─╯` / `█ ▘▝ █`), "Copilot v{version} uses AI." / "Check for mistakes." (plus a yellow "/experimental" in experimental mode). At 70 columns or wider, a rounded box adds **"Getting started"** tips: "Use the tabs above to explore your sessions and pull requests", "/init — Initialize Copilot instructions for this repository", "/model — Switch models across providers, or use Auto". | Verified: `cli-main.js` `AppHeader`, `GetStartedHeader`, `HeaderCaption`, `Glo=[…]`, `xQ=70`, mascot rows `NZr/LZr/BZr` |
| **Home tab bar** | "Current", "Sessions", "Issues", "Pull requests", "Gists". Issues and PRs are greyed out outside a GitHub repo. `tab` moves to the next tab. Order and hiding come from `tabs.sort` / `tabs.hide`. | Verified: `cli-main.js` `Wyn=[{value:"copilot",label:"Current"},…]`, `AppTabs`; settings `tabs.enabled` |
| **Timeline** | A scroll box holding the header, prompts, replies, reasoning and tool rows. Scrollbar glyph `┃` (degraded `█`). Scrolling up pauses auto-follow until you click **"Jump to latest"**, press End at prompt end, or scroll to the bottom. `pinnedPrompts` (off by default) pins the current prompt under the top bar. | Verified: `Msn="┃"`; help topic `input` "click the \"Jump to latest\" chip"; settings `pinnedPrompts`, `scrollbar` |
| **Goal panel** | In autopilot, above the prompt: the objective, "3/5 todos", elapsed time, AI credits ("4.20/20 AIC used"), and up to N parallel activity rows with "+N more". `ctrl+x → g` collapses it. | Verified: gallery `GoalPanel` demo; help topic `timeline` "In autopilot, the panel above the prompt shows todo progress" |
| **Footer project row** | Left: `[username:]cwd`, `[⎇ branch<suffix>]`, PR decoration, `+added -removed`. Right, separated by `·`: CI counts (`N ✓` passing, `N •` running, `N ✗` failing), IDE selection, quota / AI-used, "sandbox enabled"/"sandbox relaxed", "YOLO", "N scheduled". It wraps to multi-line or stacked layouts when narrow. In a remote session it shows "Connected to <task>". | Verified: `cli-main.js` `uPe`, `ARn` (`"sandbox enabled"`, `"YOLO"`, `` `${l} scheduled` ``), `AEo={passing:Sn.CHECK,running:Sn.BULLET,failing:Sn.CROSS}`, `Wst` (`[⎇ ${n}${r}]`, layout modes `single-line`/`multi-line`/`stacked`) |
| **Composer** | See section 5. It is rendered as a child of the footer, between its two rows. | Verified: `uPe({…children:L})` renders project row, `L`, hints row; the composer `e1e` is passed as that child; the `/statusline` preview renders `uPe{…}(Bd …)` then the custom row |
| **Hints row** | Left: contextual key hints, or the busy indicator (section 3), plus vim mode ("-- NORMAL --" / "-- INSERT --") and a mode label. Right: "ctrl+t show reasoning" (when reasoning is hidden), "stashed", the agent name, and the model/context text `model · effort · (NN%)`. | Verified: `cli-main.js` `uPe` (`"ctrl+t show reasoning"`, `"stashed"`), `cPe` (`` `(${n}%)` ``, joined with `" \xB7 "`), `cRn` |
| **Custom status line** | The output of `statusLine.command`, one row per printed line, below the hints row. The command gets session JSON on stdin. | Verified: settings `statusLine.command`; config help "custom status line displayed below the input" |
| **Sessions sidebar** | A split pane on the left. With the prompt empty, ←/→ opens, focuses and closes it. Enter or a click switches session, `n` spawns one, `x` twice closes one. Session cards show working, unread and plan dots. | Verified: settings `sidebar.*`; hint strings "open sidebar", "use sidebar", "close sidebar", "sidebar help"; `changelog.json` 1.0.72 |

### 1.3 Footer items (`/statusline`, alias `/footer`)

| Item label | Setting | Default | Description (verbatim) |
|---|---|---|---|
| directory | `footer.showDirectory` | on | "Current working directory" |
| branch | `footer.showBranch` | on | "Current git branch" |
| pr | `footer.showPullRequest` | on | "Pull request number with a link to open it" |
| effort | `footer.showModelEffort` | off (shown briefly after a change) | "Current model effort when supported" |
| context-used | `footer.showContextWindow` | off | "Percentage of context window used" |
| quota | `footer.showQuota` | off | "Usage against your plan limit" |
| ai-used | `footer.showAiUsed` | on | "Usage in this session" |
| agent | `footer.showAgent` | on | "Active custom agent name" |
| changes | `footer.showCodeChanges` | off | "Added/removed line counts for the session" |
| username | `footer.showUsername` | off | "Currently selected user login" |
| sandbox | `footer.showSandbox` | on | "Indicator when shell sandboxing is active" |
| yolo | `footer.showYolo` | off | "Indicator when YOLO (allow all) mode is active" |
| ci-status | `footer.showCiStatus` | off | "CI check status for the current branch's PR" |
| schedules | `footer.showSchedules` | on | "Count of active scheduled prompts (/every, /after)" |
| custom | `footer.showCustom` | on | "Custom configured statusLine.command" |

Evidence: Verified, `cli-main.js` `GRn=[{id:"directory",…}]` and the defaults function `HRn` (`directory:fv(e,"showDirectory")??!0`, …). The model name itself always shows (settings `footer.showModelEffort`: "the model name always shows").

## 2. Timeline (transcript) rendering

### 2.1 The `TimelineItem` row

A row is drawn as: icon or 2-char badge, space, **bold title**, a description (secondary colour, truncated), optional right-aligned `headerRight` (such as a time), then `└`-prefixed sub-items. Expanded children sit inside a left border (`│`).

| Variant | Icon | Icon colour | Use | Evidence |
|---|---|---|---|---|
| `loading` | `○` | textSecondary | Running tool | Verified: `cli-main.js` `jZr` (`loading:{icon:Sn.CIRCLE_EMPTY…}`) |
| `success` | `●` | statusSuccess | Finished tool | Verified, same |
| `error` | `✗` | statusError (sub-items red) | Failed tool, e.g. sub-item "Exit code 1" | Verified, same; gallery |
| `warning` | `!` | statusWarning | Rejected, e.g. "Rejected by you." | Verified, same; gallery |
| `info` | `●` | statusInfo | Notices, e.g. "Compacted / Removed 42 messages" | Verified, same; gallery |
| `muted` | `○` | textTertiary | De-emphasised | Verified |
| `brand` | `●` | brand | Assistant reply | Verified; gallery `{icon:Sn.CIRCLE_FILLED,iconColor:e.brand}` with markdown body |
| `search` | `/` | textTertiary | Search rows | Verified |
| custom | `$` | modeShell (yellow) | Shell rows ("Shell", "Run the test suite", "128 lines") | Verified: gallery `{icon:Sn.SHELL,iconColor:e.modeShell}`, "the yellow shell label" |
| badge | 2 chars (file type) | per type | Replaces the icon on Read/Edit rows | Verified: `po` (`c.label.slice(0,pTe).padEnd(pTe," ")`, `pTe=2`); gallery `badge:l` from `Vre(path)` |

Glyph table, Verified (`cli-main.js` `Sn={…}`): `CIRCLE_FILLED ●`, `CIRCLE_HALF ◐`, `CIRCLE_EMPTY ○`, `CIRCLE_DOT ◎`, `CROSS ✗`, `CHECK ✓`, `TASK ✔`, `WARNING !`, `DISABLED ⊘`, `CHEVRON_RIGHT ❯`, `CHEVRON_DOWN ⌄`, `SHELL $`, `SEARCH /`, `BULLET •`, `DOT_SEPARATOR ·`, `CHILD_LAST └`, `CHILD_MIDDLE ├`, `CHILD_SKIP │`, checkbox `•`/`✓`.

### 2.2 Entry types

| Entry | Rendering | Evidence |
|---|---|---|
| User prompt | Icon `❯` in the mode colour (interactive, plan or autopilot), text in the mode's soft colour, right-aligned `HH:mm` (`showTimestamps`, default on). Attached images render inline (Kitty/Sixel) or as a caption. | Verified: gallery "user prompt in plan mode" (`icon:Sn.CHEVRON_RIGHT,iconColor:e.modePlan`, `headerRight:"13:25"`); `UserMessageImages`; settings `inlineImages` |
| Assistant reply | `●` in brand colour, then a multi-line markdown body. Markdown covers headings, lists, tables that fit narrow widths, code blocks with syntax colours (`syntaxKeyword`… tokens; highlight.js-style highlighter) and OSC 8 links. `copyOnCodeBlockClick` copies a code block on click. `renderMarkdown:false` shows raw text. `stream:false` shows the reply only when complete. | Verified: gallery `copilot` row with `lT` markdown; settings `renderMarkdown`, `renderHexColors`, `stream`, `copyOnCodeBlockClick`. Highlighter identity Inferred (`hljs`, `highlightAuto` present) |
| Reasoning | Header row icon `❯` collapsed / `⌄` expanded, in italic tertiary text: "Thinking…" while streaming, "Thought" when done without timing, "Thought for {N}s" when timed, plus " (incomplete)". When expanded, the summary text sits in a left-bordered, dim italic block. `ctrl+t` toggles and saves `showReasoning`. Hidden reasoning stays as one "Thought for Ns" line that can be clicked. | Verified: `cli-main.js` `Pgn` (`` `Thought for ${…}s` ``, `"Thinking…"`, `" (incomplete)"`); help topic `timeline` "Reasoning" |
| Tool call (collapsed) | One line. A shell command shows the command and how many lines it printed, a read shows the lines read, and an edit shows the file with `+N -M`. Sub-items such as "5 files", "Exit code 1", "Rejected by you.". | Verified: help topic `timeline` "Tool calls … start collapsed to one line"; gallery Read/Edit/Search/Shell rows |
| Tool call (expanded) | Children inside a `│` border: output lines or a diff, with `+` lines in statusSuccess and `-` lines in statusError. | Verified: gallery `jTo` (`n.sign==="+"?t.statusSuccess:…`) |
| Subagent | Parent row (for example "Explore" with a brand-coloured description) and nested rows indented 2 columns. A live elapsed time shows while running. | Verified: gallery "Nested"; `changelog.json` 1.0.87 |
| Todos | "Todo added" / "Todo started" / "Todo completed" / "Todo blocked" entries | Verified: help topic `timeline` |
| Autopilot question | Shown with "Making best guess" | Verified: help topic `permissions` |
| Compaction | Spinner "Compacting conversation history" (info variant), then an info row | Verified: gallery `TextSpinner` "info — Compaction, Operations"; `cli-main.js` `dSn` |
| Fusion phases | "First pass", "Reviewing…/Reviewed", "Critiquing…/Critiqued", "Revising…/Revised", "Repairing…/Repaired", "Continuing…/Continued" | Verified: `cli-main.js` `doo={primary:{running:"First pass",…}}` |

### 2.3 Collapse, expand and time

| Control | Effect | Evidence |
|---|---|---|
| Click a row | Opens or closes that one entry (needs mouse) | Verified: help topic `timeline` |
| `ctrl+o` | "cycle timeline expansion". Levels are `collapsed`, `groups` (each run of tool calls opens to its calls) and `details` (each call opens to its output), saved as `timelineExpansion`. | Verified: `MH` `{cmd:"ctrl+o",description:"cycle timeline expansion"}`; settings `timelineExpansion` |
| `ctrl+t` | "toggle reasoning display" | Verified: `MH` |
| Concise transcript | A "compact highlight-reel timeline" where same-kind rows pack tightly. It is behind the `CONCISE_TRANSCRIPT` feature flag. | Verified: gallery subtitle; `cli-main.js` `Ke.CONCISE_TRANSCRIPT===!0`. Whether it is on by default is not determined |
| Durations | `showToolDurations` shows the time for calls of 5 s or more. `showTimelineTimestamps` (off by default) adds start and end time and duration, or live elapsed time, at 120 columns or wider. | Verified: settings descriptions |
| Search | `/search` (alias `/find`, experimental) searches the timeline. The hint row shows "search", "↑↓ navigate", "esc close". | Verified: help "Search the conversation timeline"; `vEo` |

## 3. Working indicator and cancel

| Aspect | Detail | Evidence |
|---|---|---|
| Location | The left of the **hints row**, under the composer. The composer stays usable while the agent works. | Verified: `cli-main.js` `activityIndicator:Pa=>{…<Cct …>}` passed to the footer `uPe` |
| Glyph | `TextSpinner` icon cycles through the pulse frames `● ◉ ◎ ○ ◎ ◉`. The tick is 90 ms and the icon advances every tick. | Verified: `KKr=["●",b8,QG,Pne,QG,b8]` with `b8="◉"`, `QG="◎"`, `Pne="○"`; `_Yr={interval:90,tickStep:3,pause:300}` |
| Label shimmer | A colour gradient sweeps across the label's graphemes, then pauses 300 ms. The variant sets the colour: `brand` (interactive), `plan`, `autopilot`, `shell` (when executing), `info`, `placeholder`, `selected`. | Verified: `EYr` variants; `HPo` (`e.mode==="executing"?"shell":…agentMode…:"brand"`) |
| Label text | "Executing" for a `!` command, "Cancelling" while cancelling, otherwise the model's current intent, falling back to "Working". The label is truncated with "…" to a minimum of 12 columns. | Verified: `Cct` (`e.mode==="executing"?"Executing":e.mode==="cancelling"?"Cancelling":a?.label??e.currentIntent??"Working"`), `GPo=12` |
| Quiet-turn activity | After **15 s** without events the label becomes one of: "Waiting for model response", "Running {tool}" / "Running N tools", "Retrying model request", "Rate limited, retrying". It is followed by "· {elapsed}" (`12s`, `3m 05s`, `1h 02m`). | Verified: `v0e=15e3`, `hUn`, `ZOo`, `XOo` |
| Response size | "· {bytes}" while streaming, e.g. "· 4.2 KB". The exact format comes from native `formatBytes`. | Verified: `Cct` `N.formatBytes(e.streamingResponseSize,1)`. Format Inferred |
| Token counts | Not shown in the busy row. Context shows as `(NN%)` on the right, and `/context` and `/usage` give detail. | Verified: `cPe`; runtime command catalogue |
| Cancel hint | "esc"/"ctrl+c" + "interrupt" / "cancel" / "clear input" / "exit shell mode" / "stop agents" / "edit prompt" / "again to {action}", and "ctrl+q enqueue" ("ctrl+enter" with the kitty protocol) | Verified: `fEo={clear:"clear input",rewind:"rewind",interrupt:"cancel","interrupt-main":"interrupt","stop-agents":"stop agents","edit-prompt":"edit prompt"}`; `IAn` returns `"ctrl+enter"` or `"ctrl+q"` |
| Cancel semantics | A first `esc` only shows what a second `esc` within 0.5 s will do. `esc esc` works in this order: cancel a `!` command or `/compact`, take back an unanswered prompt, interrupt the turn, stop background agents, clear the prompt, or open `/rewind` on an empty idle prompt. `ctrl+c` acts at once and drops the queue. A second `ctrl+c` on an empty idle prompt quits. | Verified: help topic `input` "Stopping and exiting" |
| Other spinners | "Resuming session…", "Analyzing cost profile…", "Preparing worktree…", "Indexing" → "✓ Indexed N files in 1.2s", "Applying managed plugin policy…" | Verified: `cli-main.js` |
| Terminal-level signals | OSC 9;4 indeterminate progress (`terminalProgress`, refreshed every 5 s). Title shows the intent (section 8). | Verified: `PROGRESS_INDETERMINATE:"\x1B]9;4;3;0\x07"`, `$Oo=5e3` |

## 4. Permission prompts and other bottom dialogs

**Placement.** Prompts take the place of the input area at the bottom of the screen. They keep their title and selected answer visible in short terminals, and PgUp/PgDn scrolls the details. Verified by `changelog.json`: 1.0.112 "Permission prompts and other dialogs at the bottom of the screen…", 1.0.115 "…restores the input area", 1.0.117 "Answering a permission prompt keeps the composer draft unchanged".

**Frame.** A rounded `Dialog` box (`╭ ╮ ╰ ╯`) holds:

- a bold title;
- a body, for example the command in its own rounded box;
- a question line;
- a numbered list of choices;
- a hint bar: "↑/↓ to navigate · enter to select · esc to cancel", plus "pgup/pgdn to scroll" when needed.

Screen-reader mode drops the borders. Verified: `cli-main.js` `Ubn`, `Bi` (`borderStyle:"round"`, `Bi.displayName="Dialog"`), `fdo`/`pdo`.

| Request | Title / question | Choices (verbatim) | Evidence |
|---|---|---|---|
| Shell command | Title is the tool's intention; body shows the full command; "Do you want to run this command?" | "Yes" · "Yes, and don't ask again for {cmds} in this repo ({path})" or "…in this directory ({path})" · or, with no location, "Yes, and approve {cmds} for this session (including after resume)" · "No, and tell Copilot what to do differently" | Verified: `sbo`, `aRe`, `_$` |
| File operation | "Create file" / "Edit file" / "Delete file" / "Move file" / "Write file" …; "Do you want to {edit} {path}?" with a diff that can open in the IDE | "Yes" · "Yes, and don't ask again for file operations when in this repo ({path})" or "Yes, and approve all file operations for this session (including after resume)" · "No, and tell Copilot what to do differently" | Verified: `ibo`, `abo` |
| MCP tool | "Do you want to use this tool?" | "Yes, and don't ask again for tool \"{t}\" from \"{s}\" in this repo …" · "Yes, and approve tool \"{t}\" from server \"{s}\" for the rest of the running session" · "Yes, and approve all tools from server \"{s}\" for the rest of the running session" | Verified: `cli-main.js` |
| URL / fetch | URL in its own box | "Yes, and approve all URLs from {origin} for this session (including after resume)" · "…permanently" · "Yes, and approve {domain} and its subdomains for this session (including after resume)" | Verified: `cli-main.js`; help topic `permissions` |
| Memory | "Store User Memory" / "Store Repository Memory"; "Allow Copilot to store this memory?" | "Yes, and allow memory updates without asking for this session" / "…in this repo" | Verified |
| Sandbox bypass | Warning `! This command will run outside the sandbox…` with "Reason:" | "Run this command outside of the sandbox" · "…, and disable the sandbox for the rest of this session" · a path-grant option · "Something else, and tell Copilot what to do differently" | Verified: `yit`, `uie` |
| Extension launch / env | "Launch extension \"{x}\"?" · "This extension will run arbitrary code on your machine." | "Yes, and always allow \"{x}\" …" · "Yes, and don't ask again for \"{x}\" this session" | Verified |
| Hook / custom tool | "Run extension tool \"{t}\"", "Approve once" / "Deny", "Denial feedback (optional)" | — | Verified |
| Folder trust | "Confirm folder trust" | "Yes" · "Yes, and remember this folder for future sessions" · "No" (exits) | Verified: `Oxn`; help topic `permissions` |
| Plan exit | Plan card | "Accept plan and continue in Autopilot execution mode" · "… + /fleet" · "Accept plan and continue in Interactive execution mode" · "Exit to Interactive execution mode without running the plan" · "Suggest changes" | Verified: `auo`, `ySn` |

Reject with a reason: the last choice opens an inline text field (`escapeItemWithTextInput`), and Enter with nothing typed simply rejects (`changelog.json` 1.0.115). A single `esc` rejects and stops the turn (help topic `input`).

Assisted Permissions mode adds "ctrl+e explain", "tab add feedback" and a "Help improve Assisted Permissions (optional)" box (`Gyo`).

Saved approvals live in `~/.copilot/permissions-config.json` (help topic `permissions`). For the wire side, see [protocol.md §4](protocol.md#4-permissions-custom-tools-user-input-hooks).

Other bottom dialogs use the same frame:

- `ask_user` forms: "Type your answer...", with hints enter accept / tab next / shift+tab prev / ctrl+d decline / esc cancel. Gallery "User elicitation prompts".
- Rate-limit switch: "Switch to {model}?" with "Yes, and always switch when rate limited (saves a setting)".
- "Remember screen reader mode".
- Masked password prompts for sudo/ssh/git (experimental).

## 5. Composer (input box)

| Feature | Behaviour | Evidence |
|---|---|---|
| Frame | **Rail variant** (truecolor): a left rail `╻ ┃… ╹` in the mode colour, and the input on a `backgroundSecondary` fill with half-block top `▄` and bottom `▀` edges. **Fallback**: top and bottom single rules with a `❯ ` prompt (`! ` in shell mode). `COPILOT_PROMPT_FRAME=1/0` forces one or the other. | Verified: `Bd` (`iYr="╻"`, `oYr="┃"`, `sYr="╹"`, `WJe="▄"`, `QJe="▀"`); gallery `prompt-frame` "Set COPILOT_PROMPT_FRAME=1 or =0 to override terminal detection. The frame still requires truecolor." |
| Mode colour | Accent is `modeInteractive` / `modePlan` / `modeAutopilot` / `modeShell`. The cursor takes the accent outside interactive mode. | Verified: `zMn` (`V==="shell"?J:V==="autopilot"?ge:V==="plan"?be:Re`) |
| Height | Grows to `max(3, floor((rows − 4) / 2))` lines | Verified: `Be=Math.max(3,Math.floor((n-uko)/2))`, `uko=4` |
| Multiline | `shift+enter` or `alt+enter` (`/terminal-setup` adds `shift+enter` to VS Code, Cursor, Windsurf and Windows Terminal); `ctrl+j` everywhere; `\` then enter | Verified: `MH` Input group; help topic `input` |
| External editor | `ctrl+g` opens `$COPILOT_EDITOR` / `$VISUAL` / `$EDITOR` (else vi) | Verified |
| Readline keys | `ctrl+a/e/h/w/u/k`, `meta+←/→`. Vim mode via `/vim` or `editorMode`. There is no keyboard text selection. | Verified: `MH`; `/vim` details |
| History | ↑/↓ walk earlier prompts. `ctrl+r` reverse search (again for older, Enter runs, esc keeps for editing). Shared `command-history-state.json`, `commandHistoryMaxSize` default 50. | Verified: help topic `input` |
| Stash | `ctrl+s` stashes or pops the draft. "stashed" shows in the hints row. | Verified |
| Steer vs queue | Enter while busy **steers** the running turn. `ctrl+q` (or `ctrl+enter`) **queues** a new turn. ↑ on an empty prompt takes back an unread steering message. `ctrl+x → q` manages the queue ("Edit queued message..."). | Verified: help topic `input`; leader hints |
| `@` mentions | Files (respects `.gitignore` via `respectGitignore`) and opted-in sessions. The suggestion list shows up to 10 rows above the footer. | Verified: `MH` "mention files and opted-in sessions"; `<iOn …maxRows:10>` |
| `#` references | GitHub issues and pull requests | Verified: `MH` "mention issues and pull requests"; hint "#": "issues" |
| `/` commands | Slash picker with 6 rows, argument completion and inline ghost suggestions; Tab completes | Verified: `<X1n …maxRows:6,minRows:6>`; `inlineSuggestion` |
| `!` shell | Runs `$SHELL -c` without the agent. The command and output join the conversation. Backspace at the start leaves shell mode. A lone `$` + Enter opens an interactive shell (`shellShortcut`). | Verified: help topic `input` "Shell commands" |
| `&` delegate | Sends the prompt to GitHub, like `/delegate`; hint "& send to github, copilot creates a pr" | Verified: `vEo`; `changelog.json` 0.0.384 |
| Paste | Pastes over 10 lines collapse to `[Paste #N - X lines]` (`compactPaste`). Very large pastes are saved to the workspace as `[Saved pasted content to workspace (<size>) id=N]`. Full insertion in shell mode or after a slash command. | Verified: config help `compactPaste` |
| Images | `ctrl+v` (or `alt+v`) attaches a clipboard image or file. Pasting an image or its path attaches it. | Verified: `MH`; help topic `input` |
| Voice | `/voice` (Foundry Local dictation): hold `space` to record, `ctrl+space` or `ctrl+x → v` to toggle | Verified: `MH` |
| `/refine` | Rewrites a rough prompt; `ctrl+x → /` then `/refine` cleans the current input | Verified |

## 6. Slash commands

The full list is the union of two sources:

- commands defined in `cli-main.js` (`{name:…,aliases:…,help:"…"}`, grouped by `HELP_GROUPS`);
- the native **runtime catalogue** in `cli-native.node` (`[{"name":"add-dir","displayName":"/add-dir",…}]`, 35 entries).

`/help` opens a help **dialog** with those groups. Descriptions below are verbatim, shortened with "…" where long.

**Dialog** names the `show-dialog` kind the command opens. Where marked †, the mapping is Inferred from the dialog name. Those commands return a native UI plan (`N.cliSlashUiPlan`), and their dialog-kind switch is in `cli-main.js` `case"show-dialog"`.

### 6.1 Agent environment, agents and code

| Command (aliases) | Description | Dialog / picker |
|---|---|---|
| `/init` | "Initialize instructions; add guidance after /init" | — |
| `/agent` | "Browse and select agents: /agent [name]" | `custom-agent-picker` † |
| `/skills` (`/skill`) | "Manage skills for enhanced capabilities" | — |
| `/mcp` | "Manage MCP server configuration" [list\|show\|enable\|disable\|reload] | `mcp-search`, `mcp-auth-picker` † |
| `/plugin` | "Manage plugins and plugin marketplaces" | `plugins` † |
| `/model` (`/models`) | "Select the AI model for this session (use 'auto' …)" | `model-picker` † (grouped Recent/Recommended/New; shift+tab regroups; ←/→ effort; ctrl+s saves without switching) |
| `/delegate` | "Send this session to GitHub and Copilot will create a PR; use --base …" | — |
| `/fleet` | "Enable fleet mode for parallel subagent execution" | — |
| `/autopilot` (`/goal`) | "Toggle autopilot mode, or set an autopilot objective …" | — |
| `/tasks` | "View subagents, background shells, and workflow runs" | `tasks` † |
| `/subagents` (`/agents`) | "Configure each subagent's model and settings, or turn it on or off" | `subagent-model-target-picker` † |
| `/plan` | "Create an implementation plan before coding" | — |
| `/research` | "Run deep research investigation using GitHub search and web sources" | — |
| `/code`, `/code-insiders` | "Continue this CLI session in VS Code [Insiders] Chat" (experimental) | — |
| `/ide` | "Connect to an IDE workspace" | `ide-picker` † |
| `/diff` | "Review the changes made in the current directory" | `diff-mode` † (file list, patch, search, line comments, mouse select) |
| `/pr` | "Operate on pull requests for the current branch" [view\|create\|fix\|auto\|agentmerge] | `merge-strategy-picker` † |
| `/review` | "Run code review agent to analyze changes" | — |
| `/security-review` | "Scan uncommitted changes … for security vulnerabilities …" | — |
| `/rubber-duck` | "Get an independent critique of your current work from the rubber duck agent" | — |
| `/blame` | "Trace code history with git blame and linked Copilot sessions" | — |
| `/lsp` | "Manage language server configuration" | `lsp-services` † (`/lsp logs`) |
| `/terminal-setup` | "Configure terminal for multiline input support (shift+enter)" | — |

### 6.2 Permissions and directories

| Command (aliases) | Description | Dialog |
|---|---|---|
| `/permissions` | "Switch between permission modes" [default\|assisted\|allow-all\|show] | `permissions-picker` † |
| `/allow-all` (`/yolo`) | "Enable all permissions (tools, paths, and URLs)" | — |
| `/sandbox` | "Manage sandbox settings and permissions …" | `sandbox` (Verified, `Tvr`) |
| `/add-dir` | "Allow file access to a directory and load its .github skills and agents as trusted configuration" | — |
| `/list-dirs` | "Display allowed directories and exact session path grants" | — |
| `/cwd` (`/cd`) | "Change working directory or show current directory" | — |
| `/reset-allowed-tools` | "Reset session tool and exact-path approvals, turn off allow-all, and clear saved approvals for this location" | — |

### 6.3 Session

| Command (aliases) | Description | Dialog |
|---|---|---|
| `/resume` (`/continue`) | "Switch sessions by local or cloud history ID, task ID, or name" | `session-picker` † (/ search, s sort, r refresh, x delete; All/Local/Remote) |
| `/rename` | "Rename the current session, or auto-generate a name from conversation" | — |
| `/fork` (`/branch`) | "Fork the current session into a new session … `/fork worktree` …" | — |
| `/worktree` | "Create a new git worktree from your configured base ref and switch into it …" | — |
| `/move` | "Move your uncommitted changes into a new git worktree and switch into it …" | — |
| `/new` | "Start a new conversation" (the old one keeps running in the background) | — |
| `/clear` (`/reset`) | "Abandon this session and start fresh" | `clear-confirmation` † |
| `/context` | "Show context window token usage … System Prompt, Custom Instructions, System Tools, MCP Tools, Messages, Free Space and Buffer …" | — (timeline output) |
| `/usage` | "Display session usage metrics and statistics" | — |
| `/session` (`/sessions`) | "View and manage sessions" [info\|checkpoints\|files\|plan\|rename\|cleanup\|prune\|delete…] | `session`, `sessions`, `delete-session-confirmation` † |
| `/compact` | "Summarize conversation history to reduce context window usage …" | — |
| `/share` (`/export`) | "Open sharing actions for this session, or export with file, html, gist, research, or link" | `share` † |
| `/remote` | "Show remote status or toggle remote control from GitHub web and mobile" | — |
| `/copy` | "Copy the last response to the clipboard as markdown, plus formatted HTML …" | — |
| `/undo` (`/rewind`) | "Pick an earlier turn to rewind to: restore the conversation only, or also the files …" | `undo-confirmation` † ("Conversation only" / "Conversation + files") |
| `/ask` (`/btw`) | "Ask a side question or reopen a recently cached answer without adding to history" | `quick-question` † |
| `/search` (`/find`) | "Search the conversation timeline" (experimental) | `find` (activates timeline search) |
| `/every` (`/loop`), `/after` | "Schedule a recurring / one-shot prompt, skill, or schedulable slash command for this session …" | `schedule-manager` † |
| `/limits` | "View or edit session limits; the AI Credit limit is a soft cap" | `limits` † |
| `/refine` | "Rewrite a rough, stream-of-consciousness prompt into a clear one …" | — |
| `/env` | "Show loaded environment details (instructions, MCP servers, skills, agents, hooks, plugins, LSPs, extensions)" | — |
| `/chronicle` | "Session history tools and insights" [standup\|search\|tips\|cost-tips\|improve\|reindex] | `subcommand-picker` (Verified: `Bt.dialog.command==="chronicle"`) |

### 6.4 Help, settings and app

| Command (aliases) | Description | Dialog |
|---|---|---|
| `/help` | "Show help for interactive commands" | `help` (Verified) |
| `/changelog` (`/release-notes`) | "Display changelog for CLI versions. Add 'summarize' to get an AI summary." | — |
| `/feedback` (`/bug`) | "Report a bug or feature request as a public github/copilot-cli issue, or send private feedback …" | `feedback` (Verified) |
| `/diagnose` | "Analyze session logs, including why a permission request needed approval" | — |
| `/theme` | "Open the color mode picker. /theme <mode> is deprecated; use /settings theme <mode>" | `theme` † ("Select a Color Mode") |
| `/statusline` (`/footer`) | "Configure status line items" | `statusline-picker` † (live preview) |
| `/settings` | "Open the settings UI, show, set, or unset a single value …" | `settings` † |
| `/config` | "Open the configuration screen, or one area of it (e.g. '/config mcp') …" | `config` † |
| `/environments` | "Open the Environments screen to manage incoming and outgoing connections." | `environments` † |
| `/update` (`/upgrade`), `/downgrade`, `/restart`, `/version` | Update, pin a version, restart restoring live sessions, show the version | — |
| `/experimental` | "Show available experimental features …" | — |
| `/memory` | "Show memory status, or enable/disable memory across sessions" | — |
| `/instructions` | "View and toggle custom instruction files" | `instructions-picker` † |
| `/login`, `/logout`, `/user` | Log in; sign out of an added account; "Manage signed-in accounts" | `login`, `user-switcher` † |
| `/app` | "Prefer a visual workspace? Try out the GitHub Copilot desktop app" | — |
| `/extensions` (`/extension`) | "Manage CLI extensions" (experimental) | `extension-picker` † |
| `/voice` | "Manage voice mode (dictation transcription via Foundry Local)" | `voice-models`, `voice-devices` † |
| `/vim` | "Toggle Vim mode for the input" | — |
| `/keep-alive` (`/caffeinate`) | "Prevent sleep this run: on/off/busy … or 30m/2h/1d …" | — |
| `/collect-debug-logs` | "Collect debug logs to a local .tgz file, share with GitHub after consent, or create a secret GitHub gist" | `collect-debug-logs` † |
| `/exit` (`/quit`) | "Exit the CLI; use 'print' to print the session after exiting alt screen" | — |
| `/ahp` | "Agent Host Protocol: manage the hosts your sessions run on, and the sessions on them" | — |
| `/computer` | "Show or toggle Computer Use" | — |
| `/index`, `/subconscious` | Search index and memory consolidation (experimental) | — |
| `/tuikit`, `/clikit` | "Preview TUIkit components and tokens" / "Preview CLI components" | `tuikit-preview`, `clikit-preview` |
| `/streamer-mode` (`/on-air`), `/sidekicks`, `/workflows` | Staff-only | — / `sidekicks`, `workflows` † |

Evidence: Verified from the command objects in `cli-main.js` (constants `xUt="/add-dir"` … `WX="/sandbox"`), `HELP_GROUPS` (`MH`), and the runtime JSON in `cli-native.node`. Skills, plugins and extensions add their own `/name` commands (help topic `skills`).

## 7. Keyboard shortcuts and modes

### 7.1 Modes

| Mode | How to enter | Visual | Evidence |
|---|---|---|---|
| Interactive | Default; `defaultMode` | Composer accent `modeInteractive` | Verified: settings `defaultMode` `['interactive','plan','autopilot']` |
| Plan | `shift+tab`, `/plan`, `--plan` | Accent `modePlan`; hints show "plan" | Verified |
| Autopilot | `shift+tab`, `/autopilot` (`/goal`), `--autopilot` | Accent `modeAutopilot`, goal panel, "autopilot (limited)" when permissions are limited | Verified: `Hst` |
| Shell | Type `!` (not in the shift+tab cycle since 0.0.410) | Accent `modeShell`, prompt `! `, spinner "Executing" | Verified |
| Cycle order | `shift+tab` → `["interactive","plan","autopilot"]` | — | Verified: `INo` |
| Permission policy | `/permissions` default \| assisted \| allow-all. Labels: "Manual Approval", "Assisted Permissions", "Allow All". Shown as "{Mode} · {Policy}". | Footer "YOLO" when allow-all (opt-in item) | Verified: `Tw`, `Lxe` |

### 7.2 Key bindings

All rows are Verified from `HELP_GROUPS` in `cli-main.js`, unless the help topic `input` or the hint code (`vEo`) is noted.

| Keys | Action |
|---|---|
| `?` (empty prompt) | Quick help ("show quick help"); `/help` for the full dialog |
| `/`, `@`, `#`, `!` | Commands, mentions, issues and PRs, shell |
| `shift+tab` | Switch modes |
| `tab` | Next home tab; completion in pickers |
| `enter` / `ctrl+q` (`ctrl+enter`) | Send or steer / enqueue |
| `ctrl+s` | Stash or pop the prompt |
| `ctrl+r` | Reverse history search |
| `ctrl+o` | Cycle timeline expansion |
| `ctrl+t` | Toggle reasoning display |
| `ctrl+y` | Open the plan or research report in the editor ("view/edit plan", "view research"); accept a completion in a picker |
| `ctrl+c` / `ctrl+c×2` | Cancel / exit |
| `esc esc` | "clear input, interrupt, stop agents, or rewind" |
| `ctrl+d` | Exit on an empty prompt, otherwise delete the next character |
| `ctrl+z` | Suspend (exit on an empty prompt on Windows) |
| `ctrl+l` | Clear the screen |
| `ctrl+g` | Edit the prompt in `$EDITOR` |
| `ctrl+v` / `alt+v` | Attach a clipboard image or file |
| `space` (hold) / `ctrl+space` | Voice push-to-talk / toggle dictation |
| `pgup` / `pgdown`, `home` / `end` | Scroll the timeline a page; prompt start or end, then scroll to top or bottom |
| `←` / `→` (empty prompt) | Open, focus or close the Sessions sidebar (`vEo` hints) |
| **`ctrl+x` leader**, then: `b` background task · `g` goal panel · `o` open most recent link · `v` voice · `s` review sandbox secrets · `/` commands · `q` manage queue · `ctrl+e` text editor · `m` switch to suggested model · `d` dismiss pinned hint | Verified: `MH`; leader hint list in `vEo` ("manage queue", "text editor", "switch to suggested model") |

Keys cannot be rebound: "Shortcuts can't be rebound or turned off; there is no key binding setting" (help topic `input`). Pickers share one convention: ↑/↓ navigate, enter select, esc cancel/back, `x` twice delete, `a` add, plus `pgup/pgdn`.

## 8. Themes, accessibility, title and notifications

| Feature | Detail | Evidence |
|---|---|---|
| Themes | `default` "Base-16 terminal colors" · **`github`** (the default) "GitHub Dark & Light theme" · `dim` "Reduced saturation and lightness" · `high-contrast` "Maximum contrast for readability" · `colorblind` "Blue/yellow instead of red/green". The picker is titled "Select a Color Mode" and shows a diff preview. | Verified: `cli-main.js` `$I=[…]`, `Xq="github"`, `kJ={…}`, `Wkn` |
| Light or dark | Detected from terminal fg/bg (OSC 10/11 queries) and live colour-scheme notifications (`?2031`). Colours are adjusted for APCA contrast. `NO_COLOR` / `--no-color` give level 0. | Verified: `OSC_FG_QUERY`, `COLOR_SCHEME_QUERY`; `D2e` (`mode("apca")`); `PJ` |
| Semantic tokens | `brand`, `modeInteractive/Plan/Autopilot/Shell`(+`Soft`), `statusSuccess/Error/Warning/Info`, `textPrimary/Secondary/Tertiary`, `diffTextAdditions/Deletions`, `selected`, `borderNeutral`, `mascotHead/Eyes/Goggles`, `syntax*` | Verified: `ve()` destructurings across `cli-main.js` |
| Screen reader | `screenReader` / `--screen-reader`: "stops spinners and other animation, hides the banner, mascot and scrollbar, and marks the selected or current item with words ("Selected:", "(current)") instead of symbols". Dialogs drop their borders. Starting with the flag offers "Remember screen reader mode". | Verified: settings description; `Bi` (`if(mo())…`); `Mxn` |
| Reduced motion | No separate setting. Screen-reader mode is the only switch that stops animation (`TextSpinner` stops when `mo()` is true). | Verified (absence): no `reduce*motion` setting in the settings catalogue |
| ARIA-like labels | Icons carry `aria-label` ("Success", "Error", "In progress", "Start of Prompt Indicator"). The status icon announces "status: working" / "status: done, unread" / "status: needs attention". | Verified: `Mne`/`VS`, `TYr` |
| Terminal title | "{session title} - {intent} - GitHub Copilot", reducing to "GitHub Copilot". Pushed and popped with `CSI 22/23 t`. Turn off with `updateTerminalTitle:false` or `COPILOT_DISABLE_TERMINAL_TITLE`. | Verified: `X$n`, `TITLE_PUSH:"\x1B[22;0t"` |
| Bell | `beep` (default off): BEL when a turn ends or input is needed. `beepOnSchedule` covers scheduled runs. | Verified: settings; `BEEP:"\x07"` |
| Notifications | `notifications` (default off): OS toasts, suppressed while the terminal is focused. `terminalNotifications` prefers OSC 777 in Ghostty and WezTerm. | Verified: config help; `zfr` (`\x1B]777;notify;…`) |
| Progress | `terminalProgress` OSC 9;4 (Windows Terminal, iTerm2, Ghostty, ConEmu); Windows taskbar presence | Verified: config help |
| Other display settings | `showReasoning`, `showTimestamps`, `showTimelineTimestamps`, `showToolDurations`, `renderMarkdown`, `renderHexColors` (colour swatches), `inlineImages`, `inlineImageLiveWindow` (50), `scrollbar`, `pinnedPrompts`, `copyOnSelect` (on for macOS), `streamerMode` (staff) | Verified: settings catalogue in `cli-native.node` |

## 9. What `webview/` is for

| Claim | Evidence |
|---|---|
| `webview/` holds `@webviewjs/webview` 0.6.0 ("Robust cross-platform webview library for Node.js written in Rust") and its `webview-darwin-arm64` `.node` binary. `webview/index.js` is an empty (0-byte) placeholder. | Verified: `webview/node_modules/@webviewjs/webview/package.json`; file size |
| It is used only for **extension canvas windows**. The native addon's `CanvasWindowManager` loads `webview/node_modules/@webviewjs/webview/js-bindings.js` and calls `createBrowserWindow` / `createWebview` / `loadUrl`. | Verified: `cli-native.node` strings ("CanvasWindowManager", "webview/node_modules/@webviewjs/webview/js-bindings.js", "createBrowserWindow", "Failed to open canvas window") |
| When it opens: an extension declares canvases (SDK `createCanvas`, `canvas.d.ts`). When the agent or user opens one, the session emits `session.canvas.opened` with a URL, and the TUI hook opens a native window. `session.canvas.closed` closes it. Open canvases are restored on resume. Windows open in the background without stealing focus. | Verified: `cli-main.js` `Y$n` (`new N.CanvasWindowManager(…)`, `e.on("session.canvas.opened",…)`, `e.canvas.listOpen()`); `changelog.json` 1.0.71 "Add canvas support in the CLI for extension-driven interactions", 1.0.81 "Canvas windows open and refresh in the background …" |
| Controls: `COPILOT_CANVAS_NATIVE_WINDOW` and `COPILOT_CANVAS_WEBVIEW_DATA_ROOT`. When unavailable, the message is "Native canvas windows are unavailable in this environment" / "…are disabled", and the timeline logs a warning "Failed to open canvas window.". | Verified: `cli-native.node` strings; `cli-main.js` `e.log({message:"Failed to open canvas window.",level:"warning",type:"canvas"…})` |
| It is **not** used for login, diffs or the banner. Login uses the browser or device code ("Waiting for authorization in browser..."), and `/diff` is a TUI view. | Inferred: no other webview call sites found in `cli-main.js` |

For the canvas RPCs (`session.canvas.*`), see [protocol.md](protocol.md). For extensions, see [runtime.md §4](runtime.md#4-plugins-and-extensions).

## Not determined

- **Which timeline renderer is the default.** The "concise" highlight-reel timeline is behind `CONCISE_TRANSCRIPT`. The flag's default for public users was not found, so the exact production row layout is Inferred from the gallery and help text.
- **Which commands open which dialog.** Most commands return a native UI plan (`cliSlashUiPlan`). The command → dialog mapping marked † is by name, not traced.
- **Exit summary.** The text printed after `/exit` (usage totals, resume hint) was not found in `cli-main.js`. It is probably native.
- **AI-used and quota text format** in the footer (`y8` → `aiUsedText`) was not traced.
- **Model picker internals** (columns, pricing banner) were seen only through `changelog.json` entries.
- **The "mona" banner frames** are generated in code (`DQ` frames). Their exact art was not extracted.
- **Byte-size format** of the streaming counter comes from native `formatBytes` and was not read.
