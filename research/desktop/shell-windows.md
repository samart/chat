# Claude Desktop 7.37095.0 (macOS): the native shell and its windows

**Summary**

1. The main window is one `BrowserWindow` holding a small local "shell" page (boot placeholder, load-error card, drag strip). On top of it sits one full-size `WebContentsView`, the "main view", which loads the real UI from `https://claude.ai`. In third-party-inference ("3P") mode it loads `app://localhost` instead, which serves the bundled `ion-dist.asar`.
2. There is no native title bar. The window uses `titleBarStyle: "hidden"` with traffic lights moved by code. The web page draws its own title row and drag regions (`draggableRegions: true`). Find-in-page is a separate transparent overlay view. Zoom applies to the main view and every pop-out window.
3. The bridge is a generated, typed IPC layer called "eipc". It exposes globals named after namespaces (`claude.web`, `claude.settings`, `claude.hybrid`, `claude.internal.ui`, …), each holding interfaces such as `WindowControl`, `QuickEntry` and `AutoUpdater`. These are exposed only to top frames on allow-listed origins.
4. The shell also provides a full macOS app menu, an optional menu-bar (tray) icon, a dock menu, a Quick Entry panel, `claude://` deep links, Squirrel auto-update with stable/latest/staggered channels, a single-instance lock and a login item. Closing the main window hides it. The app keeps running with no windows open.
5. The shell keeps its settings in `claude_desktop_config.json` (MCP servers, `preferences`, `globalShortcut`, …), `config.json` (internal app state), `window-state.json` and `developer_settings.json`, all under the Electron `userData` folder.

Scope: only `reference/desktop-7.37095.0/app/` was read (static analysis of minified JS). The app was not run. No user data was read. File paths are relative to `app/.vite/build/` unless stated. Most code lives in the 7.6 MB chunk `index.chunk-zlLu4KiP.js`, called **ZL** below.

Legend: **V** = Verified (seen in code; a quoted literal is the evidence). **I** = Inferred.

---

## 1. Boot sequence

| Step | What happens | Evidence | |
| --- | --- | --- | --- |
| 1 | `package.json` `"main": ".vite/build/launcher.js"` | `package.json` | V |
| 2 | `launcher.js` loads `managedConfigSchemas.js` and `index.pre.js`, from V8 bytecode (`.jsc`) when the app is packaged, then requires `index.pre.js` | `for(let e of["managedConfigSchemas.js","index.pre.js"])…require("./index.pre.js")`, `` `${…basename(e)}.${process.arch}.jsc` `` | V |
| 3 | `index.pre.js` sets up Sentry, the reset-app-data lock and the single-instance lock. It may start `earlyShell.js` (fast first paint), then requires `index.js` | `e=require("./earlyShell.js")…startEarlyShell({firstParty:…,requestInstanceLock:r3,loadMainBundle:X3})`; `require("./index.js")` | V |
| 4 | `index.js` requires the shared chunks (`index.chunk-DwvPO9uL.js`, `index.chunk-zlLu4KiP.js`) | `index.js` | V |

---

## 2. Windows and views

### 2.1 Main window and main view

| Part | Type | Key options | Loads | Preload | Evidence |
| --- | --- | --- | --- | --- | --- |
| Main window ("shell") | `BrowserWindow` | `titleBarStyle:"hidden"`, `titleBarOverlay:false`, `trafficLightPosition:` computed, `icon:undefined`; default size **1200×800** (saved in `window-state.json`); **min size 600×400** (capped to the smallest display); signed-out size **600×600**; `backgroundColor` from theme or last page colours; `opacity` 0 while the first frame is held; `vibrancy:"sidebar"` only when the page asked for the sidebar material on a previous run, or when signed out (1P) | `loadFile(".vite/renderer/main_window/index.html")` | `.vite/build/mainWindow.js` | ZL: `function hDr(e,t){return{...e,title:c_r(),titleBarStyle:"hidden",icon:void 0,webPreferences:{preload:…".vite/build/mainWindow.js"…`; `hK={width:600,height:600},w5i={width:1200,height:800},T5i={width:600,height:400}`; `MDe(w5i,…)`; `var mDr={vibrancy:"sidebar"}`; `"sidebarMaterialAsked"` — V |
| Main view | `WebContentsView` added with `y.contentView.addChildView(E)` | `sandbox:true`, `contextIsolation:true`, `nodeIntegration:false`, `draggableRegions:true`, `transparent:true`, `nodeIntegrationInSubFrames:false`, `focusOnNavigation:false` (when the focus rule is on); many `additionalArguments` (`--desktop-features=…` and others) | `https://claude.ai` (1P) or `app://localhost` (3P), plus a start path (see 2.2) | `.vite/build/mainView.js` | ZL: `H=new u.WebContentsView({webPreferences:{...n,…draggableRegions:!0,sandbox:!0,contextIsolation:!0,nodeIntegration:!1}})`; `FOe(gTa(),{…preload:…".vite/build/mainView.js"…transparent:!0…})` — V |
| Find-in-page overlay | `WebContentsView` added to the window that has focus | transparent background, hidden until used | `loadFile(".vite/renderer/find_in_page/find-in-page.html")` | `.vite/build/findInPage.js` | ZL: `BOe({webPreferences:{preload:…".vite/build/findInPage.js"…}}); r.setBackgroundColor("#00000000"),r.setVisible(!1)` — V |

