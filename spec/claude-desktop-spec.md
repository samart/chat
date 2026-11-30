# Claude Desktop: layout and architecture specification

This document specifies how the Claude Desktop app for macOS, **version 7.37095.0**, is built:

- its windows;
- the layout of the main window;
- how the page and the native app talk to each other;
- how it runs the Claude Code CLI;
- the local integrations it hosts.

It is written for people building a comparable chat client on top of the `claude` CLI, and it records the CLI surface this release depends on.

This is independent analysis of observed behaviour, not an Anthropic document. Everything here comes from a static read of the app bundle on 2026-11-30. The app was not run and no user data was read. Each claim's evidence (file, quoted string, Verified or Inferred) is in the research notes:

| Topic | Research note |
| --- | --- |
| Native shell, windows, the page–app bridge, menus, OS integration | [research/desktop/shell-windows.md](../research/desktop/shell-windows.md) |
| Main-window layout, routes, sidebar, conversation, composer, settings, shortcuts | [research/desktop/ui-layout.md](../research/desktop/ui-layout.md) |
| How the app runs Claude Code | [research/desktop/code-mode-cli.md](../research/desktop/code-mode-cli.md) |
| Local MCP, extensions, computer use, browsers, managed config, security | [research/desktop/integrations.md](../research/desktop/integrations.md) |

## Key caveats

- **The UI comes from the web.** In normal use the main window loads the live claude.ai web app. The app also ships a snapshot of the same front end (`ion-dist.asar`), but it loads it only for third-party model providers. The layout below comes from that snapshot, so the live site can differ.
- **Much of the UI is gated.** Feature flags, plan checks and layout experiments (`classic`, `home`, `home-raised`) move pieces around. Gates are named where they were seen.
- **Some items are newer than this repo tracks.** The app pins CLI **2.1.331**, newer than the 2.1.326 tracked here. Items this repo can't yet confirm against a recorded binary are marked "2.1.327+".

## 1. Architecture

```
┌──────────────────────────── Claude.app (Electron) ─────────────────────────────┐
│ Main process (Node)                                                            │
│  ├ windows, menus, tray, dock, deep links, auto-update, Quick Entry            │
│  ├ "eipc" bridge: typed IPC exposed to allow-listed pages                      │
│  ├ Agent SDK 0.3.331 ──spawn──▶ claude 2.1.331 (stream-json)   one per session │
│  │                              (local, SSH host, WSL, Cowork VM, cloud)       │
│  ├ local MCP servers (child processes / utility processes / VM)                │
│  └ utility processes: file index, pty host, transcript search, heavy work,     │
│                       artifact back-end emulator, remote HTTP MCP host         │
│                                                                                │
│ Main window (BrowserWindow, hidden title bar)                                  │
│  ├ shell page (boot placeholder, load-error card)                              │
│  ├ main view (WebContentsView) ── https://claude.ai  ← the whole UI            │
│  │   └ further views for artifacts, MCP apps, preview browser, file viewer     │
│  └ find-in-page overlay view                                                   │
│                                                                                │
│ Native modules: claude-swift (Quick Entry, computer use, notifications, VM…),  │
│ claude-native (Windows/Linux), node-pty                                        │
└────────────────────────────────────────────────────────────────────────────────┘
```

- **Startup chain:** `launcher.js` → `index.pre.js` (crash reporting, single-instance lock) → optional `earlyShell.js` (fast first paint) → `index.js` and its chunks. Code is shipped as minified JS with a V8 bytecode cache.
- **Main-view URL:**
  - First-party mode loads `https://claude.ai`. Only dev builds can change it (`CLAUDE_AI_URL`).
  - Third-party mode (`deploymentMode: "3p"`) loads `app://localhost`, which serves the bundled front end.
- **Start page:** the main view opens on `/epitaxy` (Code), `/task/new` (Cowork) or `/new` (Chat), depending on the last mode used, with `?coldLaunch=1`. After an update relaunch, the previous navigation history is restored instead.
- **Closing:** closing the main window hides it. The app keeps running with no windows open, and a second launch activates the running one.

## 2. Windows

