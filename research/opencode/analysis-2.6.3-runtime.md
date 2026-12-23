# OpenCode 2.6.3: tools, agents, plugins and terminal UI

> **Note added by the lead after verification.** The tool list was confirmed at run time: a non-GPT model was offered 12 tools (`verification/runs/opencode-2.6.3/server/model-tools.json`), and shell ran with no permission request under the default rules (`server/steer`).

1. 50 registered built-in tools plus `execute` (Code Mode), and 44 more from the bundled browser plugin. With flags off, a model sees about 12 names: 11 direct tools (10 for GPT-5+) plus `execute`. MCP and OpenCode-management tools appear as nested calls inside `execute`.
2. Seven built-in agents: `build`, `plan`, `general`, `explore`, and hidden `compaction`, `title`, `summary`. The default posture allows everything except reading `.env` files, and there is no OS sandbox.
3. An HTTP client can supply its own tools: `GET /api/experimental/client-mcp` upgrades to a WebSocket over which the client hosts an MCP server (experimental). `/api/rpc` cannot do this.
4. Subagents always run in the background as child sessions. Results return as synthetic messages, so a UI needs job, child-session, goal and queued-prompt indicators.
5. The terminal UI (TUI) groups tool activity by default (verbosity `low`), uses left-border blocks, and replaces the prompt area with permission and form prompts.

**Method.** Static source reading only; nothing was run. **[V]** = Verified (read in source), **[I]** = Inferred. A tag on a table covers every row unless a row says otherwise.
**Path prefixes** (relative to SRC): `C/` = `packages/core/src/`, `CT/` = `packages/core/src/tool/plugin/`, `S/` = `packages/schema/src/`, `P/` = `packages/protocol/src/`, `T/` = `packages/tui/src/`, `TS` = `packages/tui/src/routes/session/index.tsx`.

## 1. Built-in tools

**Count [V].** `editor.add(` / `draft.add(` occurs 52 times in `CT/*.ts`. Two are not tools: `CT/automation.ts:183` (the `/automation` command) and `CT/codemode-agents.ts:864` (a skill). That leaves 50: 12 direct, 5 direct but flag-gated, 33 Code Mode-only. `execute` is added separately (`C/tool.ts:952` "reserved for CodeMode"). The browser plugin adds 44 (`packages/plugin-browser/src/rpc.ts:292` `Operations = [`).

**Result contract [V].** `output` (Code Mode only), `content` (what the model sees), `metadata` (compact JSON for the UI) (`specs/v2/tools.md`). Large content is cut at `MAX_LINES = 2_000` / `MAX_BYTES = 50 * 1024` (`C/tool-output.ts:13-14`); metadata then gains `truncated` and `outputPath` (`:99`, `:150`).

**Names [V].** Effective name is `<namespace>_<tool>`, with namespace dots turned into `_` (`C/tool/runtime.ts:405` `effectiveName`). Inside `execute` the path is dotted (`tools.opencode.session.rename`). `codemode` defaults to on (`:410` `!== false`).

### Direct tools, flags off [V]

