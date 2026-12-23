# GitHub Copilot CLI 1.0.127 → 1.0.130-6: runtime analysis

1. **One breaking change for hosts:** MCP tools in `permissionRequest` hooks are now named `<server>-<tool>`, not `<server>/<tool>`. `preMcpToolCall` keeps the slash form. Still 15 hook events.
2. **Tools:** none found removed. `catalog_offer`, `copilot_edit` and a FusionNext helper set are new. All are gated, by a feature flag, an experiment or a trusted skill.
3. **Agents:** the seven user-selectable agents are unchanged. The background sidekick `github-context-memory` is gone with no like-for-like replacement. Four other sidekicks only lost the `claude-haiku-4.5` fallback.
4. **MCP and plugins:** built-in Computer Use is now off by default while MCP sandboxing is on, unless `sandbox.computerUseBypass` is true. Also new: `auth.redirectPath`, project `.copilot/skills/` and `.copilot/mcp-config.json`, and portable hooks from Agent Plugins 1.1.
5. **Package:** 225 → 226 files, +11.0 MB, almost all the net growth being the new 16.4 MB `myna` search binary. `runtime.node` shrank 9.1 MB. Node 24.22.3 → 24.24.0. `gen_ai.client.operation.duration` is still absent.

**Evidence key.** A and B are `reference/copilot-1.0.127/app/package/` and `reference/copilot-1.0.130-6/app/package/`. RT is `prebuilds/darwin-arm64/runtime.node`, CN is `cli-native.node`, CM is `cli-main.js`. "RT 0→3" is a whole-file count of the literal, and only 0 ↔ non-zero counts as change. "Changelog" is B's own `changelog.json`. "help" is `verification/runs/copilot-<ver>/help/`. All reads were static, darwin-arm64 only; nothing was run.

## 1. Package layout (question 7)

| Item | 1.0.127 | 1.0.130-6 | Evidence | Tag |
| --- | --- | --- | --- | --- |
| Files | 225 | 226 | file walk; `sea-blob.json` › `members` | Verified |
| Bytes | 348,730,806 | 359,772,019 | sum of sizes | Verified |
| Tree (sha256) | – | 9 removed, 10 added, 43 changed, 173 identical | hash script | Verified |
| `copilot.tgz` | 128,879,219 | 133,119,068 | `sea-blob.json` | Verified |
| Platform binary `copilot` | 226,821,760 | 231,337,216 | `bin/package/copilot` | Verified |
| **Node** | 24.22.3 | **24.24.0** | literal `node-v24.24.0` in the binary (4 hits; 24.22.3 had 4) | Verified |
| `runtime.node` | 193,633,776 | 184,487,056 (`__text` 136.4 → 129.4 MB) | sizes, `size -m` | Verified |
| `cli-native.node` | 32,428,656 | 35,832,320 | sizes | Verified |
| `cli-main.js` | 8,222,890 | 8,314,487 | sizes | Verified |
| `sea-loader.js` | 83,673 | 93,347 | sizes | Verified |
| `copilot-launcher` | 431,120 | 449,136 | sizes | Verified |
| SEA flags, `execArgv`, asset names | same | same | manifest `nodeRuntime`; `sea-blob.json` | Verified |
| `package.json` | – | version, `gitCommit`, 8 optional dependencies, and `files` gains `myna/**/*` | `diff` | Verified |

