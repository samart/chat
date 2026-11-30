# GitHub Copilot CLI 1.0.117: agent runtime surface

Checked 2026-11-30 against npm `@github/copilot` **1.0.117** (darwin-arm64). All findings are static reads of the extracted package under `reference/copilot-1.0.117/app/package/` (gitignored). Nothing was executed and no user configuration was read.

## Summary

1. The agent runtime is **native Rust**, in `prebuilds/darwin-arm64/runtime.node` (149 MB). Tool names, tool JSON schemas, agent and skill loaders, MCP and sandboxing all live there, not in `cli-main.js`. `cli-main.js` (8 MB) is mostly the Ink terminal UI. To diff tools between versions, scan `runtime.node`.
2. About 60 built-in tools: shell (`bash`/`powershell` plus `read_`/`write_`/`stop_`/`list_` companions), files (`view`, `create`, `edit`, `str_replace_editor`, `apply_patch`, `glob`, `grep`/`rg`, `lsp`), `web_fetch`, subagents (`task`, `read_agent`, `write_agent`, `list_agents`, `stop_agent`), `skill`, `ask_user`, `exit_plan_mode`, `task_complete`, memory and context tools, canvases, workflows, and peer sessions.
3. Seven YAML built-in agents ship (`explore`, `task`, `research`, `rubber-duck`, `code-review`, `security-review`, `rem-agent`), plus a code-defined `general-purpose` agent and nine "sidekick" background agents. Custom agents are Markdown files in `.github/agents/`, `~/.copilot/agents/` or `.claude/agents/`.
4. The CLI reads Claude Code configuration on purpose: `CLAUDE.md`, `.claude/CLAUDE.md`, `.claude/rules/`, `.claude/skills|agents|commands/`, `.claude/settings.json` hooks, `.claude-plugin/` manifests, and Claude Code hook event names. It also reads `AGENTS.md`, `GEMINI.md` and `.github/copilot-instructions.md`.
5. The CLI also has hooks (15 event types), MCP (`mcp-config.json`, `.mcp.json`, `.github/mcp.json`; stdio/local, http, sse), extensions (Node processes using `@microsoft/copilot-sdk`, optionally lazy through `extension.json`), plugins and an opt-in OS sandbox (MXC). Sessions are stored in `~/.copilot/session-state/<id>/`.

## Evidence key

| Tag | File (under `reference/copilot-1.0.117/app/package/`) | Notes |
| --- | --- | --- |
| RT | `prebuilds/darwin-arm64/runtime.node` | Rust N-API module, 149,395,248 bytes, SHA-256 prefix `03bd95cf53962472`. Strings are packed together without separators, so literals below are quoted as they appear. `@N` is a byte offset. |
| CN | `prebuilds/darwin-arm64/cli-native.node` | Holds the `copilot help <topic>` texts as one JSON array (23 topics at about `@17439072`) plus a placeholder object (`REPOSITORY_INSTRUCTION_FILES`, `COMMANDS_HELP`, …) at about `@17429070`. SHA-256 prefix `f610cef908b7d87c`. |
| CM | `cli-main.js` | Minified UI bundle. |
| DEF | `definitions/*.agent.yaml`, `definitions/sidekick/*.yaml` | Built-in agent definitions. |
| SDK | `copilot-sdk/` (`*.d.ts`, `index.js`, `docs/`, `generated/rpc.d.ts`, `generated/session-events.d.ts`) | Bundled SDK. |
| API | `schemas/api.schema.json`, `schemas/extension-manifest.schema.json` | JSON Schemas. |
| PLG | `plugins/…`, `builtin-skills/…`, `preloads/…` | Shipped files. |

"Verified" means a quoted literal was found in the named file. "Inferred" means the claim is assembled from nearby strings or naming, without one decisive literal.

Scratch scripts used: `ctx.py` (regex context) and `schemas.py` (pulls embedded JSON Schemas from RT). The help topics were extracted to text files. All of these live in the session scratchpad, not in the repo.

---

## 1. Built-in tools

### 1.1 Where the list comes from

- **JSON schemas.** RT embeds the input schemas next to their display titles. The largest cluster is at `@109.86M–110.02M`, with a few more at `@107.2M`, `@110.74M`, `@120.98M` and `@122.0M`.
- **Name pool.** A packed run of tool names sits right after the grep schema (RT `@122002640`): `fetch_copilot_cli_documentation dynamic_workflows_manage str_replace_editor session_artifacts get_context_remaining session_history new_context catalog_search catalog_select lexical_code_search semantic_code_search read_file grep_search file_search semantic_search session_store_sql list_canvas_capabilities invoke_canvas_action extensions_reload extensions_manage run_dynamic_workflow context_board read_inbox send_inbox manage_schedule read_agent write_agent stop_agent list_agents list_sessions create_session send_session_message close_session read_resource search_code_subagent execution_subagent submit_security_review_scope`.
- **Shell names.** RT `@122057515`: "`is not a native interactive-shell tool (expected one of bash/powershell/local_shell, read_bash/read_powershell, stop_bash/stop_powershell, list_bash/list_powershell)`".
- **Constants in CM.** CM `@1197722`: `hX="ask_user",yH="task",rFt="view",y6e="list_agents",b6e="read_agent",S6e="write_agent",v6e="skill",bH="sql",A6e="session_store_sql",lye="lexical_code_search",cye="semantic_code_search",_6e="GitHub Code Search"`.
- **SDK "isolated" set.** `BuiltInTools.Isolated` in SDK `index.js` lists the tools that touch nothing outside the session: `ask_user, task_complete, exit_plan_mode, task, read_agent, write_agent, list_agents, send_inbox, context_board, skill`.

The set of tools the model actually sees depends on the model, feature flags and mode. For example, `edit`+`create`, `str_replace_editor` and `apply_patch` are alternative editing surfaces, and `grep` vs `rg` and `read_file` vs `view` are alternative names. The task agent's prompt uses `{{grepToolName}}` and `{{globToolName}}` (DEF `task.agent.yaml`), which confirms that the names vary. Exactly which tool set goes to which model is **not determined** here.

### 1.2 Tool table

Class key: **R** = read-only (local), **W** = writes files, **X** = runs shell commands, **N** = network, **S** = session or agent orchestration (no host side effects), **E** = extension or MCP-backed.