| Tool (file) | Input (`?` = optional) | Metadata for the UI | Permission action | Offered when |
|---|---|---|---|---|
| `read` (`CT/read.ts:18`) | path, offset?, limit? | `truncated`; TUI also reads `loaded` | `read`, `external_directory` | always |
| `glob` (`CT/glob.ts:109`) | pattern, path?, hidden?, limit? | `{count, truncated}` | `glob` | not `full_codemode` |
| `grep` (`CT/grep.ts:160`) | pattern, path?, include?, literal?, caseSensitive?, limit? | `{matches, truncated}` | `grep` | not `full_codemode` |
| `edit` (`CT/edit.ts:385`) | path, oldString, newString, replaceAll? | `{files:[diff]}` | `edit` | non-GPT-5+ |
| `write` (`CT/write.ts:15`) | path, content | none; text "Wrote/Created file successfully" | `edit` | non-GPT-5+ |
| `patch` (`CT/patch.ts:20`, `:294`) | patchText (also freeform grammar) | `{files:[diff…]}` | `edit` | GPT-5+ |
| `shell` (`CT/shell.ts:35`, `:198-203`) | command, workdir?, timeout?, background? | `{status, truncated, exit?, signal?, timeout?, killed?, shellID?, pid?}` | `shell` per parsed subcommand, `external_directory` | always |
| `question` (`CT/question.ts:110`) | questions[]{question, header, options[]{label, description}, multiple?} | `{answers: string[][]}` | `question` | denied for `general` |
| `skill` (`CT/skill.ts:65`) | id | `{name, directory}` | `skill` | always |
| `subagent` (`CT/subagent.ts:217`) | agent, description, prompt, model?, sessionID? | `{sessionID, status:"running"}` | `subagent` | within depth limit |
| `webfetch` (`CT/webfetch.ts:186`) | url, format?, timeout? | `{contentType}` | `webfetch` | not `full_codemode` |
| `websearch` (`CT/websearch.ts:175`) | query | `{provider}` | `websearch` | search available for the model |
| `execute` (`C/codemode/tool.ts:57-71`) | code (+ timeout?, background? under `full_codemode`) | `{toolCalls:[{tool, status, input?, metadata?}], error?, files?}` | `execute` | not denied |

- **Diff entry:** `{file, patch, additions, deletions, status: added|deleted|modified}` (`S/file-diff.ts`, `FileDiff.Info`) [V].
- **Model switch:** "GPT-5+ edits with patch; every other model edits with edit and write" (`C/tool/model-policy.ts:20`). The test is an id containing `gpt-` but not `oss` or `gpt-4` [V].
- **Shell timeout:** default 120000 ms, max 600000 (`CT/shell.ts:36-37`). A timeout moves the command to the background rather than killing it. Progress updates carry `{shellID}` [V].
- **First web search** asks through a form with metadata `kind: "websearch.provider"` (`CT/websearch.ts:87`), not a permission prompt [V].

### Direct but flag-gated [V]

| Tool | Input / metadata | Flag |
|---|---|---|
| `todowrite` (`CT/todo.ts:71`) | todos[]{content, status} / `{todos}` | `todo` |
| `request_secret` (`CT/env-secret.ts:97`) | name, reason?, scope? / `{name, scope, status}` | `env_secrets` |
| `wait` (`CT/wait.ts:133`) | none | `full_codemode` + `codemode_wait`, without `subagent_join` |
| `cancel` (`CT/cancel.ts:95`) | ids[] | `full_codemode` |
| `structured_output` (`C/codemode/agents.ts:26`) | schema supplied by the script | `codemode_agents`; script-spawned children only |

Flags are off in release builds and on for `local` / `dev` channels (`C/flag/resolve.ts:22`). `todo`, `codemode_wait` and `env_secrets` are opt-in everywhere (`S/config/flag.ts:69`). **A release build therefore has no todo tool by default.** Clients can read UI-relevant flags at `GET /api/experimental/flag` (`:67`) [V].

### Code Mode-only [V]

| Path inside `execute` | Condition |
|---|---|
| `automation.{create, update, list, pause, resume, delete}` (`CT/automation.ts:96-165`) | config `automations` not false |
| `opencode.session.{rename, interrupt}`, `opencode.models` (`CT/opencode.ts:126`, `:248`; `CT/session-interrupt.ts:33`) | always |
| `opencode.session.move`, `opencode.worktree_{create, list, remove}` (`CT/opencode.ts:149-217`) | `environment.local` only |
| `opencode.session.{create, prompt}` (`CT/cross-session.ts:90`, `:130`) | `environment.local` only |
| `opencode.session.{search, read}` (`CT/session-search.ts:63`, `:76`) | flag `sqlite_fts` |
| `opencode.{list_mcp_events, list_mcp_resources, read_mcp_resource}` | always |
| `opencode.artifact_{create, read, update, delete}` (`CT/artifact.ts:204-285`) | flag `artifacts`; `artifact_publish` needs a rule naming it (`C/permission/policy.ts:62`) |
| `machine.{list, copy, move, forward, unforward}`, `cd` | flag `machines` |
| `classify`, `generate_image`, `generate_video` | a suitable model exists (`CT/image-generate.ts`, "Registered only while an image model is available"); media runs as jobs, metadata `{path, model, jobID}` |
| `browser.*` (44: `browser.tabs.open`, `browser.click`, `browser.screenshot`, `browser.network.list`…) | permission action `browser` (`packages/plugin-browser/src/tools.ts:216`); drives the desktop app's browser |