**Layout.** The main view fills the whole content area: `E.setBounds({x:0,y:0,width:t.width,height:t.height-0})`, rerun on resize, show and focus. On macOS it gets rounded corners: `E.setBorderRadius(Ego(y))`. (V, ZL.)

**What the shell page shows.** `main_window/index.html` draws:

- a boot placeholder: a fake sidebar painted from shapes and colours the page reported on the last run (`desktopBootPlaceholder`, `#boot-placeholder-sidebar`);
- a 48 px drag strip (`#boot-placeholder-drag-strip{…-webkit-app-region:drag}`);
- a load-error fallback (`.load-error-fallback`).

When the main view fails to load, the shell hides the view (`H?.setVisible(!e&&!Ro)`) and the shell page shows its error card (`dispatchShowLoadError`). (V.)

### 2.2 How the main window picks its URL (bundled ion or remote claude.ai)

- **1P vs 3P (V).** `ck()` returns `q().getMainWindowUrl()`. There are two implementations:
  - the first-party mode returns `this.deps.anthropicOriginUrl()`;
  - the custom-3P mode returns `Ad`, where `var Ad="app://localhost"`.

  `q().type` is `"1p"` or `"3p"`. The config schema has `deploymentMode:An(["3p","1p"])`.
- **1P origin (V).** `function Gc(){…t="https://claude.ai";return e.buildType==="dev"?process.env.CLAUDE_AI_URL||Wc().claudeAiUrl||t:globalThis.isDeveloperApprovedDevUrlOverrideEnabled&&process.env.CLAUDE_AI_URL?…:t}`. Production builds use `https://claude.ai`. Only dev builds, or developer-approved overrides, can point elsewhere (`CLAUDE_AI_URL`, or `claudeAiUrl` in the config file).
- **Bundled ion (V).** `cDr()` returns `resourcesPath/"ion-dist.asar"`, or `"ion-dist"` when the app is not packaged. It is served through `u.protocol.handle("app",…)`, which:
  - answers only host `localhost`;
  - refuses API paths requested by any page that is not `app://localhost`.

  If the asar is missing, the log says `"[custom-3p] the app's bundled web pages (ion-dist.asar) are missing…"`. The handler is installed on every launch, but only 3P mode loads it as the main URL.
- **Start path (V).** `Ara()` picks the start path:

  | Condition | Path |
  | --- | --- |
  | stored `sidebarMode` is `code` | `/epitaxy` |
  | 3P mode | `/new` |
  | stored `sidebarMode` is `task` | `/task/new` |

  Each gets `?coldLaunch=1`. After an update relaunch, the saved navigation history is restored instead (`tryRestoreNavigation`, `"[stealth-relaunch] Restoring navigation"`).
- **Recovery (V).** On an HTTP error from a host that is not Claude's, the app navigates back to `ck()` (`"Navigating back to ${ck()}"`). A reload after a crash loads `ck()` again.

### 2.3 All other windows and views

