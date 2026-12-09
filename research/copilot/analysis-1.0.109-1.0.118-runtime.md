# GitHub Copilot CLI 1.0.109 → 1.0.118: runtime analysis

> **Note added by the lead after verification (2026-12-09).** This report was written against the first build of `verification/diff-copilot-1.0.109-1.0.118.*` (2,247 entries). Two extractor faults found during review were then fixed: 1.0.118 help topics had empty summaries, so `limits`, `logging` and `providers` showed as changed; and an unindented last entry in `help environment` (`COPILOT_SDK_FILE_LOG_PATH`) was filed as native-only. The regenerated diff has **2,244** entries (1,197 additive, 960 neutral, 87 breaking) and 20 help-topic entries (18 changed, 2 added). Counts below that depend on the diff are from the first build.

Checked 2026-12-08 (darwin-arm64). Static reads only: nothing was executed and no user configuration was read.

## Summary

1. **More of the CLI is now native code.** `runtime.node` grew from 122 MB to 184 MB and `cli-native.node` from 10 MB to 28 MB, while `cli-main.js` shrank by 0.8 MB. Voice dictation moved from Node packages (`foundry-local-sdk/`, `pvrecorder/`, `voice-*.js`) into a native helper, `copilot-voice`; the feature is still there. QuickJS was dropped.
2. **Built-in tools: no tool was added, removed or renamed.** Of 97 distinct embedded input schemas, 3 changed: `exit_plan_mode` lost `showFleet` and the `autopilot_fleet` recommendation; `run_dynamic_workflow` changed one description (two schema branches). The `task` tool gained a wait-seconds parameter, and `run_program` may now call shell and file tools. Most of the 22 `nativeToolSchemas` diff entries are extractor noise.
3. **Agents and sidekicks are byte-identical** (16 YAML files). One built-in skill changed (`customize-cloud-agent`, dependency and private-package guidance).
4. **Plugins went from 2 to 3.** `autoimprove` 0.1.0 is new. `browser-use` went 0.1.0 → 0.2.1: the `manage_group` MCP tool is gone (6 tools → 5) and two hooks were added. `computer-use` is unchanged.
5. **Behaviour changes worth knowing:** the default read-only GitHub MCP tool list grew from 21 to 24 (adds `web_search`); `/sandbox enable` now saves the setting, and the sandbox locks `.git/config`, `.git/hooks` and repository settings files (including `.claude/settings.json`); `--resume` with no value no longer always opens the picker; `extensions.mode` became `extensions.enabled`. Hook events (15), the hook file format, instruction files and `.claude/` files read are unchanged.

## Evidence key

| Tag | Meaning |
| --- | --- |
| A, B | `reference/copilot-1.0.109/app/package/` and `reference/copilot-1.0.118/app/package/` (gitignored) |
| RT | `prebuilds/darwin-arm64/runtime.node` in A or B. "RT 0→1" means the quoted literal occurs 0 times in A and once in B (byte search of the whole file) |
| CN | `prebuilds/darwin-arm64/cli-native.node` |
| CM | `cli-main.js` |
| help | `verification/runs/copilot-1.0.109/help/` and `…-1.0.118/help/`; cited as `copilot help <topic>` |
| diff | `verification/diff-copilot-1.0.109-1.0.118.md` |

Counts are occurrences, not lines. Strings in RT are packed without separators, so a literal can sit inside a longer run. Counts in B are often about double those in A because B embeds some text twice; only 0 ↔ non-zero transitions are treated as evidence of a change. **Verified** means the quoted literal, file or diff was read. **Inferred** means the claim is assembled from nearby strings or naming.

Scratch scripts (file-tree diff, literal counter, context reader, schema extractor, sentence diff) were kept in the session scratchpad, not in the repo.

---

## 1. Package layout

### 1.1 Totals

| Item | 1.0.109 | 1.0.118 | Evidence | Tag |
| --- | --- | --- | --- | --- |
| Files in the unpacked app | 283 | 227 | `find -type f` on A and B; matches `members` in `reference/copilot-<ver>/sea-blob.json` | Verified |
| Bytes in the unpacked app | 252,680,848 | 331,912,453 | Sum of file sizes | Verified |
| `copilot.tgz` (the SEA asset) | 100,847,453 | 121,929,880 | `sea-blob.json` › `assets` | Verified |
| Platform binary `copilot` | 198,749,024 | 219,910,624 | `reference/copilot-<ver>/bin/package/copilot` | Verified |
| Node runtime | 24.22.1 | 24.22.3 | Literal `node-v24.22.1` / `node-v24.22.3` in the platform binary | Verified |
| SEA flags and `execArgv` | same | same | `sea-blob.json` is identical apart from sizes and hashes; manifest `nodeRuntime` is equal on both sides | Verified |
| `package.json` | — | `version`, `buildMetadata.gitCommit` (`6bbff9d3` → `24482e5a`), `optionalDependencies` versions; `files` drops `voice-server.js`, `voice-installer.worker.js`, `voice-engine.worker.js`, `foundry-local-sdk/**/*`, `pvrecorder/**/*` | `diff` of the two files; diff › `package` (3 entries) | Verified |

### 1.2 Removed

| Item | Detail | Evidence | Tag |
| --- | --- | --- | --- |
| `foundry-local-sdk/` | 69 files, 18,508,859 bytes (JS SDK, `adm-zip`, `foundry_local_node.node`, `foundry_local_preload.node`, `libfoundry_local.dylib`) | File-tree diff | Verified |
| `pvrecorder/` | 14 files, 649,427 bytes (`@picovoice/pvrecorder-node`, `pv_recorder.node`) | File-tree diff | Verified |
| `voice-server.js`, `voice-engine.worker.js`, `voice-installer.worker.js` | 134,527 + 114,815 + 13,482 bytes | File-tree diff | Verified |
| `prebuilds/…/msal-node-runtime.node`, `libmsalruntime_arm64.dylib`, `libOneAuthInterop.dylib` (+ stamp) | Microsoft sign-in libraries, 19.75 MB together. Replaced by one library (see 1.3) | File-tree diff | Verified |
| `prebuilds/…/QuickJS.LICENSE.txt`, `rquickjs.LICENSE.txt` | The QuickJS engine is no longer linked: `rquickjs` RT 14→0, `QuickJS` RT 6→0 | File-tree diff; RT counts | Verified |