### How Code Mode changes the transcript [V]

- **Default:** file, search and shell tools are top-level parts. MCP and `opencode.*` calls exist only in `metadata.toolCalls` of an `execute` part.
- **`full_codemode`:** read, edit, write, patch, shell and websearch move inside `execute` too, and glob/grep/webfetch are hidden (`C/tool/model-policy.ts:3`). Changed files are then in `metadata.files`.
- **`execute` denied:** Code Mode tools become direct tools with `_` names (`C/tool.ts` "expose them as direct tools instead"). A renderer must accept both `opencode_session_rename` and `opencode.session.rename`.
- `execute` is a restricted interpreter with no direct filesystem, process or network access (`packages/codemode/README.md`).

## 2. Agents

| Agent | Mode | Purpose and permission differences [V] |
|---|---|---|
| `build` | primary, default | General work; question allowed (`C/plugin/agent.ts:63-68`) |
| `plan` | primary | Edit denied except the plan folder under `~/.opencode/plan/` (`C/plugin/plan.ts:28-36`). No exit-plan tool; the user switches agent |
| `general` | subagent | question denied (`C/plugin/agent.ts:70-76`) |
| `explore` | subagent | Read-only by prompt: denies `*`, then allows shell, grep, glob, webfetch, websearch, read, external_directory; no nested subagents (`:78-101`) |
| `compaction`, `title`, `summary` | primary, hidden | Internal; title and summary deny all tools (`:104-118`) |

- **`explore` can still run shell commands,** so a UI should not label it "cannot modify files" [I, from the rules above].
- **Model:** none is pinned; the order is `override ?? agent.model ?? inherited` (`CT/subagent.ts:159`) [V].
- **Base rules for every agent:** allow `*`; ask for reads of `*.env` and `*.env.*`; allow `*.env.example` (`S/agent.ts:55-60`) [V].
- **Custom agents:** `{agent,agents}/**/*.md`, plus `{mode,modes}/*.md` (forced primary), in config directories (`C/config/plugin/agent.ts:22-24`), or `agents` in the config. The body is the system prompt. Frontmatter: `name, variant, model, request, system, description, mode, hidden, color, steps, disabled, permissions` (`S/config/agent.ts:12-27`). `default_agent` picks the default (`C/config/plugin/agent.ts:68`) [V].

## 3. Skills, commands, instructions, Claude compatibility

**Skills [V].** `SKILL.md` or root-level `*.md` (`C/skill-scan.ts:7`, `:29-36`) from `<config>/skill` and `/skills` (`C/config/plugin/skill.ts:125-126`), config `skills` paths or URLs (`:128-138`), and `skills/` under `.claude` and `.agents`, both in the home directory and in ancestor project directories (`:233-277`). Built in: `opencode`, `report`. MCP servers can supply skills (`C/plugin/mcp-skill.ts`).

**Server commands [V].** `/init` and `/review` (`C/plugin/command.ts:31-32`), `/goal` (`C/plugin/goal.ts:418`), `/automation` (`CT/automation.ts:183`), and MCP prompts as `/<server>:<prompt>` (`C/plugin/command.ts:113-114`). The listing returns only name and description (`S/command.ts:10-13`), so argument hints are unavailable to a UI.