| Window/view | Purpose | Main options | Loads | Preload | Evidence (file: literal) | |
| --- | --- | --- | --- | --- | --- | --- |
| Quick Entry (Electron version) | Floating prompt box | `type:"panel"`, `frame:false`, `transparent:true`, `titleBarStyle:"hidden"`, **606×470**, `resizable:false`, `closable:false`, `skipTaskbar`, `hiddenInMissionControl`, `alwaysOnTop` at level `"pop-up-menu"`, `hasShadow:true` | `.vite/renderer/quick_window/quick-window.html` | `quickWindow.js` | ZL: `var OQs=606,kQs=470`; `D7=new u.BrowserWindow({titleBarStyle:"hidden",…type:"panel"…})` | V |
| Quick Entry (native) | Swift overlay from `@ant/claude-swift`, used when supported | n/a (native) | n/a | n/a | ZL: `"Using native Quick Entry overlay"`, `Wq.quickAccess?.overlay?.toggle?.()` | V |
| About | About box | **320×388**, `titleBarStyle:"hiddenInset"`, not resizable or minimisable, `skipTaskbar` | `.vite/renderer/about_window/about.html` | `aboutWindow.js` | ZL: `width:320,height:388,…title:"About Claude"…titleBarStyle:"hiddenInset"` | V |
| Code window | Opens `/code/...` links in their own window; only one exists (an existing one is shown instead) | 850×700 default (saved state file `"code"`), title "Code" | claude.ai `/code/...` URL | `mainView.js` | ZL: `nTa=()=>…({file:"code",defaultWidth:850,defaultHeight:700})`, `uTa=()=>…find(e=>SY(e))` | V |
| Design window(s) | Design surface; up to 10, each new one offset by 28 px | 1200×800 default (saved state `"design"`), title "Design" | claude.ai design URL | `designWindow.js` (exposes `omeletteDesktopPdf`) | ZL: `SBa=10`, `OBa=28`, `CBa=()=>…({file:"design",defaultWidth:1200,defaultHeight:800})` | V |
| "Second Claude window" (own-page window) | A second full window, opened from window-open with frame name `bright-dusk` | 1000×760 default (saved state `"own-page"`) | claude.ai | `mainView.js` | `index.chunk-DGfb2n5R.js`: `{file:"own-page",defaultWidth:1e3,defaultHeight:760}`, `"Second Claude window"` | V |
| Session pop-outs | Windows the page asks for through the `@loc/electron-window` window manager; the page may set only allow-listed options (size, `titleBarStyle`, `vibrancy`, `trafficLightPosition`, `alwaysOnTop`, …) | default `backgroundColor`, `backgroundThrottling:false` | claude.ai (same origin only) | `mainView.js` | ZL: `K9.setupWindowManager({…allowedOrigins:[wM()],defaultWindowOptions:()=>({…preload:…"mainView.js"…})})`; `index.chunk-D8G1lWxk.js` allow-list `titleBarStyle:{allowed:!0,creationOnly:!0}`; channels `electron_window_$_WindowManager_$_RegisterWindow` | V |
| Third-party inference setup | Set up 3P providers | 900×720, min 720×560, title "Configure Third-Party Inference…" | ion setup page | `mainView.js` | ZL: `bCe({width:900,height:720}),…xCe({width:720,height:560})` | V |
| Device-code verify | Sign-in code for 3P | 520×340, near the top of the primary display, `alwaysOnTop` | `` `${…}/device-code-verify` `` | `mainView.js` | `index.chunk-7BuJPCYE.js`: `i=520,a=340`, `"Verify sign-in code"` | V |
| Export configuration template | Export an MDM/config template | 520×480, `autoHideMenuBar`, not resizable | `.vite/renderer/config_template_window/configTemplate.html` | `configTemplateWindow.js` | `index.chunk-fHmHDXz2.js` | V |
| Hardware Buddy | BLE "maker device" pairing | 700×460, `titleBarStyle:"hiddenInset"`, `backgroundColor:"#F4F3EE"` | `.vite/renderer/buddy_window/buddy.html` | `buddy.js` | `index.chunk-D_kRoIcW.js`: `"Hardware Buddy & Maker Devices"` | V |
| Local-exec consent | Modal for MCP connect, sign-in and config review | `frame:false`, modal sheet on its parent, not resizable | `.vite/renderer/local_exec_consent/localExecConsent.html` | `localExecConsent.js` | `index.chunk-XG9nIoV-.js` | V |
| "Approve Claude" | Approval or captcha page shown during sign-in | 480×640, `useContentSize`, not resizable | claude.ai page in a child view | (none) | `index.chunk-BVggKTCR.js`: `i=480,a=640`, `"Approve Claude"` | V |
| Side window | Separate "jobs" page with its own session partition | 1440×900, `disableDialogs` | remote page given by the server | `sideWindow.js` (exposes `claudeJobs`) | `index.chunk-Cwn8cw9s.js` | V |
| Artifact app windows | Installed artifacts that run as apps, with per-app permissions (notifications, global shortcuts, overlay, menu-bar tray, full access) | default 1000×720, min 360×300, `autoHideMenuBar`; content in a child `WebContentsView` with `draggableRegions:true`; also overlay and dialog windows | artifact content | `artifactAppWindow.js` (exposes `claudeDesktopArtifactPane`) | `index.chunk-COy-FIv6.js`: `Gh={width:1e3,height:720}`, `["notifications","shortcuts","overlay","menu-bar","full-access"]` | V |
| Computer-use overlays | Screen glow, "teach" overlay, watch-record pill and chooser, cursor label | transparent, frameless, `type:"panel"`, `alwaysOnTop` at `"screen-saver"`, ignore mouse events, hidden from Mission Control | temp HTML files / data | `computerUseTeach.js`, `computerUseWatchRecord.js`, `watchRecordChooser.js` | ZL: `"cu-glow.html"`, `` `cu-teach-${Date.now()}.html` ``; `index.chunk-CAwyIGa5.js`, `index.chunk-qQDoTlbD.js` (`partition:"cu-overlay"`) | V |
| Preview / Launch tabs | In-app browser tabs for dev-server preview and the built-in browser | `WebContentsView` per tab; `claudePagePreview.js` preload only on Claude pages | arbitrary URLs | `claudePagePreview.js` (Claude pages) | ZL: `class … createPopupTab`, `"[PreviewContext]"` | V |
| Cowork artifact view, MCP app view, file viewer | Views inside the main window for artifacts, MCP UI widgets and built-in pptx/docx previews | sandboxed `WebContentsView`s, own partitions (`persist:cowork-artifact…`) | `cowork-artifact://`, MCP app URL, `.vite/renderer/file_viewer/fileViewer.html` | `coworkArtifact.js`, `artifactShell.js`, `mcpAppView.js` | ZL: `bjs()`, `uUs()`; `index.chunk-CasefOgA.js`; `index.chunk-X13_Vpxy.js` (`o=["pptx","docx"]`) | V |
| Browser-extension windows and popups | Chrome-extension popups and windows for the built-in browser | `frame:false`, `skipTaskbar`, sized to the page | extension pages | `extensionWindow.js`, `webStorePage.js` | `index.chunk-Cx7pjxcC.js` | V |
| Sheet stand-in | Invisible `BaseWindow` that parents dialogs and sheets | `frame:false`, `transparent`, `focusable:false` | none | none | ZL: `new u.BaseWindow({...e.getBounds(),parent:e,show:!1,frame:!1,transparent:!0…})` | V |

