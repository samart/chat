# GitHub Copilot CLI 1.0.118 → 1.0.127: runtime analysis

1. **Package:** 227 → 225 files (+16.8 MB). `runtime.node` +9.5 MB, `cli-native.node` +4.3 MB, still Node 24.22.3. New files: a native `copilot-launcher` and `schemas/runtime-contracts.schema.json`. `definitions/task.agent.yaml` and two browser-use scripts are gone.
2. **Built-in tools:** none removed. Two new tools: `change_session_directory` (behind the new `sessionDirectoryTool` setting) and `call_deferred_tool` (tool-search variant). `run_program` gained a `description` parameter and a user setting, `programmaticToolCalling`. One semantic code-search schema variant was dropped and the `edit` description lost its batching examples. Most of the 18 `nativeToolSchemas` diff entries are extractor noise.
3. **Agents:** the `task` agent is **removed, not renamed**. Its YAML is gone, its entry in the code-defined agent list is gone, and the `copilot_cli_remove_task_subagent` experiment ended. The closest replacement is the `execution_subagent` tool, which is unchanged. `research` now tries `gpt-6.1-terra` first. A new built-in **code-review plugin** sits behind a feature flag: agents `code-review:main` and `reviewer`, `/review --effort`.
4. **Plugins and skills:** `browser-use` went 0.2.1 → 0.4.0. Its `preMcpToolCall` and `agentStop` hooks were removed, its skill was shortened, and it is now a built-in plugin you enable. MCP tools are unchanged (5). `computer-use` went 0.1.97 → 0.1.102 with the same MCP config and tools. Edits to `discover-resources` and `pr-stack` are small.
5. **Unchanged with evidence:** hook events (15), hook origins and the hooks help; instruction files and the Claude Code compatibility section; custom-agent frontmatter keys; skill loader keys; the GitHub MCP read-only tool list (24). **New:** the `copilot help agents` topic, the `sessions list` subcommand, per-OS sandbox path lists, `extraMachRegisters`, extension module pinning, and OSC 7577 terminal resume.

## Evidence key

| Tag | Meaning |
| --- | --- |
| A, B | `reference/copilot-1.0.118/app/package/` and `reference/copilot-1.0.127/app/package/` (gitignored) |
| RT | `prebuilds/darwin-arm64/runtime.node`. "RT 0→1" means the literal occurs 0 times in A and once in B (whole-file byte count). |
| CN | `prebuilds/darwin-arm64/cli-native.node` |
| CM | `cli-main.js` |
| help | `verification/runs/copilot-1.0.118/help/` and `…/copilot-1.0.127/help/` |
| diff | `verification/diff-copilot-1.0.118-1.0.127.md` |

All reads were static: nothing from `reference/` was run and no user configuration was read. The scripts (file-tree diff, literal counter, context reader, schema extractor, sentence diff, experiment-id diff, source-path diff) are in the session scratchpad.

- Strings in RT are packed without separators, and copy counts move between builds. Only 0 ↔ non-zero transitions count as evidence of a change.
- **Verified** means the literal, file or diff was read. **Inferred** means the claim is assembled from nearby strings or names.
- Platform: darwin-arm64 only.

---

## 1. Package layout

### 1.1 Totals

| Item | 1.0.118 | 1.0.127 | Evidence | Tag |
| --- | --- | --- | --- | --- |
| Files in unpacked app | 227 | 225 | `os.walk` over A and B; matches `members` in `sea-blob.json` (227 → 225) | Verified |
| Bytes in unpacked app | 331,912,453 | 348,730,806 | Sum of file sizes | Verified |
| File-tree diff | — | 11 removed, 9 added, 61 changed, 155 identical | Tree script (sha256 per file) | Verified |
| `copilot.tgz` (SEA asset) | 121,929,880 | 128,879,219 | `sea-blob.json` › `assets` | Verified |
| Platform binary `copilot` | 219,910,624 | 226,821,760 | `reference/copilot-<ver>/bin/package/copilot` | Verified |
| Node runtime | 24.22.3 | 24.22.3 (**no change**) | Literal `node-v24.22.3` in both platform binaries (4 hits each) | Verified |
| SEA flags, `execArgv`, assets | same | same | Manifest `nodeRuntime` is equal (3 keys). `sea-blob.json` differs only in sizes, hashes, `sea-loader.js` size and member count | Verified |
| `package.json` | — | Only `version`, `buildMetadata.gitCommit` (`24482e5a` → `ab9eb1fe`) and the eight `optionalDependencies` versions change. `files` is unchanged | `diff` of the two files; diff › `package` (3 entries) | Verified |
| `npm-loader.js` | — | When `OSC7577_TOKEN` is set, the spawned binary gets `COPILOT_OSC7577_OWNER_PID=<loader pid>` | `diff` of the two files | Verified |

### 1.2 Removed