**Command files [V].** `{command,commands}/**/*.md` (`C/config/plugin/command.ts:125`); frontmatter `description, agent, model, subagent, subtask` (deprecated) (`S/config/command.ts:7-13`).
- `$ARGUMENTS` and `$1…$n` are substituted (`C/config/plugin/command.ts:222-223`); the last numbered placeholder takes the rest. With no placeholder, arguments are appended (`:190`).
- `` !`cmd` `` runs a shell command (`:193-207`). It calls the process runner directly, and I saw no permission check in that function.

**Instructions [V].** `AGENTS.md`, with "CLAUDE.md stands in for AGENTS.md in a directory that has none" (`C/instruction-discovery.ts:127-129`), and `~/.claude/CLAUDE.md` when there is no global `AGENTS.md` (`:43`). Nested files load lazily after a `read`.

**Claude Code compatibility is limited to skills and CLAUDE.md.** A search for `.claude` found no reader for its agents, commands, hooks or settings [V, by search].

**`claude-agent` provider [V]** (`C/plugin/provider/claude-agent/`)
- Uses `@anthropic-ai/claude-agent-sdk` to drive the locally installed `claude`. It is a model provider: OpenCode keeps its own loop.
- Claude's own tools, settings and hooks are off: `tools: []`, `settingSources: []`, `disableAllHooks`, `permissionMode: "dontAsk"`, `allowedTools: ["mcp__opencode__*"]` (`claude/query-options.ts:98-106`). OpenCode tools reach it as an MCP server with prefix `mcp__opencode__` (`tools/names.ts:6`).
- **For a host:** tool names and permission requests should be the ordinary OpenCode ones [I]. If `claude` is missing, the integration reports `needs_auth` and says to install it and run `claude auth login` (`integration.ts`). Subscription use shows no cost (`provider.ts:164`), so a cost display must tolerate its absence.
- **Scratchpad:** `CHANGELOG.md:20` says sessions no longer write to Claude Code's scratchpad under `/var/tmp`. The source comment explains that Claude Code turns the scratchpad off only for `sdk-*` entrypoints and that OpenCode's `CLAUDE_CODE_ENTRYPOINT: "opencode"` turned it back on (`query-options.ts:29-30`). The variable set next is `CLAUDE_CODE_DISABLE_ARTIFACT: "1"` (`:32`); that this is what disables the scratchpad is [I]. No host action is needed [I].

## 4. Plugins and host-supplied tools

- **Hooks [V]:** tool `execute.before` (can reject) and `execute.after` (`packages/plugin/src/effect/tool.ts:26`, `:36`); shell `create.before`; permission `evaluate`; session `fork, prompt, context, compaction, generate, title, model.request, http.request, http.response, retry` plus `experimental.*` (`packages/plugin/src/effect/session.ts:224-239`). `aisdk` and `push` are further domains (`C/plugin/hooks.ts:15-22`).
- **Transforms [V]:** agent, command, integration, mcp, model, provider, reference, skill, tool, vcs, websearch (`packages/plugin/src/README.md`). TUI plugins fill slots such as `sidebar.content` and `prompt.footer`.
- **Loading [V]:** config `plugins` (npm, Git URL or path, optionally with options) and `.ts`/`.js` files in `{plugin,plugins}` (`C/plugin/source-directory.ts:7`, `:23`). State is `active` or `failed` (`S/plugin.ts:10-49`).

### Can an HTTP client supply its own tools? Yes, through client-hosted MCP

| Route | What it does | Tag |
|---|---|---|
| `GET /api/experimental/client-mcp?name=…` (WebSocket) | "the client hosts an MCP server named after `name`; its tools stay available while the socket is open. One JSON-RPC message per text frame" (`P/groups/mcp.ts:11`, `:189`) | V |
| `POST …/client-mcp/token` | Short-lived single-use ticket for browser clients (`:166`) | V |
| `PUT /api/experimental/mcp/:server` | Adds a normal local or remote MCP server at runtime (`:43`) | V |
| `POST /api/rpc/:rpcID/:method` | Calls an RPC that a server-side plugin registered (`P/groups/rpc.ts:14`). Does not register tools | V |
| Embed `@opencode/sdk` with `plugins` | In-process tools (`packages/sdk/README.md:14`, `:33-59`) | V |