---

## 3. Main-window structure

- **Layers (V).** There are three: the window's own webContents (the shell page), the main view on top of it, and the find-in-page view on top when active. The Cowork, MCP-app and preview views are added as further child views in panes the page lays out (I: positions come from `reportFrameLayout` and similar calls).
- **Drag region (V).** The main view has `draggableRegions:true`, so the claude.ai page marks drag areas with CSS app-region. The shell page has its own drag strip only while the boot placeholder shows. A `FoamyTrinket` interface (`drag`, `setRegions`, `dragRefused`) carries extra drag areas from the page.
- **Window controls (V).**
  - Traffic lights sit at `x = y = 16.5` (`l8s=33/2`), shifted so they line up with the page's title row. The row's centre defaults to 24 px; the page reports it with `WindowControl.reportTitleRowCenter`, values 16–32 are allowed, and it is saved as `windowControlsTitleRowCenter`.
  - Positions are scaled by the zoom factor: `e.setWindowButtonPosition(c8s(t,VW(e.webContents.zoomFactor)))`.
  - On other platforms the page gets `electronWindowControl` (I).
- **Find in page (V).** The app menu items Find / Find Next / Find Previous (`CmdOrCtrl+F/G/Shift+G`) show the overlay. The page can take over search as a provider (`claude.web.FindInPageProvider`: `setProviderActive`, `findRequest`, `reportFindResult`), for example for virtualised lists. Escape closes the overlay.
- **Zoom (V).**
  - Menu items: Actual Size `CmdOrCtrl+0`, Zoom In `CmdOrCtrl+Plus` (and a hidden `CmdOrCtrl+=`), Zoom Out `CmdOrCtrl+-`, plus numpad variants.
  - Each step is 0.5 zoom levels (`C8s=.5`). The factor is clamped to 0.25–5×.
  - The level is applied to the main view and copied to every window-manager pop-out (`V8s`). A focused pop-out with its own zoom uses `setZoomMode("isolated")`.
  - The page is told about changes through `WindowState.zoomFactorChanged`.
- **Close behaviour (V).** Closing the main window hides it (`sG("window_closed_to_tray")…y.hide()`), leaving full screen first if needed. `app.on("window-all-closed",()=>{})` does nothing, so the app keeps running.
- **Reload (V).** `Cmd+R` in the shell reloads the main view, or the shell when it shows a load error (`t.meta&&t.key.toLowerCase()==="r"`).

---

## 4. Preload / IPC bridge

**Mechanism (V).**

- Each preload builds an object with keys such as `"claude.web"`, which hold interfaces such as `WindowControl`, and runs `contextBridge.exposeInMainWorld(key, value)` for each key. The page reads them as `window["claude.web"].WindowControl.show()`.
- Each method is `ipcRenderer.invoke("$eipc_message$_<uuid>_$_<namespace>_$_<Interface>_$_<method>", …)`. Events use `on<Event>(cb)`, which returns an unsubscribe function.
- The main process implements interfaces with `X.for(webContents).setImplementation({...})` and pushes events with `getDispatcher(webContents)?.dispatchX()`.

**Origin gate (V).** Each interface is exposed only when the frame is the top frame and its origin is one of:

- `https://claude.ai`
- `https://preview.claude.ai`
- `https://preview.claude.com`
- `localhost`
- `app://localhost`
- `*.ant.dev`

Evidence: `mainView.js` `function Y(){…"https://claude.ai"||…"app://localhost"||….endsWith(".ant.dev")}`.

### 4.1 Globals per preload

