# GitHub Copilot CLI: surface specification

This document specifies the surface of the **GitHub Copilot CLI** (`copilot`, npm `@github/copilot`) at **version 1.0.127** on macOS arm64 (first written for 1.0.117; updated by the [1.0.109 → 1.0.118](differentials/copilot-1.0.109-to-1.0.118.md) and [1.0.109 → 1.0.127](differentials/copilot-1.0.109-to-1.0.127.md) differentials). Statements dated 1.0.129 or 1.0.130 come from the [1.0.127 → 1.0.130-6](differentials/copilot-1.0.127-to-1.0.130-6.md) differential; everything else describes 1.0.127. It covers:

- the command line;
- the programmatic protocol;
- the agent runtime;
- the terminal UI;
- the tooling this repo uses to track changes between versions.

It is written for people who build on or alongside the Copilot CLI. Section 6 compares it with the Claude Code CLI documented in the rest of this repo.

This is independent analysis of observed behaviour, not a GitHub document. Everything was checked on 2026-11-30 (1.0.117), 2026-12-09 (1.0.118), 2026-12-16 (1.0.127) and 2026-12-23 (1.0.130-6):

- **Static reads** of the npm packages, verified against npm's integrity hashes.
- **Help text:** the binary was run only for `--help`, `--version` and `help <topic>`, hermetically.
- **One live handshake:** offline, with no sign-in, no prompt and no model call.

Each claim's evidence is in the research notes:

| Topic | Research note |
| --- | --- |
| Subcommands, flags, `-p` mode, permissions syntax, environment, config files, auth, models | [research/copilot/cli-surface.md](../research/copilot/cli-surface.md) |
| JSON-RPC transports and methods, session events, permission and tool callbacks, SDKs, ACP, comparison with Claude Code | [research/copilot/protocol.md](../research/copilot/protocol.md) |
| Built-in tools, agents, skills, plugins, extensions, MCP, instructions, hooks, sessions | [research/copilot/runtime.md](../research/copilot/runtime.md) |
| Terminal UI layout, timeline, working indicator, prompts, slash commands, keys, themes | [research/copilot/tui-layout.md](../research/copilot/tui-layout.md) |
| Channels, package layout, extraction and diff tooling, 1.0.116 → 1.0.117 | [research/copilot/versioning.md](../research/copilot/versioning.md) |
| 1.0.109 → 1.0.118, 1.0.118 → 1.0.127 and 1.0.127 → 1.0.130-6, by surface | `research/copilot/analysis-1.0.109-1.0.118-*.md`, `research/copilot/analysis-1.0.118-1.0.127-*.md`, `research/copilot/analysis-1.0.127-1.0.130-6-*.md` |

## Key caveats

- **The protocol is all experimental.** Every one of the 1,125 RPC methods is marked `experimental`, and 506 are `internal`. Expect breaking changes between releases (17 labelled breaking in 1.0.116 → 1.0.117; 87 in 1.0.118 → 1.0.127, including a second rewrite of the accounts API).
- **Most behaviour is native code.** The flag parser, help text, agent runtime, tools, MCP and sandbox are compiled Rust (`cli-native.node`, `runtime.node`). Tool parameters that are built at run time are therefore not fully known.
- **Event order is pieced together.** The order of events in a turn (section 3.4) comes from schemas and SDK code. No real model turn was recorded.

## 1. Packaging and versions

| Item | Specification |
| --- | --- |
| Install | `npm install -g @github/copilot`. The package is a 2 KB loader (`npm-loader.js`) that resolves `@github/copilot-<platform>-<arch>` and spawns it with inherited stdio, forwarding SIGINT, SIGTERM, SIGHUP and SIGQUIT |
| Platform binary | A Node 24 single-executable application (SEA). Its blob holds `sea-loader.js` and one asset, `copilot.tgz` (about 117 MB), which is the real app |
| First run | Unpacks the app to the package cache (macOS `~/Library/Caches/copilot/pkg/darwin-arm64/<version>/`, override with `COPILOT_PKG_CACHE_HOME` / `COPILOT_CACHE_HOME`) |
| App contents | `cli-main.js` (about 8 MB, mostly the terminal UI); `prebuilds/<platform>/cli-native.node` (23 MB: argument parser and help text); `prebuilds/<platform>/runtime.node` (149 MB: the agent runtime in Rust); JSON schemas; built-in agents, skills and plugins; ripgrep, tgrep; tree-sitter grammars for highlighting |
| Auto-update | A **newer version already in the cache can run instead of the binary you launched**. Pass `--no-auto-update` (or `COPILOT_AUTO_UPDATE=false`) for reproducible runs. It is off by default in CI |
| Channels (npm dist-tags) | On 2026-12-23: `latest` 1.0.129, `prerelease` 1.0.130-6, plus `unstable` builds; there is no `stable` tag. Releases come every few days; `changelog.json` ships inside the app |
| SDK | `@microsoft/copilot-sdk` **2.0.14** pairs with CLI 1.0.127 (`copilotCliVersion` 1.0.127, protocol 4); 2.0.N pairs with 1.0.(113+N), and prerelease 2.0.N-preview.K with 1.0.(113+N)-K. The CLI bundles the same SDK. `@github/copilot-sdk` (up to 1.0.34, CLI 1.0.112) is the older line on protocol 3, and its own version check refuses 1.0.113 and later. The SDK defaults to the in-process transport; `COPILOT_SDK_DEFAULT_CONNECTION=stdio` spawns a child instead |