- The attachment belongs to a **location (directory), not a session** (`packages/server/src/handlers/mcp.ts`, `LocationServiceMap.canonical`). Its tools may be offered to every session in that directory [I].
- An attached server is "Internal: never listed" (`C/mcp/index.ts:164`), so do not expect it in `GET /api/mcp`. Its tool shadows a configured server's tool with the same server and tool name (`:1410`) [V].
- The TUI's own use is behind the experimental setting `client-mcp` (`T/config/index.tsx:439`). I saw no such gate in the part of the server handler I read [V].
- For a driver, this is the closest equivalent to Claude Code's SDK MCP servers [I].

## 5. MCP

| Topic | Finding [V] |
|---|---|
| Config | `local` (command, cwd, environment…) and `remote` (url, headers, oauth…) (`S/mcp.ts:27`, `:58`) |
| Statuses | `connected`, `pending`, `disabled`, `failed` + error, `needs_auth` + error (`S/mcp.ts:81-98`) |
| Auth | A server carries `integrationID` (`:127`); sign-in goes through the integration OAuth flow. A connection never starts a login itself (`C/mcp/oauth.ts:350`) |
| Tool naming | `<server>_<tool>` normalized (`C/tool/mcp.ts:28-30`); nested in `execute` unless `codemode: false` (`:93-98`) |
| Permission | Action = effective name, resource `*`, metadata `{input}` (`:105-111`) |
| Elicitation | Form and URL modes become Form requests, metadata `kind: "mcp-elicitation"`. **They belong to session id `"global"`** (`C/mcp/index.ts:181`, `:828-874`) |
| Resources | Catalog at `GET /api/mcp/resource` (`P/groups/mcp.ts:109`); tools for the model listed in section 1 |
| MCP Apps | `metadata.mcpApp` behind flag `mcp_apps` (`C/tool/mcp.ts:151-168`) |

A UI that filters forms by the current session id will miss MCP elicitations [I, from the `"global"` id].

## 6. Permissions and isolation

- **No sandbox.** "OpenCode does **not** sandbox the agent. The permission system exists as a UX feature" (`SECURITY.md:15-17`) [V].
- **Default posture:** edits, shell and outside-directory access run without asking; only `.env` reads ask. The policy fallback for an unmatched action is `ask` (`C/permission/policy.ts:134`), but the base `*` allow rule normally matches first [V]. A wrapper wanting approvals must set rules.
- **Rules:** `{action, resource, effect: allow|deny|ask}`, last match wins. Path actions are `external_directory`, `read`, `edit` (`:10`) [V].
- **Request:** `id, sessionID, action, resources, save?, metadata?, source?, message?`. **Reply:** `once | always | reject` (`S/permission.ts:26-43`). Offer "always" only when `save` is non-empty. A reject can carry feedback [V].
- **Auto-accept is client-side.** The TUI replies itself, except when `metadata.required === true` (`TS:240`, `:329`). A driver must implement this itself, including that exception [V].
- **LSP:** config and an event exist but no runtime ("TODO: Add LSP notification and diagnostics after LSP runtime exists", `CT/edit.ts:274`). Do not build a diagnostics panel [V].

## 7. Subagents, jobs, goals, automations