### 1.3 Added

| Item | Detail | Evidence | Tag |
| --- | --- | --- | --- |
| `prebuilds/…/copilot-voice` | 5,909,952-byte native executable | File-tree diff | Verified |
| `prebuilds/…/copilot-voice-assets.<hash>/` | `libfoundry_local.dylib` (16,876,336), `libpv_recorder.dylib` (638,240) and four licence files; `copilot-voice-assets.path` names the folder | File-tree diff | Verified |
| `prebuilds/…/libMicrosoftAuthClientCore.dylib` (+ stamp, version 12.2.0) | 12,768,896 bytes. The old `libOneAuthInterop.dylib` stamp said 12.1.0 | File-tree diff; both `.stamp.json` files | Verified |
| `prebuilds/…/Unicode.LICENSE.txt` | New licence notice | File-tree diff | Verified |
| `plugins/autoimprove/` | 19 files (section 5) | File-tree diff | Verified |
| `plugins/browser-use/scripts/browserSessionHook.mjs` | 145,434 bytes (section 5) | File-tree diff | Verified |
| `schemas/extension-manifest.schema.json` | 10,295 bytes: schema for an extension's `extension.json` | File-tree diff | Verified |
| `copilot-sdk/` | 4 new `.d.ts` files (`generated/options-compatibility.d.ts`, `jsonValue.d.ts`, `optionsCompatibility.d.ts`, `settingsJson.d.ts`); 34 → 38 files. Protocol analyst's scope | File-tree diff | Verified |

### 1.4 Changed size (selected)

| File | 1.0.109 | 1.0.118 | Tag |
| --- | --- | --- | --- |
| `prebuilds/…/runtime.node` | 122,390,384 | 184,105,344 (+61,714,960) | Verified |
| `prebuilds/…/cli-native.node` | 10,373,296 | 28,163,584 (+17,790,288) | Verified |
| `cli-main.js` | 8,881,871 | 8,059,621 (−822,250) | Verified |
| `prebuilds/…/copilot-runtime` | 453,584 | 633,232 | Verified |
| `tgrep/bin/darwin-arm64/tgrep` | 14,716,640 | 14,752,736 | Verified |
| `preloads/extension_bootstrap.mjs` | 3,600 | 5,831 | Verified |
| `changelog.json` | 1,918,183 | 2,444,952 | Verified |

Unchanged (`diff -rq` empty): `animations/`, `assets/`, `queries/`, `webview/`, `definitions/`. Same size on both sides (content not hashed): `ripgrep/` and all 18 `tree-sitter*.wasm` files. 143 files have the same size on both sides. Verified. Note: `animations/` exists in **both** versions (1 file, 4,887 bytes); it was not removed.

### 1.5 Voice: gone or moved?

**Moved, not removed.**

| Claim | Evidence | Tag |
| --- | --- | --- |
| The `/voice` command and `voice.*` settings are documented in both versions | `copilot help commands` ("`/voice               Manage voice mode (dictation transcription via Foundry Local)`"), `copilot help config` (`voice.enabled`, `voice.selectedModel`, `voice.selectedDevice.*`), same lines in both | Verified |
| In A, voice ran in Node: `cli-main.js` loads `foundry-local-sdk` and `@picovoice/pvrecorder-node` from the app folder | CM in A: "`const __foundryEntrypoint = __path.join(__appPath, "foundry-local-sdk", "index.js");`"; `foundry` CM 8→0, `pvrecorder` CM 3→0 | Verified |
| In B, the native module starts the `copilot-voice` helper and talks to it over a socket or stdio | CN in B: "`native voice service exited with`", "`COPILOT_VOICE_SERVICE_CONFIG--stdio`", "`copilot-voice.path`", "`voice child started`"; `copilot-voice` CN 0→3 | Verified |
| The same two native libraries (Foundry Local, PvRecorder) ship, now as plain dylibs beside the helper | File names in `copilot-voice-assets.<hash>/` | Verified |

### 1.6 Why `runtime.node` grew

| Mach-O section | 1.0.109 | 1.0.118 | Growth |
| --- | --- | --- | --- |
| `__TEXT,__text` (machine code) | 94,833,132 | 125,486,884 | +30,653,752 |
| `__TEXT,__eh_frame` (unwind data) | 49,584 | 19,504,056 | +19,454,472 |
| `__TEXT,__const` (constants, embedded text) | 19,437,680 | 27,585,848 | +8,148,168 |
| `__TEXT,__unwind_info` | 441,024 | 2,109,680 | +1,668,656 |
| `__DATA_CONST,__const` | 5,477,960 | 6,944,824 | +1,466,864 |

Source: `size -m -x` on both files. Verified. These five sections account for 61.4 MB of the 61.7 MB growth.

Reading of the numbers:

- **About half is more code** (+30.7 MB). Embedded Rust source paths (`src/runtime/src/…`) show 503 paths new in B and 252 gone from A (1,778 → 2,029 distinct paths). New module folders include `js_engine/` (25 files), `mcp_host_base/` (18), `mcp_transport_engine/` (12), `mcp_host_native/` (11), `host_transport_runtime/` (8), `session_registry_runtime/` (6), `builtin_tool_contract/` (5), `edit_syntax_check/`, `indexed_search/`, `import_engine/`. Verified as literals; the paths only appear for files that contain panic or log sites, so this is a sample, not a full file list.
- **About a third is unwind tables** (+21.1 MB in `__eh_frame` and `__unwind_info`). That is a build-setting change, not new behaviour. **Inferred.**
- **Logic moved from JavaScript to native.** `.claude/skills` is CM 1→0 and RT 0→1; `.agents/skills` is CM 2→0; `.claude/agents`, `.claude/commands`, `.claude/settings.json` and `.claude/settings.local.json` are each RT 0→1. `cli-main.js` shrank at the same time. **Inferred** that discovery of skills, agents, commands and settings moved into the runtime.
- **An in-house JavaScript interpreter replaced QuickJS** for `run_program` (source paths `src/runtime/src/js_engine/{syntax/lexer.rs, syntax/parser/mod.rs, interpreter/…, heap/gc.rs, builtins/…}`; `rquickjs` 14→0). **Inferred** from module names; no decisive literal ties `js_engine` to `run_program`.
- `cli-native.node` grew for the same reasons plus the voice client and more help text (2 new help topics; `copilot-voice` CN 0→3). **Inferred**; its sections were not broken down.