| Window | Purpose | Size and style | Loads |
| --- | --- | --- | --- |
| Main window | Everything | 1200×800 default, 600×400 minimum, 600×600 when signed out. Hidden title bar with traffic lights placed by code; rounded corners; `vibrancy: "sidebar"` only once the page has asked for it | Local shell page plus a full-size claude.ai view |
| Quick Entry | Floating prompt box | Native Swift overlay when available. Otherwise an Electron panel: 606×470, frameless, transparent, always on top, closes when it loses focus | Bundled `quick_window` page |
| Code window | Opens `/code/...` links | 850×700; at most one | claude.ai |
| Design windows | Design canvas | 1200×800; up to 10, each offset by 28 px | claude.ai |
| Second Claude window | A second full window | 1000×760 | claude.ai |
| Session pop-outs | Sessions torn out of the main window | Options limited to an allow-list; layout restored from `session-popouts.json` | claude.ai, same origin only |
| Artifact app windows | Installed artifacts run as apps | 1000×720 default, 360×300 minimum. Per-app permissions: notifications, global shortcuts, overlay, menu-bar icon, full access | Artifact content |
| About | About box | 320×388 | Bundled page |
| Consent sheet | Approves MCP connect, sign-in and config apply | Modal, frameless; blocks typing into itself | Bundled page |
| Computer-use overlays | Screen glow, teach overlay, recording pill | Transparent, click-through, above everything | Generated pages |
| Others | Third-party provider setup (900×720), device-code sign-in (520×340), config-template export, Hardware Buddy, "Approve Claude", side window, browser-extension popups | | |

**Zoom:** ⌘0 / ⌘+ / ⌘−, in steps of half a zoom level, clamped to 0.25–5×. The level is shared with every pop-out window. The traffic lights move to follow the zoom and the title row.

**Find in page:** ⌘F / ⌘G / ⇧⌘G show a transparent overlay. The page can take over search itself (`FindInPageProvider`), for example in virtualised lists.

## 3. Main-window layout

The claude.ai page draws the whole window, title bar included. It marks drag regions with CSS, and the native window only places the traffic lights.

```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ ● ● ●  [≡] [‹ ›]   [ Chat | Cowork | Code ]   Project › Title ▾       [Share] [◔]    │ chrome bar 44px
├──────────────────────┬────────────────────────────────────────────────┬──────────────┤
│ ┌──────────────────┐ │        ┌──────────────────────────────┐        │ side panel   │
│ │ Claude       [«] │ │        │ user message                 │        │ [tab][tab][x]│
│ │ + New chat       │ │        └──────────────────────────────┘        │              │
│ │ ⌕ Search         │ │  ◇ Thought process ▸                           │ artifact,    │
│ │ Projects         │ │  ◇ Searched the web ▸                          │ file,        │
│ │ Artifacts        │ │  assistant prose …                             │ research,    │
│ │ Customize        │ │  [artifact card] [file card]  Sources          │ web search,  │
│ │ ── Starred ───── │ │  [copy][👍][👎][retry][‹1/2›]                  │ connector    │
│ │ ── Recents ───── │ │                                                │ app, browser │
│ │  · …             │ │  ┌──────────────────────────────────────────┐  │              │
│ │  View all        │ │  │ Reply to Claude…                         │  │              │
│ │ [avatar Name ▾]  │ │  │ [+] [tools]           [model ▾] [🎙] [↑] │  │              │
│ └──────────────────┘ │  └──────────── max-width 48rem ─────────────┘  │              │
│ sidebar 288px        │                main pane                       │              │
└──────────────────────┴────────────────────────────────────────────────┴──────────────┘
```

| Region | Specification |
| --- | --- |
| Chrome bar | 44 px high, draggable. Holds the sidebar toggle, Back and Forward, the mode switcher slot, a title or breadcrumb slot and a trailing slot (Share, usage ring). On macOS a 74 px spacer leaves room for the traffic lights |
| Sidebar | A floating card 8 px from the edges with 8 px corner radius. Default width 288 px, drag-resizable between 200 and 420 px; the width is remembered. When collapsed it becomes a row of buttons, and hovering the left edge "peeks" it as a popover. It collapses itself when a side panel or Code pane needs room: below roughly sidebar + 16 + 1120 px with no panel, or sidebar + 16 + 420 + panel width with one. Below 700 px wide it stops docking |
| Main pane | The route content. The conversation column is centred and at most `--transcript-width` wide: 48rem by default, with a "Transcript width" setting |
| Side panel (Chat) | A tabbed panel on the right (⌘. toggles it). Tab kinds include artifact, file or attachment, research, web search, MCP app, browser, design, image annotation and skill. An artifact can also take the whole window with the chat docked beside it |
| Panes (Code, Cowork) | The main pane becomes a CSS grid of panes, with two rows and a split view. Pane kinds: terminal (⌘J), changes or diff (⇧⌘D), browser preview (⇧⌘P / ⇧⌘B), files (⇧⌘F) and side chat (⌘;). There is also a details rail with Progress, Outputs, Context, Changes, Environment, Usage, Background tasks and more |

### 3.1 Modes and routes

There are three modes, switched with a pill control or ⌥⌘← / ⌥⌘→. Each has its own "New …" row, nav items and Recents list. A mode the account can't use shows an upsell instead.