## 2. Command line

### 2.1 Subcommands

| Command | Purpose |
| --- | --- |
| `copilot` | Interactive session (terminal UI) |
| `login [--device-code\|--web-flow\|--with-token] [--host]` | Sign in (browser loopback on desktops, device code on remote machines and CI) |
| `help [topic]` | 24 help topics: `acp`, `agents`, `billing`, `commands`, `config`, `environment`, `extensions`, `hooks`, `input`, `limits`, `logging`, `lsp`, `mcp`, `monitoring`, `network`, `parallel-work`, `permissions`, `providers`, `providers-env`, `providers-local`, `sandbox`, `sessions`, `skills`, `timeline` |
| `init` | Write `.github/copilot-instructions.md` |
| `config [key] [value] [--global\|--repo\|--local] [--list\|--json\|--rm]` | Read and write settings |
| `update [stable\|prerelease]`, `version` | Updates and version |
| `workflow run <name>` | Run a dynamic workflow (experimental) |
| `sessions import`, `memories import` | Import transcripts or memories |
| `plugin install\|uninstall\|update\|list\|enable\|disable\|marketplace …` | Plugins; the built-in marketplace is `awesome-copilot` |
| `mcp list\|get\|add\|remove\|enable\|disable` | MCP client config. There is **no** MCP-server mode |
| `skill list\|add\|remove\|enable\|disable`, `instruction list`, `lsp list` | Skills, instruction sources, language servers |
| `sandbox ca status\|rotate\|remove\|create\|trust` | Credential-proxy certificate authority |
| `completion bash\|zsh\|fish`, `app` | Shell completion; open the desktop app |

### 2.2 Root flags

`--help` lists 79 root flags (83 in 1.0.130-6), and the parser accepts about 44 more that are hidden. The main groups:

| Group | Flags |
| --- | --- |
| Run mode | `-p/--prompt <text>`, `-i/--interactive <prompt>`, `-s/--silent`, `--output-format text\|json`, `--stream on\|off`, `--attachment`, `--share`, `--usage-output-file`, `--fleet`; `--service-tier flex\|default` with `--service-tier-timeout` and `--service-tier-fallback` (1.0.130-6, prerelease; `-p` only) |
| Model | `--model <id\|auto>`, `--reasoning-effort none\|minimal\|low\|medium\|high\|xhigh\|max` (alias `--effort`), `--context default\|long_context`, `--agent`, `--mode interactive\|plan\|autopilot`, `--plan`, `--autopilot`, `--max-autopilot-continues`, `--max-ai-credits` |
| Sessions | `-r/--resume [id\|prefix\|name]`, `--continue`, `--session-id`, `-n/--name`, `--connect`, `-C <dir>`, `--resume-all` (1.0.130-6, prerelease) |
| Permissions | `--allow-tool`, `--deny-tool`, `--allow-all-tools`, `--allow-url`, `--deny-url`, `--allow-all-urls`, `--allow-all-paths`, `--add-dir`, `--allow-all` / `--yolo`, `--assisted-approval`, `--available-tools`, `--excluded-tools`, `--no-ask-user`, `--secret-env-vars`, `--sandbox` / `--no-sandbox` |
| MCP and plugins | `--additional-mcp-config <json\|@file>`, `--disable-mcp-server`, `--enable-mcp-server`, `--disable-builtin-mcps`, `--add-github-mcp-tool(set)`, `--plugin-dir`, `--no-custom-instructions` |
| Programmatic (hidden) | `--headless` / `--server`, `--stdio`, `--port`, `--host`, `--ui-server`, `--managed-server`, `--auth-token-env <var>`, `--no-auto-login`, `--session-idle-timeout`, `--new-session-id`. Plus `--acp` (public), and the experimental `--host-ahp`, `--ahp`, `--host-environment`, `--environment`, `--cloud` |
| Housekeeping | `--no-auto-update`, `--prefer-version`, `--log-dir`, `--log-level`, `--disable-client-telemetry`, `--config-dir` (deprecated, use `COPILOT_HOME`), `--print-debug-info` |