| Item | Detail | Evidence | Tag |
| --- | --- | --- | --- |
| `definitions/task.agent.yaml` | 2,131 bytes. The Task Agent (section 3) | Tree diff; diff › `builtinAgents` (removed `agent:task`) | Verified |
| `plugins/browser-use/scripts/browserSessionHook.mjs` | 145,434 bytes. The `agentStop` hook script added in 1.0.118 | Tree diff | Verified |
| `plugins/browser-use/scripts/browserPrerequisites.d.mts` | 1,700 bytes | Tree diff | Verified |
| `copilot-sdk/decisions.d.ts` | 3,060 bytes (protocol analyst's scope) | Tree diff | Verified |
| `plugins/autoimprove/…/chunks/sessionHost-3MGTA5DN.mjs` | Replaced by `sessionHost-A2XJCXBM.mjs` (81,433 bytes) | Tree diff | Verified |
| `copilot-voice-assets.1b946b…/` (6 files) | Renamed to `copilot-voice-assets.7cf2b1…/`. Same six files and the same sizes | Tree diff | Verified |

### 1.3 Added

| Item | Detail | Evidence | Tag |
| --- | --- | --- | --- |
| `prebuilds/…/copilot-launcher` | 431,120-byte arm64 Mach-O written in Rust. Its strings show it `dlopen`s `cli-native.node` and calls a `copilot_main` entry ("`CLI library has no compatible copilot_main entry`", "`launcher executable has no package directory`"). `copilot_main` is CN 0→1. Nothing in `index.js`, `app.js`, `sea-loader.js`, `restart-supervisor.js`, CM, CN or RT names the file | `strings`; counts | Literals Verified. That it is a future native entry point that replaces the Node SEA start-up is **Inferred** |
| `schemas/runtime-contracts.schema.json` | 223,122 bytes, 305 definitions (includes `BuiltinToolDescriptor` and `ContextTier`). Protocol analyst's scope | File read | Verified |

### 1.4 Changed size (selected)

| File | 1.0.118 | 1.0.127 | Tag |
| --- | --- | --- | --- |
| `runtime.node` | 184,105,344 | 193,633,776 (+9,528,432) | Verified |
| `cli-native.node` | 28,163,584 | 32,428,656 (+4,265,072) | Verified |
| `cli-main.js` | 8,059,621 | 8,222,890 (+163,269) | Verified |
| `sea-loader.js` | 131,985 | 83,673 (−48,312) | Verified |
| `index.js` / `app.js` | 54,682 / 53,257 | 73,954 / 67,333 | Verified |
| `preloads/extension_bootstrap.mjs` / `extension_sdk_resolver.mjs` | 5,831 / 1,467 | 9,916 / 2,430 (section 12) | Verified |
| `plugins/computer-use/computer-use-mcp` | 3,368,544 | 4,294,144 | Verified |
| `schemas/api.schema.json` | 4,078,756 | 4,495,562 | Verified |

`runtime.node` sections (`size -m`):

| Section | 1.0.118 | 1.0.127 |
| --- | --- | --- |
| `__text` | 125,486,884 | 136,352,520 (+10.87 MB) |
| `__eh_frame` | 19,504,056 | 21,066,604 (+1.56 MB) |
| `__TEXT,__const` | 27,585,848 | 25,701,688 (−1.88 MB) |
| `__DATA_CONST,__const` | 6,944,824 | 5,955,368 (−0.99 MB) |

So the growth is code, not embedded text. Verified.

Embedded `src/runtime/src/…rs` paths went from 2,029 to 2,041: 138 new, 126 gone. New modules include:

- `next_action_prediction/` and `next_action_prediction_base/` (20 files);
- `pr_auto/` (6 files);
- new `task_analytics/classifiers/` (`agent_slop`, `agent_overengineering`, `multi_agent_workflow`, `user_anger_attribution`, `agent_context_disclosure`, …).

`session_bindings/` (29) and `bindings/` (23) are gone. The paths are Verified as literals. Reading the classifiers as telemetry or analytics of sessions is **Inferred**.

---

## 2. Built-in tools

### 2.1 Method

1. Every tool name in `research/copilot/runtime.md` §1.2 (about 70 names) was counted in RT of A and B. None went to 0. Verified.
2. All embedded schemas starting `{"type":"object","properties":{` were decoded from both RT files. A has 102 copies (79 distinct), B has 104 (80 distinct). The raw prefix also occurs 102 / 104 times.
   - **2 schemas in A have no byte-equal twin in B, and 3 in B have none in A.** Every other schema is byte-identical.
   - A second extractor that mirrors `tools/extract-copilot.py` (skipping nested schemas) found the same 2 and 3.
   - The 1.0.118 report's count of "150 copies / 99 distinct" for 1.0.118 could not be reproduced: this extractor finds 102 / 79 in the same file.
3. Backticked snake_case names and `copilot_cli_*` experiment ids were set-diffed across A and B to find new names.

Manifest `builtinTools` is equal (36 entries each), and the diff has no `builtinTools` section. That section is drawn from UI labels and prompts, so it does not see the new tools below.

### 2.2 Added and removed

| Tool | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `change_session_directory` | **New.** Title "Change session directory". Schema `{path}`, where `path` is an "Existing directory, absolute or relative to the current tool execution directory". It changes the tool execution directory without changing project configuration: "MCP servers, skills, hooks, instructions and model policy stay rooted in the original project. The override survives resume; an explicit /cd clears it." Off by default behind the new setting `sessionDirectoryTool` | Schema at RT `@142530288` (B only); `change_session_directory` RT 0→9, CM 0→3; `sessionDirectoryTool` RT 0→60; `copilot help config` and `copilot help parallel-work` (B) | Verified |
| `call_deferred_tool` | **New.** Title "Call deferred tool". Schema `{name, arguments}`: "Invoke a deferred tool discovered via tool_search_tool." A second tool-search description now says "Returns full definitions and parameter schemas for matching deferred tools, which you can then invoke using call_deferred_tool." | Schema at RT `@151997799` (B only); `call_deferred_tool` RT 0→11; `tool_search_tool` RT 8→17; validation messages "`Invalid call_deferred_tool input: …`" (B only) | Verified. That it is offered only in a generic-client tool-search arm (`copilot_cli_tool_search_generic_static_tools` RT 0→4; `GENERIC_CLIENT_TOOL_SEARCH` 1→1) is **Inferred** |
| Removed tools | **None.** All baseline names are still present: `bash`/`powershell` families, `view`, `create`, `edit`, `str_replace_editor`, `apply_patch`, `glob`, `grep`/`rg`, `lsp`, `web_fetch`, `web_search`, code search, `task`, agent tools, `skill`, `ask_user`, `exit_plan_mode`, `task_complete`, `update_todo`, memory, `context_board`, `session_artifacts`, `session_history`, `manage_schedule`, peer-session tools, workflows, `run_program`, canvas, `read_resource`, `catalog_*`, image generation, `submit_security_review_scope`, `report_dreaming_artifact`, `search_code_subagent`, `execution_subagent` | Counts are non-zero on both sides | Verified for known names |

### 2.3 Parameter and description changes

| Tool | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `run_program` | **New optional parameter `description`**: "A 100-200 character hint describing what the program does and why, shown to the user in approval prompts and the timeline." `code` is unchanged. It also became a user setting: `programmaticToolCalling` ("Off by default. Set true or false to override any feature flag or experiment.") | Schema RT `@131606818` (A, `{code}`) against `@142564824` (B, `{code, description}`); `programmaticToolCalling` RT 9→73; `copilot help config` (B only). The experiment `copilot_cli_client_side_programmatic_tool_calling` is RT 1→0 and `copilot_cli_client_side_ptc_arm` is 0→4 | Verified |
| Semantic GitHub code search ("GitHub Code Search" variant) | The long-description variant is **removed**: "Find code by behavior in one GitHub repository's indexed default branch…", with `query` described as "Ask one focused question…" and `repo` as "GitHub owner/name for one verified repository…". The plain `semantic_code_search` schema (`query`: "Natural-language query.") remains | A schema `@131453989` has no twin in B; both phrases RT 1→0; the experiment `copilot_cli_semantic_code_search_factorial` RT 3→0 | Verified. That the A/B test ended in favour of the plain variant is **Inferred** |
| `edit` | Schema unchanged. The long "batch edits" examples block was replaced by one line: "Prefer batching independent edits as separate **edit** tool calls in the same response…" | "`If renaming a variable in multiple places`" RT 1→0; "`You can use the **edit** tool to batch edits`" 1→0; the `EDIT_BATCHING_EXAMPLES_ABLATION` experiment id is gone | Verified |
| `create` | New prompt line "The create tool creates missing parent directories but requires a new file path." It sits beside the old "Create files require parent directories to exist already…" | RT 0→1; experiment `copilot_cli_create_missing_parent_directories` 0→1 | Verified as literal. Which line applies is experiment-gated (**Inferred**) |
| `task` | **No schema change.** Fields `description`, `prompt`, `agent_type`, `name`, `model`, `context_tier` (`default`/`long_context`), `mode`, and the wait-seconds parameter ("Wait up to this many seconds…" 1→1; "`"timeout": Number must be greater than or equal to -1`" 1→1). What changed is the `agent_type` set (section 3) | Context at RT `@142374775` | Verified |
| All other static schemas | **No change.** This covers `grep` (only neighbouring text moved), `view`, `glob`, `web_fetch`, `session_artifacts` (`expected_revision` RT 8→8), shell list and stop (`List shells` 1→1, `Stop shell` 1→1), tool search (`pattern`/`limit`, `query`/`limit`), canvas, `ask_user`, `exit_plan_mode`, workflows, peer sessions and the rest | Byte-equal schema twins | Verified |

### 2.4 Manifest `nativeToolSchemas` entries (18)

| Diff entry | Verdict | Evidence |
| --- | --- | --- |
| changed `Run program` (+description) | **Real** | 2.3 |
| added `Call deferred tool`, `Change session directory` | **Real** | 2.2 |
| changed `params(query,repo)`, `params(query,repo) #2`; added `params(query,repo) #3` | **Real in part.** One semantic-search variant is gone (2.3). The rest is re-keying of the remaining copies | Schema set diff |
| changed `Editing file` | **Real** (description only) | 2.3 |
| removed `List shells`, `Manage session checkpoint artifacts`; added `Stop shell`, `params(content,destination,expected_revision,operation,path,recursive)`, `params(paths,pattern)` | Noise: same schemas, titled differently by neighbouring bytes; title literals 1→1 | Counts |
| changed `params(-A,…,type)` (grep), `params(name)` | Noise: byte-equal schemas; the hash covers following text, such as the new `run_program` title | Schema set diff |
| removed `Blocks`, `Versionfewer elements in array`; added `Blocks/custom/name/function/name`, `Search tools #2` | Noise: titles built from unrelated bytes | Schema set diff |

### 2.5 Experiments that ended or started (selected)

Identifiers are taken from `copilot_cli_*` literals (set diff). Each is Verified as a literal; what it controls is **Inferred** from its name.

- **Gone:**
  - `copilot_cli_remove_task_subagent` (3→0);
  - `copilot_cli_research_subagent_terra` (3→0);
  - `copilot_cli_semantic_code_search_factorial` (3→0);
  - `copilot_cli_client_side_programmatic_tool_calling`;
  - `copilot_cli_static_session_context`;
  - `copilot_cli_task_complete_summary_complement`;
  - `copilot_cli_hydrafusion_*` (rollout, long_context, sticky_root);
  - `copilot_cli_memory_jit_topics`;
  - `copilot_cli_websocket_lost_turn_recovery`.
- **New:**
  - `copilot_cli_code_review_plugin`, `…code_review_default_effort`;
  - `copilot_cli_scoped_shell_list`;
  - `copilot_cli_tool_search_generic_static_tools`;
  - `copilot_cli_client_side_ptc_arm`;
  - `copilot_cli_compaction_goal_preservation`, `…compaction_verbatim_file_paths`, `…responses_native_compaction`, `…mai_code_2_rollover_threshold`;
  - `copilot_cli_next_action_prediction`;
  - `copilot_cli_subagent_sticky_refusal_fallback`;
  - `copilot_cli_trim_system_prompt`, `copilot_cli_trim_sql_guidance`, `copilot_cli_task_guidance_dedupe`;
  - `copilot_cli_post_edit_syntax_check`.

---

## 3. Built-in agents and sidekicks

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `task` agent | **Removed, not renamed and not moved into code.** The YAML is gone; it said "Execute development commands like tests, builds, linters, and formatters. Returns brief summary on success, full output on failure." Its prompt text is RT 0→0 on both sides; only the YAML held it | Tree diff; diff › `builtinAgents` (removed); manifest `builtinAgents` 16 → 15 | Verified |
| Code-defined agent list (the `agent_type` menu) | A: `general-purpose`, `explore`, **`task`** ("Runs verbose commands such as tests, builds, lints, and installs…"), `REMOVE_TASK_SUBAGENT` (the gate), then descriptions for `rubber-duck`, `code-review`, `research`, `rem-agent`. B: `general-purpose explore code-review rubber-duck research rem-agent security-review` (then test sidekicks, `custom-agent`, sidekick names) | RT `@131424036` (A) against `@142365940` (B); "`Runs verbose commands such as tests`" RT 1→0 | Verified |
| What `agent_type` offers now | Built-ins: `general-purpose`, `explore`, `code-review`, `rubber-duck`, `research`, `security-review`, `rem-agent` (only when directed). Also custom agents, plugin agents (`<plugin>:<agent>`), and `code-review:main` when the code-review plugin flag is on. The enum is still built at run time ("`/input_schema/properties/agent_type/enum`" 1→1). A call with an unknown name fails (`unknown_agent` 1→1) | As above | Built-in list Verified. That the exact enum is assembled from this list plus custom and plugin agents is **Inferred** |
| Replacement for task-agent work | `execution_subagent` (tool, unchanged): "MANDATORY: For execution tasks and terminal work such as builds, tests, package installs, and multi-command shell sequences, use execution_subagent…" | `execution_subagent` RT 31→31; "`MANDATORY: For execution tasks`" 2→2 | Verified literal. That it is the intended replacement is **Inferred** (it predates this step) |
| Leftover mention | A new analytics classifier prompt still lists "Built-in subagents (`explore`, `task`, `general-purpose`, `code-review`, `security-review`, `rubber-duck`, `research`)" | RT 0→1 | Verified (classifier text, not routing) |
| `research` | `model: [claude-sonnet-5.5, gpt-6.1-terra]` → `[gpt-6.1-terra, claude-sonnet-5.5]`. Nothing else changed (same file size) | `diff` of the YAML; diff › `agent:research @model` (reorder only); experiment `copilot_cli_research_subagent_terra` RT 3→0 | Verified. "The experiment was adopted" is **Inferred** |
| `code-review`, `explore`, `rem-agent`, `rubber-duck`, `security-review` YAML | **No change** | Tree diff: byte-identical | Verified |
| Sidekicks (9 YAML) | **No change** | `diff -r definitions/sidekick` empty | Verified |
| **New built-in code-review plugin** (embedded in RT; no files under `plugins/`) | Agent `main.agent.md` (name "Code Review"): "Reviews local code changes with an ensemble of AI reviewers that it starts itself, the way Copilot code review does." Tools: `bash, powershell, view, grep, rg, glob, task, read_agent, annotate_diff_line`. It has scope options (`--staged`, `--unstaged`, `--uncommitted`, `--all`, `--base`, `--diff`, `--context`) and effort levels lite, balanced, max and adaptive. A second agent, `reviewer.agent.md` ("Code Review Reviewer", `user-invocable: false`). `/review` now says "Use the task tool with agent_type: "code-review:main"…". The old `agent_type: "code-review"` routing text is still there (1→1). `annotate_diff_line` is used only "as in the Copilot app", so it is a host-supplied tool, not a built-in | "`You are Copilot code review`" RT 0→1; `code-review:main` 0→2; `CODE_REVIEW_PLUGIN` 0→4; `copilot_cli_code_review_plugin` 0→1; "`Adaptive review effort isn't available to you yet`" 0→1; `--effort` 0→12 | Verified as literals. That it is gated by `CODE_REVIEW_PLUGIN` is **Inferred** from both routing texts being present |
| `general-purpose` override rule | Unchanged: "The special `general-purpose` agent is not overrideable" is still in `schemas/api.schema.json` (1→1). The RT copy of the RPC description moved (RT 1→0) | Counts | Verified |

---

## 4. Built-in skills

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Set | Same four: `customize-cloud-agent`, `discover-resources`, `github-pr-media`, `pr-stack`. `builtin/` equals `builtin-skills/` in B | `diff -r` empty | Verified |
| `discover-resources/SKILL.md` | The description example list swaps "database access" for "external design links, tickets". The privacy rule adds "or internal backing catalogue service names or domains in user-facing replies" | `diff` (lines 3, 35) | Verified |
| `pr-stack/SKILL.md` | Whitespace only (two spaces of indentation on line 49) | `diff` | Verified |
| `customize-cloud-agent`, `github-pr-media` | No change | Tree diff identical | Verified |
| Skill loader | **No change.** Keys `licenseallowed-tools` 1→1; length checks 1→1; `copilot help skills` is byte-equal | Counts; `cmp` | Verified |

---

## 5. Plugins

| Plugin | 1.0.118 | 1.0.127 | Evidence | Tag |
| --- | --- | --- | --- | --- |
| `browser-use` | 0.2.1, 20 files | **0.4.0**, 18 files | `.plugin/plugin.json`; diff › `plugins` | Verified |
| `computer-use` | 0.1.97 | **0.1.102** | `plugin.json`, `Info.plist` | Verified |
| `autoimprove` | 0.1.0 | 0.1.0 (same `plugin.json` and `extension.json`). `extension.mjs` +459 bytes; one chunk renamed | Tree diff | Verified |

### 5.1 `browser-use` 0.2.1 → 0.4.0

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Hooks | **`preMcpToolCall` and `agentStop` removed**, leaving `sessionStart` only (the 0.1.0 shape). `hooks.json` 1,609 → 480 bytes; `scripts/browserSessionHook.mjs` deleted | `diff hooks/hooks.json` | Verified |
| MCP tools | **No change (5):** `list_browser`, `list_tabs`, `manage_tab`, `manage_user_tab`, `run_javascript` | The same `Object.freeze({list:…})` literal in both `dist/browser-mcp.cjs`; `.mcp.json` diff empty | Verified |
| Skills | Same four. `browser-use/SKILL.md` 8,230 → 4,796 bytes and `BROWSER-RUN.md` 29,350 → 14,276 bytes (rewritten and shorter: tab lifecycle with keep, release or close, Code Mode, safety). The 1.0.118 "30 idle minutes" wording is in neither. `activate`, `deactivate` and `doctor` are unchanged | `diff -rq` | Verified |
| Distribution | README: now "ships as a built-in plugin" that "requires built-in host provenance and is not installed from a standalone directory via `/plugin install`". Turn it on with `/plugin enable browser-use` and off with `/plugin disable`. Extension and plugin versions are "negotiated at runtime through Browser RPC". `postInstallMessage` was rewritten | `diff README.md`, `plugin.json` | Verified as documentation |
| Built-in plugin setup RPC | "Runs the sessionStart hooks of one built-in plugin without a session" (new in 1.0.118) is gone | RT 1→0 | Verified as literal (protocol analyst should confirm the method) |

### 5.2 `computer-use` 0.1.97 → 0.1.102

`mcp.json` is unchanged (stdio `./computer-use-mcp`). The tools are still `exec_js` and `exec_js_reset` (both strings present in both binaries). The binaries were rebuilt: `computer-use-mcp` +925,600 bytes, app +378,896 bytes. Verified, except that tool behaviour was not compared (Inferred: no change).

### 5.3 Plugin system

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Packaged-plugin list | Unchanged: `plugins/computer-use`, `plugins/browser-use`, `plugins/autoimprove` (CN 2→4 copies each) | CN | Verified |
| `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | Still read (RT 2→2) | Counts | Verified |
| `features.browserUse` / `features.computerUse` | Unchanged (3→3) | Counts | Verified |

---

## 6. MCP

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Config files, schema, transports, precedence | **No change.** `mcp-config.json`, `.mcp.json`, `.github/mcp.json`; `.vscode/mcp.json` still 0 | `copilot help mcp` diff is +3 lines, all about OAuth; RT counts | Verified |
| OAuth | New: "If a configured confidential OAuth client needs a secret, press e on the authentication failure screen to enter the secret and retry." The secret is stored in the credential store, not the config | `copilot help mcp` diff; CN 0→1; `clientSecret` RT 14→17 | Verified |
| Built-in `github-mcp-server` read-only tools | **No change (24)**, identical packed list after `/mcp/readonly`. A new request header literal `Copilot-Harness-Version` is next to it | RT `@132034862` (A), `@143004804` (B); `Copilot-Harness-Version` RT 0→3 | Verified |
| Sandboxed MCP on Windows | New note: packaged (MSIX) apps under `WindowsApps` cannot run in the sandbox; use `sandboxMcpServers: false` | `copilot help sandbox` diff | Verified as documentation |
| Tool cache, server filters, catalog | No change (`COPILOT_MCP_TOOL_CACHE` 1→1, `disabledMcpServers`/`allowedMcpServers` non-zero, catalog literal 1→1) | Counts | Verified |

---

## 7. Hooks

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Event types | **No change (15)** | `api.schema.json` › `HookType` equal | Verified |
| Origins | **No change** (`user`, `repository`, `plugin`, `policy`) | `HookOrigin` equal | Verified |
| File format and locations | **No change.** `copilot help hooks` is byte-equal; "`Invalid hook config version`" 1→1 | `cmp`; count | Verified |
| Hook env vars | **No change.** Same names (`COPILOT_HOOK_ALLOW_LOCALHOST`, `…_ALLOW_HTTP_AUTH_HOOKS`, `COPILOT_HOOK_DEPTH`, `COPILOT_HOOK_DIR`). The RT count fell from 93 to 17 because packed environment-filter lists were de-duplicated | Distinct-name lists; help lines equal | Verified |
| Discovery API | `DiscoveredHook.enabled` now also cites "managed hooks lockdown" (`allowManagedHooksOnly` 10→10 already existed). New definitions `HookResourceRow`, `HooksListResourcesRequest/Result`, `UserSettingsRepoHookSources` (`directories` from `.github/hooks` plus repository `hookDirectories`), `HostAttachmentHookOptions` (16 → 21 hook definitions). New RPC literal `hooks.listResources` (RT 0→1). Protocol analyst's scope | `api.schema.json` diff | Verified |
| Plugin hooks | `browser-use` dropped two hooks (5.1) | — | Verified |

---

## 8. Instructions and memory

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Repository instruction files | **No change.** `REPOSITORY_INSTRUCTION_FILES` lists the same 7 entries in A and B (`CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.claude/rules/**/*.md`, `.github/instructions/**/*.instructions.md`, `.github/copilot-instructions.md`) | CN placeholder text equal | Verified |
| Personal files, "Files and directories" | **No change.** That help section, through the end of the Claude section, is byte-equal | `diff` empty | Verified |
| `CLAUDE.local.md` | Still not read (0 in RT on both sides) | Count | Verified |
| Memory | New note: "Memories belong to your GitHub account, so a separate `COPILOT_HOME` does not isolate them; set this to `false` or pass `--excluded-tools=store_memory,vote_memory`…". The `memory` permission kind now "Matches requests to store or vote on a memory" (A: store only) | `copilot help config`, `copilot help permissions` diffs | Verified as documentation. A behaviour change for voting is **Inferred** |
| `copilot memories` help | Unchanged (not in the changed list) | Help `cmp` | Verified |

---

## 9. Sessions

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Storage layout | **No change** (`events.jsonl`, `workspace.yaml`, `session.db`, `checkpoints/`, `session-store.db`) | Files section byte-equal; literals non-zero on both sides | Verified |
| **`copilot sessions list`** (new) | Options `--local` (default), `--remote` (Mission Control sessions for the signed-in account), `--json` (`{"sessions":[…]}` with `source`, `resumeId`, `taskId`, `name`, `createdAt`, `modifiedAt`, `cwd`, `repository`, `branch`, always present and `null` when absent), `--cwd`, `--repo`, `--limit` 1–100 (default 20). Sorted by newest `modifiedAt`. Plain output is TSV with a header. Exit codes 0/1/2. "Never starts an interactive session or login flow." | `sub-sessions-list.txt`; `copilot help sessions` (+17 lines); CN `sessions list` 0→9, `resumeId` 0→3 | Verified. The command lives in CN, not RT (RT 2→2) |
| Terminal-driven resume (OSC 7577) | New `OSC7577_TOKEN`: on terminals that support the Program Resume Protocol, an interactive local session asks the terminal to run `copilot --resume=<session-id>` after the terminal restarts. The npm loader forwards its pid as `COPILOT_OSC7577_OWNER_PID` | `copilot help environment`; `npm-loader.js` diff; CN `OSC7577` 0→3 | Verified |
| Directory override survives resume | `change_session_directory` moves are kept on resume in the same project; `/cd` ends them | `copilot help parallel-work`; RT tool text | Verified |
| Compaction | Thresholds unchanged (0.8, 0.95), but both now note "Session Memory rollover" replacing compaction for some models (`mai-code-2`). New experiments: goal preservation, verbatim file paths, Responses-native compaction, mai-code-2 rollover threshold | `copilot help environment` diff; experiment ids (2.5); `Session Memory` RT 3→3 (the feature existed already) | Documentation Verified. Behaviour **Inferred** |
| Rewind, fork | No change found. `copilot help commands` and the rest of `copilot help sessions` are unchanged; "`rewind index`" 2→2 | Help `cmp`; counts | Verified for the documented surface |
| Sidebar sessions | ctrl+d quits the CLI and every sidebar session; `/exit` and `sidebar.ctrlCClosesSession` close one session. "Open sessions return when copilot next starts in that folder." | `copilot help input` diff | Verified as documentation (UI analyst's scope) |

---

## 10. Sandbox

All rows come from the diffs of `copilot help sandbox`, `copilot help config` and `copilot help permissions`; RT and CN counts back them where given.

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Per-OS path lists | **New:** `sandbox.userPolicy.filesystem.platforms.{windows,linux,macos}.{readwritePaths,readonlyPaths,deniedPaths,enumeratePaths}`, appended to the common lists on the OS where it runs. WSL counts as `linux`. `/sandbox` dialogs suggest the OS for absolute native paths. `/sandbox policy` shows common, active and inactive branches and the locked managed floor | `enumeratePaths` RT 74→250, CN 6→25; `platforms` RT 11→158 | Verified |
| macOS Mach rules | `extraMachLookups` now accepts dot-terminated prefixes (`….*`). **New** `extraMachRegisters` (names or prefixes that commands may register, for example Chromium IPC) | `extraMachRegisters` RT 0→69, CN 0→7; `MachPortRendezvousServer` RT 0→2 | Verified |
| Git in the sandbox | Newly documented: sandboxed shells isolate global Git config (`GIT_CONFIG_GLOBAL=/dev/null`, `core.excludesFile`, `core.attributesFile`) and reset `credential.helper`. Host author identity is restored only with `auth.git` | `GIT_CONFIG_GLOBAL` RT 5→5 | Behaviour already existed; documentation is new (Verified) |
| Bypass mode | `permissions.disableBypassPermissionsMode` is now boolean (the legacy `"disable"` is still accepted). **New** managed override `sandbox.permissions.disableBypassPermissionsMode` for sandboxed execution | `sandbox.permissions` RT 0→12 | Verified |
| Variable expansion in paths | Clarified: denied paths fail closed on unset variables even if the literal path exists; a literal `$` must be written `$$` | Help only | Verified as documentation |
| Git config, hooks and settings-file lock | No change ("`Git config, hooks and repository settings files are read-only in the sandbox`" 1→1) | Count | Verified |

---

## 11. Custom agents: the new `copilot help agents` topic compared with `research/copilot/runtime.md` §2.3

| Item | Help (1.0.127) | Compared with runtime.md §2.3 and RT | Tag |
| --- | --- | --- | --- |
| File names | `<name>.agent.md`; "a plain `<name>.md` works too". `<name>` is what you pass to `/agent` and `--agent` | §2.3 had only `<name>.agent.md`. Whether plain `.md` is new behaviour was not determined (`.agent.md` CM 2→2, RT 3→6) | Documentation Verified |
| Locations | Project: `.github/agents/` or `.claude/agents/`, in the start folder and each parent up to the repository root (up to the home folder outside a repository); never subfolders. Personal: `~/.copilot/agents/` (`$COPILOT_HOME/agents`). Plugins: `<plugin>:<file name>`. Organization or enterprise agents (`customAgents.defaultLocalOnly` skips them). "`~/.claude/agents/` is never read." `--add-dir` folders are searched too | Matches §2.3. The parent walk, `--add-dir` and the home-folder bound are newly documented | Verified as documentation |
| Precedence | "Files with the same file name are one agent (the name field does not count); the first found wins: personal, then the start folder and its parents (all .github/agents/ first, nearest first), then each --add-dir folder" | Not in §2.3 (new information) | Verified as documentation |
| Frontmatter keys | `description` (required), `tools` (categories `read`, `edit`, `search`, `shell`, `web`, or an MCP server name), `model` (one or a list), `disable-model-invocation`, `user-invocable`, `name`, `reasoning-effort`, `model-policy`, `mcp-servers`, `skills`, `hooks`, `include-custom-instructions`, `strict-tools-list`, `deferred-tool-loading`, `github`, and legacy `infer: false` (meaning `disable-model-invocation: true`). "Any other field is ignored with a warning." | **The RT key list is byte-identical in A and B**: "`mcp-servers infer disable-model-invocation user-invocable model-policy github skills deferred-tool-loading strict-tools-list include-custom-instructions hooks`" (packed, 1→1); `reasoning-effort` 2→2. §2.3 is missing `infer`, `disable-model-invocation`, `user-invocable`, `skills`, `hooks` and `reasoning-effort`, but they already existed in 1.0.118. Update §2.3 | Verified (no runtime change) |
| Validation | 1 MiB limit and malformed-frontmatter error unchanged (1→1) | Counts | Verified |

---

## 12. Claude Code compatibility, and extensions

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| "Claude Code plugins, skills, hooks and settings" help section | **Byte-equal** | `diff` of the section empty | Verified |
| `.claude/` files read | **No change:** `.claude/skills`, `.claude/agents`, `.claude/settings.json`, `.claude/settings.local.json`, `.claude/CLAUDE.md`, `.claude/rules` (RT 1→1 each); `.claude/commands` 1→2 (copies); `.claude-plugin/*` 2→2; `CLAUDE_PLUGIN_ROOT` 9→9 | Counts | Verified |
| Personal `~/.claude/*` | Still not read; the agents help now says so explicitly for agents | Help | Verified |
| Extensions: launch approval | New "Approving an extension launch" section: a "Yes, and always allow" approval is saved per repository or directory. Extensions in `~/.copilot/extensions` can be approved for "any folder under" a folder or for "any repository or folder". `--allow-all-tools`/`--yolo` approve without saving. `/reset-allowed-tools` revokes | `copilot help extensions` diff | Verified as documentation |
| Extensions: module pinning | `extension_bootstrap.mjs` reads `COPILOT_EXTENSION_MODULE_SNAPSHOT` and `COPILOT_EXTENSION_MODULE_SHA256` and loads the extension entry from a snapshot through new resolver `initialize`/`load` hooks. CommonJS and ESM share one cache entry | `diff` of both preload files | Verified as code. That an approval is bound to the exact module bytes is **Inferred** |

---

## Not determined

1. **What starts `copilot-launcher`.** Nothing in the shipped JS or native modules names it. Whether it will replace the Node SEA start-up path is unknown.
2. **Exact gating of the code-review plugin** (`CODE_REVIEW_PLUGIN` / `copilot_cli_code_review_plugin`): who gets `code-review:main` and who keeps the YAML `code-review` agent from `/review`. Both routing texts ship.
3. **Exact runtime `agent_type` enum.** It is built at run time. The list in section 3 is from the code-defined descriptor list; a recorded `tools` array would settle it.
4. **When `call_deferred_tool` is offered** (generic-client tool-search arm or experiment), and the purpose of the RT tool list `run_program change_session_directory dynamic_workflows_manage create edit …` that now includes `change_session_directory` and `edit`.
5. **Whether plain `<name>.md` custom-agent files and the documented discovery precedence are new behaviour** or only newly documented.
6. **`create` parent-directory behaviour.** Both texts ship, and which applies depends on an experiment.
7. **Session Memory rollover and the new compaction experiments.** Only the documentation and identifiers were compared, not the logic.
8. **`next_action_prediction`, `pr_auto` and the new `task_analytics` classifiers.** The modules exist; whether any of them is user-visible in 1.0.127 was not determined.
9. **Other platforms.** Everything here is darwin-arm64.