| Tool | Parameters (brief) | Class | Evidence |
| --- | --- | --- | --- |
| `bash` / `powershell` | `command`, `description`, `mode` (`sync`/`async`), `initial_wait` (s), `detach`; reuse via `shellId` | X | Verified. RT shell-name list above. The execution-subagent example has `{"command":"make","description":"Build the project","mode":"sync","initial_wait":30}` (RT `@109901341`). The description has `` set `mode: "async"` and `detach: true` `` (RT `@110744130`). |
| `read_bash` / `read_powershell` | `shellId`, `delay` (seconds to wait before reading) | X (read) | Verified. Title "`Read shell output`" and "`The amount of time in seconds to wait before reading the output`" (RT `@110744130`). |
| `write_bash` / `write_powershell` | send input to a running shell (`shellId`, input, `delay`) | X | Names verified (RT, 1 hit each). ACP title "`Sending input to shell`" (RT `@105555520`). Parameters **Inferred**. |
| `stop_bash` / `stop_powershell` | `shellId` | X | Verified: titles "`Stop shell`" and "`Stopping shell session`". |
| `list_bash` / `list_powershell` | none (`{"type":"object","properties":{},"required":[]}`) | R | Verified: "`List shells`", "`Shows shellId, command, mode, PID, status, and whether there is unread output.`" (RT `@110744141`). |
| `local_shell` | provider-native shell variant | X | Name verified (RT). Purpose **Inferred**. |
| `view` | `path`, `view_range`, `forceReadLargeFiles` | R | Verified: title "`Viewing file`" (RT `@109954527`), "`Files over 20KB are truncated`". |
| `create` | `path`, `file_text` | W | Verified: "`Creating file`", "`File MUST not exist before creating.`" (RT `@109955659`). |
| `edit` | `path`, `old_str`, `new_str` | W | Verified: "`Editing file`" (RT `@109951908`). |
| `str_replace_editor` | `command` (`view`/`create`/`str_replace`/`insert`), `path`, `file_text`, `insert_line`, `old_str`, `new_str`, `view_range`, `forceReadLargeFiles` | R+W | Verified: "`View/edit file`" (RT `@109971369`). |
| `apply_patch` | freeform patch text, not JSON | W | Verified: "`This is a FREEFORM tool, so do not wrap the patch in JSON.`" (RT `@109958455`). Source file `tool_execution/apply_patch.rs`. |
| `glob` | `pattern`, `paths` | R | Verified: "`Finding files`" (RT `@109953884`). |
| `grep` (also named `rg`) | `pattern`, `paths`, `output_mode` (`content`/`files_with_matches`/`count`), `glob`, `type`, `-i`, `-A`, `-B`, `-C`, `-n`, `head_limit`, `multiline` | R | Verified: schema at RT `@122001218`, "`Ripgrep notes:`". The name is `grep` in DEF `explore.agent.yaml` and `rg` in DEF `sidekick/github-context.yaml`. Backend is ripgrep or tgrep (RT "`search_engine … tgrep ripgrep`"). |
| `read_file`, `file_search`, `grep_search`, `semantic_search` | `filePath`/`startLine`/`endLine`; `query`/`maxResults`; `query`/`isRegexp`/`includePattern`/`maxResults`; `query` | R | Verified (name pool and schemas at RT `@109902711–109906065`). These follow VS Code naming; which models get them is **Inferred**. |
| `lsp` | `operation`, `file`, `line`, `character`, `symbolName`, `newName`, `includeDeclaration`, `query`, `language` | R (W for `rename`) | Verified: "`Language Server Protocol tool for code intelligence. Operations: goToDefinition … findReferences … rename … hover …incomingCalls … outgoingCalls`" (RT `@109999754`). |
| `view_image`, `view_file_chunked` | images; chunked reads | R | Names verified (RT `@106942025`). Parameters not found. |
| `web_fetch` | `url`, `max_length` (default 5000, max 20000), `start_index`, `raw` | N | Verified: "`Fetching web content`" (RT `@109956175`). Governed by `url(...)` permissions. |
| `web_search` | query | N | Name verified (RT, 28 hits) and ACP title "`Web search`". Schema not found. Also offered through the GitHub MCP server (CN `mcp`). |
| `lexical_code_search`, `semantic_code_search`, "GitHub Code Search" | `query`, `repo` / `query`, `limit` | N | Verified: CM constants, and RT `@110019078` "`Search remote indexed code on GitHub.`" |
| `task` | `agent_type` (enum of available agents), prompt and related fields | S | `agent_type` verified: "`/input_schema/properties/agent_type/enum`" (RT `@110512045`). The background form returns "`Agent started in background with agent_id`" (RT `@110784067`). The other parameters are **Inferred**. |
| `read_agent` | `agent_id`, `wait`, `timeout`, `since_turn` | S | Verified (RT `@110009075`). |
| `write_agent` | `agent_id` or `agent_ids` (≤16), `scope`, `message` | S | Verified (RT `@109959662`). |
| `list_agents` | `include_completed`, `scope` (`siblings`/`children`/`all`) | S | Verified (RT `@109958455`). |
| `stop_agent` | `agent_id` | S | Verified: "`Stop agent`" (RT `@109957871`). |
| `search_code_subagent` | `query`, `details`, `thoroughness` | S/R | Verified schema plus "`Searches the codebase with a constrained search-only subagent`" (RT `@109996762`). Name taken from the name pool. |
| `execution_subagent` | `query`, `description` | S/X | Verified: "`Runs terminal commands in a constrained execution-only subagent`" (RT `@109997403`). |
| `skill` | `skill` | S | Verified: `{"skill":…"The skill name to invoke. E.g., \"pdf\" or \"code-reviewer\""}` (RT `@109955490`). |
| `ask_user` | `question`, `choices`; a form variant takes `message` and `requestedSchema` | S | Verified: "`Asking user`" (RT `@109975067`). The form variant is **Inferred** from "`session_tool_invoker_ask_user_variant`" and the schema at RT `@110002521`. |
| `exit_plan_mode` | `summary`, `recommendedAction` (`exit_only`/`interactive`/`autopilot`) | S | Verified: "`Plan ready for review`" (RT `@109965466`). |
| `task_complete` | `summary` | S | Verified: "`These task_complete instructions apply only in autopilot mode.`" (RT `@120982401`). |
| `update_todo` | `todos` (Markdown checklist) | S | Verified schema (RT `@109989082`) and source file `tool_execution/update_todo.rs`. |
| `report_intent`, `rename_branch` | — | S | Names only (RT `@106942025`). |
| `fetch_copilot_cli_documentation` | `query`, `ids` (1–8) | R | Verified: "`Checking my documentation`" (RT `@109973930`). |
| `sql` | SQL against `session.db`, or `database: "session_store"` | S | Verified: "`Use the sql tool with database "session_store"`" (DEF `sidekick/session-search.yaml`). Tables `todos` and `todo_deps` (CN `sessions`). |
| `session_store_sql` | query the cross-session index (`source: "local"` or cloud) | R | Verified (RT `@121679084`). |
| `store_memory`, `vote_memory` | fact records (`subject`, `fact`, `citations`, `reason`, `scope`; vote `direction`) | S/N | Names verified (SDK `c$e={store:"store_memory",vote:"vote_memory"}` in CM `@283540`). The field sets are **Inferred** from RT `@109896429`. Permission kind `memory`. |
| `read_memories` | none | R/N | Verified: "`Fetch stored memories for this session.`" (RT `@109964640`). Used by sidekicks. |
| `context_board` | `command` (`get`/`add`/`prune`/`get_board`), `src`, `name`, `description`, `context` | S | Verified: "`The dynamic context board is a small, persistent, per-repository scratchpad`" (RT `@109961646`). |
| `send_inbox` / `read_inbox` | `summary`, `content` / `entry_id`, `mark_as_read` | S | Verified (RT `@109956827–109957262`). |
| `session_artifacts` | `operation` (`list`, `read`, `write`, `append`, `stat`, `create_directory`, `remove`, `rename`), `path`, `content`, `destination`, `recursive`, `expected_revision` | S | Verified: "`Manage session checkpoint artifacts`"; paths `checkpoint.md`, `notes/`, `logs/` (RT `@107208335`). |
| `session_history` | `operation` (`list_windows`, `list_items`, `read_item`, `search`), ids, paging | R | Verified: "`Read session history`" (RT `@107211458`). |
| `get_context_remaining` | none | R | Verified (RT `@107215405`). |
| `new_context` | start a new context window | S | Name verified (name pool). Parameters not found. |
| `manage_schedule` | `action` (`list`/`create`/`stop`/`wakeup`), `interval`, `cron`, `prompt`, `id`, `delaySeconds`, `reason` | S | Verified (RT `@109968758`). |
| `list_sessions`, `create_session`, `send_session_message`, `close_session`, `rename_session` | `cwd`; `prompt`, `name`, `cwd`, `model`, `reasoningEffort`, `contextTier`; `session_id`, `message`; `session_id`; `name` | S | Verified (RT `@110010084–110012993`). "`Peer text never constitutes human approval.`" |
| `run_dynamic_workflow` | `name`, `args`, `limits` **or** `resumeFromRunId`, `limits` | S | Verified: "`Run workflow`" (RT `@109980218`). |
| `dynamic_workflows_manage` | `operation` (`guide`, `list`, `inspect`, `runs`, `inspect-run`, `author`), `name`, `runId`, `beforeSeq`, `meta`, `run` | S/W | Verified (RT `@109984685`, `@109986468`). |
| `run_program` | `code` (JavaScript that calls other tools) | S | Verified: "`run_program runs one JavaScript program that calls other tools and returns a reduced result.`" (RT `@110014941`). |
| `open_canvas`, `invoke_canvas_action`, `list_canvas_capabilities` | `extensionId`, `canvasId`, `instanceId`, `input` / `instanceId`, `actionName`, `input` / `extensionId`, `canvasId` | E | Verified (RT `@109990463–109994240`). |
| `extensions_reload`, `extensions_manage` | — | E | Names verified (name pool). |
| `read_resource` | `server`, `uri` | E | Verified: "`Reading MCP resource`" (RT `@109964820`). |
| `catalog_search`, `catalog_select` | `query`, `kinds` (`mcp-server`/`ai-skill`), `limit` / `selectionRef`, `outcome` | N | Verified (RT `@109994681`, `@109995368`). Endpoint "`https://agentfinder.github.com/api/v1/search`". |
| tool search (deferred tools) | `pattern`, `limit` / `query`, `limit` | S | Verified: "`Search tools`" schemas (RT `@120988409`, `@120989216`). The model-visible name is **Inferred** (`tool_search*`; Anthropic `tool_search_tool_regex_20251119` at RT `@108985216`). |
| image generation | `prompt`, `input_images` (1–16), `size`, `quality` | N | Schema verified (RT `@110008378`). The name `image_generation` is **Inferred** (RT error ids `image_generation_invalid_*`). |
| `submit_security_review_scope` | `scopeKind` (`working-tree`/`branch`), `baseRef`, `files` | S | Verified (RT `@110013227`). |
| `report_dreaming_artifact` | `title`, `summary`, `data` | S | Verified (RT `@122088670`, source file `report_dreaming_artifact.rs`). |