Two old flags fail with a message: `--environment-compute-id` and `--environment-host`. `--remote-export` and `--no-remote` did too in 1.0.117 and 1.0.118, but are accepted again from 1.0.120.

### 2.3 Non-interactive mode

- **Starting it.** `-p <text>`, or a prompt piped on stdin.
- **Output.** `--output-format json` writes JSONL to stdout. It has one line per persisted session event (a list of ephemeral and UI event types is filtered out) and ends with `{"type":"result","sessionId","exitCode","usage":{premiumRequests,totalApiDurationMs,sessionDurationMs,codeChanges}}`. Secret values are masked.
- **Exit codes.** `0` on success. `1` on an error, abort, blocked task, empty answer, or failed export or usage write. From 1.0.120 an empty answer after tool work first gets one summary prompt, and from 1.0.127 it no longer fails the run after successful tool use. From 1.0.129, a user `settings.json` that isn't a valid JSON object also exits `1`, with an error on stderr; `--headless` and `--acp` do the same before answering anything. On a signal: `129` (HUP), `130` (INT), `131` (QUIT), `143` (TERM).
- **Permissions.** Any request that would prompt is **denied** unless an allow rule, `--allow-all-tools` / `--yolo` or `--assisted-approval` covers it.
- **Untrusted folders.** Workspace MCP servers and repository hooks are skipped unless `--trust-folder` is given.
- **Memory.** Off unless `--enable-memory`.

### 2.4 Permission rules

- **Syntax.** Rules take the form `kind(argument)`:
  - `shell(git:*)`: `:*` matches the command and anything after it. Multi-command tools match their first subcommand, so `shell(gh pr)` covers `gh pr merge`.
  - `write(glob)` and `read(path)`: relative paths match trailing components, and `**` matches across directories.
  - `url(domain-or-url)`: defaults to `https://`, and accepts `*.domain`.
  - `memory`.
  - `<mcp-server>(tool)`.
- **Precedence.** **Deny beats every allow**, including `--yolo`. Organisation policy (`permissions.deny/ask/allow`, `disableBypassPermissionsMode`) also applies in allow-all mode.
- **Paths.** Access is limited to the working directory and temp unless `--add-dir` or `--allow-all-paths` is given.
- **Saved approvals.** They go to `~/.copilot/permissions-config.json` for each repository or directory. Session approvals survive a resume (1.0.117+). From 1.0.129 the file also holds folders saved with `/add-dir <dir> --save`, which grant file access to later sessions; `/remove-dir` revokes them.
- **Modes.** Permission modes are `manual` (default), `assisted` (an LLM safety reviewer) and `allow-all`. Agent modes, a separate axis, are `interactive`, `plan` and `autopilot`.

### 2.5 Configuration, environment and auth

- **Config files.** They live in `$COPILOT_HOME`, `~/.copilot` by default:
  - `settings.json` (a 220-entry settings catalog);
  - `config.json` (CLI-managed state, trusted folders, accounts);
  - `mcp-config.json`, `lsp-config.json`, `permissions-config.json`, `providers.json`;
  - `session-state/`, `logs/`.
- **Repository settings.** `.github/copilot/settings.json` and `settings.local.json`. Hooks are also read from `.claude/settings.json`.
- **Managed policy.** `/Library/Application Support/GitHubCopilot/managed-settings.json`, MDM, or the server.
- **Environment.** `help environment` documents 76 variables. Notable ones:
  - `COPILOT_HOME`, `COPILOT_MODEL`, `COPILOT_ALLOW_ALL`, `COPILOT_AUTO_UPDATE`, `COPILOT_OFFLINE`;
  - `COPILOT_PROVIDER_*` (bring your own model);
  - `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`, `COPILOT_SKILLS_DIRS`;
  - `COPILOT_BACKGROUND_COMPACTION_THRESHOLD`.

  The binary contains about 400 `COPILOT_*` names in all, many of them test or cloud-agent internals.