---

## 2. Built-in tools

### 2.1 Method

1. Every tool name in the 1.0.117 baseline study (`research/copilot/runtime.md` §1.2) was counted in RT of A and B. Of 80 names tried, 74 occur in both versions and 6 in neither (`ide_diagnostics` and five guesses); none is present on one side only. Verified.
2. All embedded input schemas starting `{"type":"object","properties":{` were extracted from both RT files and compared by content: 104 copies (97 distinct) in A, 150 copies (99 distinct) in B. Three schemas in A have no identical twin in B; five in B have none in A. Verified.
3. Prose in the schema regions was split into sentences; a sentence counts as added or removed only if a whole-file search of the other version finds no copy.

Limits: schemas built at run time (`bash`, `task`, `sql`, `store_memory`, `web_search`) are not caught by step 2; step 3 covers them only in part.

### 2.2 Added, removed, renamed

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Tool names | **None added, removed or renamed.** | Step 1 above. Manifest `builtinTools` is equal on both sides (36 entries each); the diff has no `builtinTools` section | Verified for the known names. A tool with a brand-new name that appears in no static schema would not be found by this method |

### 2.3 Parameter and description changes

| Tool | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `exit_plan_mode` ("Plan ready for review") | Parameter `showFleet` (boolean) removed. `recommendedAction` enum lost `autopilot_fleet`; its description lost the sentence about fleet. Remaining parameters: `summary`, `recommendedAction` | Schema at RT `@99586288` (A) vs `@131536786` (B). `showFleet` RT 10→2. Prose "``set `showFleet` to also offer the autopilot + /fleet option``" RT 1→0. `copilot help parallel-work` dropped "approving it can offer \"Accept plan and continue in Autopilot execution mode + /fleet\"" | Verified. `autopilot_fleet` still occurs in RT (12→10) and CM (3→3), so the value survives elsewhere (not determined where) |
| `run_dynamic_workflow` ("Run workflow") | `limits` description only: "The user approves every run…" became "The user approves each run and sees its effective limits first, unless all tool permissions are pre-approved, in which case the run starts without review." No parameter change | Both `oneOf` branches, RT `@99602907`/`@99604622` (A) vs `@131559886`/`@131561691` (B) | Verified |
| `open_canvas`, `list_canvas_capabilities` | A second copy of each schema appears with `canvasId` described as coming "from the latest `<available_canvases>` reminder" instead of "from the `<canvases>` section". The old wording is still present too. Same parameters | RT `@131571442`, `@131573990` (B). `<available_canvases>` RT 0→15 | Verified |
| `task` | New integer parameter: "`Wait up to this many seconds for the first answer. -1 (default): sync with no caller deadline. 0 starts a background agent and returns immediately.`" The prompt hint "`Task, essential context, and constraints.`" is new (the old "`Task; include complete context.`" is also still present). `context_tier` now shows the values `default` and `long_context` beside it | New sentence RT 0→1 (`@131432843`). Validation message "`"timeout": Number must be greater than or equal to -1`" RT 0→1 | Text Verified. That the parameter is named `timeout` is **Inferred** from the validation message |
| `run_program` | **Shell and file tools may now be called inside a program** ("`shell and file tools can be called inside a program`", RT 0→1); A said "`terminal tools, and recursive run_program calls are direct-only`" (`terminal tools` RT 1→0). Images from child tools are now shown to the model after the program ends ("`Images from successful tools are shown`", RT 0→1). Removed: "`Uncorrelated MCP elicitation is cancelled`", "`Array helpers require actual arrays`" (both RT 1→0). New usage paragraph "`one JavaScript program`" (RT 0→1). Schema (`code`) unchanged | RT `@99646586` (A), `@131606807` (B) | Verified |
| All other tools with a static schema (`ask_user`, `view`, `create`, `edit`, `str_replace_editor`, `glob`, `grep`, `web_fetch`, `lsp`, `skill`, `read_agent`, `write_agent`, `list_agents`, `stop_agent`, `context_board`, `session_artifacts`, `session_history`, `manage_schedule`, peer-session tools, `catalog_*`, `read_resource`, `invoke_canvas_action`, `update_todo`, `task_complete`, `fetch_copilot_cli_documentation`, tool search, image generation, `submit_security_review_scope`, `report_dreaming_artifact`, `search_code_subagent`, `execution_subagent`, `read_file`/`file_search`/`grep_search`/`semantic_search`) | **No schema change** | Step 2: every A schema other than the three above has a byte-equal twin in B | Verified |
| `bash` / `powershell` family | No change found ("`Detached commands cannot run inside the sandbox`" RT 3→4; "`Run it without detach so the sandbox can be enforced`" RT 1→1) | Sentence diff filtered on shell terms returned no real additions | Inferred (run-time schema not readable) |

### 2.4 Manifest `nativeToolSchemas` entries (22): which are real