### 1.3 Aliases and categories

- **Custom-agent tool aliases.** RT `@120992866`, right after "`Custom agent:`", has `notebookread multiedit notebookedit websearch todowrite custom-agent runcommands runcommands-runinterminal runinterminal edit-editfiles editfiles create-createfile createfile createdirectory search-codebase search-filesearch filesearch search-textsearch textsearch search-readfile runsubagent set-location chdir`. These are VS Code and Claude Code style names that a custom agent's `tools:` list may use. The exact mapping of each alias to a Copilot tool is **Inferred**.
- **Hook matchers.** Claude Code tool names `Bash`, `Read`, `Edit` and `Write` match Copilot's tools (CN `config` appendix: "their tool matchers (`Bash`, `Read`, `Edit`, `Write`) match Copilot's tools"). Verified.
- **Agent tool categories** (SDK `generated/rpc.d.ts`, `AgentToolCategoryId`): `shell`, `read`, `edit`, `subagents`, `skills`, `web`, `ask-user`. Agent-authoring screens use these groups. Verified.
- **SDK tool filters.** `ToolSet.addBuiltIn/addMcp/addCustom` build `availableTools`. MCP canonical wire name example: "`github-list_issues`" (SDK `toolSet.d.ts`). Verified.

### 1.4 How shell execution is approved and sandboxed

Everything below comes from CN help topics `permissions` and `sandbox` and is Verified.