- **Auth precedence.** `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` > `GITHUB_TOKEN` > stored login (keychain, or plain text in `config.json`) > `gh auth token`. Classic `ghp_` tokens are not supported.
- **Models.** They come from a server catalog, and `copilot help config` lists 32 IDs in 1.0.117 and 1.0.118, 36 in 1.0.127, and 35 in 1.0.130-6 (five dropped, four added), so don't hard-code them. Selection order: `--model` > `COPILOT_MODEL` > the `model` setting.

## 3. Programmatic protocol

### 3.1 Transports

| Transport | How | Notes |
| --- | --- | --- |
| In-process (SDK default) | The SDK loads `runtime.node` with `koffi` and calls its C ABI (`copilot_runtime_host_start`, `…_connection_open/write/close`) | No child process |
| Spawned stdio | `copilot --headless --no-auto-update --stdio [--auth-token-env COPILOT_SDK_AUTH_TOKEN] [--no-auto-login] [--session-idle-timeout N]` | What a host in another language would use |
| TCP | `--headless --port N [--host H]`; shared secret `COPILOT_CONNECTION_TOKEN` | A non-loopback host requires the token |
| TUI plus server | `--ui-server` | The interactive UI that SDK clients can also drive |

- **Framing.** JSON-RPC 2.0 with **LSP-style `Content-Length` headers** on every transport. Nothing else is written to stdout.
- **One process, many sessions.** A single runtime hosts many sessions, and every event carries `sessionId`.

### 3.2 Handshake and shutdown

1. **`connect`** with `{supportedTaskKinds, token?, clientInfo?}` returns `{ok, protocolVersion, version, taskKinds}`. Live runs returned `{"ok":true,"protocolVersion":4,"version":"1.0.118","taskKinds":["agent","shell","client"]}` (protocol 3 on 1.0.112 and earlier; the same reply from 1.0.127). Older runtimes are reached with `ping` instead.
2. **Version check.** The SDK refuses a server outside its `[MIN, MAX]` protocol range (2.0.4 accepts only 4).
3. **Unknown methods** return `-32601 "Unhandled method <name>"`.
4. **Shutdown.** Send `session.detach` for each session, then `runtime.shutdown`, then close stdin. A live run exited with code 0. The SDK kills the process after 10 s.

### 3.3 Methods

`schemas/api.schema.json` ships in the package and lists 1,125 methods in four blocks (1.0.127):

| Block | Direction | Count |
| --- | --- | --- |
| `server` | client → CLI, process-wide (auth, models, MCP config, plugins, skills, session store, settings) | 534 |
| `session` | client → CLI, per session (`session.<area>.<verb>`) | 513 |
| `clientSession` | CLI → client, per session (file system, canvas, workflow, provider tokens) | 30 |
| `clientGlobal` | CLI → client, connection-wide (hooks, proxy auth, token providers, install confirmation) | 48 |

**Core methods outside the schema** (hand-written in the SDK):

- `session.create` and `session.resume`. These take the whole session config: tools, permission and hook flags, system message, agents, MCP servers, streaming and execution limits.
- `session.detach`, `session.getMessages`.
- The notifications `session.event` and `session.lifecycle`.
- The CLI → client requests `userInput.request`, `exitPlanMode.request`, `autoModeSwitch.request`, `shellAuthentication.request` and `systemMessage.transform`.

**Everyday methods:**

| Area | Methods |
| --- | --- |
| Send and queue | `session.send {prompt, attachments, mode: enqueue\|immediate, maxToolTurns?}` → `{messageId}`; `session.queue.*` |
| Interrupt | `session.abort {reason}`, `session.interruptMainTurn {flushQueued}` |
| Modes and models | `session.mode.set`, `session.permissions.setMode`, `session.model.switchTo`, `models.list` |
| History | `session.history.compact`, `session.history.rewind {eventId, mode: conversation\|conversation-and-files}`, `session.eventLog.read` |

### 3.4 Session events

There are **191 typed events** (`schemas/session-events.schema.json`), delivered as `session.event` notifications.

- **Envelope.** Each event is `{id, timestamp, parentId, ephemeral?, agentId?, checkpoint?, occurredAt?, type, data}`. `occurredAt` is new in 1.0.116 or earlier. By then `parentToolCallId` was removed from seven events (use `agentId`); it remains on `assistant.turn_start` / `turn_end`, `model.call_start` / `call_failure` and `hook.start` / `end`.
- **Linking.** `parentId` links each event to the one before it, forming a chain.
- **Ephemeral events.** 101 types are never written to disk.
- **No content blocks.** The model is flat events, not Messages-API content blocks.

The likely order of events in a turn (pieced together, not recorded):