| Mode | New | Session | Other routes |
| --- | --- | --- | --- |
| Chat | `/new` ("New chat") | `/chat/$uuid` | `/recents`, `/projects`, `/project/$uuid`, `/artifacts`, `/artifacts/design` |
| Cowork | `/task/new` ("New task") | `/cowork/$sessionId` | `/cowork/agent` (Dispatch), `/scheduled-task`, `/cowork-artifact`, `/cowork/projects` |
| Code | "New session" | `/epitaxy/$sessionId` | `/epitaxy/scheduled` (Routines), `/epitaxy/projects/browse`, `/epitaxy/search`, `/epitaxy/sessions`, `/epitaxy/apps`, `/epitaxy/dispatch` |
| Any | | | `/customize/{connectors,skills,plugins,memory}`, `/settings/$section`, `/admin-settings/...` |

The web app's Code routes live under `/code/...`, while the desktop app uses `/epitaxy/...`.

### 3.2 Sidebar

From top to bottom:

1. **Title row.** Traffic-light spacer, Claude wordmark (links to `/new`), collapse button.
2. **Mode pills.**
3. **"+ New chat / New task / New session".**
4. **Search.** Opens the search palette (⇧⌘K): "Search chats and projects".
5. **Nav items.** Projects, Artifacts, Design, Routines (Scheduled), Dispatch, Customize, and others behind gates. Each item lists the modes it appears in.
6. **Starred or Pinned.** You can drag items here to pin them; projects can be pinned too.
7. **Recents.** Rows have hover menus, and there is a "View all" link.
   - Chat rows: star, rename, copy link, move to project, archive, mark read, delete.
   - Session rows: pin, fork, share, copy link, export, rename, archive, mark read.
8. **Footer.** An update strip ("Restart needed") and the account button (avatar, name, plan). The account menu holds Settings, Organization settings (admins), Usage, Language, Get help, Give feedback, Get apps and extensions, Learn more (including Keyboard shortcuts) and Sign out.

### 3.3 Conversation view

- **Header.** Sticky: project › chat breadcrumb, editable title with a menu, Share, and a context or usage ring.
- **Message list.** Virtualised. A "Scroll to bottom" button appears when you're not at the bottom, and auto-scroll follows streaming until you scroll away.
- **User message.** Actions: Retry, Edit, Copy, Rewind. A version switcher reads "‹ n / m ›". A failed send offers Retry or Discard.
- **Assistant turn**, in order:
  1. a status row ("Thinking…");
  2. a collapsible "Thought process" block;
  3. grouped tool steps with past-tense summaries ("Searched the web", "Read 3 pages", "Used the browser (5 actions)", "Edited 2 files");
  4. prose;
  5. artifact and file cards;
  6. inline citation chips and a "Sources" heading;
  7. an action bar: Copy, thumbs up/down, Spin off task (Cowork), Retry, version switcher, Read aloud, and a timestamp on hover.
- **New chat (`/new`).** The greeting "How can I help you today?", starter categories (Research, Code, Learn, Write, …) and an Incognito toggle.
- **Prompt navigation.** ⌥⌘↑ / ⌥⌘↓ jump between prompts.

### 3.4 Composer

- **The box.** A rounded card pinned to the bottom, at most `--transcript-width` wide. The text area grows up to `min(24rem, 40svh)`.
  - Placeholder text: "How can I help you today?", "Reply to Claude…", or "Reply at any time, even when Claude is working" (agents).
- **"+" menu.** Add files or photos (⌘U), screenshot, add from GitHub or Drive, add to project, Research, Web search, and submenus for Connectors, Skills and Plugins. On agent surfaces it adds a permission mode item and a linked-computer item.
- **Model menu** (⇧⌘.). "Model: {name}", with a "More models" search, thinking-mode switches (⇧⌘E toggles extended thinking) and Effort from Low to Max ("Faster" … "Smarter").
- **Voice.**
  - Dictation: hold to record, or ⌘D.
  - Voice mode: Connecting / Listening / Processing / Claude is speaking.
- **Send and Stop.**
  - Send becomes "Start task" in Cowork.
  - Stop reads "Stopping…" while it takes effect, and research asks for confirmation first.
  - While Claude works, ⌘↵ queues a message ("Queue for later").
- **Code footer.** Permission mode ("Auto is recommended"), Fast mode, a context meter ("{tokens} until auto-compact"), usage limits, slash commands, and Connectors and Plugins menus.
- **Keys.**
  - Enter sends; there is a ⌘↵-sends setting.
  - ↑ in an empty box recalls the last message; Esc Esc edits it.
  - ⌃R searches earlier prompts (Code).

### 3.5 Settings

Settings opens as a dialog, and each section also has its own route (`/settings/<section>`). Its navigation groups:

- **Preferences:**
  - General: theme, fonts, transcript width, motion, voice, notifications;
  - Account;
  - Privacy;
  - Billing, Usage;
  - Capabilities: artifacts, code execution, network egress, memory, skills, tool access;
  - Claude Code: PR auto-fix, worktree location, SSH, cloud environments, simulators, bypass permissions;
  - Cowork;
  - Claude in Chrome;
  - Import and export;
  - and more.