| Feature | What the UI must show | Evidence [V] |
|---|---|---|
| Subagent | Row linking to child session `metadata.sessionID`; the tool part finishes at once with `status: "running"`, so take live state from the child or job. Depth default 2 | `CT/subagent.ts:217`, `S/config/experimental.ts:68` |
| Jobs | Kinds shell, subagent, image, video, codemode; status running, completed, error, cancelled; list and cancel routes | `S/job.ts:9-104`, `P/groups/job.ts:32`, `:45` |
| Completion | Synthetic message with metadata `source` and `state`, body `<background-result …>`. Show a one-line notice, not a user bubble | `C/session/background-result.ts:4` |
| Goal | active / paused / complete, reason, rounds. Limits: 50 rounds, 3 stalls, 30 min wait. RPC `opencode.goal` `get`, event `changed` | `S/goal.ts:33-46`, `C/plugin/goal.ts:22-26` |
| Automations | Triggers `at`, `every`, `cron`, `event`; actions prompt, code, shell; status active, paused, done; run child ids start `ses_aut_` | `S/automation.ts`, `P/groups/automation.ts:36-96` |

A goal left by an earlier process comes back paused, and its continuation prompts are hidden from the timeline (`C/plugin/goal.ts:257`) [V].

## 8. Official terminal UI

Layout, assembled from the components cited below; not a screenshot [I].

```
┃ user message (raised background, agent colour)   │ Session title
                                                   │ Context: tokens, % used
   + Thought: title · 4s                           │ MCP servers
   assistant markdown (indent 3)                   │ Todo (if any)
   → read path      ✱ grep "x" (3 matches)         │
┃  $ npm test                                      │
┃  output, collapsed at 10 lines                   │
┃  ← Edit src/a.ts   (diff)                        │
   Build · Model · 12s                             │
┃ Ask anything… "…"                                │
┃ Build auto · Model Provider · variant            │
╹▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀ │
 ■■⬝⬝ esc interrupt      ↓ 2 subagents  38K (19%)  ctrl+p commands
```

The sidebar appears automatically when width exceeds 120 (`T/component/session-frame.tsx:109`) [V].

### Blocks [V]

| Block | Rendering | Source |
|---|---|---|
| Spinner | `⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏`, 80 ms | `T/component/spinner-frames.ts:1`, `spinner.tsx:34` |
| Busy indicator | `■` / `⬝` scanner, 40 ms, beside "esc interrupt", then "again to interrupt" | `T/ui/spinner.ts:324`, `T/component/prompt/index.tsx:2128`, `:171` |
| Reasoning | "Thinking: title", then `+ Thought: title · duration` (`-` when open) | `T/routes/session/message-parts.tsx:180-200` |
| Turn footer | Agent · Model · duration, plus "· interrupted" | `TS:2397`, `:2449` |
| Retry | `⚠ Retrying in Ns · attempt N · …` | `TS:3001` |
| Shell | `$ cmd`; "Writing command…"; collapses at `maxLines = 10`; "Command exited with code N" | `TS:3577`, `:3556`, `:2786` |
| Edit | `← Edit path`; diff is split above 120 columns, else unified | `TS:3967`, `:3957` |
| Patch | "Patching", "# Patch failed" | `TS:4061` |
| Write / read | "Preparing write…"; `→` read with `↳ Loaded path` | `TS:3648`, `:3698` |
| Search / fetch | `✱` glob and grep, `%` webfetch, `◈` "Web Search via X" | `TS:3184-3740` |
| Subagent | "Delegating…"; click opens the child session | `TS:3789` |
| `execute` | `│` running, `✓` / `✗`, with nested `›` rows | `TS:3184-4141` |
| Todos | `[✓]`, `[•]`, `[-]`, `[ ]` | `T/util/todo.ts:26-27` |
| Tool states | Denied: struck through. Failed: red, click to expand. Awaiting permission: warning colour | `TS:3284-3311` |
| Compaction | Rule line "Compaction" | `TS:2621` |

**Verbosity [V].** `low` (default), `medium`, `high` (`T/component/dialog-config.tsx:118-125`). At `low`, activity collapses to summaries such as "3 commands, 1 edit", with "Preparing …" / "Running …" while busy (`T/routes/session/activity-summary.ts:51`).