```
user.message
assistant.turn_start            ┐ one per model/tool iteration
  assistant.intent              │
  assistant.message_delta …     │ deltas only with events.streaming
  assistant.reasoning_delta …   │
  assistant.message {content, toolRequests[]}
  assistant.usage               │
  tool.execution_start          │
    permission.requested → permission.completed     (only when approval is needed)
    external_tool.requested → external_tool.completed (host-defined tools)
  tool.execution_complete       │
assistant.turn_end              ┘
assistant.idle                  foreground work settled
session.idle                    whole session quiet   (or session.error / abort)
```

### 3.5 Permissions, host tools, questions, hooks

- **Approvals.** The CLI emits the **event** `permission.requested`. It has 13 request kinds (`shell`, `write`, `read`, `mcp`, `url`, `memory`, `custom-tool`, `hook`, `extension-*`, `workflow`) and a UI-ready `promptRequest`. The host answers with the **method** `session.permissions.handlePendingPermissionRequest {requestId, result: {kind}}`. There are 16 result kinds, such as `approve-once`, `approve-for-session`, `approve-for-location`, `reject` and `user-not-available`. Then `permission.completed` closes the prompt.
- **Approving without a person** (1.0.130-6, prerelease). The event can carry `approvalPolicy {hostAutoApprovalAllowed, canAcceptAssistedApproval}`. Apply your own auto-approval only when `hostAutoApprovalAllowed` is true. When `canAcceptAssistedApproval` is true you may accept the CLI's recommendation. When both are false, ask a person. If the field is missing, auto-approve only when neither `managedApprovalRequired` nor `requestSandboxBypass` is set; the SDK does the same.
- **Host tools** are first-class:
  1. The host declares them in `session.create.tools.definitions`, with a JSON Schema and `hasHandler`.
  2. The CLI emits `external_tool.requested`.
  3. The host answers with `session.tools.handlePendingToolCall {requestId, result}`.
- **Questions.** Direct requests `userInput.request` and `exitPlanMode.request`, plus the event `elicitation.requested`.
- **Hooks.** With `hooks.hasHandlers`, the CLI calls `hooks.invoke {hookType, input}` for 12 hook types. Separately, file hooks accept Claude Code's event names and read `.claude/settings.json`.

### 3.6 Other modes

| Mode | Flag | What it is |
| --- | --- | --- |
| ACP | `--acp` (stdio, or `--port` on loopback) | The Agent Client Protocol for editors. Newline-delimited JSON-RPC, protocol version 1; a live `initialize` confirmed `loadSession`, image prompts and an auth method `copilot-login`. GitHub extensions add opt-in runtime events |
| AHP (experimental) | `--host-ahp`, `--ahp <ws-url>` | Agent Host Protocol over WebSocket |
| One-shot JSONL | `-p … --output-format json` | Output only (section 2.3) |

## 4. Agent runtime

- **Built-in tools** (about 60):
  - shell: `bash` / `powershell`, with `read_`, `write_`, `stop_` and `list_` companions;
  - files: `view`, `create`, `edit`, `str_replace_editor`, `apply_patch`, `glob`, `grep` / `rg`, `lsp`;
  - web: `web_fetch`, `web_search`, GitHub code search;
  - subagents: `task`, `read_agent`, `write_agent`, `list_agents`, `stop_agent`;
  - interaction: `skill`, `ask_user`, `exit_plan_mode`, `task_complete`, `update_todo`;
  - memory and context: `store_memory`, `context_board`, `session_history`, `new_context`;
  - canvases, workflows (`run_dynamic_workflow`), `run_program` (JavaScript that calls other tools), and peer sessions.

  Which editing and search tools a given model sees varies with the model and with feature flags.
- **Agents.**
  - Six YAML agents ship in 1.0.127: `explore`, `research`, `rubber-duck`, `code-review`, `security-review`, `rem-agent`. The `task` agent was removed in 1.0.127; build and test runs use the `execution_subagent` tool.
  - There is also a fixed `general-purpose` agent and background "sidekick" agents.
  - Custom agents are `<name>.agent.md` files with frontmatter, in `.github/agents/`, `~/.copilot/agents/` or `.claude/agents/`.
- **Skills.**
  - Four built-in skills.
  - Discovery order: `.github/skills/`, then `.agents/skills/`, then `.claude/skills/`, then personal `~/.copilot/skills/` and `~/.agents/skills/`. The first name found wins. From 1.0.129, trusted workspaces also load `.copilot/skills/`; its place in the order is not documented.
  - Each skill is a `SKILL.md` with frontmatter (`name`, `description`, `allowed-tools`, `user-invocable`, …) and is also a `/<name>` command.