| Preload | `exposeInMainWorld` names |
| --- | --- |
| `mainView.js` (claude.ai page) | `claude.web`, `claude.settings`, `claude.hybrid`, `claude.artifactApps`, `claude.buddy`, `claude.engineSurface`, `claude.fizzyFrost`, `claude.foamyTrinket`, `claude.hushedHeron`, `claude.officeAddin`, `claude.paneExtensions`, `claude.pluginResources`, `claude.quietLantern`, `claude.simulator`, `claude.skills`, `claude.windowVibrancy`; plain globals `claudeAppBindings`, `claudeAppSettings`, `electronWindowControl`, `electronIntl`, `buddyBle`, `desktopManagedConfig` / `desktopEnterpriseConfig` / `desktopTelemetryConfig`, `desktopBootFeatures`, `desktopDeviceClass`, `desktopPreferredLanguages`, `desktopHomePath`, `desktopUpdateRelaunchAt`, `desktopProcessStart`, `desktopLaunchSpeedChanges`, `desktopStartArms`, `desktopScrollDraw`, `desktopHttpCacheSize/Test`, `desktopQuicTest`, `process` |
| `mainWindow.js` / `quickWindow.js` / `aboutWindow.js` / `configTemplateWindow.js` (one shared "internal UI" preload) | `claude.internal.ui` (`MainWindowTitleBar`, `QuickWindow`, `AboutWindow`, `ConfigTemplateExport`), `claude.hybrid` (`DesktopIntl`), `__SENTRY_IPC__`, `desktopEssentialTelemetryDisabled`, `process`; `mainWindow.js` adds `desktopBootPlaceholder` |
| `findInPage.js` | `claude.internal.findInPage.FindInPage`, `claude.hybrid.DesktopIntl` |
| `buddy.js` | `buddy`, `claude.buddy.Buddy` |
| `computerUseTeach.js`, `computerUseWatchRecord.js`, `watchRecordChooser.js` | `claude.internal.computerUse` (`CuTeach`, `CuWatchRecordChooser`, `CuWatchRecordPill`), `claude.internal.sableOtter.SableOtterHud` |
| `localExecConsent.js` | `claude.internal.localExecConsent.LocalExecConsent` |
| `artifactAppWindow.js`, `artifactShell.js`, `claudePagePreview.js` | `claudeDesktopArtifactPane` |
| `coworkArtifact.js` / `mcpAppView.js` / `sideWindow.js` / `designWindow.js` | `cowork` / `mcpAppBridge` / `claudeJobs` / `omeletteDesktopPdf` |

### 4.2 Main-view interfaces by purpose (representative methods)

| Purpose | Namespace.Interface (method count) | Representative methods |
| --- | --- | --- |
| Window and chrome | `claude.web.WindowControl` (25) | `show`, `close`, `focus`, `resize`, `setThemeMode`, `reportTitleRowCenter`, `reportFrameLayout`, `reportSidebarMenuState`, `reportBootPlaceholderColors`, `setIncognitoMode`, `replacePageProcess` |
| | `claude.web.WindowState` (15) | `getZoomFactor`, `zoomFactorChanged`, `fullscreenChanged`, `visibilityChanged`, `windowActiveChanged`, `resetZoom` |
| | `claude.web.WindowLayout`, `SessionPopouts`, `PagePopups`, `claude.windowVibrancy.WindowVibrancy` | `layoutCommand`; `reportOpenWindows`, `takeRestorableWindows`; `close`; `showUnderSidebar`, `tintUnderSidebar` |
| Menus and navigation | `claude.web.MenuEvents` (27) | `newWindow`, `toggleSidebar`, `openCommandPalette`, `splitViewCommand`, `reopenClosedSession`, `findInFiles`, `openFile` |
| | `claude.web.Navigation`, `BrowserNavigation`, `DeepLink` | `navigate`; `goBack`, `historyPages`, `requestMainMenuPopup`; `handleDeepLink`, `frameOpenedAppLink` |
| Find | `claude.web.FindInPageProvider` (7), `claude.web.Resources` (18) | `findRequest`, `reportFindResult`; `setFindInPageClaimed`, `searchFileContents`, `fetchMentionOptions` |
| Quick Entry and shortcuts | `claude.web.QuickEntry` (4), `claude.settings.GlobalShortcut` (3) | `onQuickEntrySubmit`, `setRecentChats`; `getGlobalShortcut`, `setGlobalShortcut`, `setRecordingShortcut` |
| App settings | `claude.settings.AppPreferences`, `AppConfig`, `AppFeatures`, `Startup`, `DesktopInfo`, `MCP`, `Extensions`, `FilePickers` | `getPreferences`, `setPreference`; `getAppConfig`; `getSupportedFeatures`; `setStartupOnLoginEnabled`, `setMenuBarEnabled`; `getSystemInfo`, `showLogsInFileManager`; `getMcpServersConfig`, `revealConfig`; `installDxtUnpacked` |
| Update | `claude.web.AutoUpdater` (11) | `checkForUpdates`, `restartToUpdate`, `restartToUpdateWhenIdle`, `getRunningLocalSessionCount` |
| Account and auth | `claude.web.Account`, `Auth`, `claude.settings.Custom3p*` | `setAccountDetails`, `activeAccountChanged`; `doAuthInBrowser`; `openSetupWindow`, `relaunchApp` |
| OS integration | `claude.web.DesktopNotifications` (10), `FileSystem` (20), `OsEntryPlaces`, `OsOpenHandlers`, `Toast`, `Dictation` | `showNotification`, `requestAuthorization`; `browseFolder`, `readLocalFile`, `showInFolder`; `report`; `ready`; `showToast`; `getStreamCredential` |
| Local agents, Code and Cowork | `claude.web.LocalSessions` (423), `LocalAgentModeSessions` (151), `Launch` (131), `ClaudeCode`, `ClaudeVM`, `Cowork*`, `CCDScheduledTasks`, `CustomPlugins`, `LocalPlugins`, `GitState` | (large surfaces for local Claude Code sessions, preview browser, VM and plugins: outside this note) |
| Device and other | `claude.web.DeviceRegistry`, `DeviceStorage`, `ChromeExtension`, `ComputerUseTcc`, `ComputerUseLivePreview`, `claude.simulator.Simulator` (91), `claude.buddy.Buddy`, `claude.paneExtensions.PaneExtensions` | `signSessionRequest`; `getUsage`; `installExtension`; `requestScreenRecording`; … |
| Older channels | `claudeAppBindings` | `registerBinding`, `listMcpServers`, `connectToMcpServer`, `openMcpSettings` (plain `ipcRenderer` channels) |