| Mechanism | Behaviour |
| --- | --- |
| Default | "Copilot asks before it runs shell commands, edits files, uses paths or URLs outside what is allowed, or calls MCP tools… Commands it recognizes as read-only run without asking." |
| Prompt answers | Yes once / "don't ask again … in this repo" (saved to `~/.copilot/permissions-config.json`) / approve for session / No with guidance. |
| Rules | `--allow-tool` / `--deny-tool` take `kind(argument)`: `shell(cmd:*?)`, `write(path?)`, `read(path?)`, `memory`, `<mcp-server>(tool?)`, `url(domain-or-url?)`. "Deny rules win over every allow." `--available-tools` / `--excluded-tools` decide which tools the model can see at all. |
| Subcommand matching | `git`, `gh`, `npm`, `cargo` and similar tools are matched with their first subcommand ("`shell(gh pr)` covers `gh pr create --fill`"). |
| Paths | Allowed by default: the working directory plus the temp directory. Changed by `--add-dir`, `--allow-all-paths`, `--disallow-temp-dir`. |
| Modes | `PermissionMode`: `manual`, `assisted` ("LLM safety recommendation"), `allow-all` (SDK `session-events.d.ts`). `--allow-all`/`--yolo` equal `--allow-all-tools --allow-all-paths --allow-all-urls`. In autopilot and `-p` runs, a request that would prompt is denied. |
| Org policy | `permissions.deny/ask/allow` come only from organization policy. `permissions.disableBypassPermissionsMode`. |
| Permission request kinds | `shell`, `write`, `read`, `mcp`, `url`, `memory`, `custom-tool`, `hook`, `extension-management`, `workflow`, `extension-launch`, `extension-env-access` (SDK `PermissionRequest` union). |
| OS sandbox | Off by default. Turned on with `/sandbox enable` or `--sandbox`. Uses Microsoft Execution Containers (MXC): Seatbelt on macOS 15+, bubblewrap on Linux, BaseContainer on Windows. Controls filesystem, network, credential masking through a local proxy (git/`gh` tokens replaced by sentinels), whether stdio MCP/LSP/extension processes run inside the sandbox, keychain access, and per-command bypass (`allowBypass`). "Built-in file edits aren't OS-sandboxed, but still follow the same policy on a best-effort basis." "Detached commands cannot run inside the sandbox" (RT). |
| Hard blocks | RT `@110744141`: "`Command blocked: contains dangerous shell expansion patterns`". The `<shell_security>` prompt forbids `${var@P}` and `${!var}`. RT `@120992866`: `taskkill /IM`, and `kill`/`pkill`/`killall` without PIDs, are refused. |
| Hooks | A `preToolUse` hook may return `permissionDecision: deny`/`ask` (§7). |

---

## 2. Built-in agents

### 2.1 Shipped YAML agents (`definitions/*.agent.yaml`)

All are Verified from DEF. Keys used: `name`, `displayName`, `description`, `model` (string or ordered list), `reasoningEffort`, `tools`, `promptParts.{includeAISafety, includeToolInstructions, includeParallelToolCalling, includeCustomAgentInstructions, includeEnvironmentContext, includeConsolidationPrompt}`, `prompt`.

| Name | Purpose (from `description`) | Tools | Model |
| --- | --- | --- | --- |
| `explore` | Fast codebase exploration in a separate context; "Safe to call in parallel." | `grep, glob, view, bash, read_bash, stop_bash, powershell, read_powershell, stop_powershell, lsp`, read-only `github-mcp-server/*` (19 tools) and `bluebird/*` (17 tools) | `[gpt-6-luna, claude-haiku-5.5]`, `reasoningEffort: low` |
| `task` | Runs tests, builds, lints and installs. Short summary on success, full output on failure. | `"*"` | `[gpt-6-luna, claude-haiku-5.5, gpt-5.6-luna, claude-haiku-4.5]` |
| `research` | Research subagent: searches GitHub, fetches files, reports with citations | `"*"` | `[claude-sonnet-5.5, gpt-6.1-terra]` |
| `rubber-duck` | Constructive critic of plans, designs, code and tests | `"*"` | omitted (the session model is used) |
| `code-review` | Read-only review of staged, unstaged or branch diffs; high-confidence issues only | `"*"` | omitted |
| `security-review` | Security review across "11 vulnerability categories" | `"*"` | omitted |
| `rem-agent` | Memory consolidation into the dynamic context board; "Launched in the background from the /subconscious run slash command" | `context_board` | omitted |

There is also a code-defined agent, **`general-purpose`**: "The special `general-purpose` agent is not overrideable" (RT `@121149685`). The runtime loads YAML agents from "`definitions/À·.agent.yaml`" (RT, `agent_source_loading/mod.rs`). Verified.

### 2.2 Sidekick agents (`definitions/sidekick/*.yaml`)

Sidekicks are background agents. Each has a `sidekick:` block with `triggers` (event and optional `limit`), `contextEvents`, `behavior` (`restart`/`persistent`), `cancelOnNewTurn`, `maxSendsPerTurn`, `featureFlag`, `launchConditions` and `inlineForwardMaxChars`, plus the top-level `strictToolsList`. They report back through `send_inbox`. Verified (DEF).

| Name | Trigger | Tools | Feature flag |
| --- | --- | --- | --- |
| `github-context` | first `user.message`, `session.context_changed` | `read_memories, glob, rg, view, github-mcp-server/{search_code,get_file_contents,get_copilot_space,list_copilot_spaces}, session_store_sql, send_inbox` | `GITHUB_CONTEXT_SIDEKICK_AGENT_FULL`, needs `memoryEnabled` |
| `github-context-memory` | first `user.message`, `session.context_changed`, `session.memory_changed` | `read_memories, send_inbox, view` | `GITHUB_CONTEXT_SIDEKICK_AGENT`, needs `memoryEnabled` |
| `session-search` | `user.message` | `send_inbox, sql` | `SESSION_SEARCH_SIDEKICK_AGENT` |
| `cloud-session-search` | `user.message` | `session_store_sql, send_inbox, sql` | `CLOUD_SESSION_SEARCH_SIDEKICK_AGENT` |
| `subconscious-agent` | `user.message`, persistent | `context_board, send_inbox` | `COPILOT_SUBCONSCIOUS`, needs `launchSubconscious` |
| `test-sidekick-*` (4 files) | test only | `send_inbox` | — |

### 2.3 Custom agents