| Diff entry | Verdict | Evidence |
| --- | --- | --- |
| changed `Plan ready for review` (−`showFleet`, ~`recommendedAction`) | **Real** | 2.3 |
| changed `Run program` (description hash) | **Real** (description text) | 2.3 |
| changed `params(name)`, `params(query,repo)` (description hash, `@mentions`) | Noise: the schema bytes are equal; the hash covers neighbouring text | Step 2 |
| removed `Execution subagent` | Noise: "`Execution subagent`" RT 5→5; "`Runs terminal commands in a constrained execution-only subagent`" RT 1→1 | Counts |
| removed `params(actionName,input,instanceId)`; added `Invoking canvas action`, `… #2` | Noise: same schema, now titled | Step 2 |
| added `Blocks`, `Versionfewer elements in array` | Noise: titles made from unrelated neighbouring bytes | Step 2 |
| added `GitHub Code Search #2`, `params(limit,query) #2`, `params(description,query)`, `params(max_length,raw,start_index,url)`, `params(server,skill,uri) #2`, two `params(-A,…,type)` entries, three `params(canvasId,extensionId) #n`, two `params(canvasId,extensionId,input,instanceId) #n` | Noise except for one new wording variant each of `open_canvas` and `list_canvas_capabilities` (2.3). The rest are extra copies: B holds 150 schema copies against 104 in A, for 99 against 97 distinct | Step 2 |

The run-time `run_dynamic_workflow` description change (2.3) is real but is **not** in the manifest diff.

### 2.5 System-prompt changes that affect tool use

All Verified as literals (RT counts in brackets); the effect on the model is Inferred.

- **"State notes".** B delivers the lists of available agents, skills and canvases as notes that supersede earlier ones: "`state note`" (0→22), "`Current skill catalog, superseding every earlier skills note.`", "`Current task agents and models, superseding every earlier agents note.`" (`superseding every earlier` 0→2), `<skills>` (0→8).
- **Denied actions.** "`If an effect is denied, never retry, rephrase, repackage, or bypass that effect unless a later message from the user asks for it`" (B only).
- **`task_complete` summaries** must not repeat what the user already saw ("`After a prior visible response, the summary is not a recap.`", B only).
- **Security review routing.** "`While security-review is listed`, for /security-review or explicit requests to find exploitable vulnerabilities, invoke security-review first" (0→1).
- **Sandbox git guidance** for the model (section 10).

---

## 3. Built-in agents and sidekicks

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `definitions/*.agent.yaml` (7: `code-review`, `explore`, `rem-agent`, `research`, `rubber-duck`, `security-review`, `task`) | **No change** in tools, models or prompts | `diff -r A/definitions B/definitions` is empty; the hash over all 16 files is equal; manifest `builtinAgents` equal (16 entries); no `builtinAgents` section in diff | Verified |
| `definitions/sidekick/*.yaml` (9: `cloud-session-search`, `github-context`, `github-context-memory`, `session-search`, `subconscious-agent`, four `test-sidekick-*`) | **No change** | Same `diff -r` | Verified |
| Code-defined `general-purpose` agent | Still present, still not overridable | "`agent is not overrideable`" RT 1→1 | Verified |
| Custom-agent frontmatter keys | No change found: `model-policy`, `deferred-tool-loading`, `strict-tools-list`, `include-custom-instructions`, `github.toolsets`, `github.permissions` present in both; "`file exceeds the 1 MiB size limit`" 1→1 | RT counts | Verified for these keys; a new key would not be detected |
| Tool aliases for custom agents (`notebookread`, `multiedit`, `runsubagent`) | No change | Each RT 1→1 | Verified |

Because the definitions are identical, any difference in how the built-in agents behave comes from the runtime prompt changes in 2.5, not from the YAML.

---

## 4. Built-in skills

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Set of skills | Same four: `customize-cloud-agent`, `discover-resources`, `github-pr-media`, `pr-stack`. `builtin/` equals `builtin-skills/` in B | Directory listings; `diff -r B/builtin B/builtin-skills` empty | Verified |
| `discover-resources`, `github-pr-media`, `pr-stack` | No change | `diff -r A/builtin-skills B/builtin-skills` reports only `customize-cloud-agent/SKILL.md` | Verified |
| `customize-cloud-agent/SKILL.md` | 18,679 → 19,375 bytes. Three edits, all in the `copilot-setup-steps.yml` guidance: (1) the note that the workflow "will automatically be run as a normal GitHub Actions workflow" is replaced by a caution that its status shows only that the steps passed, not that the project can use its dependencies; (2) the dependency paragraph now tells the agent to read the manifest, README and CI, restore dependencies even on a cache miss, and run the cheapest build, import or test that uses them; a new paragraph covers private dependencies (use existing read-only access, keep private names off public proxies, no credentials to untrusted pull requests, fail the fetch step rather than skip it); (3) the example workflow gains a "Check TypeScript imports" step (`npm run typecheck`). Frontmatter unchanged | `diff` of the two files (lines 87, 101–104, 126–129); diff › `builtinSkills › customize-cloud-agent` | Verified |
| Skill loader | Frontmatter keys unchanged (`allowed-tools`, `disable-model-invocation`, `user-invocable`, `argument-hint` present in both). Documented discovery order in B: `.github/skills/`, `.agents/skills/`, `.claude/skills/`, then personal | RT counts; `copilot help skills` (B) | Verified for B. A has no `skills` help topic; that A used the same order is **Inferred** from the unchanged Claude Code section of `copilot help config` |

---

## 5. Plugins

| Plugin | 1.0.109 | 1.0.118 | Evidence | Tag |
| --- | --- | --- | --- | --- |
| `computer-use` | 0.1.97 | 0.1.97, **byte-identical** (11 files) | `diff -r` empty | Verified |
| `browser-use` | 0.1.0, 19 files | **0.2.1**, 20 files | `.plugin/plugin.json`; diff › `plugins › browser-use` | Verified |
| `autoimprove` | absent | **0.1.0**, 19 files | diff › `plugins › autoimprove` (added) | Verified |

`diff -rq` of `plugins/` between 1.0.117 and 1.0.118 is empty, so all three plugins in B are the ones already described in `research/copilot/runtime.md` §4.3. Verified.