### 4.3 Shell-page interfaces (`claude.internal.ui`)

| Interface | Methods |
| --- | --- |
| `MainWindowTitleBar` | `titleBarReady`, `firstPaintPresented`, `showLoadError`, `hideLoadError`, `requestReloadMainView`, `requestRestartApp`, `requestOrganizationSignIn`, `openSupportedRegions`, `requestMainMenuPopup` |
| `QuickWindow` | `requestDismiss`, `requestSkooch` (moves the window back onto the screen), `restorePrompt`, `restoredPromptUsed` |
| `AboutWindow` | `getAppName`, `getBuildProps`, `openHelp`, `getSupport`, `ancientJournal` |
| `ConfigTemplateExport` | `exportTemplates` |

The full per-method list was extracted from the preloads with a script that matches `"<Interface>_$_<method>"` literals. (V.)

---

## 5. App menu, tray, dock, shortcuts, links, updates, lifecycle

### 5.1 Application menu (V, ZL)

Order: app menu, File, Edit, View, Go, [Developer], Window, Help (`[await v$s(),B3s(e),p3s(),A8s(e),qXs(e),...NB()?[await c3s()]:[],Z8s(),x6s(e)]`). A focused artifact app can replace the menu bar with its own (`focusedArtifactAppMenuBar`).