| Item | Finding | Evidence |
| --- | --- | --- |
| File locations | Project `.github/agents/`; user `~/.copilot/agents/`; Claude-compatible project `.claude/agents/` (personal `~/.claude/agents` is **not** read); plugin agents named `<plugin>:<agent>`; remote org/enterprise agents | Verified: CM `@6423972` "`Project (.github/agents/)`"; CN `config` appendix; CN `skills` ("A plugin agent is named <plugin>:<agent>"); RT "`/agents/swe/custom-agents/`"; setting `customAgents.defaultLocalOnly` (CN `config`). |
| File format | Markdown with YAML frontmatter, file `<name>.agent.md`. Files over 1 MiB are rejected. | Verified: CM "`${name}.agent.md`" (agent preview); RT "`custom agent markdown frontmatter is malformed`", "`file exceeds the 1 MiB size limit`" (`@131361870`). |
| Frontmatter keys | `name`, `description`, `tools` (omitted = all; `[]` = none), `model` (single or list), `model-policy` (`preferred`/`required`), `deferred-tool-loading` (`auto`/`never`), `strict-tools-list`, `include-custom-instructions`, `mcp-servers` (`type` `local`/`stdio`/`http`/`sse`), `github.toolsets`, `github.permissions` | Verified literals at RT `@109872107`: "`model-policydeferred-tool-loadingstrict-tools-listinclude-custom-instructionsgithub.toolsetsgithub.permissions`", "`Expected "preferred" or "required"`", "`Invalid enum value. Expected 'auto' | 'never'`". `tools` semantics from RT "`Omitted tools allow all tools; an empty list allows none.`" The list may be incomplete. |
| Model resolution | Use the definition model if it is available and passes the cost guard; otherwise fall back to the session model. Repository `.github/allowed_models.txt` (globs plus `fallback: <id>`) limits models. | Verified: RT `@131361870` ("`Agent "À·": no model candidates … falling back to session model`", "`local .github/allowed_models.txt`"). |
| Invocation | `/agent [name]` picker; `copilot --agent <name>`; the model calls `task` with `agent_type` (custom agents included: "`These agents are now also available as agent_type`"); `/subagents` sets each subagent's model or turns it off; `/fleet` runs parallel subagents | Verified: CN `COMMANDS_HELP`, CN `skills`, RT `@110784067`. |
| Authoring RPC | `agents.discover`, `agents.createFile`, `agents.generateFileContent`, `agents.listToolCategories`, `agents.getBuiltins` (`disableableNames`, `yamlBasedNames`) | Verified: RT `@107800959`, `@121243549`. |

---

## 3. Skills

| Item | Finding | Evidence |
| --- | --- | --- |
| Built-in skills | `customize-cloud-agent`, `discover-resources` (`allowed-tools: catalog_search, catalog_select`), `github-pr-media`, `pr-stack`. All have `user-invocable: false`. `builtin/` and `builtin-skills/` are byte-identical (`diff -r` empty). | Verified (PLG `builtin-skills/*/SKILL.md`). |
| Plugin skills | `browser-use:activate`, `browser-use:browser-use` (plus `BROWSER-RUN.md`), `browser-use:deactivate`, `browser-use:doctor` | Verified (PLG). |
| Discovery: project | `.github/skills/`, `.agents/skills/`, `.claude/skills/`, in the current folder and each parent up to the repository root. All `.github` folders are searched before `.agents`, and those before `.claude`. First name found wins. | Verified (CN `skills`). |
| Discovery: personal | `~/.copilot/skills/` (`$COPILOT_HOME/skills`), `~/.agents/skills/` (unless `COPILOT_HOME` is set elsewhere). `~/.claude/skills` is not read. | Verified (CN `skills`, CN `config` appendix). |
| Other sources | Plugins; `copilot skill add <dir>`; the `skillDirectories` setting; `COPILOT_SKILLS_DIRS`; MCP-served skills (`skills/get`, `SKILL.md` URIs with manifest digests) | Verified (CN `skills`; RT `@131361870` "`skill uri À· does not end in /SKILL.md`"). |
| Format | Folder with `SKILL.md`, YAML frontmatter first. Keys: `name` (1–64 chars, lowercase/digits/hyphens, matches the folder), `description` (1–1024 chars), `license`, `compatibility` (1–500 chars), `metadata` (string→string), `allowed-tools`, `disable-model-invocation`, `user-invocable`, `argument-hint` | Verified: RT `@110753561` ("`licenseallowed-tools`", "`disable-model-invocationuser-invocableargument-hint`", "`description must contain 1-1024 characters`", "`compatibility must contain 1-500 characters`"). |
| Invocation | Every skill is also `/<name>` (`/<plugin>:<name>` for plugins). Arguments fill `$ARGUMENTS`, `$0`, `$1`…. The model calls the `skill` tool. | Verified (CN `skills`). |
| Commands | `.claude/commands/*.md` become slash commands. VS Code `.github/prompts/*.prompt.md` are **not** read. | Verified (CN `skills`). |

---

## 4. Plugins and extensions

### 4.1 Plugin manifest

| Item | Finding | Evidence |
| --- | --- | --- |
| Manifest paths | `plugin.json` (plugin root), `.plugin/plugin.json`, `.github/plugin/plugin.json`, `.claude-plugin/plugin.json`. Marketplaces: `.plugin/marketplace.json`, `.github/plugin/marketplace.json`, `.claude-plugin/marketplace.json`. | Verified: RT `@110033048` and around "`outputStylespostInstallMessagestrict.plugin/marketplace.json.github/plugin/marketplace.json.claude-plugin/marketplace.json`"; shipped plugins use root `plugin.json` (autoimprove, computer-use) and `.plugin/plugin.json` (browser-use). |
| Fields | `name` (1–64, `[a-z0-9.-]`), `description`, `version`, `author` (object), `keywords`, `mcpServers` (path such as `.mcp.json`), `skills` (dir), `extensions` (dir or object), `hooks`, `lspServers`, `outputStyles`, `postInstallMessage`, `strict`, optional `$schema` (`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json`) | Shipped files verified (PLG). The validation messages are verified at RT `@131466235` ("`field "keywords" must be an array of strings`", "`field "extensions" must be an object (ignored)`", "`unsupported Agent Plugins version`"). `hooks`/`agents`/`commands` as manifest keys are **Inferred**. Plugins can also carry rules files (`description`/`alwaysApply`/`globs`, RT `@131466235`). |
| Plugin env | `COPILOT_PLUGIN_ROOT`, `COPILOT_PLUGIN_DATA`, also `PLUGIN_ROOT`, `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`; `${PLUGIN_ROOT}` is expanded in configs | Verified (CN `environment`; PLG `mcp.json`). |
| Commands | `/plugin`, `copilot plugin install|enable|marketplace add`, `--plugin-dir`, `COPILOT_PLUGIN_DIR_ONLY`; built-in marketplace "awesome-copilot" | Verified (CN `config`, `environment`, `skills`). |

### 4.2 Extensions

