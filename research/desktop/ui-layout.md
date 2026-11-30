# Claude Desktop 7.37095.0: main-window UI layout

**Summary**

1. The main window loads the claude.ai single-page app (`ion/index.html`) inside a desktop "frame" (`.dframe-root`): a 44 px chrome bar on top, a floating, resizable left sidebar (default 288 px, 200–420 px), and a main content pane that can split to host side panels.
2. The app has three top-level **modes**, switched with a pill control: **Chat** (`/new`, `/chat/$uuid`), **Cowork** (`/task/new`, `/cowork/$sessionId`) and **Code** (`/epitaxy`, `/epitaxy/$sessionId`). Each mode has its own "New …" row, nav items and Recents list in the sidebar.
3. A chat turn is: user bubble (edit, retry, copy, versions), then the assistant turn (status row, "Thought process", grouped tool steps, prose, artifact and file cards, "Sources"), then an action bar (copy, thumbs, retry, versions, timestamp). The composer is a rounded box pinned to the bottom, capped at `--transcript-width` (default 48rem), with a "+" add menu, model and effort menu, voice and dictation, and Send or Stop.
4. Side content (artifacts, files, research, web search, connectors' apps, browser) opens in a tabbed **side panel** to the right of the chat. Code and Cowork sessions add panes (terminal, changes, browser, files, side chat) and a details rail (Progress, Outputs, Context, and more). Settings open as a **dialog** with grouped sections.
5. Shortcuts live in one registry (`DD` in `shared-1-BOAJW6uH.js`). The help dialog opens with ⌘/. Key bindings include ⌘K (command menu), ⇧⌘K (search), ⌘B (sidebar), ⌘. (side panel), ⌘; (side chat), ⇧⌘. (model menu) and ⌘U (attach).

## Contents

- [Scope, method and conventions](#scope-method-and-conventions)
- [Window sketch](#window-sketch)
- [1. App shell](#1-app-shell)
- [2. Modes and routes](#2-modes-and-routes)
- [3. Sidebar](#3-sidebar)
- [4. Conversation view](#4-conversation-view)
- [5. Composer](#5-composer)
- [6. Side panels and panes](#6-side-panels-and-panes)
- [7. Settings](#7-settings)
- [8. Keyboard shortcuts](#8-keyboard-shortcuts)
- [Not determined](#not-determined)

## Scope, method and conventions

- **Source.** The source is the bundled web front end at `reference/desktop-7.37095.0/ion/`. All file names below are under `ion/assets/v1/` unless a path is given. Chunks are minified, and their hashed names are stable only for this build.
- **Method.** Searches ran over the shipped JS and CSS. English labels appear in the code as `defaultMessage:"…"` with an `id`, and the same id is in `ion/i18n/en-US.json`. The app was not run.
- **Verified** means the literal was seen in code; the file and the quoted literal are given.
- **Inferred** means the claim is put together from code structure or naming, and was not seen rendered.
- **Feature flags.** Many surfaces are gated by GrowthBook flags (`__gb__…`), by `gate:"…"` keys or by plan checks. Gates are named where seen.
- **Variants.** The UI is heavily experimented on, with layout variants such as `"classic"`, `"home"` and `"home-raised"` (`shared-1-BOAJW6uH.js`: `gS=["classic","home","home-raised"]`), "hub rail", "kohlrabi" and the "chorus" tabs. The layout below is the default shape; variants move pieces around.

## Window sketch

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●  [≡ sidebar] [‹ ›]   [Chat|Cowork|Code]   <title slot / crumb ▾>      [share] [◔] │ ← chrome bar, 44px
├───────────────────────┬──────────────────────────────────────────────┬───────────────────┤
│ ┌───────────────────┐ │  ┌ chat header (sticky): Project › Title ▾ ┐ │ side panel (tabs) │
│ │ Claude  wordmark  │ │  └─────────────────────────────────────────┘ │ ┌─[tab][tab][x]─┐ │
│ │ + New chat        │ │                                              │ │ artifact /    │ │
│ │ Search            │ │        user message (right-aligned bubble)   │ │ file / web    │ │
│ │ Projects          │ │                                              │ │ search /      │ │
│ │ Artifacts         │ │  ◇ Thought process ▸                         │ │ research /    │ │
│ │ Customize         │ │  ◇ Searched the web ▸                        │ │ connector app │ │
│ │ ─ Starred/Pinned ─│ │  assistant prose …                           │ │ / browser     │ │
│ │  · chat           │ │  [artifact card] [file card]                 │ │               │ │
│ │ ─ Recents ─────── │ │  Sources                                     │ │               │ │
│ │  · chat           │ │  [copy][👍][👎][retry][‹1/2›]   time          │ │               │ │
│ │  · chat           │ │                         [↓ Scroll to bottom] │ │               │ │
│ │  View all         │ │  ┌──────────────────────────────────────┐    │ │               │ │
│ │                   │ │  │ Reply to Claude…                     │    │ │               │ │
│ │ [avatar Name ▾]   │ │  │ [+] [tools]        [model ▾] [🎙] [↑] │    │ └───────────────┘ │
│ └───────────────────┘ │  └──────── max-width var(--transcript-width,48rem)               │
│  sidebar 288px        │            main pane (.dframe-content)       │ (drawer; resizes) │
│  (200–420, resizable) │                                              │                   │
└───────────────────────┴──────────────────────────────────────────────┴───────────────────┘
```

In Code and Cowork sessions the main pane becomes a grid of panes (`.dframe-pane-host`): transcript, terminal, changes (diff), browser, files and side chat. A details rail can open on the right (see section 6).

## 1. App shell

### 1.1 Frame structure

**Verified**, from `shared-22-BFOuZ1I_.js`, the frame component (function `eu`). It renders this tree:

- `div.dframe-root` with the attributes `data-collapsed`, `data-wco`, `data-web`, `data-fullscreen` and `data-variant:"web"`. Its inline style sets `--df-sidebar-width`, `--df-sidebar-floor` and `--df-traffic-light-spacer`.
  - `TopBars`: the chrome bar.
  - `aside.dframe-sidebar`: the `FrameSidebar`.
  - `CollapsedSidebarEdge`: a hover strip shown when the sidebar is collapsed.
  - `main.dframe-content`
    - `div.dframe-content-inner`
      - `.dframe-content-banner`
      - the route content
      - `TrailingMounts`

The implementations are registered in `index-SznvFIdJ.js` as `CZt={Mounts:yZt,TopBars:bZt,CollapsedSidebarEdge:mZt,TrailingMounts:…}` and `fv(hLe,{FrameSidebar:jun})`.

### 1.2 Regions

| Region | What it holds | Size and behaviour | Evidence |
|---|---|---|---|
| **Chrome bar** (top) | The sidebar toggle ("Show sidebar" / "Hide sidebar"), Back and Forward, a mode-switcher slot (`data-chrome-switcher`), a title slot (`.dframe-chrome-title-slot`) and a trailing slot | `height:44`; `--df-chrome-bar-height:44px` when the window draws its own title bar. A macOS traffic-light spacer is `--df-traffic-light-spacer,74px`. | `index-SznvFIdJ.js` (`dframe-chrome-bar draggable absolute top-0 inset-x-0`, `{height:44,…}`, `defaultMessage:"Hide sidebar"`, `"Back"`, `"Forward"`); `shared-styles-CFHg2yFM.css` |
| **Sidebar** (left) | A title row (wordmark or home link to `/new`, collapse button, optional compact mode switcher), the nav, the lists and a footer with the account menu | Floating card: `top:calc(8px + var(--df-chrome-bar-height))`, `inset-inline-start:var(--df-sidebar-left)` (8px), `border-radius:var(--df-radius-card)` (8px), with a shadow. Title row `.df-titlebar{height:46px}`. Body `px-[8px] pt-3 pb-1.5`. | `shared-styles-CFHg2yFM.css`; `index-SznvFIdJ.js` (`jun`) |
| **Main pane** | The route outlet; the chat column is centred and capped | `padding-top:var(--df-chrome-bar-height)`; start padding clears the sidebar (`--df-sidebar-clearance:calc(var(--df-sidebar-width) + var(--df-sidebar-left))`); gutter `--df-content-gutter:8px` | `shared-styles-CFHg2yFM.css` |
| **Right side** | The side panel or drawer (chat), panes and the details rail (Code and Cowork) | See section 6 | |

### 1.3 Sidebar width, resize and collapse

All **Verified** in `shared-25-Bdv6xZNv.js` unless stated.

- **Width limits.** `O$={MIN:200,MAX:420,DEFAULT:288}`, clamped by `k$`. The default persisted state is `M$={collapsed:!1,sidebarWidth:288}`, stored under the persisted store name `"dframe-store"`.
- **Resize.** A `.dframe-resize-handle` drag commits with `commitSidebarWidth` (`index-SznvFIdJ.js`, `settle:…setProperty("--df-sidebar-width",…)`). The handle is hidden when collapsed: `.dframe-root[data-collapsed] .dframe-resize-handle{display:none}`.
- **Collapse.** The toggle is ⌘B (section 8). When collapsed, the sidebar shrinks to a row of buttons at the top-left (`.dframe-root[data-collapsed] .dframe-sidebar{width:auto;…flex-direction:row}`).
- **Hover peek.** Hovering the left edge or the toggle "peeks" the sidebar as a popover (`id:"frame-peek-popover"`, `.dframe-peek-bridge`). The state fields are `hovering`, `peeked` and `peekSuppressedUntilLeave`.
- **Narrow windows.**
  - `Rpe="(max-width: 700px)"` is the narrow-viewport query.
  - `A$(e)=Math.max(700,Math.ceil(e)+330-1)` gives the width below which the sidebar stops docking: about sidebar width + 330 px.
  - Phone-sheet mode exists (`isPhoneSheet`).
- **Auto-collapse.** The sidebar gives way when a side panel or pane needs room. The telemetry event is `"page.sidebar_auto_collapse"`, with causes such as `cause:"chat_drawer"` and `cause:"code_pane"`. The threshold helper is in `c33d14702-D6LjqM7o.js`: `Math.round(e+16+(t===void 0?1120:420+t))`. Without a panel, the sidebar yields below about sidebar + 16 + 1120 px; with a panel of width *t*, below sidebar + 16 + 420 + *t*. The exact pairing of these numbers to panels is **Inferred**.
- **CSS breakpoints** (`shared-styles-CFHg2yFM.css`): `width<=420px`, `width<=512px`, `width>=701px` and `width>=64rem`.
- **Page grids.** Some pages lay out with `md:grid-cols-[min(var(--df-sidebar-width,288px),max(15rem,288px_+_100vw_-_64rem))_minmax(0px,_1fr)]` (`c6a992d55--FZ3BZd2.css`).

## 2. Modes and routes

### 2.1 Mode switcher

**Verified.** The modes are `["chat","cowork","code"]`, labelled "Chat" / "Cowork" / "Code" (`c71860c77-CozcVBwH.js`: `K=["chat","cowork","code"]`, `defaultMessage:"Chat"`, `"Cowork"`, `"Code"`).

- **Controls.** The switcher is a segmented radio-pill control.
  - Component `l3` is the compact version (`data-compact-mode-switcher`); `G$t` is the full pill row (`.df-pills`).
  - The event is `"claudeai.desktop.sidebar.mode_pill_selected"` (`index-SznvFIdJ.js`).
- **Upsell instead of a mode.** A mode the account can't use shows a full-pane upsell ("Get Cowork" / "Get Claude Code", `df-discovery-takeover`).
- **Shortcuts.** Switching between adjacent modes is ⌥⌘← / ⌥⌘→ (`K$t` returns `"cmd+alt+left"` / `"cmd+alt+right"`; registry ids `chorus_surface_prev` / `chorus_surface_next`, "Previous/Next sidebar tab").

### 2.2 Router

The app uses TanStack-style routes (`dO({getParentRoute,path,component})` in `index-SznvFIdJ.js`). The main-window routes sit under the layout route `id:"_withSidebar"` (`WithSidebarLayoutRoute`).

| Path | Component or purpose | Mode |
|---|---|---|
| `/new` | `NewChatRoute`: the new-chat landing (greeting and composer) | Chat |
| `/chat/$uuid` | a conversation (added via `t("chat/$uuid")`; staticData `"chat/$uuid":{titleCarriesUserContent:!0,…}`) | Chat |
| `/recents`, `/chats` | `RecentsRoute` (the "All chats" list); `/chats` is `ChatsRedirectRoute` | Chat |
| `/projects`, `/projects/create`, `/project/$uuid` | `ProjectsListRoute`, `ProjectsCreateRoute`, `ProjectDetailRoute` | Chat, Cowork |
| `/artifacts`, `/artifacts/design` | `ArtifactsNavLayoutRoute` → `ArtifactsMyRoute`, `ArtifactsDesignRoute` | Chat |
| `/artifact/$artifactUuid/chat` | an artifact opened full-window with chat beside it | any |
| `/task/new` | `TaskNewRoute`: new Cowork task | Cowork |
| `/cowork/$sessionId` | `CoworkSessionPageRoute` | Cowork |
| `/cowork/agent` | Dispatch (nav item `href:"/cowork/agent"`, badge `"beta"`, gate `"dispatch"`) | Cowork |
| `/cowork/projects`, `/cowork/project/$uuid` | Cowork projects | Cowork |
| `/scheduled-task`, `/scheduled-task/$id` | scheduled tasks list and detail | Cowork |
| `/cowork-artifact`, `/cowork-artifact/$id` | Cowork artifacts | Cowork |
| `/epitaxy`, `/epitaxy/$sessionId` | `EpitaxyRoute`: Code mode in the desktop app (layout `_epitaxyGroup`, `staticData:{ownsFrameHeader:!0,epitaxyChrome:!0}`) | Code |
| `/epitaxy/scheduled[/new\|/$taskId]` | Code "Routines" (scheduled) | Code |
| `/epitaxy/projects/browse`, `/epitaxy/project/$projectId` | Code projects (beta gate `"epitaxy-projects"`) | Code |
| `/epitaxy/search`, `/epitaxy/sessions`, `/epitaxy/apps`, `/epitaxy/dispatch` | session search, list, apps and dispatch | Code |
| `/code/...` | the web Code layout (`CodeLayoutRoute`, `_codeWithSidebar`); `/code/artifacts` is the Code "Artifacts" nav target | Code |
| `/customize`, `/customize/{connectors,skills,plugins,memory}` | the Customize hub | all |
| `/settings/$section` | the Settings dialog (see section 7) | all |
| `/admin-settings/...` | organisation admin | all |
| `/messages`, `/duet`, `/dm` | "Claude Duet" messaging (gate `"messages"`, badge `"preview"`) | Chat, Cowork |
| `/directory`, `/learning`, `/security`, `/library`, `/drive` | the connector directory, Academy, Security, Library and Google Drive (gated) | varies |

The new-item route for each mode is "New chat" (`/new`), "New task" (`/task/new`) and "New session" (Code). Evidence: `index-SznvFIdJ.js`, `Utn={code:n8.newSession,cowork:n8.newTask}` and the command-registry hrefs `"/new"` and `"/task/new"`.

## 3. Sidebar

### 3.1 Structure, top to bottom

**Verified**: the component is `jun` in `index-SznvFIdJ.js`. The **Inferred** order comes from the render order.

1. **Title row.**
   - Traffic-light spacer (macOS).
   - The Claude wordmark, or a home link to `/new` (`aria-label` "Home").
   - The collapse button.
   - Optionally the compact mode switcher.
   - Optionally a search or notifications bell.
2. **Mode pills** (Chat / Cowork / Code) when they are not in the title row (`G$t`).
3. **"New …" row.** "New chat", "New task" or "New session", with a leading "+" (`Add` icon). The labels come from `shared-1-BOAJW6uH.js` `mS.newChat` = "New chat" and `newSession` = "New session", and from `index-SznvFIdJ.js` `newTask` = "New task".
4. **Search row** in the "classic" layout (`classicSearchRow`). It opens the search palette (⇧⌘K). The placeholder is "Search chats and projects" (`c2771e1f6-DoMc54DX.js`).
5. **Nav items.** The list is in `shared-19-CGdQC-au.js` (`t2=[…]`); each item carries `modes:[…]` and usually a `gate`. See 3.2.
6. **Pinned / Starred section.**
   - Label "Starred" (`c71dee58b-CkYQp21i.js`) or "Pinned" (`index-SznvFIdJ.js`).
   - Drag-to-pin hint: "Tip: you can drag {kind, select, code {sessions} cowork {tasks} other {chats}} here to pin them".
   - Projects can be pinned too: "Pin projects to keep them here", "All projects", "Create project".
7. **Recents.**
   - Heading "Recents" (`CRKRWkBSJ8`), or "{kind, select, tasks {Tasks} chats {Chats} other {Chats and tasks}}".
   - Rows have a hover menu and "View all".
   - The empty state reads "Sessions you start will show up here." (testid `sidebar-recents-empty-line`).
8. **Footer.**
   - The update notice (`.df-update-strip`, "Restart needed").
   - The account button (`data-testid:"user-menu-button"`, `className:"df-user-menu-btn …"`), showing avatar, name and plan, plus a pending-invites badge.

### 3.2 Nav items

**Verified**, from `shared-19-CGdQC-au.js`, `t2`. The `modes` column decides which mode shows the item.

| id | Label | Target | Modes | Gate or badge |
|---|---|---|---|---|
| projects | Projects | projects surface | chat, cowork | — |
| cowork-artifacts | Artifacts | `/cowork-artifact` | cowork | gate `cowork-artifacts` |
| artifacts-chorus | Artifacts | `/artifacts` | cowork | gate `artifacts-chorus` |
| drive / drive-chorus | Google Drive | `/drive` | chat / cowork | badge `new-neutral`, gate `drive` |
| epitaxy-projects | Projects | `/epitaxy/projects/browse` | code | badge `beta` |
| epitaxy-apps | Artifacts | `/code/artifacts` | code | gate `frame-gallery` |
| scheduled | Scheduled (shown as "Routines" in Code) | scheduled surface | cowork, code | gate `scheduled` |
| routines-chorus | Routines | — | cowork | gate |
| dispatch / dispatch-code | Dispatch | `/cowork/agent` | cowork / code | badge `beta` |
| code-upsell-chorus | Code | upgrade link | cowork | badge `upgrade` |
| artifacts | Artifacts | `/artifacts` | chat | gate `artifacts` |
| design | Design | `/artifacts/design` | chat, cowork | gate `design` |
| security | Security | `/security` | all | gate `security` |
| library | Library | `/library` | all | gate `library` |
| teachers | Teachers | `/teachers` | chat, cowork | gate |
| messages-tray | Claude Duet | `/messages` | chat, cowork | badge `preview` |
| customize | Customize | customize surface | all (no `modes` key) | — |

The preview-skeleton defaults per mode are `Wtn={cowork:["projects","scheduled","cowork-artifacts","dispatch","customize"],code:["scheduled","customize"]}` (`index-SznvFIdJ.js`).

The command registry also defines nav entries ("All chats" → `/chats`, "Projects" → `/projects`, "Artifacts" → `/artifacts`, "Code" → `/code`, "New task" → `/task/new`). Evidence: `shared-1-BOAJW6uH.js`, `DD`.

### 3.3 Row (item) menu

**Verified.** These test ids appear in the curated key-element list in `ion/assets/rumEncoder.worker-B3Uu85V1.js`:

- **Chat rows:** `star-chat-trigger`, `rename-chat-trigger`, `copy-chat-link-trigger`, `move-to-project-trigger`, `remove-from-project-trigger`, `archive-chat-trigger` / `unarchive-chat-trigger`, `toggle-chat-read-trigger`, `select-for-bulk-trigger` and `delete-chat-trigger`.
- **Session rows (Code and Cowork):** `session-menu-pin`, `session-menu-fork`, `session-menu-share`, `session-menu-copy-link`, `session-menu-export`, `rename-session-trigger`, `archive-session-trigger` and `toggle-session-read-trigger`.

The "Star" label flips to "Pin" in some layouts (`c09d7445a-BXceliRw.js`: `f?P?…Q.unpin:…Q.pin:P?"Unstar":"Star"`).

Bulk actions on the Recents page use the test ids `recents-bulk-add-to-project`, `recents-bulk-archive`, `recents-bulk-delete` and `recents-bulk-move-to-group`.

### 3.4 Account menu

**Verified.** The order follows the label sequence in `shared-19-CGdQC-au.js`, offsets 358k–384k. The menu is `w-[17rem]`, aligned to the start edge.

- The header: the current account and organisation, with a switch-organisation list (`user-menu-header`, `user-menu-orgs`).
- **Settings** (`user-menu-settings`)
- **Organization settings** (`user-menu-admin-settings`) and **Analytics** (`/analytics`), for admins only
- "Inference configuration" and "Apps gateway admin" (`/gateway-admin-3p`), for third-party deployments
- **Usage** (`user-menu-usage`)
- **Language** submenu (`user-menu-language`)
- **Get help** (`https://support.claude.com`)
- **Give feedback** (`user-menu-feedback`)
- **Get apps and extensions** (`/downloads`)
- **Learn more** submenu: About Anthropic, Usage policy, Privacy policy, Commercial terms or Terms of service, Your privacy choices, **Keyboard shortcuts**, View changelog, Claude Academy / Tutorials / Courses, Get API keys / Claude Platform (`user-menu-console`)
- Share guest passes, Invite teammates, Join your team (each conditional)
- **Sign out** (`user-menu-logout`)

## 4. Conversation view

### 4.1 Layout

**Verified.**

- **Column width.** The transcript column is centred: `mx-auto flex w-full max-w-[var(--transcript-width,48rem)] … px-5 md:px-[var(--chat-list-inset,1rem)]`. In the desktop frame it is `calc(var(--transcript-width,48rem) + 2.5rem)` (`shared-1-BOAJW6uH.js`, `s0`/`pke`).
- **Width setting.** `--transcript-width` is a user setting ("Transcript width", group `appearance`; `cd19fedd2-C0r28jwQ.js`), applied in rem (`index-SznvFIdJ.js`: ``setProperty("--transcript-width",`${r}rem`)``).
- **Sticky header.** The chat header (`data-testid:"chat-header"`, `sticky:!0`) holds:
  - a breadcrumb (`project-crumb`, `chat-crumb`);
  - the editable title with a caret menu (`chat-title-menu`; "More options");
  - a Share button (`share-chat-trigger`);
  - a context or usage ring (`chat-context-ring`, `header-usage-ring`).

  Source: `c8688ed97-oriRc1YB.js`.
- **Message list.** The list is virtualised (`virtual-message-list`, `transcript-list`, `last-message-sentinel`, `transcript-bottom-fade`), from the rumEncoder test-id list.

### 4.2 User message

**Verified**, from `cb604277f-DC88Q1D8.js`.

- Test ids: `user-message`, with `user-message-actions` holding Retry, **Edit**, **Copy** and Rewind (`user-message-retry`, `user-message-edit`, `user-message-copy`, `user-message-rewind`).
- **Version switcher:** "Previous version" / "{selectedOption} / {totalOptions}" / "Next version".
- **Failed send:** "Retry" and "Discard" (`failed-send-retry`, `failed-send-discard`).
- **Screen-reader label:** "You said: {prompt}".

### 4.3 Assistant turn

**Verified**, from `cb604277f-DC88Q1D8.js`, `c09a4f97e-BDlPuAB_.js`, `cfcbc6ab7-DDFn_0bZ.js` and `cbaae0d6d-MSN4xkq-.js`. A turn is made of these parts, top to bottom:

1. **Status row.** `pre-content-row` with `TurnStatus` shows "Thinking…" while waiting.
2. **Thinking.** A collapsible block labelled "Thought process" (`zl6fNbo7RW`, `xIksaL4N9Q`). A timed title can replace the label (`c09a4f97e`).
3. **Tool steps.** Steps are grouped into a collapsible run (`collapsed-steps-toggle`, `tool-row-header`, `tool-row-caret`, `tool-status-pill`). The summary is a past-tense phrase:
   - "Searched the web" / "Searching the web" / "Stopped searching the web"
   - "Read a page" / "Read {count} pages"
   - "Used the browser ({count} actions)"
   - "Used {name} integration" / "Used a tool"
   - "Looked for files", "Searched files"
   - "Created" / "Edited" / "Read" + "{count} files"
   - "You declined"
4. **Body text.** Prose in `font-claude-response`.
5. **Cards.** Artifact and file cards: `artifact-card-open`, `file-card-open`, `frame-card-open`, `frame-card-share`. File-type labels include "Code", "Table", "Spreadsheet", "Document", "Image", "Diagram" and "Presentation".
6. **Citations.** Inline reference chips (`ref-chip-link`), plus a "Sources" heading appended for markdown with citations (`cbaae0d6d`: `sourcesHeading:"Sources"`). The research panel lists sources too (`cf454cdcb-BcjVqbWl.js`, `aria-label` "Sources").
7. **Action bar** (`message-actions`), in render order:
   - **Copy** (`action-bar-copy`)
   - **Feedback** thumbs ("Give positive feedback" / "Give negative feedback"; `action-bar-thumbs-up` / `-down`)
   - **Branch / spin off task** (`action-bar-branch-task`, "Spin off a new task"; Cowork)
   - **Retry** (`action-bar-retry`; "Retry with {fromName}" exists)
   - **Version switcher** (`action-bar-previous-version` / `-next-version`)
   - **Read aloud** (`action-bar-read-aloud`)
   - a staff-only debug item
   - a **timestamp** revealed on hover (`Timestamp … revealOnHover:!0`)

### 4.4 Scrolling

**Verified.**

- **Jump to latest.** A "Scroll to bottom" button (`data-testid` `jump-to-latest`, `cf854d0e8-DyRKs0qB.js`) floats above the composer. It hides when the dock grows past the view.
- **Auto-scroll.** Auto-scroll follows streaming inside `[data-autoscroll-container]`. A click on prose, a status toggle or jump-to-latest is treated as user intent (`84650ad…js`, `WUe`).
- **Prompt navigation.** ⌥⌘↑ / ⌥⌘↓ jump to the previous or next prompt.
- **Cross-region jumps.** Bang commands in the command menu: `!jlm` (last message), `!ji` (input), `!js` (side panel), `!jr` (artifact), `!jn` (nav), `!jm` (main) (`shared-1-BOAJW6uH.js`).
- **Pane scrolling.** Pages flagged `scrollsInPane` (Recents, Projects, Artifacts) scroll inside the pane, not the window.

### 4.5 New-chat landing (`/new`)

**Verified.**

- **Greeting.** The placeholder and greeting is "How can I help you today?" (`c71dee58b-CkYQp21i.js`, `shared-36-EnFiRsZp.js`).
- **Starter categories** (`c6056b962-BNnDyBzh.js`): Research, Code, Learn, Write, Strategize, Create, Life stuff, Career chat, Claude's choice, From Drive, From Calendar and From Gmail. Each opens a list of prompts. Which ones show depends on plan.
- **Incognito.** An incognito toggle reads "Incognito on" / "Incognito off" (`index-SznvFIdJ.js`).

## 5. Composer

### 5.1 Box

**Verified.**

- **Shape.** A rounded card: `bg-surface-popover rounded-composer shadow-composer focus-within:shadow-composer-focus … w-[calc(100%-1rem)] max-w-[var(--transcript-width,48rem)]`. It is pinned to the bottom (`sticky bottom-0 mx-auto w-full` in `ca2ef848d-DOvjzSiu.js`).
- **Growth.** In one composer variant the text area grows up to `max-h-[min(24rem,40svh)]` (`shared-18-CLlpaaM6.js`).
- **Placeholders** (`shared-36-EnFiRsZp.js` and i18n):
  - "How can I help you today?" (new chat)
  - "Reply to Claude…" / "Reply"
  - "Write a message…"
  - "Reply at any time, even when Claude is working" (agent mode)
  - "Type / for commands" / "Type / for skills"
  - "Write your prompt to Claude" (aria-label)

### 5.2 "+" add menu

The trigger has `aria-label` "Add files, connectors, and more" (`c90d7fd86-DHY49rsV.js`, `shared-18`). The test ids and labels are **Verified** (`index-SznvFIdJ.js`, offsets 1.41M–1.44M). The item order is **Inferred**.

| Item | testid | Notes |
|---|---|---|
| Add files or photos | `add-menu-upload-file` | ⌘U; it reads "Add image" when only images are allowed |
| Take a screenshot | `add-menu-screenshot` | desktop |
| Add from {github} | `add-menu-github` | |
| Add from {server} (e.g. Google Drive) | — | connector-backed sources |
| Add to project | `add-menu-project` | |
| Research | `add-menu-research` | disabled with reasons: "Enable a search integration to use research" |
| Web search | `add-menu-web-search` | toggle |
| Connectors ▸ | `add-menu-connectors` | submenu: per-connector toggles, "Manage connectors", "Add connectors", "Browse connectors" |
| Skills ▸ | `add-menu-skills` | |
| Plugins ▸ | `add-menu-plugins` | "Add plugins", "Manage plugins", "Browse plugins" |
| Design system | — | |
| Model / Permission mode | `add-menu-permission-mode` | for agent and Code surfaces |
| Record a skill | — | |
| This computer / linked computer | `add-menu-linked-computer` | |

### 5.3 Model, thinking and effort

**Verified.**

- **Model selector.** The trigger reads "Model: {name}" (`model-selector-dropdown`). Options have badges and tooltips, plus a "More models" submenu with "Search models" (`shared-8-DEidWKeT.js`, `shared-25-Bdv6xZNv.js`).
- **Thinking modes.** These are switch items inside the model menu (`data-testid:"thinking-mode-toggle"`, each a title and description; the default is "Standard"; `shared-37-Ca4oFLyV.js`). The ⇧⌘E shortcut is "Toggle extended thinking".
- **Effort selector.** Labelled "Effort", from "Faster" to "Smarter": Low / Medium / High / Extra high / Max (`c41507aab-BY5wDRAL.js`). A warning reads "Claude thinks longer with Max effort and uses your limits faster than High."
- **Style.** No "Use style" or style-picker label was found in this build (see "Not determined").

### 5.4 Voice, send and stop

**Verified**, from `shared-8-DEidWKeT.js` and `shared-36`.

- **Dictation.** The mic reads "Press and hold to record" (testid `composer-dictate`, ⌘D on desktop). States: "Finishing dictation…" and "Stop dictation".
- **Voice mode.** "Use voice mode" (`voice-mode-button`). States: Connecting… / Listening… / Processing… / Claude is speaking…. Audio settings let you pick Speakers and Microphone.
- **Send.** "Send message" (`chat-input-send`). It becomes "Start task" in Cowork.
- **Stop.** "Stop response" (`chat-input-stop`), with "Stopping…". Research has its own confirm: "Want to stop researching?" → "Keep researching" / "Stop research".
- **Queue.** "Queue for later" with ⌘↵ while Claude is working.
- **Usage ring.** A context/usage ring in the composer (`usage-ring-composer`).
- **Code composer footer** (`c808895f2-DnGoarAh.js`):
  - Permissions or Mode menu ("Claude asks before making changes. Auto is recommended.")
  - Fast mode on/off
  - Context meter ("{tokens} until auto-compact")
  - Usage limits
  - Slash commands
  - Connectors and Plugins menus

### 5.5 Composer keys

**Verified**, from `c518a31cc-hS2KdMIm.js` and `c561be045-B2KhcLpv.js`.

- Enter sends; a setting swaps this to ⌘↵ (`cmdEnterSends`). "New line in message" is the other key.
- ↑ in an empty box goes to the last message; ⌘↑ reuses an earlier message.
- Esc Esc edits your last message.
- ⌃R searches earlier prompts (Code).
- Enter finishes dictation and Esc cancels it.
- 1…9 picks a menu item.

## 6. Side panels and panes

### 6.1 Chat side panel (drawer with tabs)

**Verified.**

- **Toggle.** "Toggle side panel", ⌘. (`cai_rosy_feather_toggle`). The panel closes with "Close side panel" (`drawer-tabs-close`) and expands with `drawer-tabs-expand`.
- **Tabs.** The panel holds a tab bar (`side_panel_view_tab_bar`, `cc43287c9-CQfQafmj.js`). Tab kinds (`c186a4e20-B03nOZpk.js`, `cn={…}`):
  - `artifact`, `awaited_artifact`, `cowork_artifact`, `frame_artifact`, `working_doc_draft`
  - `attachment`, `blob_file`, `file`, `read_snapshot`, `gdrive_embed`, `tamarin_embed`
  - `compass` (Research), `web_search`
  - `mcp_app`, `mcp_server` (connectors' apps)
  - `cowork_browser`, `browser_extension`, `session_preview`
  - `design_embed`, `image_annotation`, `skill`, `skill_proposal`, `ccr_workers`, `horizon_pane`, `side_panel_launcher`
- **Artifact header** (`cca654f75-C1qWzL2c.js`, `cbaae0d6d-MSN4xkq-.js`): `frame-artifact-viewer-header`, a version menu (`artifact-version-trigger`), a menu (`artifact-menu-trigger`), actions (`artifact-pane-actions`), Copy link, Share and Close (`artifact-pane-close`).
- **Layout effect.** Opening the drawer can auto-collapse the sidebar (`cause:"chat_drawer"`). The chat column keeps a minimum width; the "keeps column" logic is in `c767b96e0-D_l9_XTx.js`.
- **Composed mode.** An artifact can take the whole window with the chat docked beside it (`html[data-composed-chat=beside]`, `--composed-chat-width`). If the window is too narrow, the message reads "Make the window wider to show the chat beside this app." (`c7e9c8ff0-hNvmlsv6.js`). The panel's own pixel width was not found (**not determined**).

### 6.2 Code and Cowork panes

**Verified**, from `shared-styles-CFHg2yFM.css` and the `shared-1` registry.

- **Grid.** `.dframe-pane-host` is a CSS grid with `grid-template-columns:var(--df-col-tracks,…)` and two rows (`--df-pane-row:.5`). It supports a split view.
- **Pane toggles:**
  - Show/Hide terminal (⌘J)
  - Show/Hide changes (⇧⌘D)
  - Show/Hide browser (⇧⌘P / ⇧⌘B)
  - Show/Hide files (⇧⌘F)
  - Show/Hide side chat (⌘;)
  - "New side chat", "New terminal"
  - "Close pane" (⌘\\), "Expand pane" / "Collapse pane" (⇧⌘\\)
- **Split view:** "New session on the right" (⌃⌘\\), "New session below" (⌃⌘-), "Focus next/previous split view" (⌃] / ⌃[).
- **Pane widths.** A PR/diff side list uses `U={DEFAULT:240,MIN:160,MAX:640}` (`cbbf81135-9ABOOKnt.js`). A library file tree uses `{DEFAULT:244,MIN:160,MAX:520}` (`cd7ade0e3-1erCeXWE.js`).

### 6.3 Session details rail

**Verified.**

- **Code and agent sessions** (`c73f45bc3-CQc5bFyX.js`, `i_`, `data-rail-panel`): the rail panels are Environment, Goal, Settings, Connectors, Context, Usage, Progress, Outputs, Changes, Servers and Background tasks.
- **Cowork task panel** (`ce5658dc8-CZ6OHG-1.js`):
  - **Progress**: todo list, "{count} of {count}", "Progress on longer tasks appears here."
  - **Outputs**: "View and open files created during this task.", Working folders
  - **Context**: "Track tools and referenced files used in this task."
  - **Instructions**
- **Session status card** (`c1c1ec7b9-DO8ZqQUX.js`): groups Session, Environment and Account, with rows Model, Permissions, Output style, Folder, Worktree, MCP servers, Sandbox and more.

## 7. Settings

### 7.1 Container and navigation

Settings opens as a **dialog** over the app. Evidence: `shared-160-DlSB17o8.js` says `"desktop/storage":{…intentWarm:{none:"a link to it opens the Settings dialog"}}`; the dialog store is opened with `.open("general")`; and the flag `inSettingsDialog` appears in several chunks. Each section also has a route, `/settings/<section>`.

Navigation groups (`shared-8-DEidWKeT.js`, `y3`):

- **Preferences:**
  - General
  - Notifications
  - Privacy (`data-privacy-controls`)
  - Billing
  - Usage
  - Insights
  - System prompt (`sys-prompt`)
  - Capabilities
  - Memory (→ `/customize/memory`)
  - Design systems
  - Reflect
  - Time limits
  - Connectors (→ `/customize/connectors`)
  - Claude Code
  - Cowork
  - Import & export
  - Claude in Chrome (`browser-extension`)
  - Claude Security
  - Teachers
  - Parent organization join request

  Most of these are conditional.
- **This computer** (desktop only): System (`desktop`), Extensions (`desktop/extensions`), Developer (`desktop/developer`), Browser extensions and Keyboard shortcuts (`desktop/keyboard-shortcuts`).
- **Customize:** plugins, skills and connectors pages, when merged into Settings.
- **Organization:** a link to admin settings.

The full route list is `bf` in `shared-160-DlSB17o8.js`: general, account, billing, browser-extension, capabilities, claude-code, claude-security, connectors[/$connectorId], cowork, data-privacy-controls, design-systems, import, insights, desktop[/browser-extensions|/developer|/extensions[/advanced|/manage-directory|/$extensionId]|/keyboard-shortcuts|/storage], join-proposal, members, plugins/submissions, plugins/submit, reflect, time-limits, sys-prompt, teachers and usage.

### 7.2 Main contents of each page

**Verified.** These come from the settings search index in `ca25db325-CN272k4b.js` (`{section:"…",label:{defaultMessage:"…"}}`), from `c7357c32b-BUIAZFXQ.js` and from `cd19fedd2-C0r28jwQ.js`.

| Section | Main rows |
|---|---|
| account | Avatar, Full name, What should Claude call you?, What best describes your work?, Instructions for Claude, Global instructions, Your role, Organization ID, Active sessions, Trusted devices, Log out of all devices, Delete account |
| general | Appearance: Theme, Interface font (Anthropic / System / OpenDyslexic / Atkinson Hyperlegible Next), Response font, Transcript width, Motion. Voice: Style, Language, Speed. Preferred browser. Notifications: Response completions, Scheduled tasks, Code notifications, Code permission requests, Dispatch messages |
| data-privacy-controls | Help improve our AI models, Location metadata, Memory preferences, Shared chats, Shared artifacts, Uploaded files, Export data, Your feedback |
| billing | Your plan, Payment, Billing address, Tax ID, Invoices, Auto-reload, Cancellation |
| capabilities | Allowed websites, Artifacts, Code execution and file creation, Run code in the cloud, Allow network egress (domain allowlist), Inline visualizations, Memory (Generate memory from chats, Search and reference chats), Skills, Tool access mode, Connector search |
| claude-code | Code appearance (code font and size), Auto-fix pull requests, Auto-archive after PR merge, Prompt suggestions, Browser tools, Open links in built-in browser, Auto-open files Claude writes, SSH sessions, Branch prefix, Cloud environments, iOS Simulator, Android Emulator. Local sessions: Allow bypass permissions mode, Notification sound, Worktree location, Archive inactive sessions |
| cowork | Global instructions, Cowork files, Trusted Cowork folders, Dispatch, Preferred browser |
| browser-extension | Enable Claude in Chrome, Site permissions |
| import | Import, Export |
| desktop (System) | Run on startup, Quick access shortcut ("Quickly open Claude from anywhere."), Voice shortcut, Menu bar, Keep computer awake, Pause downloads on low-data networks, Computer use, Screen recording, Accessibility, Browser use, Desktop app version, Storage |
| desktop/extensions | Enable auto-updates for extensions, Use built-in Node.js for MCP |
| desktop/developer | Local MCP servers |
| desktop/keyboard-shortcuts | "See the app's shortcuts and change many of them." (Manage) |
| desktop/storage | Storage by kind (Cowork tasks, Code sessions and worktrees, Runtime, App caches and logs), Clean up inactive sessions, Remove unused worktrees |

## 8. Keyboard shortcuts

### 8.1 Where they live

- **Registry.** `DD` in `shared-1-BOAJW6uH.js`. Each entry has a description, a `group` and per-platform `bindings`, with `platform:"mac"|"non-mac"` and optionally `app:"web"|"desktop"`.
- **Help dialog.** "Keyboard shortcuts" (⌘/). The modal is `c518a31cc-hS2KdMIm.js` and its labels are in `c561be045-B2KhcLpv.js`. Its groups are General, Sessions, Split view, Changes and files, Browser, Terminal, Panes, Composer and In projects.
- **Rebinding.** Many shortcuts can be rebound in Settings › Keyboard shortcuts.
- The macOS bindings are listed below. Off macOS, ⌘ becomes Ctrl.

### 8.2 macOS bindings

**Verified.**

| Shortcut | Action | Notes |
|---|---|---|
| ⌘K | Command menu ("Search or start a chat / session") | `command_palette` |
| ⇧⌘K | Search (chats, projects) | `search_palette` |
| ⌃⌘K | Quick chat | `quick_chat` |
| ⌘B | Toggle sidebar | `{id:"toggle_sidebar",key:"b"}` |
| ⇧⌘\\ | Toggle sidebar and chat | |
| ⇧⌘O (web) / ⌘N (desktop, **Inferred**) | New chat or new session | registry `new_conversation` is `app:"web"`; modal uses `r?"cmd+n":"cmd+shift+o"` |
| ⇧⌘I | Incognito chat | |
| ⇧⌘N | New incognito chat (desktop) or new session with current settings (Code) | |
| ⇧⌘, | Settings (General) | |
| ⌘/ | Keyboard shortcuts | |
| ⌘U | Add files or photos | |
| ⇧⌘E | Toggle extended thinking | |
| ⇧⌘. | Open model menu | |
| ⌘D | Toggle dictation (desktop) | |
| ⌘; | Toggle side chat | |
| ⌘. | Toggle side panel | |
| ⌥⌘. | Side pane | |
| ⌥C | Comments mode | |
| ⌘J | Terminal (desktop) | |
| ⇧⌘D / ⇧⌘P / ⇧⌘B / ⇧⌘F | Changes / browser preview / browser / files pane | Code |
| ⌘\\ | Close pane | |
| ⌥⌘↑ / ⌥⌘↓ | Previous / next prompt | |
| ⌥⌘P / ⌥⌘R / ⌥⌘O / ⌥⌘U / ⌥⌘G / ⌥⌘A | Pin, rename, fork, mark read, open PR, archive (session) | |
| ⌘L (desktop) / ⌥⌘L | Copy session or project link | |
| ⇧⌘J | Next waiting session | |
| ⌥⌘K (desktop) | Overview | |
| ⌘1…9 / ⌘W | Jump to session / close tab, pane or session | |
| ⌥⌘← / ⌥⌘→ | Previous / next mode tab | |
| ⌃] / ⌃[ | Focus next / previous split | desktop |
| ⌃⌘\\ / ⌃⌘- | New session right / below | desktop |
| F6 / ⇧F6 | Focus next / previous page area | |
| ⌃⌘S | Switch organization | |
| ⌘F, Esc, Esc Esc | Find; stop the response; rewind or edit the last message | |

## Not determined

- **Side panel width.** No min, max or default was found for the chat artifact or side panel. The only sizing found is the sidebar-yield thresholds in section 1.3.
- **Exact sidebar order per mode.** Which nav items show for a given account depends on gates and plan, and the "classic" / "home" / hub-rail variants rearrange the header. The order in section 3.1 is inferred from render order.
- **Exact "+" menu order and grouping.** Only the labels and test ids were seen.
- **The Account section in the Settings nav.** `/settings/account` exists and has search rows, but the nav builder I read did not list an "Account" row. It may sit under General or the dialog header. **Inferred**.
- **The new-chat shortcut on desktop (⌘N).** The Electron menu that probably binds it is outside this scope. The other agent covers windows and IPC.
- **Response styles.** No "Use style" or style-picker label was found in the composer; it may have been removed or renamed.