| Menu | Items (accelerator) |
| --- | --- |
| Claude | About Claude; Settings… (`CmdOrCtrl+,`, opens `/settings/desktop`, or `/settings/claude-code` in Code mode); Services; Hide Claude (`Command+H`); Hide Others; Show All; Quit (`CmdOrCtrl+Q`) |
| File | New Chat / New Task / New Session (`CmdOrCtrl+N`), New Session in New Window, New Side Chat, New Project…; Open File… (`Cmd+O`), Open Folder… (`CmdOrCtrl+Shift+O`); Close Window (`CmdOrCtrl+Shift+W`) / Close Session, Pane, Chat, Task or Page (`CmdOrCtrl+W`); Reopen Closed Session (`CmdOrCtrl+Shift+T`) |
| Edit | standard edit roles, plus Find… (`CmdOrCtrl+F`), Find Next (`CmdOrCtrl+G`), Find Previous (`CmdOrCtrl+Shift+G`) |
| View | Command Palette… (`CmdOrCtrl+K`); Show/Hide Sidebar (`CmdOrCtrl+B`); pane toggles (Terminal `Command+J`, Diff, Preview, Files, Side Chat); Split View submenu (New Session on the Right `Control+Command+\`, Below `Control+Command+-`, Focus Next/Previous `Control+]`/`[`, Move…, Close `Control+Command+W`); Actual Size / Zoom In / Zoom Out; Reload (`CmdOrCtrl+R`); Enter/Exit Full Screen (`Control+Command+F`) |
| Go | Back `Command+[`, Forward `Command+]`, session history items, previous/next session `Command+Shift+[`/`]`, search `Command+Shift+K` |
| Developer (only when enabled: `NB()`) | Open MCP Log File; Reload MCP Configuration; Configure Third-Party Inference…; Export Configuration Template…; more |
| Window | Minimize; Zoom; Show Main Window; Bring All to Front |
| Help | Claude Help; Keyboard Shortcuts (`CmdOrCtrl+/`); View Changelog; Get Support |

The page can remap some accelerators (table `t9`/`Q8s`, ids `new_session`, `toggle_sidebar`, `toggle_terminal_pane`, …).

### 5.2 Tray (menu-bar icon) (V, ZL `oOc`)

- Shown only when the preference `menuBarEnabled` is true (the default is `menuBarEnabled:!0`).
- The macOS icon is `TrayIconTemplate.png`; the tooltip is the app name.
- Left click activates the app or the Quick Entry handler (`cOc`).
- Right click opens a menu: "Show App", plan items (`"{tier} plan"`, `"Usage: {pct}"`) and "Quit {appName}".
- Artifact apps can add their own tray items when granted the `menu-bar` permission.

### 5.3 Dock (V)

- `app.dock.setMenu(...)` is rebuilt with recent and waiting sessions ("OS entry points", which also feed Spotlight and macOS Services).
- The dock is hidden by switching to `setActivationPolicy("accessory")` for background or hidden launches (`CLAUDE_DESKTOP_BACKGROUND_LAUNCH`, artifact-app launches).
- `setBadgeCount` is used (it appears in the instrumented API list). (I: the badge shows pending items.)

### 5.4 Global shortcuts and Quick Entry (V)

- Three kinds of global shortcut: `QUICK_ENTRY`, `DICTATION`, `HUSHED_HERON`. All are skipped while the screen is locked.
- **Native Quick Entry** (macOS, Swift module available):
  - The preference `quickEntryShortcut` defaults to `"double-tap-option"`, a double-tap of the Option key heard by the Swift module (`"Option key double-tapped, toggling Quick Entry"`).
  - Other allowed values are `"off"` or `{accelerator}`.
  - Admins can set `workspace.quickEntryDefaultShortcut`.
  - The dictation shortcut is `quickEntryDictationShortcut` (default `"off"`; `capslock` and `double-tap-capslock` are also accepted).
- **Older Electron Quick Entry** (no native support):
  - Uses the top-level `globalShortcut` key in `claude_desktop_config.json`.
  - When the key is missing, the default is `"Alt+Space"` (Option+Space): `IRe="Alt+Space"`, `dmo(){…return …IRe}`.
  - Gated by `legacyQuickEntryEnabled`.
- **Behaviour:**
  - The panel opens at the last saved position (`quickWindowPosition` in `config.json`) or centred on the primary display.
  - Losing focus dismisses it.
  - A submission creates a new chat, or sends to a chosen chat, and brings up the main window (`"[QuickEntry] Creating new chat (no chatId provided)"`).
  - If the main window is in full screen, the shortcut focuses it instead.
- Computer use temporarily registers `Escape` as a global shortcut to stop a run (`"[cu-esc] registered"`).

### 5.5 Deep links and protocol handlers (V)

- **Schemes:**
  - production `claude:`;
  - development `claude-dev:`;
  - other build variants `claude-nest:`, `claude-nest-beta:`, `claude-nest-dev:`, `claude-nest-prod:`.

  Registered with `app.setAsDefaultProtocolClient` (`Tri()`). Admins can turn deep links off (`authentication.disableDeepLinks`). Even then, `claude://login` and the claude.ai magic-link / SSO-callback paths still work.
- **Hosts** (`id` enum): `hotkey`, `login`, `claude.ai`, `preview`, `cowork`, `code`, `debug-handoff`, `sable-otter`, `simulator`. `preview`, `debug-handoff` and `simulator` are refused in this build ("only available in nest builds").
- **Examples:**
  - `claude://cowork/new?q=…&folder=…&file=…` opens `/task/new?...`;
  - `claude://cowork/shared-artifact?uuid=…`;
  - `claude://code/continue?session=…`;
  - `claude://claude.ai/<path>`, with paths from the `ad` enum: `magic-link`, `new`, `sso-callback`, `mcp-auth-callback`, `chat`, `project`, `settings`, `code`, `epitaxy`, `design`, `cowork`, `scheduled-task`, ….
- **Delivery:** links arrive through `open-url`, `second-instance`, `activate`, `open-file` and `continue-activity` (Handoff). https claude.ai "universal links" are handled too (`desktop_universal_link_received`).
- **Internal schemes:** `app:`, `cowork-artifact:`, `cowork-file:`, `claude-media:`, `claude-simulator:` and others are registered as privileged schemes for internal views (`Gyc`).

### 5.6 Auto-update (V)

- Uses Electron `autoUpdater` (Squirrel.Mac) with a JSON feed: `` `${mB()}/api/desktop/${process.platform}/${arch}/squirrel/update?…` `` and `setFeedURL({url:e,serverType:"json"})`.
- Arch is `universal`, `arm64` or `x64`, chosen by a probe. Channels are `stable` (reported as `production`), `latest` and `staggered`.
- It can wait for idle (`restartToUpdateWhenIdle`), hold during voice calls, and handle staged-update replacement and rollback.
- Admin policy keys: `autoUpdate.disabled`, `autoUpdate.dangerousMaxVersion`, `autoUpdate.viaUpdatesHost`.
- The update host is obfuscated (`Om=K("47a8751944ce")`), so the hostname could **not** be determined.

### 5.7 Single instance, login item, multi-window (V)

- **Single instance:** `index.pre.js` calls `app.requestSingleInstanceLock(...)`, coordinated with a `reset-app-data.lock`. A second launch fires `second-instance`, which activates the existing app (except for `--startup` / `--reopened-after-update`).
- **Login item:** `Startup.setStartupOnLoginEnabled` calls `app.setLoginItemSettings({openAtLogin:e,enabled:e,…,name:"Claude"})`. A login launch (`wasOpenedAtLogin`) starts the main window hidden (`born_hidden_reason:"os_login"`).
- **Multi-window:**
  - There is one main window (global `V`).
  - Additional windows: session pop-outs (window manager, with layout saved to `session-popouts.json`), one Code window, up to 10 Design windows, a "Second Claude window", artifact app windows, and the side window.
  - The Window menu has "Show Main Window".
  - Pop-outs close when the account changes (`for(let e of To)e.isDestroyed()||e.destroy()`).

---

## 6. Shell settings and config files (names only, from code)

All paths are relative to Electron `userData` (on macOS, I: `~/Library/Application Support/Claude/`).

| File | Holds | Evidence |
| --- | --- | --- |
| `claude_desktop_config.json` | user-editable settings. Top-level keys: `mcpServers`, `globalShortcut`, `claudeAiUrl` (dev only), `features`, `isHardwareAccelerationDisabled` (+ auto-disable flags), `chromiumFlags`, `isUsingBuiltInNodeForMcp`, `isDxtAutoUpdatesEnabled`, `dxtMaxTotalSizeMB`, `deploymentMode` (`1p`/`3p`), `hybridIdentity`, `coworkUserFilesPath`, …, `preferences` | ZL: `nGe=j({claudeAiUrl:…,globalShortcut:…,mcpServers:…,…,preferences:qs.optional()})`, `"There was an error reading or parsing claude_desktop_config.json"` |
| `claude_desktop_config.json` → `preferences` | shell preferences. Defaults include `menuBarEnabled:true`, `legacyQuickEntryEnabled:true`, `quickEntryShortcut:"double-tap-option"`, `quickEntryDictationShortcut:"off"`, `dictationShortcut:"default"`, `chromeExtensionEnabled:true`, `hardwareBuddyEnabled:false`, plus many Code/Cowork/preview keys | ZL: `var KAe={…menuBarEnabled:!0,legacyQuickEntryEnabled:!0,…quickEntryShortcut:"double-tap-option",…}` |
| `config.json` | internal app state (electron-store style, mode 0600; an unreadable file is moved aside as `.corrupt-<ts>`). Keys seen: `userThemeMode`, `quickWindowPosition`, `sidebarMaterialAsked`, `windowControlsTitleRowCenter`, `updaterStagedPayloadKind`, `modernInstallerRunOnStartup`, `earlyShellLook` (removed) | ZL: `…join(u.app.getPath("userData"),"config.json")`, `ko.get("userThemeMode")`, `ko.set("quickWindowPosition",r)` |
| `window-state.json` | main-window bounds and maximised/full-screen state | ZL: `var EDe="window-state.json"` |
| other saved-window-state files | `file:"code"`, `"design"`, `"own-page"` window-state stores (I: separate state files per window kind) | ZL / `index.chunk-DGfb2n5R.js` |
| `session-popouts.json` | pop-out layout to restore | file-name list |
| `developer_settings.json` | `allowDevTools` (Developer Mode) | ZL: `j({allowDevTools:k().optional()})`, `"developer_settings.json"` |
| `last-run-marks.json` | launch timing marks | ZL: `EB="last-run-marks.json"` |
| `/etc/claude-desktop/managed-settings.json`, MDM profile (plist), GPO registry | admin/managed policy (macOS uses the `plist` source) | ZL: `{plist:"MDM profile",registry:"GPO registry policy",etc_file:"/etc/claude-desktop/managed-settings.json"…}[ARe]` with `ARe="plist"` |
| logs | `main.log` (rotated `main1..4.log`), `mcp.log`, `swift.log`, `chrome-native-host.log`, … | file-name list |

The shell also knows Claude Code's files (`.claude.json`, `settings.json`, `settings.local.json`, `.mcp.json`) and many Cowork/plugin stores. Those are outside this note.

---

## 7. Not determined

- The update server hostname (obfuscated through `K("…")` hash lookups).
- The exact pixel layout of panes and views inside the main window. The page reports it at run time (`reportFrameLayout`) and it is not in the shell code.
- What `badge` and dock-badge values mean in practice (only API use was seen).
- Full behaviour of the native Swift Quick Entry overlay (it lives in the native `@ant/claude-swift` module, not in JS).
- Windows/Linux specifics were not studied (macOS only, as asked).