- **Plugins and extensions.**
  - Plugins use `plugin.json`, which can also sit at `.claude-plugin/plugin.json`. The marketplace is `awesome-copilot`.
  - Shipped plugins:
    - `computer-use`: macOS, exposes the MCP tools `exec_js` and `exec_js_reset`;
    - `browser-use`: Chrome or Edge, through a browser extension;
    - `autoimprove`.
  - Extensions are Node processes that join the session through `@microsoft/copilot-sdk/extension` (experimental). A lazy `extension.json` declares tools, canvases and commands.
- **MCP.**
  - Config files: `~/.copilot/mcp-config.json`, `.mcp.json`, `.github/mcp.json` and `--additional-mcp-config`. `.vscode/mcp.json` is not read. From 1.0.129, trusted workspaces also load `.copilot/mcp-config.json`.
  - Transports: stdio, HTTP and SSE.
  - A per-server `tools` filter limits what each server exposes.
  - The built-in `github-mcp-server` starts read-only.
- **Instructions.** The CLI reads `CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.claude/rules/**`, `.github/instructions/**/*.instructions.md` and `.github/copilot-instructions.md`, plus personal files in `~/.copilot/`. Nested `AGENTS.md` files are listed for the model to open, not inlined.
- **Hooks.** 15 events. File hooks use `{"version":1,"hooks":{…}}`, and a `preToolUse` hook can return `permissionDecision: deny|ask`. MCP tools appear as `<server>-<tool>` in `preToolUse`, `permissionRequest` and `postToolUse`, and as `<server>/<tool>` in `preMcpToolCall`. Before 1.0.130-0, `permissionRequest` used `<server>/<tool>` too.
- **Sessions.**
  - Stored in `~/.copilot/session-state/<id>/`: `events.jsonl`, `workspace.yaml`, `plan.md`, `session.db`, `checkpoints/`, `files/`.
  - Commands: `/resume`, `/fork`, `/rewind` (conversation only, or conversation and files), `/compact`.
  - Background compaction starts at 80% of the context window.
- **Sandbox.** An OS sandbox (Seatbelt on macOS, bubblewrap on Linux), **off by default**. It masks credentials through a local proxy, and repository settings files are read-only inside it (1.0.117+).

## 5. Terminal UI

```
 Current   Sessions   Issues   Pull requests   Gists                    ← tab bar (optional)
╭───────────────────────────────────────────────────────────────╮
│  mascot   Copilot v1.0.117 uses AI. │ Getting started …       │      ← header card (scrolls away)
╰───────────────────────────────────────────────────────────────╯
❯ Fix the token refresh bug                                13:25 ┃    ← prompt, mode colour
❯ Thought for 3s                                                 ┃    ← reasoning (ctrl+t)
TS Read src/auth/session.ts 73 lines                             ┃    ← tool rows, collapsed
$ Shell Run the test suite 128 lines                             ┃
  └ pnpm test                                                    ┃
● Refreshed the token flow and added a regression test.          ┃    ← reply (markdown)
~/project [⎇ branch] [#1234] +128 -42    5 ✗ 2 • 10 ✓ · YOLO           ← project row
┃ Summarize the changes                                                ← composer
◉ Working  esc interrupt · ctrl+q enqueue      Agent · model · medium · (42%)   ← hints row
```

- **Rendering.** React with Copilot's own Ink-style renderer, always on the alternate screen. Mouse tracking is on by default (wheel, select, click to expand). It also uses kitty keyboard, OSC 8 links, OSC 52 clipboard and OSC 9;4 progress.
- **Timeline rows.** Status glyphs: `○` running, `●` done, `✗` failed, `!` rejected, `$` shell, `/` search. Read and edit rows carry a two-letter file-type badge, and sub-items hang off `└`.
  - `ctrl+o` cycles collapsed → groups → details.
  - `ctrl+t` toggles reasoning ("Thinking…" becomes "Thought for Ns").
- **Working indicator.**
  - **Glyph:** pulses `● ◉ ◎ ○ ◎ ◉` every 90 ms.
  - **Label:** "Working" or the model's current intent, with a shimmering colour.
  - **After 15 s of quiet:** "Waiting for model response · 12s" or "Running <tool>".
  - **Context use:** shown as `(NN%)` on the right of the hints row.
- **Permission prompts.**
  - **Placement:** they replace the composer, in a rounded dialog box.
  - **Choices:** "Yes", "Yes, and don't ask again for X in this repo/directory", "Yes, and approve … for this session", and "No, and tell Copilot what to do differently".
  - **Variants:** shell, file, MCP, URL, memory, sandbox bypass, extension, folder trust and plan exit.