### 5.1 `browser-use` 0.1.0 → 0.2.1

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Description | "GitHub Copilot Browser Use plugin." → "Browser Use is currently in preview." | `.plugin/plugin.json` | Verified |
| MCP server config | No change | `diff` of `.mcp.json` empty | Verified |
| MCP tools | **Six → five: `manage_group` removed.** Remaining: `list_browser`, `list_tabs`, `manage_tab`, `manage_user_tab`, `run_javascript` | `dist/browser-mcp.cjs`: A has "`Object.freeze({list:"list_browser",group:"manage_group",listTabs:"list_tabs",tab:"manage_tab",userTab:"manage_user_tab",run:"run_javascript"})`"; B has the same object without `group`. `manage_group` occurs 2 times in A's file and 0 in B's | Verified |
| Model | "Task Groups" are gone from the instructions. A's skill said "Use the six Browser tools as one peer-owned Task Group lifecycle" and required finalizing the group. B works with tabs only: Agent Tabs persist across turns and return to the user after 30 idle minutes; User Tab claims expire after 10 idle minutes; a tab is finished by keep, release (`manage_tab({action:"release",tabId})`) or close | `diff` of `skills/browser-use/SKILL.md` and `BROWSER-RUN.md` | Verified |
| Hooks | A: `sessionStart` only. B adds `preMcpToolCall` (matcher `browser-use/.*`, runs `dist/browser-mcp.cjs --session-hook=pre-mcp`, 10 s timeout) and `agentStop` (runs the new `scripts/browserSessionHook.mjs`, 3 s timeout, always exits 0) | `diff` of `hooks/hooks.json` (480 → 1,609 bytes) | Verified |
| Skills | Same four (`activate`, `browser-use`, `deactivate`, `doctor`). `browser-use` rewritten as above; `doctor` adds WSL guidance for `browser-prerequisite`; `activate` and `deactivate` SKILL.md unchanged | `diff -rq` | Verified |
| `channel.json` | No change | `diff` empty | Verified |

### 5.2 `autoimprove` 0.1.0 (new)

| Item | Finding | Evidence | Tag |
| --- | --- | --- | --- |
| Manifest | Root `plugin.json`: `name`, `description` ("Prepare review-only local performance improvement workflows with private Windows/C# evaluator execution."), `version`, `"extensions": "extensions/"`. No MCP server, hooks or skills | `plugins/autoimprove/plugin.json` | Verified |
| What it exposes | One extension with a lazy manifest (`extension.json`: `schemaVersion: 1`, `initialization: "module"`) declaring the slash command `/autoimprove [check | resume | refresh | status | diff | cancel]` | `extensions/autoimprove/extension.json` | Verified |
| Contents | `extension.mjs`, five chunk files, nine Jinja prompt files (`agent`, `idea_seeder`, `idea_refiner`, `idea_matcher`) and a tool-free workflow agent (`workflow-agents/autoimprove-source-data-only.md`) | File-tree diff | Verified |
| Runtime wiring | The native module lists it beside the other two: "`plugins/computer-useplugins/browser-useplugins/autoimprove`" (CN, `autoimprove` 0→2); RT has the source paths `…/session_control/implementation/autoimprove_execution.rs` and `packaged_trusted_extensions.rs` (`packaged_trusted_extensions` 0→1) | CN, RT | Verified. That it is loaded as a trusted packaged extension without a launch prompt is **Inferred** from the file name |