**Permission prompt [V].** Heading "Permission required" (`T/routes/session/permission.tsx:205`); buttons "Allow once", "Always allow", "Reject" (`T/util/permission.ts:170-173`); edits show the diff; rejecting in a child session asks "Tell OpenCode what to do differently" (`permission.tsx:329`).

**Forms [V].** "Field n of m", then "Review" (`T/routes/session/form.tsx:789`); free text "Type your answer" (`:186`); external links "open link" then "I finished" (`:203`). Use one form renderer for questions, elicitation and search consent [I].

**Prompt and footer [V].** Placeholders `Ask anything… "…"` and, in shell mode, `Run a command… "…"` (`T/component/prompt/index.tsx:1809-1812`). The footer can show running jobs, goal state, context tokens, cost and cache percentage (`T/feature-plugins/prompt/footer.tsx`, `goal.tsx`).

### Slash commands registered by the TUI [V]

Handled in the client; a wrapper must reimplement any it wants. Server commands (section 3) are additional.
- **`T/app.tsx`:** sessions (resume, continue), new, clear, open (projects, project), models, agents, usage, mcps, variants (thinking, effort) "Switch model variant", connect (login, auth), highlights, settings, status, update, pair (web), restart, reload, debug, themes, help, exit (quit, q).
- **`TS`:** rename, timeline "Jump to message", find, fork, compact, undo, redo, copy, export.
- **Prompt and feature plugins:** cd, editor, skills, worktrees, plugins, diff, stats, btw "Ask a side question", terminal.

### Keys [V] (`T/config/keybind.ts`)

Leader `ctrl+x` (`:41`), 2000 ms (`T/config/index.tsx:324`).

| Key | Action | Key | Action |
|---|---|---|---|
| escape | interrupt (`:130`) | leader n / l | new / list sessions (`:110-111`) |
| shift+tab | next agent (`:178`) | leader m / a | models / agents (`:169`, `:177`) |
| ctrl+t | cycle variant (`:180`) | leader c | compact (`:132`) |
| ctrl+p | palette (`:57`) | leader u / r | undo / redo (`:197-198`) |
| ctrl+b | move work to background (`:131`) | leader b / t | sidebar / terminal (`:96`, `:100`) |
| return / shift+return | submit / newline (`:212-213`) | leader return | queue prompt (`:202`) |

## 9. Compared with Claude Code and Copilot CLI

The OpenCode column restates findings above. The other columns come from this repo's own docs and general knowledge of those CLIs; I did not re-verify them, so treat them as [I].

| Topic | OpenCode 2.6.3 | Claude Code | Copilot CLI |
|---|---|---|---|
| Mode switch | Agent (`build` / `plan`) plus client-side auto-accept | Permission modes | Three modes |
| Default approvals | Almost none | Asks for edits and shell | Asks |
| Sandbox | None | Available | Available, off by default |
| MCP tool name | `server_tool`, nested in `execute` | `mcp__server__tool`, top-level | Top-level |
| Host tools | Client-hosted MCP over WebSocket (experimental) | SDK MCP servers | Registered over JSON-RPC |
| Edit tools | `edit`/`write` or `patch`, by model | Edit, Write | Differs by model |
| Todos | Flag-gated, off in release | Built in | Built in |
| Subagents | Always background, full child sessions | Foreground or background | Task agents |

For a shared UI: normalize on "tool part + metadata", support nested tool calls, model modes as agent plus approval policy, and make todos and cost optional [I].

## Not determined

- Whether client-hosted MCP tools default to Code Mode like configured ones, and whether they can be limited to one session.
- Whether browser tools are registered when no desktop app is connected.
- Permission behaviour of `` !`cmd` `` beyond the function read.
- Exact line numbers for some TUI rows cited as ranges, and most slash-command registrations.
- Anything about actual appearance: colours, timing and wrapping were not observed in a running TUI.
- Which flags a published 2.6.3 binary really enables; this rests on `C/flag/resolve.ts`, not on a run.