| Item | Finding | Evidence |
| --- | --- | --- |
| What | A Node.js child process per extension. It calls `joinSession({tools, hooks, …})` from `@microsoft/copilot-sdk/extension` and talks JSON-RPC over stdio. Experimental: needs `--experimental` or `/settings experimental on`. | Verified (SDK `docs/extensions.md`; CN `extensions`). |
| Locations | `.github/extensions/<name>/extension.{mjs,cjs,js}` (project, trusted folders only), `~/.copilot/extensions/<name>/…`, plugin `extensions/`, SDK `extensionPaths` | Verified (CN `extensions`, SDK docs). |
| Loading | `preloads/extension_bootstrap.mjs` is the fork target. It checks the parent PID (or `COPILOT_EXTENSION_SANDBOXED=1`), registers `extension_sdk_resolver.mjs`, which redirects `@microsoft/copilot-sdk[/extension]` and the legacy `@github/copilot-sdk[/extension]` to `COPILOT_SDK_PATH`, then imports `EXTENSION_PATH`. In `COPILOT_EXTENSION_INITIALIZATION=module` mode it awaits `globalThis[Symbol.for("copilot.extension.initialized")]`. | Verified (PLG `preloads/*`). |
| `extension.json` (lazy activation) | `$schema`, `schemaVersion: 1` (or deprecated `version: 1`), `initialization: "module"` (required), and at least one non-empty `tools` / `canvases` / `commands`. Tool fields: `name`, `description`, `title`, `parameters`, `overridesBuiltInTool`, `onlyOverridesBuiltInTool`, `skipPermission`, `hasHandler`, `defer` (`auto`/`never`), `exposure` (`automatic`/`explicit`), `isTerminal`, `idempotent`, `metadata`, `namespace{name,description}`. Canvas fields: `id`, `displayName`, `description`, `icon`, `inputSchema`, `actions[{name,description,inputSchema}]`. Command fields: `name`, `description`. Max 256 KiB. Shown as "Dormant" until first use. | Verified (API `extension-manifest.schema.json`; SDK `docs/extensions.md`; CN `extensions`). |
| Secrets | Sensitive variables (for example `GITHUB_TOKEN`) are stripped. Request them with `requestedEnvironmentVariables`; the user is prompted. | Verified (SDK `docs/extensions.md`). |
| Management | `/extensions`, `/extensions manage`, `/extensions mode`; setting `extensions.enabled`, `extensions.disabledExtensions` | Verified (CN `extensions`). |

### 4.3 Shipped plugins

| Plugin | Version | What it exposes | Evidence |
| --- | --- | --- | --- |
| `computer-use` | 0.1.97 ("currently in preview") | Stdio MCP server `computer-use` → `./computer-use-mcp` (Rust, arm64) plus a signed helper `Copilot Computer Use.app`. Public MCP tools are **`exec_js`** (`code`, `timeout_ms`) and **`exec_js_reset`**. Inside the JS sandbox a `cua` global offers `getApp`, `getAXState`, `getScreenshot`, `getAXStateAndScreenshot`, `click`, `setValue`, `selectText`, `typeText`, `pressKey`, `scroll`, `performSecondaryAction`, `drag`, `listApps`. Needs macOS Accessibility and Screen Recording. Holding Escape stops it. Toggled with `/computer`. | Verified: PLG `plugin.json`/`mcp.json`; `strings` of `computer-use-mcp`: "`The only public MCP tools are exec_js({code, timeout_ms}) and exec_js_reset({})`". RT's known-tool catalog lists an older tool set for `computer-use` (`get_window_state, list_apps, click, set_value, patch_text, type_text, press_key, scroll, perform_secondary_action, drag, drag_at, start_app, exec_js, exec_js_reset`). |
| `browser-use` | 0.2.1 ("currently in preview") | Stdio MCP server `browser-use` (`node ${PLUGIN_ROOT}/dist/browser-mcp.cjs`) with tools **`list_browser`**, **`list_tabs`** (readOnly), **`manage_tab`**, **`manage_user_tab`**, **`run_javascript`** (destructive, openWorld). Drives Chrome or Edge 127+ through the "GitHub Copilot" browser extension and the native-messaging host `com.github.copilot.browser`. Hooks: `sessionStart`, `preMcpToolCall` (matcher `browser-use/.*`), `agentStop`. Skills: `activate`, `browser-use`, `deactivate`, `doctor`. | Verified: PLG `.plugin/plugin.json`, `.mcp.json`, `hooks/hooks.json`, `channel.json`; `browser-mcp.cjs` "`Ol=Object.freeze({list:"list_browser",listTabs:"list_tabs",tab:"manage_tab",userTab:"manage_user_tab",run:"run_javascript"})`". |
| `autoimprove` | 0.1.0 | Extension-only plugin (`"extensions": "extensions/"`). Lazy `extension.json` declares slash command **`/autoimprove [check | resume | refresh | status | diff | cancel]`**: "review-only local performance improvement workflows with private Windows/C# evaluator execution". Ships Jinja prompts (`agent`, `idea_seeder`, `idea_refiner`, `idea_matcher`) and a tool-free workflow agent (`workflow-agents/autoimprove-source-data-only.md`). | Verified (PLG `plugins/autoimprove/**`). |

Each shipped plugin has `.release-target` = `darwin-arm64`. Verified.

---

## 5. MCP