### 5.3 Plugin system

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Manifest locations | No change: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` present in both | RT counts (non-zero both sides) | Verified |
| Built-in plugin setup | New RPC description "`Runs the sessionStart hooks of one built-in plugin without a session`, so that the plugin can do its host setup before the first turn." | RT 0→1 | Verified |
| Managed switch | `features.browserUse` joins `features.computerUse` as a managed-settings leaf ("False disables the entire bundle") | `features.browserUse` RT 0→3 | Verified |
| `--plugin-dir` | Now also loads the plugin's language servers for that run | `copilot help lsp` diff | Verified |

---

## 6. MCP

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Config files | **No change**: `~/.copilot/mcp-config.json`, `.mcp.json`, `.github/mcp.json`, `--additional-mcp-config`. `.vscode/mcp.json` still not read | `copilot help mcp` diff changes only wording around these lines; `.mcp.json`, `.github/mcp.json`, `mcp-config.json` non-zero in RT on both sides | Verified |
| JSONC | The help now states it: "workspace files and `mcp-config.json` are read as JSONC". Also new advice: copy `.vscode/mcp.json` to `.mcp.json` and rename `servers` to `mcpServers`; "with `servers` the CLI loads none of them" | `copilot help mcp` (B) | Verified as documentation. Whether A already accepted JSONC is not determined |
| Schema and transports | **No change** found: `type` `local`/`stdio`/`http`/`sse`, `tools` filter | The help diff has no change in the schema block; `streamable` RT 29→33 | Verified from help; RT only confirms the transports exist in both |
| Precedence | No change | Help diff | Verified |
| Built-in `github-mcp-server`: default read-only tools | **21 → 24.** Added `web_search`, `search_repositories`, `get_workflow_run`. A: `get_file_contents, search_code, get_copilot_space, list_copilot_spaces, search_users, list_branches, list_commits, get_commit, issue_read, list_issues, search_issues, pull_request_read, list_pull_requests, search_pull_requests, actions_list, actions_get, get_job_logs, list_workflow_runs, list_workflows, get_workflow_run_logs, get_workflow` | The packed list that follows "`/mcp/readonly`" at RT `@99918210` (A) and `@132034862` (B) | Verified as literals; the split into names is **Inferred** because the names run together |
| Built-in server: Azure DevOps | New: "In a repository whose only remote is Azure DevOps, it offers only web search." | `copilot help mcp` (B); RT "Preserves invocation tool overrides, shell filters, `Azure DevOps` narrowing" (`Azure DevOps` 0→2) | Verified |
| Built-in server: documentation | The help gained a "Built-in GitHub MCP server" section (read-only by default; `githubMcpToolsets`, `githubMcpTools`, `enableAllGithubMcpTools` and the three flags make it read-write; `/mcp disable github-mcp-server`; a server you add under that name replaces it; off under an org policy that disables MCP) | `copilot help mcp` diff (+19 lines) | Verified as documentation. Whether these controls are new in this step was not checked in A |
| OAuth | Re-sign-in now also happens when "the server asks for access your saved sign-in does not cover" | `copilot help mcp` diff | Verified |
| Tool cache | `COPILOT_MCP_TOOL_CACHE` and per-server `disableToolCache` are newly documented, but both literals are RT 1→1 | `copilot help environment` diff; RT counts | Verified: documentation only, not new behaviour |
| Tool filtering | No change: `disabledMcpServers`, `allowedMcpServers` present in both | RT counts (non-zero both sides) | Verified |
| Known-server catalog | Still present: `azure-mcp-server`, `playwright`, `sequentialthinking`, "`built-in MCP server catalog must be a JSON object`" (1→1) | RT counts | Verified that it exists in both; its contents were not compared tool by tool |
| Sandbox interaction | `sandbox.sandboxMcpServers` text now says a sandboxed session "connects to remote (HTTP) servers only at hosts those rules allow" | `copilot help config` diff | Verified |

---

## 7. Hooks

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Event types | **No change: 15.** `preToolUse, preMcpToolCall, postToolUse, postToolUseFailure, userPromptSubmitted, userPromptTransformed, sessionStart, sessionEnd, errorOccurred, agentStop, subagentStart, subagentStop, preCompact, permissionRequest, notification` | `schemas/api.schema.json` › `definitions/HookType/enum` is the same list in A and B | Verified |
| Hook origins | No change: `user`, `repository`, `plugin`, `policy` | `definitions/HookOrigin` equal | Verified |
| File format | **No change.** `{"version":1,"hooks":{…}}` with `type: "command"`, `bash`, `powershell`, `matcher`, `env`, `timeoutSec` | "`Invalid hook config version`" RT 1→1; `browser-use/hooks/hooks.json` uses this shape in both A and B; `copilot help config` in A and B: "`hooks`: inline hook definitions, keyed by event name (same schema as .github/hooks/*.json)" | Verified |
| Locations | No change: `~/.copilot/hooks/`, `.github/hooks/*.json`, `hooks` key of user or repository `settings.json` (including `.claude/settings.json`), plugin `hooks/hooks.json` | `copilot help hooks` (B) against `copilot help config` (A) lines on `hooks`, `hooks/` and `.claude/settings.json` | Verified |
| Help | **New topic `copilot help hooks`** (3,294 bytes). It gathers what A spread across `config` and `environment`. Statements not found in A's help: the longer list of Claude Code event names that get Claude field names (adds `PostToolUseFailure`, `SessionEnd`, `ErrorOccurred`, `SubagentStop`, `PreCompact`), and the note that `PermissionRequest`, `SubagentStart` and `Notification` keep camelCase | Help listing diff (`topic-hooks.txt` only in B); `copilot help config` (A) names only `PreToolUse`, `PostToolUse`, `UserPromptSubmit`, `Stop`, `SessionStart` | Verified as documentation. Whether A's runtime already mapped the extra names is not determined (`PreToolUse` RT 3→3, `SubagentStart` RT 8→9) |
| `disableAllHooks` | Description tightened: "when set in the primary repository's settings, disables user, primary repository, and plugin hooks; managed policy hooks still run. An additional trusted repository's setting disables only that repository's hooks." A said only "disable all hooks (repo-level and user-level)" | `copilot help config` diff | Verified as documentation; a behaviour change is **Inferred** |
| Hook API schema | Two new types: `SessionOpenHookOptions`, `SessionUpdateHookOptions` (14 → 16 definitions with "hook" in the name). Protocol analyst's scope | `schemas/api.schema.json` | Verified |
| Notification hook | New RPC description "`Fires the notification hook` with the runtime-captured message and original owner." | RT 0→1 | Verified |
| Hook environment variables | No change (`COPILOT_HOOK_*`) | `copilot help environment` lines matching `COPILOT_HOOK` are equal | Verified |
| New `env` setting | Variables in the new top-level `env` setting are added to every process the CLI starts, hooks included; a hook's own `env` block wins | `copilot help config` (B) has an `` `env` `` entry; A has none | Verified |

---

## 8. Instructions and memory

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Repository instruction files | **No change in what is read.** The documented list gained `.claude/CLAUDE.md`, but A already read it | CN placeholder `"REPOSITORY_INSTRUCTION_FILES"`: A lists `CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.claude/rules/**/*.md`, `.github/instructions/**/*.instructions.md`, `.github/copilot-instructions.md`; B adds `.claude/CLAUDE.md` after `CLAUDE.md`. `.claude/CLAUDE.md` is RT 1→1, and A's `copilot help config` already says "instructions in `CLAUDE.md`, `.claude/CLAUDE.md` and `.claude/rules/`" | Verified |
| Other files | No new instruction file names found. `CLAUDE.local.md` is 0 in RT, CN and CM of both versions | Counts | Verified |
| Personal files and extra dirs | No change (`~/.copilot/copilot-instructions.md`, `~/.copilot/instructions/*.instructions.md`, `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`) | "Files and directories" appendix of `copilot help config` differs by the one line above only | Verified |
| Nested `AGENTS.md`, limits, source tags | No change: "`nested AGENTS.md`" (2→2), "`Stopping instruction discovery after reaching the entry limit`" (1→1), `vscode-instructions`, `child-instructions` present in both | RT counts | Verified |
| New prompt rule | The model is told not to search "ancestor directories, or `sibling worktrees for` `AGENTS.md` or other instruction files unless the user's task explicitly requires it" | "`sibling worktrees for`" RT 0→1 | Verified |
| Memory commands and settings | No change | `copilot memories` and `copilot memories import` help pages are byte-equal; `store_memory`, `vote_memory`, `read_memories` present in both | Verified |
| Memory prompt | The "topic files" memory prompt ("Read `…/index.md` first and open the topic files…") exists in both (`/index.md` RT 1→2) | RT counts | Verified that it exists in both; wording not compared |

---

## 9. Sessions

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Storage layout | **No change.** `session-state/<session-id>/` with `events.jsonl`, `workspace.yaml`, `plan.md`, `session.db`, `checkpoints/`, `files/`; `session-store.db`; `logs/` | "Files and directories" appendix of `copilot help config` is equal apart from one instruction-file line; all names non-zero in RT on both sides | Verified |
| `--continue` | Now also "skipping any session open in another Copilot process" | `copilot help sessions` diff; "`skipping any session open`" CN 0→1 | Verified |
| `--resume` with no value | A: "open the session picker." B: "open the session picker when there is more than one session to choose from; otherwise resume the only local session, or start a new one if there is none." `/resume` with no value still always opens the picker | `copilot help sessions` diff | Verified |
| Approvals across resume | The prompt choice now reads "Yes, and approve <command> for this session (including after resume)" (A: "for the rest of the running session"); "Session URL approvals are not saved to settings, but still apply when you resume that session." | `copilot help permissions` diff; "`including after resume`" CN 0→1 | Verified |
| Rewind, undo, fork | No change | The rest of `copilot help sessions` is equal; the lines of `copilot help commands` that mention compact, checkpoint, rewind, `/undo`, `/resume` or `/fork` are equal; `history_list_rewind_points`, `history_preview_rewind` RT 2→2; "`rewind index`" RT 2→2 | Verified |
| Compaction | No change found. The `COMPACTION` and `BUFFER_EXHAUSTION` lines in `copilot help environment` are equal; "`Invalid compaction settings`" 2→2; `pre_compact_hook` 2→2 | Help and RT counts | Verified for the documented thresholds. Internal compaction logic was not compared |
| Model switch and compaction | New text: "If the conversation is over that model's prompt limit, Copilot first offers to summarize it, to switch with a long-window tier … or to keep the current model."; "Changing contextTier requires compaction." | RT sentences present in B with no copy in A | Verified as literals; behaviour **Inferred** |
| Mid-session context notes | New notes tell the model when the workspace, extra directories, tools on PATH, connected IDE or session files changed ("Current workspace, superseding the starting workspace and every earlier workspace note:") | RT, B only | Verified |

---

## 10. Sandbox

All rows come from the diff of `copilot help sandbox` and `copilot help config` unless stated. Verified as documentation; RT and CN literals are given where found.

| Item | Change | Extra evidence |
| --- | --- | --- |
| Enabling | `/sandbox enable` now "also saves the setting for new sessions". New `/sandbox enable session` enables it for one session, as `--sandbox` does; it is also the documented way to test host support | "`enable session`" CN 0→2 |
| Still off by default | No change | Opening paragraph unchanged |
| **Git and settings lock** | New help section "Git config and hooks": inside a repository the sandbox keeps `.git/config`, `.git/hooks`, the `core.hooksPath` directory and, once a linked worktree exists, `.git/worktrees` read-only. It also locks the repository settings files that exist: `.github/copilot/settings.json`, `.github/copilot/settings.local.json`, `.claude/settings.json`, `.claude/settings.local.json`. `git remote add`, `git config` writes, `git push -u` (upstream not saved) and `git worktree add/remove/prune` fail. "No sandbox setting lifts it." | "`Git config, hooks and repository settings files are read-only in the sandbox`" RT 0→1, CN 0→1; "`is git config, git hooks or a repository settings file, which the sandbox keeps read-only`" RT 0→1; a matching model prompt is new in RT. The baseline spec dates the settings-file lock to 1.0.117 |
| Default filesystem policy | A: read-only access to the working directory, PATH directories, temp directory "and your user profile". B: working directory and temp directory; PATH directories and developer-tool locations only while `allowDevToolAccess` is on; always the session log, images, process logs, personal skill directories (read-only) and the session `files/` directory (read/write). "Your home directory is not granted as a whole." | `allowDevToolAccess` RT 8→68 |
| Developer-tool access | Cargo's and pnpm's whole home are now granted (A excluded Cargo's config and credentials). `~/.gnupg` joins the excluded credential stores. Commands that run `az` get read/write access to the Azure CLI config directory | `AZURE_CONFIG_DIR`, `PNPM_HOME` RT 1→1 |
| New settings | `sandbox.userPolicy.network.extraCaCertificates`, `sandbox.userPolicy.seatbelt.extraMachLookups` (macOS Mach service names), `sandbox.userPolicy.capabilities` (Windows, default `["packageQuery"]`) | Set difference of `` `sandbox.*` `` keys in `copilot help config`: exactly these three. `extraCaCertificates` RT 0→68; `packageQuery` RT 0→6; `extraMachLookups` RT 3→65 (existed internally in A) |
| Path settings | `readwritePaths`, `readonlyPaths`, `deniedPaths` now describe variable expansion and globs; a `deniedPaths` glob "that matches more than 100 paths … is refused and sandboxed commands do not run" | "`more than 100 paths`" CN 0→2 |
| macOS | Requires macOS 15 or later (now stated). The host check is described as probing Seatbelt's `sandbox_init`, where A said `sandbox-exec`. If policy denies the shell's working directory the command is refused before the shell starts. Direct TCP to local ports only when outbound is allowed and no host rules apply | `sandbox-exec` CN 2→0; `sandbox_init` RT 7→7 |
| Linux | "Not supported on Alpine Linux or other musl-based distributions." The private network namespace is needed only when the policy allows network access. Longer prerequisite list (`ip`, `nf_conntrack`, user and network namespaces) | `nf_conntrack`, `apparmor_restrict_unprivileged_userns` RT 1→1 |
| Windows | A build number alone does not prove capability; an `E_NOTIMPL` error means the OS capability is off | Help only |
| Policy | New: a managed policy with `failIfUnavailable: true` blocks the session on an unsupported host. A sandbox requirement delivered through GitHub (not managed settings, MDM or a policy helper) is skipped on such a host, unless `forceRemoteSettingsRefresh` is set and the refresh fails | `failIfUnavailable` RT 5→10; `forceRemoteSettingsRefresh` RT 7→16 (both existed in A) |
| `/sandbox policy` | Now shows which credential source sandboxed `gh` uses, effective loopback access and Mach names | Help only |
| Sign-in inside the sandbox | New help section "Signing in to tools" (use device-code flows; add the credential folder to `readwritePaths`) | Help only |
| New `env` setting | Applies "with or without the sandbox" to shell commands, local stdio MCP servers, LSP servers, hooks and extensions | `copilot help config` (B) |
| Backend | Still MXC (`mxc` RT 46→44; `BaseContainer` RT 2→2). The `src/mxc-sdk/src/…` source paths (12 in A) are gone from B | RT. No behaviour claim; why the paths vanished is not determined |

---

## 11. Claude Code compatibility

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| "Claude Code plugins, skills, hooks and settings" help section | **Byte-equal** in A and B | `diff` of `copilot help config` from "Files and directories:" to the end shows one changed line, and it is in the instruction-file list, not in this section | Verified |
| Project files read | No change: `.claude/skills/`, `.claude/agents/`, `.claude/commands/`, `CLAUDE.md`, `.claude/CLAUDE.md`, `.claude/rules/`, `.claude/settings.json`, `.claude/settings.local.json` (hooks, `disableAllHooks`, `enabledPlugins`, `extraKnownMarketplaces`, `companyAnnouncements`), `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | Same section; the path literals are non-zero in CN on both sides | Verified |
| Personal files | Still not read: `~/.claude/skills`, `~/.claude/agents`, `~/.claude/settings.json` | Same section | Verified |
| Where the readers live | The literals appear in `runtime.node` for the first time (`.claude/skills` CM 1→0, RT 0→1; `.claude/agents`, `.claude/commands`, `.claude/settings.json`, `.claude/settings.local.json` RT 0→1) | Counts | Verified as literals; "the reader moved to native code" is **Inferred** |
| `.claude/CLAUDE.md` | Now listed in the instruction-file list as well as in the Claude section. Already read in A | Section 8 | Verified |
| `.claude/settings*.json` in the sandbox | Read-only inside the sandbox when they exist (new in this step's help) | Section 10 | Verified |
| `.claude/commands/*.md` | Now described in `copilot help skills` ("A Markdown file in a project's .claude/commands/ folder is a slash command named after the file … A built-in command with the same name wins"). A's help mentioned the folder only | `copilot help skills` (B) | Verified as documentation |
| Hook names and fields | Longer documented list of Claude event names (section 7). Tool matchers `Bash`, `Read`, `Edit`, `Write` unchanged | Section 7; the unchanged help section | Verified |
| Plugin variables | No change: `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PROJECT_DIR` | RT non-zero both sides | Verified |

---

## 12. Extensions (adjacent to plugins)

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| SDK name | Extensions now import `@microsoft/copilot-sdk/extension`; the old `@github/copilot-sdk` name still resolves | `preloads/extension_sdk_resolver.mjs` diff ("`specifier === "@microsoft/copilot-sdk" || specifier === "@github/copilot-sdk"`"); `copilot help extensions` diff | Verified |
| Launch approval | Extensions load "once you trust the folder and approve the launch". With `-p` an extension starts only if its launch is already approved | `copilot help extensions` diff; "`extension-launch`" RT 0→4 | Verified |
| Setting | `extensions.mode` (`disabled`, `load_only`, `load_and_augment`) is replaced by the boolean `extensions.enabled`; old values migrate (`load_only` and `disabled` → `false`) | `copilot help config` and `copilot help extensions` diffs; `extensions.enabled` RT 0→7 | Verified |
| Lazy manifest | `extension.json` ("Dormant" extensions) is documented, and its JSON Schema ships (`schemas/extension-manifest.schema.json`) | `copilot help extensions` diff; `Dormant` CN 0→1; `extension.json` RT 3→25 | Verified. The literal existed in A's runtime, so some support predates B |
| Orphan handling | `extension_bootstrap.mjs` now runs the extension's `exit` handlers and then kills itself with `SIGKILL` (2-second deadline through a worker thread) when the parent process is gone | `diff` of the two files | Verified |

---

## Not determined

1. **The name of the new `task` wait parameter.** The description text is certain; `timeout` is inferred from a validation message. The `task` schema is built at run time.
2. **Whether any tool with a completely new name was added.** The search covered the known names and every statically embedded schema. A new tool whose schema is built at run time and whose name is not in the baseline list would be missed. A recorded `tools` array from a real request would settle it.
3. **Where `autopilot_fleet` still lives** after leaving the `exit_plan_mode` schema (10 hits remain in RT, 3 in CM), and whether fleet after plan approval is still reachable another way.
4. **Whether the in-house `js_engine` is what runs `run_program`.** Module names and the removal of QuickJS point that way; no literal links them. In A the rquickjs licence text sits next to proxy auto-config strings (`FindProxyForURL`), so QuickJS may also have served PAC scripts.
5. **Why the unwind tables grew by 21 MB** (build flags; no behaviour evidence either way), and why the `mxc-sdk` source paths vanished.
6. **Whether A already accepted JSONC MCP files** and already mapped the extra Claude Code hook names (`PostToolUseFailure`, `SessionEnd`, `SubagentStop`, `PreCompact`, …). B documents both; A's help is silent.
7. **Whether `disableAllHooks` changed behaviour** or only its description.
8. **Contents of the known-MCP-server catalog** (`playwright`, `azure-mcp-server`, …) were not compared tool by tool.
9. **Internal compaction and rewind logic.** Only documented thresholds, command help and a few literals were compared.
10. **Which models get which editing and search tools**: unchanged open question from the baseline study.
11. **Other platforms.** Everything here is darwin-arm64; package layout on Linux and Windows was not examined.