- **Modes.** shift+tab cycles interactive → plan → autopilot. `!` runs a shell command, and `&` sends the prompt to GitHub (`/delegate`).
- **Look and accessibility.** Themes: default, github (the default), dim, high-contrast and colorblind. Screen-reader mode stops animation and uses words instead of symbols. The footer has 15 items you can toggle with `/statusline`.
- **`webview/`.** Used only for extension canvas windows.

## 6. Compared with Claude Code

| | Claude Code CLI 2.1.x | Copilot CLI 1.0.127 |
| --- | --- | --- |
| Packaging | Native binary from npm platform packages | Node SEA from npm platform packages, unpacked to a cache. A newer cached version can run instead of the one launched |
| Programmatic launch | `claude --input-format stream-json --output-format stream-json --verbose …`, one process per session | `copilot --headless --stdio …`, or in-process through the C ABI, or TCP. One process hosts many sessions |
| Framing | Newline-delimited JSON | JSON-RPC 2.0 with `Content-Length` headers (ACP mode uses newline-delimited JSON) |
| Handshake | `initialize` control request; features detected from the response | `connect` → integer `protocolVersion`; the SDK refuses a mismatch |
| Message model | Messages-API shapes: content blocks, `stream_event` deltas, `result` at turn end | 191 flat typed events, `*_delta` events, `assistant.idle` / `session.idle` at turn end |
| Approvals | `can_use_tool` control request; reply on the same `request_id` | `permission.requested` event; reply with a separate RPC call |
| Host tools | In-process SDK MCP servers | First-class `tools.definitions` + `external_tool.requested` |
| Modes | One axis: `default`, `acceptEdits`, `plan`, `bypassPermissions`, `dontAsk`, `auto` | Two axes: permission `manual`, `assisted`, `allow-all`; agent `interactive`, `plan`, `autopilot` |
| Resume | Respawn with `--resume` / `--fork-session` | In-protocol: `session.resume`, `sessions.fork`, `session.history.rewind` |
| Published schema | None; SDK `.d.ts` only | JSON Schemas ship in the package, but everything is `experimental` |
| Non-interactive JSON | `-p --output-format stream-json` or `json` | `-p --output-format json` (JSONL plus a `result` line) |
| Permission rules | `Bash(cmd:*)`, `Edit(path)`, `WebFetch(domain:…)` | `shell(cmd:*)`, `write(glob)`, `url(domain)`; deny beats `--yolo` |

**Copilot reads Claude Code's files on purpose:**

- `CLAUDE.md`, `.claude/CLAUDE.md`, `.claude/rules/**`;
- `.claude/agents/`, `.claude/skills/`, `.claude/commands/*.md`;
- hooks in `.claude/settings.json`, with Claude event names and snake_case fields;
- `.claude-plugin/plugin.json`.

It does **not** read the personal `~/.claude/skills` or `~/.claude/agents`. A repository set up for Claude Code mostly works unchanged.

## 7. Tracking versions

The tooling lives in `tools/`. A run never executes anything but the help commands:

| Step | Command |
| --- | --- |
| Fetch and verify | `npm pack @github/copilot@V` and `@github/copilot-darwin-arm64@V`; compare `integrity` with `npm view … dist.integrity` |
| Unpack the binary | `python3 -I tools/extract-copilot-sea.py <binary> reference/copilot-V/` (parses Mach-O and ELF itself; writes only inside the output folder) |
| Save help pages | `tools/collect-copilot-help.sh <binary> <dir>`: all 76 pages, hermetic (empty environment, throwaway HOME, auto-update off, offline, 20 s limit) |
| Build the manifest | `python3 -I tools/extract-copilot.py reference/copilot-V/app/package --sea-blob … --help-dir <dir> [--sdk …] > verification/manifests/copilot-V.json` |
| Diff | `python3 -I tools/diff-manifest.py manifests/copilot-A.json manifests/copilot-B.json [--json]` |
| Changelog | `python3 -I tools/extract-copilot-changelog.py …/changelog.json A B --diff diff.json` |

The manifest has 20 sections, including:

- the CLI surface: `cliFlags`, `helpFlags`, `helpSubcommands`, `slashCommands`, `envVars`, `configKeys`, `helpTopics`;
- the protocol: `rpcMethods`, `sessionEvents`, `schemaTypes`, `schemaEnums`, `sdkExports`;
- the runtime: `builtinTools`, `nativeToolSchemas`, `builtinAgents`, `builtinSkills`, `plugins`.