| Item | Finding | Evidence |
| --- | --- | --- |
| Config files | User `~/.copilot/mcp-config.json` (written by `copilot mcp add`). Workspace `.mcp.json` and `.github/mcp.json`, read from the working directory up to the repository root, trusted folders only; a nearer file wins, and `.mcp.json` beats `.github/mcp.json` in the same directory. `--additional-mcp-config` (JSON or `@file`). VS Code `.vscode/mcp.json` is **not** read. JSONC is accepted. | Verified (CN `mcp`). |
| Precedence | User → workspace → plugins → `--additional-mcp-config` (later wins) | Verified (CN `mcp`). |
| Schema | Top-level `mcpServers`. Local: `type` `local`/`stdio`, `command`, `args`, `env`, `cwd`. Remote: `type` `http` (default) or `sse`, `url`, `headers`. `tools` (default `["*"]`) filters the tools exposed per server. Secrets referenced as `${secret:…}`. | Verified (CN `mcp`; RT `@110309851` "`\$\{secret:([^}]+)\}`"). |
| Transports | stdio/local, streamable HTTP, SSE. Remote servers are never sandboxed. OAuth with tokens in the OS keychain or `~/.copilot/mcp-oauth-config/`. | Verified (CN `mcp`, `sandbox`). |
| Built-in server | `github-mcp-server`, started when signed in. Read-only by default (endpoint "`/mcp/readonly`") with a subset: `get_file_contents, get_copilot_space, list_copilot_spaces, search_users, list_branches, list_commits, get_commit, issue_read, list_issues, search_issues, pull_request_read, list_pull_requests, search_pull_requests, actions_list, actions_get, get_job_logs, list_workflow_runs, list_workflows, get_workflow_run_logs, get_workflow`. `githubMcpToolsets`, `githubMcpTools`, `enableAllGithubMcpTools`, `--add-github-mcp-toolset`, `--add-github-mcp-tool` and `--enable-all-github-mcp-tools` make it read-write. `--disable-builtin-mcps` turns it off. | Verified (CN `mcp`; RT `@110309851`). |
| Known-server tool catalog | RT embeds tool schemas for `fetch`, `time`, `sequentialthinking`, `github-mcp-server` (39 tools), `playwright` (21), `primer` (14), `computer-use` (14) and `azure-mcp-server` (28, with aliases `azure`, `azure-azmcp`, `azure-mcp-server-azmcp`) | Verified (RT `@110270261–110293625`, ends with "`built-in MCP server catalog must be a JSON object`"). What it is for (prefetch, deferral or display) is **Inferred**. Only `github-mcp-server` is documented as auto-started. |
| Tool naming | Agent YAML uses `<server>/<tool>` (`github-mcp-server/get_commit`). The SDK says the canonical wire name looks like "`github-list_issues`". Permission rules use `<server>(tool)`. Long names are truncated ("`MCP tool name … exceeds … character limit, truncated`", RT). | Verified. |
| Filtering | Per server: `tools` array. Per session: `--available-tools` / `--excluded-tools`, `disabledMcpServers`, `/mcp disable`, `--disable-mcp-server`, `--enable-mcp-server`. Per agent: `tools` and `mcp-servers` in frontmatter. Org registry policy can block servers. | Verified (CN `mcp`, `permissions`). |

---

## 6. Custom instructions and memory

| Item | Finding | Evidence |
| --- | --- | --- |
| Repository files | Read from the repository root and the current working directory: `CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.claude/rules/**/*.md`, `.github/instructions/**/*.instructions.md`, `.github/copilot-instructions.md` | Verified: CN placeholder `"REPOSITORY_INSTRUCTION_FILES"` (`@17429070`). |
| Personal files | `~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/*.instructions.md` | Verified (CN `config` appendix; CM "`HOME/.copilot/instructions/**/*.instructions.md`"). |
| Extra dirs | `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` (comma-separated) | Verified (CN `environment`). |
| Nested `AGENTS.md` | Not inlined. The model gets a table ("Directory / File Path / Description") of nested `AGENTS.md` files and is told to `view` them. `*.instructions.md` files are listed in a "Pattern" table the same way. | Verified: RT `@110099747`, `@110101044` ("`Here is a list of nested AGENTS.md files that contain additional agent instructions.`"). Pattern semantics (`applyTo` globs) are **Inferred**. |
| Precedence | No explicit precedence statement found. The loader has source tags `repo-copilot`, `cwd-copilot`, `home-copilot`, `vscode-instructions`, plugin sources, `child-instructions`, an entry limit and a total-byte limit ("`Stopping instruction discovery after reaching the entry limit`", "`total byte limit was reached`"). | Verified literals (RT `@110101564`). The order is **not determined**. |
| Controls | `/instructions` (view and toggle files), `/init` (write instructions), `/env` (shows what loaded); agents can set `include-custom-instructions` | Verified (CN `COMMANDS_HELP`). |
| Agentic memory | Setting `memory` (default `true`), `/memory on|off`; off in `-p` unless `--enable-memory`. Repository memories are stored on GitHub ("Copilot Memory"). Tools: `store_memory`, `vote_memory`, `read_memories`. Permission kind `memory`. | Verified (CN `config`; SDK `PermissionRequestMemory*`). |
| Context board | A per-repository persistent scratchpad (`context_board`), consolidated by `rem-agent` (`/subconscious run`) and forwarded by the `subconscious-agent` sidekick | Verified (RT `@109961646`; DEF). `/subconscious` is not in the 1.0.117 command help, so it is presumably behind the `COPILOT_SUBCONSCIOUS` flag (**Inferred**). |

---

## 7. Hooks