- **Added:** `myna/bin/darwin-arm64/myna`, `copilot-sdk/decisions.d.ts` (1,527 bytes; SDK analyst's scope), and renamed voice-asset and autoimprove chunk files.
- **Removed:** `definitions/sidekick/github-context-memory.yaml` and the old names of the renamed files.
- **Unchanged (`diff -r` empty):** `builtin/`, `builtin-skills/`, `preloads/`, `npm-loader.js`.
- **Class I** throughout. A changelog entry (1.0.129) also says the bundled Node trust store drops the eMudhra "emSign Root CA - G1" root. I did not confirm that in the binary.

## 2. Built-in tools (question 1)

**Method.** I decoded every embedded JSON schema in both RT files and compared them as sets. **No schema in A is missing from B.** Nine are only in B; one of those is a nested sub-schema of `copilot_edit`. The diff has no `changed-shape` entry in `nativeToolSchemas`, and manifest `builtinTools` is equal (36).

### 2.1 New tools

| Tool | Description and schema | Gate | Tag | Class, action |
| --- | --- | --- | --- | --- |
| `catalog_offer` (title "Curating resource offers") | "Curate one or two verified candidates returned by catalog_search in this session for presentation to the user without invalidating their selection references." `{selectionRefs: string[1..2], reason?: string ≤200}` | "`catalog_offer requires both DISCOVER_RESOURCES (trusted skill invoked) and ON_DEMAND_RESOURCE_DISCOVERY.`" | Verified (RT 0→14). Pairing the schema with the name is Inferred from the adjacent error text | A: render as a normal tool |
| `copilot_edit` | Hands implementation to an editing child agent. `intent` (required), `rationale`, `targets`, `relevantFiles[{path,reason}]`, `observations`, `successCriteria`, `constraints`, `invariants`, `verify`. A follow-up call uses `continueFrom: "latest"` and `correction` | Flag `COPILOT_EDIT` / experiment `copilot_cli_copilot_edit` (RT 0→2) | Verified. "Gated" is Inferred from the flag table | A: expect a long call that edits files |

### 2.2 FusionNext helper tools (new, flagged)

A primary model works with a second "helper" model. FusionNext is RT 0→32, in new sources `src/runtime/src/fusion_next/`. The literals `COPILOT_FUSION_NEXT` (also in the flag table) and `COPILOT_FUSION_NEXT_PLAN_OVERRIDES` are new.

| Tool | Input | Purpose |
| --- | --- | --- |
| `delegate_to_helper` | `{task}` | "Delegate a task to your helper: a second model that works in this same workspace with its own conversation." |
| `decide_helper_answer` | `{decision: present\|rewrite\|revise\|take_over\|continue, feedback?}` | "Required after every helper reply." |
| `brief_helper` | `{message}` | Summary of a turn for the helper |
| `request_critique` | `{request}` | "Ask your helper, a second model, to critique your work." |
| `read_helper_tool_call` | `{id?, offset?}` | "Read recorded helper calls from the current delegation…" |

- `{kind: answer\|question\|progress, answer_for_user, notes_for_primary}` is **not a tool**. It is the helper's structured reply ("the reply schema is valid JSON").
- Names, descriptions and schemas are Verified literals. Matching each name to its schema is Inferred from adjacent text.
- **Class I while flagged.** No host action.

### 2.3 Verdict on the 13 diff entries

| Entry | Verdict |
| --- | --- |
| `Authoritative` | Real: `copilot_edit`. The title is junk from adjacent bytes |
| `Curating resource offers` | Real: `catalog_offer` |
| `params(task)`, `params(decision,feedback)`, `params(message)`, `params(request)`, `params(id,offset)` | Real: the FusionNext tools |
| `params(answer_for_user,kind,notes_for_primary)` | Real schema, but a reply format rather than a tool |
| `Blocks` added, `Blocks/custom/name/function/name` removed | Noise: same `descHash` (`fdb82559bc`), re-titled |
| `Invoking canvas action #2`, `params(canvasId,extensionId) #4`, `params(canvasId,extensionId,input,instanceId) #3` removed | Noise: a duplicate compiled copy went (3 → 2 copies each); the canvas tools remain |

79 + 8 real schemas − 3 duplicate copies = 84, which matches the manifest.

### 2.4 Other tool facts

- `change_session_directory`, `call_deferred_tool` and `execution_subagent` are still present. Verified.
- **`isTerminal` was re-documented.** In `ProtocolExternalToolDefinition` and `BuiltinToolDescriptor` it went from "Whether the tool executes commands in a terminal." to "Whether a successful call to the tool ends the current agent turn…". Verified (`extension-manifest.schema.json`, `api.schema.json`). **R:** a host that sets it on shell-like tools should stop. The protocol analyst should confirm.
- New `/escalate` command behind `ESCALATE_COMMAND` ("/escalate is disabled; enable the ESCALATE_COMMAND feature flag to use it."). Verified. I.

## 3. Agents (question 2)

| Item | Change | Evidence | Tag, class |
| --- | --- | --- | --- |
| `explore`, `code-review`, `rubber-duck`, `research`, `security-review`, `rem-agent` | **No change** in model, tools or prompt | YAML byte-identical | Verified |
| `general-purpose` | Still first in the same seven-name list | RT `@134578193` | List Verified; its code-defined prompt was not compared |
| `sidekick:github-context-memory` | **Removed.** It ran `read_memories`, classified the results and sent one inbox entry. Name RT 2→0; experiment `copilot_cli_github_context_sidekick_agent` RT 2→0 | `diff -r definitions` | Verified, I |
| Replacement | None one-for-one. `github-context` already lists `read_memories`, but its flag is a different one (`GITHUB_CONTEXT_SIDEKICK_AGENT_FULL`) and neither its prompt nor its triggers changed. The old flag name now sits in a list beside `REMOVE_TASK_SUBAGENT`, which looks like a retired-flags list | YAML; RT flag table | No replacement found: Verified for the YAML. "Retired" is Inferred |
| `cloud-session-search`, `github-context`, `session-search`, `subconscious-agent` | One line removed from each: `- claude-haiku-4.5`. `github-context`, for example, now lists `claude-haiku-5.5`, `gpt-6-luna`, `gpt-5.6-luna` | `diff` | Verified, I |

Sidekicks are not user-selectable, so the diff's "breaking" marks here are I. In the spec, only the agent version label needs updating.

## 4. The `myna` binary (question 3)

| Fact | Evidence | Tag |
| --- | --- | --- |
| 16,430,032 bytes, arm64 Mach-O, Rust, version string `0.1.0-29120`, sha256 `1e7a531d…51368e` | `file`, `strings`, `shasum` | Verified |
| "Fast grep for directories and repositories, backed by a background index". It uses ripgrep's file filtering, includes uncommitted changes and non-Git folders, and starts its own daemon on demand | `strings` | Verified |
| Subcommand names include `index`, `status`, `gc`, `daemon`, `log`, `ingest`. Reads `MYNA_RUNTIME_DIR`. The optional `myna-symbols` companion is not shipped | `strings`; file list | Verified |
| Used by the runtime's file search: new source `indexed_search_session/myna.rs`, and `myna` beside `search_backend`, `search_engine` and `search_fallback_reason`. "myna: No files were searched. A filter may have excluded all files." No `myna` string in CN or any top-level `.js` | RT 0→20 | Literals Verified; "RT launches it" is Inferred |
| Can fall back (`myna_declined`, `myna_eligibility`, `no_index_service`). `tgrep` and `rg` still ship | RT; file list | Literals Verified; behaviour Inferred |
| **Gate:** no `copilot_cli_myna*` experiment, `MYNA` flag, setting or help text. A new `COPILOT_EVAL_SEARCH_BACKEND` (RT 0→1) looks like the selector | counts | Absence Verified; selector Inferred |

Correction by the lead: the note "The search index is still catching up with recent file changes…" is not new. It occurs twice in `runtime.node` in both versions.

## 5. Plugins (question 4)

| Item | Change | Evidence | Tag, class |
| --- | --- | --- | --- |
| `browser-use` | 0.4.0, **no change** | `diff -rq` empty | Verified |
| `computer-use` | 0.1.102 → **0.1.104**. Binaries rebuilt (MCP server 4,294,144 → 4,390,960). `mcp.json` unchanged; `exec_js` and `exec_js_reset` still present | `diff`, `strings` | Verified, I |
| `autoimprove` | 0.1.0, **no functional change**: two chunk files renamed with identical content, imports updated | character comparison | Verified, I |
| Agent Plugins schema URLs | 1.0.0 and 1.1.0 plugin URLs were **already in 1.0.127** (RT 3→3 and 3→5). New in B: `…/1.1.0/hooks.schema.json` (RT 0→1) | counts | Verified |
| Portable hooks | New (RT "Portable hook" 0→16). Rules: "Hook and plugin schema versions must both be supported and match"; "Command must be a bare executable name or a contained plugin-relative path"; "Unknown portable hook event"; "Portable hook command escapes plugin root" | RT `@135046666`, `@132141823` | Verified, A |
| Manifest checks | "Agent Plugins requires plugin.json at the plugin root (plugin rejected)"; `extensions` "must be an object" | CN | Text Verified |
| Skills | Unknown frontmatter fields now warn instead of skipping the skill | Changelog 1.0.129 | Documented only |
| "MCP profiles" | Announced in 1.0.128; **no matching literal found** | counts | Not determined |
| `PLUGIN_ROOT`, `PLUGIN_DATA` | "Agent Plugins hooks and stdio MCP get `PLUGIN_ROOT` and `PLUGIN_DATA`." Other plugin hooks still get the `COPILOT_` and `CLAUDE_` names too | help `topic-environment` | Verified as documentation, A |
| RPC `Plugin`, `InstalledPluginInfo` | Gain `displayName` | `api.schema.json` | Verified, A: prefer it as a label |

**New project locations**

| Item | Detail | Tag, class |
| --- | --- | --- |
| `.copilot/skills/`, `.copilot/mcp-config.json` | Loaded "in trusted workspaces" (changelog 1.0.129). New errors: "Project .copilot directory escapes the trusted workspace root."; "Project .copilot/mcp-config.json must be a regular file inside the workspace." (RT 0→1). `copilot help skills` and `copilot help mcp` **do not mention them**, so precedence is undocumented | Error literals Verified; loading documented only. A: list them in config views and in the spec's discovery order |
| `.mcp.json` in VS Code | "Load workspace MCP servers from .mcp.json and show them in /mcp when Copilot CLI starts in a trusted VS Code workspace." (1.0.130-0). A fix, not a new location. I found no change to `.vscode/mcp.json` handling | Documented only. I |

## 6. Hooks (question 5)

| Item | Finding | Evidence | Tag, class |
| --- | --- | --- | --- |
| Events and origins | **No change:** 15 events, 4 origins | `HookType`, `HookOrigin` equal in `api.schema.json` | Verified |
| MCP name in `permissionRequest` | "`preToolUse`, `permissionRequest` and `postToolUse` share the model-facing `<server>-<tool>` `toolName` (for example `github-mcp-server-get_file_contents`), while `preMcpToolCall` matches `<server>/<tool>`." | help `topic-hooks`; changelog 1.0.130-0 | Verified as documentation. **B:** change matchers and scripts from `server/tool` to `server-tool` |
| `postToolUseFailure` | Reports the same `<server>-<tool>` name, "without matcher filtering" | same | Verified as documentation, I |
| `serverName` | "MCP `permissionRequest` payloads also include the raw `serverName`." | same | Verified as documentation. A: use it instead of splitting the name |
| `matcher` | Documented as supported on `preToolUse`, `permissionRequest`, `postToolUse`, `preMcpToolCall` | same | Verified as documentation, I |
| Claude-format hooks | `write_agent` now maps to `SendMessage` (RT 0→1) | RT `@135044370`; changelog | Verified, A |

## 7. MCP and sandbox (question 6)

| Item | Finding | Evidence | Tag, class |
| --- | --- | --- | --- |
| `auth.redirectPath` | String beside `redirectPort`: "Custom callback path for the OAuth loopback redirect URI (for example "/callback")." Errors say it "must be a valid URL path without whitespace…" and must not contain a query or fragment. Also on `McpOauthAuthenticateRequest` | `api.schema.json`; RT 0→9 | Verified, A: expose in MCP server forms |
| Computer Use and MCP sandboxing | "Fail-closed: omitting it disables Computer Use while MCP sandboxing is enabled. Default: false (opt-in)." Managed `false` wins. Message: "Computer Use is disabled while MCP sandboxing is enabled…" | `SandboxConfig.computerUseBypass`; help `config`, `sandbox`; RT 0→3 | Verified. **R** if a host turns on the sandbox and relies on Computer Use: set the bypass or explain the absence. Otherwise A |
| SSH agent | Sandboxed processes lose the host SSH agent and get a private temp directory (Linux, macOS) | Changelog 1.0.129; `SSH_AUTH_SOCK` near sandbox code | Documented; code link Inferred. R: git over SSH may fail in the sandbox |
| `ToolExecutionCompleteData.sandboxEnforcement` | New counts of sandbox decisions | `session-events.schema.json` | Verified, A (protocol scope) |
| ACP and GitHub MCP | Built-in GitHub tools stay available when an editor supplies a server of the same name | Changelog 1.0.130-5 | Documented only, I |

## 8. Permissions and assisted approvals

| Item | Finding | Tag, class |
| --- | --- | --- |
| `commandSummary` on permission requests | "Runtime-generated plain-language summary of detected shell command effects… Display-only and heuristic" (experimental) | Verified (schema). A: show in the prompt |
| `approvalPolicy` | Has `hostAutoApprovalAllowed` and `canAcceptAssistedApproval` | Verified (schema). A: do not auto-approve when `hostAutoApprovalAllowed` is false |
| `parkOnAutopilotBlock`, `authorityGrants` | New host options | Verified (schema). A, protocol scope |
| Assisted Permissions | No reuse of one-time approvals; reviews commands up to 48,000 characters; one retry after a user reply; fewer prompts for normal pushes to the session's own repository | Documented only (1.0.130-2, -4). I: prompt frequency changes |
| Saved folders | `/add-dir <dir> --save` stores file access in `permissions-config.json`; `/remove-dir` revokes it | Verified as documentation (help `permissions`). A |

## 9. OpenTelemetry (question 8)

- `gen_ai.client.operation.duration` is **still absent**: 0 hits in RT, CN and CM in both versions. Verified.
- The metrics in RT are `gen_ai.client.inference.*`, including `gen_ai.client.inference.duration` ("GenAI client inference operation duration."). The 11 `gen_ai.client.` hits match between versions, and `copilot help monitoring` is identical.
- The *Unverified* note in `spec/differentials/copilot-1.0.109-to-1.0.127.md` (line 228) can say the metric is also absent in 1.0.130-6, and that `gen_ai.client.inference.duration` is the LLM-call duration metric. That it is a rename is Inferred.

## 10. Extractor artifacts

- Five of the 13 `nativeToolSchemas` entries are noise, and the `Authoritative` title is junk (section 2.3).
- `builtinTools` sees none of the new tools, because it is drawn from UI labels and prompts.
- The manifest `nodeRuntime` section does not record the Node version, so the diff misses 24.22.3 → 24.24.0.
- The diff does not report the `myna` binary, the `files` change in `package.json`, or the `isTerminal` description change.

## 11. Not determined

- What selects `myna` over `tgrep` or `rg`, and whether it is on by default.
- What "MCP profiles" in Agent Plugins 1.1 are, and which events portable hooks accept.
- Precedence of `.copilot/skills/` and `.copilot/mcp-config.json` against the existing locations.
- How `/workiqmcp`-style bundled connector skills are delivered (1.0.130-0): no file in the package and no `workiqmcp` literal.
- Whether the prompt of `general-purpose`, or prompt text outside the tool schemas, changed.
- Runtime behaviour of anything above, and other platforms.