Always pass `--help-dir`. The `config` help page is generated at run time, so only the real output lists every setting.

**1.0.116 → 1.0.117** ([diff](../verification/diff-copilot-1.0.116-1.0.117.md)): 270 changes, of which 170 additive, 83 neutral and 17 breaking. All 17 breaking changes are `experimental` RPC methods or the SDK exports that mirror them.

- **New RPC methods.** 36, including `sessions.findByName`, `skills.load`, `host.transports.*` and `agents.validateSpawn*`. One method was removed.
- **Accounts API rework.** `session.accounts.login.list` was removed, and `selectionId` became `accountId`.
- **Tool-turn budget.** `maxToolTurns` was added on `session.send`, and `toolTurnBudget` on `assistant.turn_start`. The changelog doesn't mention it.
- **Extensions.** A new permission kind `extension-launch`: extensions now need launch approval.
- **Help text.**
  - the new setting `sandbox.userPolicy.network.extraCaCertificates`;
  - session approvals now survive a resume;
  - repository settings files, including `.claude/settings.json`, are read-only inside the sandbox.
- **Unchanged.** No flags or subcommands were added or removed.
- **Changelog coverage.** The changelog explains only 9 of the 270 changes.

**1.0.109 → 1.0.118** ([differential spec](differentials/copilot-1.0.109-to-1.0.118.md), [diff](../verification/diff-copilot-1.0.109-1.0.118.md)): 2,244 changes, of which 1,197 additive, 960 neutral and 87 labelled breaking. Ready, with two required changes:

- protocol 3 → 4 and the SDK move from `@github/copilot-sdk` to `@microsoft/copilot-sdk`;
- `session.create` / `session.resume` regrouped from flat keys into named groups.

Also: `tool.execution_partial_result` removed and `parentToolCallId` dropped from seven events; `copilot -p` exits 1 on an empty answer; `extensions.mode` became `extensions.enabled`. The 1.0.117 → 1.0.118 step alone has [151 changes](../verification/diff-copilot-1.0.117-1.0.118.md).

**1.0.109 → 1.0.127** ([differential spec](differentials/copilot-1.0.109-to-1.0.127.md), [diff](../verification/diff-copilot-1.0.109-1.0.127.md)): 2,950 changes (1,465 additive, 1,358 neutral, 127 labelled breaking); the 1.0.118 → 1.0.127 step alone has [960](../verification/diff-copilot-1.0.118-1.0.127.md). Ready, with three required changes: the protocol-4 SDK, the grouped `session.create`, and the accounts API rewritten again in 1.0.127 (`account.list`, `account.authenticate.*`, `session.account.*`). The `task` agent was removed. ACP clients that name themselves now count as automation.

In 1.0.127 the slash-command catalogue moved into native code, so the extractor no longer sees slash commands; read those diff entries as artifacts. The new `schemas/runtime-contracts.schema.json` is not read by the extractor yet.

**1.0.127 → 1.0.130-6** ([differential spec](differentials/copilot-1.0.127-to-1.0.130-6.md), [diff](../verification/diff-copilot-1.0.127-1.0.130-6.md)): a prerelease, so the baseline stays at 1.0.127. 579 changes (189 additive, 341 neutral, 49 labelled breaking, of which 36 are the quota rework). Ready, with two things to check:

- a malformed user `settings.json` now stops headless, ACP and `-p` runs with exit 1 before any reply (1.0.129);
- `permissionRequest` hooks see MCP tools as `server-tool` instead of `server/tool` (1.0.130-0).

The protocol stays at 4, with 1,136 methods (513 internal) and 195 events. `session.quota.*` and `session.quota_observation` were removed in favour of `session.account.getQuota` and `quota` on `assistant.usage`; this spec never used them. `session.create` and `session.resume` only gained optional keys.

## 8. Open questions

- **Event order.** The real order of events in a turn is unrecorded. A free recording looks possible by pointing `COPILOT_PROVIDER_BASE_URL` at a local OpenAI-compatible mock, like this repo's `verification/mock-api.mjs`.
- **Which tools each model sees.** For example `edit` versus `str_replace_editor` versus `apply_patch`. Some tool parameters (`bash`, `task`, `sql`) are built at run time.
- **Missing response schemas.** The responses of `session.create` / `session.resume` are not in any schema.
- **Precedence and storage.** The precedence between instruction files, the on-disk format of `permissions-config.json`, and where the TCP connection token is checked.
- **Platforms.** Only macOS arm64 was studied.