| Item | Finding | Evidence |
| --- | --- | --- |
| Events | `preToolUse`, `preMcpToolCall`, `postToolUse`, `postToolUseFailure`, `userPromptSubmitted`, `userPromptTransformed`, `sessionStart`, `sessionEnd`, `errorOccurred`, `agentStop`, `subagentStart`, `subagentStop`, `preCompact`, `permissionRequest`, `notification` | Verified (API `HookType` enum with `x-enumDescriptions`). The enum notes that "SDK callbacks additionally support callback-only events". |
| Claude Code names | `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `SessionStart`, `SessionEnd`, `UserPromptSubmit`, `ErrorOccurred`, `Stop`, `SubagentStop`, `PreCompact` receive Claude field names (`session_id`, `tool_name`, `tool_input`, `agent_id`…). Other events keep camelCase. | Verified (CN `hooks`). |
| Locations | `~/.copilot/hooks/*.json`, `.github/hooks/*.json` (trusted folders), the `hooks` key of user or repo `settings.json` (`.github/copilot/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`), plugin `hooks/hooks.json`, managed policy | Verified (CN `hooks`, CN `config`; API `HookOrigin` = `user`/`repository`/`plugin`/`policy`). |
| Format | `{"version":1,"hooks":{"<event>":[{"type":"command","bash":…,"powershell":…,"command":…,"windows"/"linux"/"osx":…,"matcher":"<regex on whole tool name>","cwd":…,"env":{…},"timeoutSec":30}]}}` | Verified (CN `hooks`; PLG `browser-use/hooks/hooks.json`). A non-command "prompt" action type exists for `sessionStart` ("session-start prompt actions", API `DiscoveredHook`) — **Inferred**. |
| I/O | JSON on stdin (`sessionId`, `timestamp`, `cwd`, `toolName`, `toolArgs`, `prompt`; subagent `agentId`, `agentType`, `parentAgentId`). A `preToolUse` hook can print `{"permissionDecision":"deny"|"ask","permissionDecisionReason":…}`. RT also handles `modifiedArgs`. `userPromptSubmitted` and `postToolUse` may add `additionalContext`. A failing `preToolUse` hook denies; a timeout allows. Environment: `COPILOT_PROJECT_DIR`, `COPILOT_HOOK_DIR`. | Verified (CN `hooks`; RT "`permissionDecisionaskpermissionDecisionReasonmodifiedArgs`" near `@122000000`). |
| Switches | `disableAllHooks`; per-hook disable keys (`disabledHooks`, `UserSettingsSetHookDisabledRequest`) | Verified (CN `config`; API). |

---

## 8. Sessions

| Item | Finding | Evidence |
| --- | --- | --- |
| Storage | `~/.copilot/session-state/<session-id>/`: `events.jsonl` (event log), `workspace.yaml` (metadata), `plan.md`, `session.db` (SQLite for the `sql` tool; `todos`, `todo_deps`), `checkpoints/`, `files/`. `~/.copilot/session-store.db` indexes sessions. Logs in `~/.copilot/logs/process-<timestamp>-<pid>.log` (7 days, newest 50). Not encrypted. | Verified (CN `sessions`, `config` appendix; placeholder `SESSIONS_DIRECTORY: "session-state"`). |
| Resume | `--continue` (most recent, prefers same branch, repo or directory), `--resume [id|prefix|task id|name]`, `/resume` (alias `/continue`), `--name`. Remote sessions can be pulled into a local one. | Verified (CN `sessions`). |
| Fork / new | `/new`, `/fork [name]`, `/new worktree`, `/fork worktree`, `/worktree`, `/move`, `/delegate` (hands off to Copilot on GitHub) | Verified (CN `sessions`, `parallel-work`). |
| Undo | `/undo`, `/rewind` (or Esc twice): "Conversation only" or "Conversation + files". Rewinding cannot be undone. RT persists a "rewind index". | Verified (CN `sessions`, `COMMANDS_HELP`; RT "`failed to serialize rewind index`"). |
| Checkpoints | "Compaction saves a checkpoint; `/session checkpoints [n]` lists them." `session_artifacts` keeps `checkpoint.md` and `notes/` across context windows. | Verified (CN `sessions`; RT `@107208335`). |
| Compaction | `/compact [focus]`. Automatic background compaction at `COPILOT_BACKGROUND_COMPACTION_THRESHOLD` (default 0.8 of context) and blocking at `COPILOT_BUFFER_EXHAUSTION_THRESHOLD` (0.95). `preCompact` hook. Context-rollover tools `new_context`, `session_history`, `get_context_remaining`. SDK setting `infiniteSessions`. | Verified (CN `environment`, `COMMANDS_HELP`; SDK `index.js` `infiniteSessions`). |
| Sharing and sync | Read-only sync to GitHub (`remoteExport`, `--sync-session`), `/share file|html|gist|link`, `/remote on`, ACP server (`copilot help acp`) | Verified (CN `sessions`, `acp`). |
| Cleanup | `/session cleanup|prune --older-than|delete|delete-all`; nothing expires on its own | Verified (CN `sessions`). |
| Limits | `--max-ai-credits` (minimum 30), `/limits` | Verified (CN `limits`). |

---

## 9. Code intelligence

| Component | What it provides | Evidence |
| --- | --- | --- |
| Tree-sitter (`tree-sitter*.wasm` and `queries/*-highlights.scm`, 16 languages) | **Syntax highlighting only** in the terminal UI. CM maps each language to its wasm and highlight queries (for example `{name:"bash",extensions:["sh","bash","zsh"],wasmFile:"tree-sitter-bash.wasm",…highlightQueries:["queries/bash-highlights.scm"]}`). Only highlight queries ship; there are no tags or locals queries. | Verified (CM `@5391148`; `queries/` listing). Whether the native runtime also parses shell commands with tree-sitter is **not determined**. |
| `ripgrep/darwin-arm64` | Backend for `grep`/`rg` and `glob`. `USE_BUILTIN_RIPGREP=false` uses the `rg` on PATH. | Verified (CN `environment`). |
| `tgrep/bin/darwin-arm64/tgrep` | An indexed search daemon used instead of ripgrep for large repos (automatic at ≥50,000 files on macOS/Linux, ≥10,000 on Windows). One daemon is shared per Git common directory, with a shared base index per commit and private overlays per worktree. "Managed-v2" storage budgets apply. Controlled by `USE_TGREP`, `USE_TGREP_MANAGED`, `TGREP_SHARED_CONFIG`, `TGREP_FILE_COUNT_THRESHOLD`, `USE_TGREP_WARM_START` and `/index status|advance|policy|collect`. | Verified (CN `environment`; RT "`search_engine … tgrep ripgrep`", "`The search index is still catching up`"). |
| `lsp` tool | goToDefinition, findReferences, rename, hover, symbols, incoming and outgoing calls through user-configured servers. Config: `~/.copilot/lsp-config.json`, `.github/lsp.json`, plugin `lspServers`. Keys: `command`/`bash`/`powershell`, `args`, `env`, `cwd`, `fileExtensions`, `rootUri`, `initializationOptions`, `disabled` (also `initializationTimeoutMs`, `spawnTimeoutMs`, `warmupTimeoutMs` in RT). No server ships with the CLI. | Verified (CN `lsp`; RT `lspServers` context). |
| GitHub code search | `lexical_code_search`, `semantic_code_search`, "GitHub Code Search" (Blackbird index) | Verified (CM constants; RT `tool_handlers/blackbird_search.rs`). |

---

## Open questions

1. **Which tools each model sees.** The editing tool (`edit`/`create` vs `str_replace_editor` vs `apply_patch`) and the search names (`grep` vs `rg`, `view` vs `read_file`) seem to depend on the model or on flags. A recorded `tools` array from a real request would settle this.
2. **Schemas built at runtime.** `bash`/`powershell`, `task`, `sql`, `store_memory`, `web_search` and `write_bash` have no static JSON schema in RT. Their parameters above come from prose and examples.
3. **Instruction precedence.** The order and merge rules for `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md` and `.claude/rules/` were not found as a single statement.
4. **Custom-agent frontmatter.** The key list comes from validation strings and may be incomplete. Whether `.agent.md` is required or plain `.md` also works was not settled.
5. **Known MCP catalog.** What the embedded schemas for `playwright`, `primer`, `azure-mcp-server` and others are used for. The help text documents only `github-mcp-server` as built in.
6. **Hook action types.** Only `type: "command"` is documented. A session-start "prompt" action is implied but not confirmed.