- **This computer** (desktop only):
  - System: run on startup, Quick access shortcut, menu bar, keep awake, computer use, screen recording, accessibility, storage;
  - Extensions: auto-update, built-in Node.js for MCP;
  - Developer: local MCP servers;
  - Keyboard shortcuts: rebindable.
- **Customize.**
- **Organization.**

### 3.6 Keyboard shortcuts

All shortcuts live in one registry with per-platform bindings, and many can be rebound. ⌘/ opens the shortcuts help.

| Area | Shortcuts |
| --- | --- |
| General | ⌘K command menu, ⇧⌘K search, ⌃⌘K quick chat, ⌘B sidebar, ⌘N new chat or session, ⇧⌘I incognito, ⇧⌘, settings, ⌘/ shortcuts |
| Composer | ⌘U attach, ⇧⌘. model menu, ⇧⌘E extended thinking, ⌘D dictation, ⌘↵ queue |
| Panels and panes | ⌘. side panel, ⌘; side chat, ⌘J terminal, ⇧⌘D changes, ⇧⌘P / ⇧⌘B browser, ⇧⌘F files, ⌘\\ close pane, ⇧⌘\\ expand pane |
| Sessions | ⌘1…9 jump to session, ⌘W close, ⇧⌘T reopen closed session, ⇧⌘J next waiting session, ⌥⌘P / R / O / U / G / A pin, rename, fork, mark read, open PR, archive |
| Split view | ⌃⌘\\ new session on the right, ⌃⌘- new session below, ⌃] / ⌃[ focus next or previous split |
| Navigation | ⌘[ / ⌘] back and forward, ⇧⌘[ / ⇧⌘] previous or next session, ⌥⌘← / ⌥⌘→ mode, F6 next page area |

The native app menu (Claude, File, Edit, View, Go, Window, Help, plus Developer when enabled) mirrors most of these and sends them to the page as `MenuEvents`.

## 4. Page ↔ app bridge

The page talks to the native app through a generated, typed IPC layer:

- **Interfaces.** Each preload exposes namespaced globals, such as `window["claude.web"].WindowControl.show()`.
- **Calls.** Each call is an `ipcRenderer.invoke` on a channel named `$eipc_message$_<uuid>_$_<namespace>_$_<Interface>_$_<method>`.
- **Events.** Events arrive as `on<Event>(callback)` subscriptions.

**Which pages get the bridge:** only top frames on `https://claude.ai`, `https://preview.claude.ai`, `https://preview.claude.com`, `localhost`, `app://localhost` and `*.ant.dev`.

| Area | Interfaces (method count) |
| --- | --- |
| Window and chrome | `WindowControl` (25: show, resize, theme, `reportTitleRowCenter`, `reportFrameLayout`), `WindowState` (zoom, full screen, visibility), `WindowLayout`, `SessionPopouts`, `WindowVibrancy` |
| Menus and navigation | `MenuEvents` (27), `Navigation`, `BrowserNavigation`, `DeepLink`, `FindInPageProvider` |
| Settings and app | `AppPreferences`, `AppConfig`, `AppFeatures`, `Startup`, `GlobalShortcut`, `MCP`, `Extensions`, `AutoUpdater` (11) |
| OS | `DesktopNotifications`, `FileSystem` (20), `Dictation`, `Toast`, `OsEntryPlaces` |
| Agents | `LocalSessions` (423: Code tab), `LocalAgentModeSessions` (151: Cowork), `Launch` (131: preview browser), `ClaudeVM`, `CCDScheduledTasks`, `GitState`, plugins |
| Devices | `ChromeExtension`, `ComputerUseTcc`, `Simulator` (91), `Buddy` |
| Older | `claudeAppBindings` (`listMcpServers`, `connectToMcpServer` → a transferred `MessagePort`) |

For a client of your own, this shows a workable split. The web UI owns layout and state. The native side owns windows, the file system, processes and secrets, and the native side reports window geometry back to the UI and takes layout commands from it.

## 5. How the app runs Claude Code

This is the part that matters most to this repo. The Code tab and Cowork run the `claude` CLI through the Agent SDK.

### 5.1 Versions and binary

| Item | Value |
| --- | --- |
| Agent SDK | **0.3.331**, bundled |
| CLI | **2.1.331**, pinned in an embedded manifest. Not shipped in the app: it is downloaded on demand |
| Download | `https://downloads.claude.ai/claude-code-releases/<version>[/desktop]/<platform>/claude.zst`. On macOS it is `claude.app.tar.zst` and runs `claude.app/Contents/MacOS/claude` |
| Integrity | SHA-256 from the manifest checked on a resumable download; a `.verified` marker; a Mach-O architecture check on macOS |
| Cache | `<userData>/claude-code/<version>/<sha12>/`; the Cowork VM copy goes to `<userData>/claude-code-vm/<version>/` |
| Updates | Reads a `/stable` pointer, then a manifest with an RSA signature (`claude-code-release-signing-key`). It checks a version floor and ceiling (managed `requiredMaximumVersion`), that SDK 0.3.331 is listed in `sdkCompat.testedWrapperVersions` (0.3.299–0.3.330 for the pinned build), and a staged rollout |
| Org launcher | With managed `claudeCodeProcessWrapperEnabled`, the CLI is started through a corporate launcher instead |

### 5.2 Spawn (Code tab)

The SDK's `query()` is called with:

- `cwd`;
- `model` (`"default"` when unset);
- `effort`, plus `thinking: {type: "adaptive"}` on models that support it;
- `managedSettings` and `settings` (view mode, attribution, fast mode, the lazy-worktree setting, denied MCP servers);
- `canUseTool`, `onUserDialog`, `onElicitation`, `supportedDialogKinds`;
- `perTaskStopAffordance: true`;
- `permissionMode` and `allowDangerouslySkipPermissions`;
- `settingSources`;
- `includePartialMessages: true`;
- `env`, `extraArgs` and `hooks`;
- `toolConfig.askUserQuestion.previewFormat: "html"` (behind a gate);
- `promptSuggestions` (behind a gate);
- `getOAuthToken` and `getHostAuthToken`;
- `systemPrompt: {type: "preset", preset: "claude_code", append: …}`;
- `enableFileCheckpointing` (on unless policy turns it off).

The resulting command line:

| Flag | When |
| --- | --- |
| `--output-format stream-json --verbose --input-format stream-json` | always |
| `--include-partial-messages`, `--replay-user-messages` | always |
| `--permission-prompt-tool=stdio` | always (`canUseTool` is set) |
| `--setting-sources user,project,local` | normally. Just `user` for folders that aren't trusted, or are worktree- or launcher-marked |
| `--model`, `--effort`, `--thinking=adaptive` | per session |
| `--managed-settings <json>`, `--settings <json>` | almost always |
| `--permission-mode`, `--allow-dangerously-skip-permissions` | see 5.4 |
| `--resume`, `--resume-session-at`, `--fork-session` | resume, rewind, fork |
| `--add-dir`, `--agent`, `--allowedTools`, `--disallowedTools` | as needed (scheduled tasks disallow `AskUserQuestion`) |
| `--thinking-display summarized\|omitted` | when the CLI supports it and a gate is on |
| `--project-config-root <dir>` | worktree sessions |
| `--mcp-config <json>` | only for servers that aren't SDK servers |
| `--cloud` | a stub in this build, so effectively never |

The VS Code extension passes four flags the app does not: `--debug`, `--debug-to-stderr`, `--enable-auth-status` and `--no-chrome`.

**Environment** (the main values):

- **Identity and auth:**
  - `CLAUDE_CODE_ENTRYPOINT=claude-desktop`, or `claude-desktop-3p` with a third-party provider.
  - `CLAUDE_CODE_DESKTOP_APP_VERSION`, `CLAUDE_CODE_HOST_SESSION_ID`.
  - The app's own `CLAUDE_CODE_OAUTH_TOKEN`, refreshed through `getOAuthToken`, with `ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` blanked. Authorization headers are removed from an inherited `ANTHROPIC_CUSTOM_HEADERS`.
- **Updates and timeouts:**
  - `DISABLE_AUTOUPDATER=1`: the app manages the binary.
  - `API_TIMEOUT_MS=900000`.
- **MCP:** `MCP_CONNECTION_NONBLOCKING=true`, `MCP_SERVER_CONNECTION_BATCH_SIZE=8`.
- **Tools:** `CLAUDE_CODE_ENABLE_ASK_USER_QUESTION_TOOL=true`, `CLAUDE_CODE_EMIT_TOOL_USE_SUMMARIES=false`, `CLAUDE_CODE_DISABLE_TERMINAL_TITLE=1`, `DISABLE_MICROCOMPACT=1`.
- **Output timing:** `CLAUDE_CODE_EAGER_FLUSH=1`, `CLAUDE_CODE_EMIT_STARTUP_TIMING=1`.
- **Inherited values removed:** variables such as `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION` and `CLAUDE_CODE_REMOTE` are removed.
- **PATH:** rebuilt from the login shell.

### 5.3 Tools, hooks and dialogs

- **Tools.** The app's tools are in-process SDK MCP servers (`type: "sdk"`). Most are app-owned `ccd_*` servers:

  | Server | Tools |
  | --- | --- |
  | `ccd_session` | spawn and hand off tasks, start sessions, move to cloud |
  | `ccd_session_mgmt` | delete sessions, set their permission mode, read cloud sessions |
  | `ccd_turn` | `wrap_up`, `update_plan` |
  | `ccd_pr` | PR status, monitor, auto-merge |
  | `ccd_view` and `ccd_window` | show and close panes, get the layout, split view, collapse the sidebar |
  | `ccd_directory` | request or change folder, propose a branch |
  | `ccd_host` | storage use, worktree clean-up |
  | `ccd_settings` | read and set settings |
  | `ccd_sidebar` | groups, sections, pinning |
  | `ccd_connectors` | connector status and toggles |

  Others are `terminal`, `scheduled-tasks`, `computer-use`, the browser servers and `remote-devices`. claude.ai connectors are proxied as SDK servers too.

  So the agent can drive the app's own UI (open panes, split, collapse the sidebar) through tools.
- **Hooks.** `PreToolUse` callbacks only, used as guards:
  - the allowed-folders fence;
  - the worktree write fence;
  - no `SendMessage` from unattended sessions;
  - forced asks for some tools.

  The extension's `PostToolUse` diagnostics hook has no equivalent here.
- **`canUseTool`.** It shows a card in the UI, and the answer comes back through `LocalSessions.respondToToolPermission`. It reads the SDK's decision fields (`decisionReason*`, `matchedAskRule`, `blockedPath`, `agentID`, `mcpServer`, `suppressAlwaysAllowRule`, `defaultToNo`, …).
- **Dialog kinds declared.**
  - Always: `refusal_fallback_prompt`.
  - When gated: `auto_mode_server_fallback` and `send_to_project_remote_control_offer`.
  - Unlike VS Code 2.1.311, it does not declare `fable_overage_consent_prompt`.
  - Undeclared or unanswered dialogs resolve as `cancelled`.

### 5.4 Permission modes

- **Modes:** `default`, `acceptEdits`, `plan`, `bypassPermissions`, `dontAsk` and `auto`.
- **Where the mode comes from**, in order of precedence: the session record, then the folder's `defaultMode`, then the start options.
- **Bypass:** `bypassPermissions` is downgraded to `acceptEdits` unless policy allows bypass ("Allow bypass permissions mode" setting, managed `disableBypassPermissionsMode`).
- **Auto:** `auto` starts as `default` while the organisation's auto-mode answer is pending.

### 5.5 Control requests and messages

- **Requests the app sends** (call sites found):
  - interrupt and stop: `interrupt`, `stop_task`, `background_tasks`, `cancel_async_message`;
  - session settings: `set_permission_mode`, `set_model`, `set_max_thinking_tokens`, `apply_flag_settings`, `get_settings`;
  - context and state: `get_context_usage`, `get_hooks_listing`, `get_task_output`, `rewind_files`;
  - MCP: `mcp_status`, `mcp_set_servers`, `mcp_reconnect`, `mcp_toggle`, `mcp_read_resource`, `mcp_authenticate`;
  - plugins and skills: `reload_plugins` (with `refuse_if_busy`), `reload_skills`;
  - remote and misc: `remote_control`, `generate_session_title`, `submit_feedback`, `ultrareview_launch`, `get_usage`.
- **System messages the Code tab handles:**
  - lifecycle: `init`, `status`, `compact_boundary`, `commands_changed`, `background_tasks_changed`, `session_title_changed`, `session_metadata`;
  - hooks and retries: `hook_*`, `api_retry`, `bridge_state`;
  - summaries and state: `model_refusal_fallback`, `post_turn_summary`, `task_summary`, `per_turn_effort_changed`, `vcs_state_changed`, `code_change_published`, `peer_message_hold`;
  - observed or internal: `dev_intent`, `plugin_install`, `notification`, `ui_invalidate`, `ui_notify*`;
  - and **`shell_cwd`** (2.1.327+).
- **Handled inside the SDK:** `can_use_tool`, `hook_callback`, `mcp_message`, `elicitation`, `request_user_dialog`, `oauth_token_refresh`, `host_auth_token_refresh` and `remote_control_work_secret`.

### 5.6 Sessions and where the CLI runs

- **Records.** The app keeps its own session records in `<userData>/claude-code-sessions/` (Code) and `<userData>/local-agent-mode-sessions/` (Cowork). The CLI's transcripts stay in its config directory under `projects/`.
- **Resume, rewind, fork.**
  - Resume uses `resume`.
  - Rewind uses `resume` + `resumeSessionAt` + `forkSession`.
  - Fork copies the transcript (and subagent transcripts) first, then resumes the copy.
- **Terminal sessions.** Sessions started in a terminal can be discovered, imported and resumed in the Code tab.
- **Worktrees.** They go in `<repo>/.claude/worktrees/<name>`. A "lazy worktree" mode enters the worktree on Claude's first edit.
- **Concurrency.** Many sessions can run at once, and hidden pre-warmed CLI processes are started before the user types.
- **Where the CLI runs:**
  - this computer;
  - an **SSH host**: the app deploys a `claude-ssh` helper and the CLI to `~/.claude/remote/` and sends a `workspaceTrust` attestation;
  - **WSL**;
  - the **Cowork Linux VM**: `/usr/local/bin/claude`, `CLAUDE_CODE_ENTRYPOINT=local-agent`, `settingSources: ["user"]`, background tasks off;
  - the **cloud**, in three ways: "Move to cloud" teleport (commits work in progress, pushes, creates a cloud session), cloud side sessions, or mirroring a local session to a claude.ai code session.

  The app can also register itself as a Remote Control worker that runs dispatched work.

### 5.7 Compared with the VS Code extension 2.1.311

| | VS Code extension 2.1.311 | Claude Desktop 7.37095.0 |
| --- | --- | --- |
| SDK / CLI | 0.3.311 / bundled 2.1.311 | 0.3.331 / downloaded 2.1.331 |
| Entrypoint | `claude-vscode` | `claude-desktop`, `claude-desktop-3p`; Cowork `local-agent` |
| Thinking | `{type:"enabled", budgetTokens:31999}` | `{type:"adaptive"}` + `effort` |
| Setting sources | always `user,project,local` | `user` alone for untrusted folders |
| Auth | the CLI's own login | the app supplies and refreshes the OAuth token |
| Tool servers | `claude-vscode` (`getDiagnostics`) | many `ccd_*` servers plus terminal, browser, computer use |
| Hooks | `PreToolUse` + `PostToolUse` diagnostics | `PreToolUse` guards only |
| Dialog kinds | adds `fable_overage_consent_prompt` | doesn't |
| Remote | VS Code remote windows | SSH, WSL, VM, cloud teleport, Remote Control worker |

## 6. Local integrations

- **Local MCP servers.**
  - **Config:** `claude_desktop_config.json` in the app's data folder, under `mcpServers`. Each entry is `{command, args?, env?, extensionId?}`, and `${PATH}` in `env.PATH` expands to the login-shell PATH.
  - **Remote servers:** entries with only a `url` are refused, with a pointer to Connectors instead.
  - **How they run:** as stdio child processes, in the app's own Node (a utility process that refuses to re-run the app binary), with system Node or Python, with a bundled `uv`, or inside the Cowork VM.
  - **How tools reach the model:** the claude.ai page asks for a server and receives a `MessagePort`, so the web page itself is the MCP client.
- **Desktop extensions** (`.mcpb`, or `.dxt` under the old name).
  - **Format:** a zip with `manifest.json`, versions 0.1–0.4. `server.type` is `node`, `python`, `binary` or `uv`, and `user_config` fields are substituted into the command.
  - **Install:** a preview, a PKCS#7 signature check (signed, self-signed or unsigned), the organisation allow-list check (`/api/organizations/{org}/dxt/can_install`), then the extension is unpacked to `Claude Extensions/<id>`. Zip-bomb and path-escape checks apply.
- **Built-in servers** are enabled only by managed config: GitHub (a native binary), Microsoft 365 and web search (Brave, Tavily, Exa or custom). The in-app `visualize` server (`show_widget`) draws inline diagrams and widgets.
- **Computer use** (`computer-use`, 44 tools).
  - **Access:** one approval covers a set of apps, at three tiers. `read` is screenshots only; browsers and remote-desktop apps are capped here. `click` adds left-click only; terminals and IDEs are capped here. `full` has no limits.
  - **Screenshots:** apps that weren't granted are left out at the compositor level.
  - **Switches:** off by default (`chicagoEnabled`), with an admin switch (`computerUseEnabled`).
- **Browsers.**
  - **Claude in Chrome** (22 tools) works through a native-messaging host registered for Chrome, Brave, Chromium, Arc, Vivaldi and Opera.
  - The **built-in browser pane** has page tools plus `preview_*` dev-server tools, checked against a site blocklist.
  - A `$BROWSER` shim sends URLs that CLI tools open to the pane.
- **Other.**
  - Three macOS Services: "New Claude Code Session Here", "Send to Claude" and "Ask Claude".
  - Seven bundled skills: docx, pdf, pdf-reading, pptx, xlsx, frontend-design, draft-design-system.
  - An artifact runtime with a local back-end emulator and offline Chart.js, Grid.js and Mermaid.
  - Background workers: a file index (git + ripgrep), a pty host for terminals, transcript search.
  - Dictation, and the Hardware Buddy (Bluetooth) feature.

## 7. Managed configuration

Administrators configure the app through an MDM profile (`com.anthropic.claudefordesktop`), the Windows registry (GPO) or `/etc/claude-desktop/managed-settings.json` on Linux, with an optional remote "bootstrap" URL. There are about 27 groups and 241 keys. The main groups:

- **`inference`:** the model provider (Anthropic, a gateway, Bedrock, Vertex, Foundry) and its credentials.
- **`mcp`:** managed servers with per-tool `allow` / `ask-session` / `ask` / `blocked` policies (the strictest wins), and whether local stdio servers are allowed.
- **`extensions`:** on/off, directory, required signatures.
- **`workspace`:** allowed folders, egress allow-list, VM sandbox, auto mode, bypass, computer use, Quick Entry.
- **`codeSurface`:** the Code tab, its default permission mode, SSH allow-list, allowed repositories.
- **`claudeCode`:** managed Claude Code settings.
- **`builtinBrowser`:** the built-in browser pane's site policy.
- **`artifacts`:** artifact features and app permissions.
- **`models`:** the model list and default effort.
- **`telemetry` / `otlp`:** telemetry switches and an OTLP export endpoint.
- **`autoUpdate`:** update switches and release channel.
- **`authentication`:** sign-in rules, forced org, deep links off.
- **`sessionRetention`:** how long sessions are kept.

## 8. OS integration

- **Menu-bar icon.** On by default (`menuBarEnabled`). Its menu offers Show App, the plan and usage, and Quit.
- **Dock menu.** Recent and waiting sessions.
- **Quick Entry.**
  - Opens on a double-tap of Option with the native overlay, or Option+Space (`"Alt+Space"`) with the older panel.
  - Admins can set the default.
  - A submission creates or continues a chat and shows the main window.
- **Deep links.**
  - Scheme: `claude://`. Hosts: `login`, `claude.ai/<path>`, `cowork/new?q=&folder=&file=`, `code/new?folder=`, `code/continue?session=`, `hotkey`.
  - Admins can disable them, except sign-in callbacks.
- **Auto-update.** Squirrel.Mac with a JSON feed, on stable, latest or staggered channels. It can wait until the app is idle.
- **Startup.** A single-instance lock, and an optional login item that starts hidden.
- **Files in the app's data folder:**
  - `claude_desktop_config.json`: MCP servers, `preferences`, `globalShortcut`, `deploymentMode`, …;
  - `config.json`: internal state;
  - `window-state.json`;
  - `session-popouts.json`;
  - `developer_settings.json`;
  - logs: `main.log`, `mcp.log`, ….

## 9. What this means for the CLI surface tracked here

Most of what the app passes to the CLI already exists in 2.1.326, but four items do not: `shell_cwd`, `offersBypassSwitchBack`, `keepsBypassHeld` and `--initialize-fields`. Those need CLI 2.1.327 or later, and a 2.1.331 analysis (`/analyze-cli-versions 2.1.331`) should confirm them. The table checks each item against the 2.1.326 binary and manifest:

| Item | Seen in | Status in 2.1.326 |
| --- | --- | --- |
| `system/shell_cwd` message | handled by the Code tab | absent from the binary |
| `initialize.offersBypassSwitchBack`, `initialize.keepsBypassHeld` | SDK 0.3.331 | absent from the binary |
| `initialize.settings`, `initialize.disallowedTools`, `--initialize-fields` | SDK 0.3.331 (the app doesn't use them) | `--initialize-fields` absent from the binary |
| `prompt_draft_activity` control request | SDK 0.3.331 (no call site in the app) | present (internal) |
| `--thinking-display`, `--project-config-root`, `--replay-user-messages` | the app's extra args | present (hidden flags) |
| Environment: `CLAUDE_CODE_HOST_SESSION_ID`, `CLAUDE_CODE_EAGER_FLUSH`, `CLAUDE_CODE_HOST_GUARDS_ARTIFACTS_MCP`, `CLAUDE_CODE_NOTIFICATIONS_HOST`, `CLAUDE_CODE_SDK_READS_STARTUP_MARKS`, `CLAUDE_CODE_DESKTOP_APP_VERSION` | set by the app | all present |
| `request_user_dialog` kinds `auto_mode_server_fallback`, `send_to_project_remote_control_offer` | declared by the app | present |

For a host built from this repo's spec, the useful patterns are:

- an app-owned in-process MCP server that lets the agent drive the UI (`ccd_view`, `ccd_window`);
- `PreToolUse` callback hooks as folder and worktree fences;
- supplying the OAuth token from the host and refreshing it through `getOAuthToken`;
- pre-warming a CLI process before the user types;
- treating `--setting-sources user` as the untrusted-folder default.

## 10. Open questions

- **The page side.** How the claude.ai page builds its tool list for local MCP tools, and how it chooses where a Code session runs (local, SSH or cloud). That code is served live and isn't fully in the bundle.
- **Which `ccd_*` servers are on by default.** This needs a runtime capture.
- **Pixel sizes.** The side panel's width and the pane grid's default columns are not in the shell code.
- **Cowork transcripts.** Where Cowork's CLI transcripts live: inside the VM or on the host.
- **Stubbed features.** "Violin bow" (`--cloud`) and "Lanyard" dialogs are empty stubs in this build.
- **Platforms.** Windows and Linux behaviour was not studied.

A runtime check needs Computer use (Settings → System → Computer use) or screenshots you supply, to confirm the layout against the live app.
