# GitHub Copilot CLI 1.0.109 → 1.0.118: what changed

This document lists everything found to differ between two stable releases of the GitHub Copilot CLI, **1.0.109** (2026-11-10) and **1.0.118** (2026-12-01), on macOS arm64. It covers the command line, settings and environment, help text, the JSON-RPC protocol and session events, the SDK, and the built-in tools, agents, skills and plugins.

- The two CLIs pair with different SDKs: `@github/copilot-sdk` **1.0.31** (protocol 3) and `@microsoft/copilot-sdk` **2.0.5** (protocol 4).
- Releases in between: 1.0.110, 111, 112, 113, 114, 115, 116 and 117.
- On 2026-12-09 npm tags `latest` 1.0.123 and `prerelease` 1.0.124-2. 1.0.118 is no longer the newest release.

**Verdict: Ready, with two required changes for anyone using the SDK or older `session.create` shapes.** No flag, subcommand, slash command or setting a host is likely to pass was removed without a replacement, and the wire handshake is the same apart from the protocol number. The breaks are concentrated in the SDK and the shape of the session-creation request.

What needs attention:

1. **Protocol 3 → 4, with a new SDK.** Each SDK accepts exactly one protocol version, so `@github/copilot-sdk` (up to 1.0.34) cannot drive 1.0.118, and `@microsoft/copilot-sdk` cannot drive 1.0.109. Move to `@microsoft/copilot-sdk` 2.0.x.
2. **`session.create` / `session.resume` are regrouped.** About 95 flat keys became 20 named groups (`requestPermission` → `permissions.request`, `streaming` → `events.streaming`, `tools[]` → `tools.definitions[]`, …). A host that builds these requests itself must send the grouped shape.
3. **`parentToolCallId` is gone from seven events**, including five in a normal turn (`assistant.message`, `assistant.message_delta`, `assistant.usage`, `tool.execution_start`, `tool.execution_complete`), and the deprecated `tool.execution_partial_result` event was removed. Use the event envelope's `agentId` and `tool.shell_output`.
4. **`copilot -p` now exits 1 on an empty model reply** (1.0.116 or earlier). Wrappers that treated exit 0 as "answered" should still check the output.
5. **`extensions.mode` was replaced by the boolean `extensions.enabled`**, and extensions now need launch approval; with `-p` they start only if already approved.

This is independent analysis of observed behaviour, not a GitHub document. Items marked *internal* are outside the public surface and can change without notice. Nearly every RPC method is marked `experimental` by GitHub.

## How this was measured

| Signal | 1.0.109 → 1.0.118 |
| --- | --- |
| Integrity | Loader and darwin-arm64 tarballs of both CLIs, and both SDK tarballs, match `npm view … dist.integrity`. Binary SHA-256: 1.0.109 `8ee3fa6d…2bf4`, 1.0.118 `9bc4275d…97f0` |
| Bundled copies | Each CLI's bundled SDK type files are identical to its paired npm SDK apart from `cliVersion.d.ts` |
| Manifests | `verification/manifests/copilot-1.0.109.json` and `copilot-1.0.118.json`, built with `--help-dir`; each extractor run twice gives identical bytes |
| Surface diff | **2,244** changes: 1,197 additive, 960 neutral, 87 labelled breaking ([diff](../../verification/diff-copilot-1.0.109-1.0.118.md)) |
| Raw diffs (second signal) | 74 → 76 help pages: 2 new topics (`hooks`, `skills`), 23 pages changed (18 topics, `help.txt`, `version.txt`, three command pages); schema name lists: methods 741 → 1,030 (+292, −3), events 210 → 220 definitions with a `type` constant (+12, −2: `terminal` and `tool.execution_partial_result`) |
| Runtime | Offline handshakes on both versions (`connect`, `ping`, `status.get`, `session.list`, unknown method, `runtime.shutdown`): all exit 0; `protocolVersion` 3 vs 4; ACP `initialize` identical apart from the version string |
| Changelog | 988 bullets across nine releases; the cross-check matches 338 diff entries and leaves 1,906 silent ([cross-check](../../verification/changelog-copilot-1.0.109-1.0.118.json)) |
| Analysts | Four reports, each spot-checked by the lead. An independent review of this document found five wrong claims, one count it could not reproduce, and several omissions; all are corrected here |

Two extractor faults were found and fixed during this run, and all Copilot manifests were rebuilt: 1.0.118 embeds its help topics differently and carries duplicate copies of some tool schemas; topic summaries were empty; and an unindented last line in `help environment` was missed. The earlier 1.0.116 → 1.0.117 diff regenerates with the same 270 entries.

## What to do

| Priority | Change | Action |
| --- | --- | --- |
| Must (SDK users) | Protocol 3 → 4; SDK package `@github/copilot-sdk` → `@microsoft/copilot-sdk` [B] | Upgrade to `@microsoft/copilot-sdk` 2.0.x. The old flat option names are still migrated at run time (90 session and 14 client renames), but `provider` throws |
| Must (raw-protocol hosts) | `session.create` / `session.resume` regrouped [B] | Send the grouped shape. `spec/copilot-cli-spec.md` §3.3 already describes it, so a host built from the spec is correct for 1.0.118 and wrong for 1.0.109 |
| Must | `parentToolCallId` removed from seven events (five in a normal turn); `tool.execution_partial_result` removed [B] | Attribute subagent output by the envelope's `agentId`; read shell output from `tool.shell_output` |
| Should | `copilot -p` exits 1 on an empty final answer [R] | Treat exit 1 with the message "The model returned an empty response…" as no answer |
| Should | `extensions.mode` → `extensions.enabled`; extension launch approval (`extension-launch` permission kind) [R] | Update settings writers; answer the new permission kind |
| Should | SDK default transport is now in-process, not spawned stdio [R] | Set `COPILOT_SDK_DEFAULT_CONNECTION=stdio` or use `RuntimeConnection.forSpawnedStdio` if you need a child process |
| Should | `session.accounts.enumerate/get/set` removed [B, internal-adjacent] | Use `session.accounts.list`, `getActive`, `switchActive`, `setCredentials`, `logout`, `lastErrors` |
| May | `assistant.turn_start.toolTurnBudget`, `session.start.maxToolTurns`, `session.error.turnId` and `dlpBlock` [A] | Show a turn budget; correlate errors with turns; handle data-loss-prevention blocks |
| May | `--decision boolean\|choice` with `--choice` (needs `COPILOT_CLI_ENABLED_FEATURE_FLAGS=DECISIONS_API`) [A] | One-shot yes/no or multiple-choice answers from `-p` |
| May | 92 new public RPC methods [A] | See "JSON-RPC methods" |

## Command line

**Root flags in `--help`: 75 → 77.**

| Change | Flag | Notes |
| --- | --- | --- |
| Added | `--decision <boolean\|choice>`, `--choice <value>` | One-shot decision inference; needs `-p` and the `DECISIONS_API` feature flag; absent from the 1.0.109 parser |
| Now public | `--sandbox` | Was a hidden flag |
| Removed from help | `--plain-diff` | Still parsed, but no help text and no reader in `cli-main.js`; `PLAIN_DIFF` also left `help environment` |
| Reworded | `--allow-tool`, `--deny-tool`, `--assisted-approval` (the `AUTO_APPROVAL` condition is gone), `--disable-mcp-server` (matches by name, case-insensitively), `--disallow-temp-dir`, `--extension-sdk-path` (now names `@microsoft/copilot-sdk`) | |
| Reworded | `login --host` | Documents the fallback `COPILOT_GH_HOST` → `GH_HOST` → github.com |

- **Subcommands:** the 17-command list in `--help` is identical. Of the nested command pages, only `workflow run --help` changed.
- **Hidden flags:** all 43 hidden flags known at 1.0.117 are in both binaries. Two are new since 1.0.109: `--host-allow-session-creation`, and `--effort` as an alias of `--reasoning-effort` (1.0.110).
- **Diff entries that are not real changes:** `--on-conflict` and `--force` ("removed") are still in the help pages of both versions, and `--ahp-host` is still in the 1.0.118 native code. `--agent` and `--environment-compute-id` ("added") and the subcommands `app` and `plugin list` ("added") were already in 1.0.109. These come from the heuristic flag and subcommand lists; the help pages are authoritative.
- **`--decision`:** refusals exit with a nonzero status.
- **Non-interactive mode:** the final JSON result line, the filtered event list and the signal exit codes (129, 130, 131, 143) are unchanged. The exit expression gained an empty-answer term (see What to do). A prompt combined with a subcommand is rejected (1.0.110).

**Slash commands.** The command objects in the bundle are 91 in both versions; none added or removed. `help commands` lists 75 → 79: `/after` and `/every` are no longer experimental, and `/ahp` and `/environments` are new in the list. Six descriptions changed; `/clear`, `/new` and `/resume` gained `switchesForegroundSession`.

## Settings and environment

**Settings: 7 added, 1 removed, 25 reworded** (`copilot help config`).

| Change | Setting | What it does |
| --- | --- | --- |
| Replaced | `extensions.mode` → `extensions.enabled` | Boolean; "Load Only" migrates to disabled |
| Added | `env` | Environment variables for processes Copilot starts, including hooks |
| Added | `timelineExpansion`, `showTimelineTimestamps` | Timeline collapse level; per-row timestamps |
| Added | `sandbox.userPolicy.network.extraCaCertificates` | Extra CA files trusted for sandboxed traffic through the local proxy |
| Added | `sandbox.userPolicy.capabilities`, `sandbox.userPolicy.seatbelt.extraMachLookups` | Sandbox capability grants; extra macOS Mach services |

Notable rewordings: sandbox path settings accept `~`, relative paths and `$VAR`; host lists accept CIDR ranges; `sandbox.allowDevToolAccess` now covers Cargo's whole home, including credentials. The model list in `help config` went from 27 to 32 IDs (two removed, seven added).

**Environment variables (documented): 83 → 88.** Added: `COPILOT_ALLOW_PROCESS_SPAWN`, `COPILOT_CLI_POLICY_HELPER_FAILURE_MODE`, `COPILOT_MCP_TOOL_CACHE`, `COPILOT_PAC_EVALUATION_TIMEOUT_MS`, `COPILOT_INSTALLATION_TELEMETRY`, `COPILOT_SDK_FILE_LOG_PATH`. Removed: `PLAIN_DIFF`. The provider variables mention a new `google` provider type. The diff's other 38 environment entries are undocumented names found in code. Of the 19 labelled "removed", about 10 are really gone (for example `COPILOT_VOICE_SERVER_BOOT`, `COPILOT_AHP_SHARE_BIND`, `GITHUB_TELEMETRY_EVENT`). The other 9 still appear in 1.0.118's native modules (for example `COPILOT_MC_BASE_URL`, `COPILOT_AHP_HOST_BIN`, `COPILOT_ENABLE_BUILTIN_GITHUB_MCP`): the extractor only scans those modules for names it can delimit cleanly, so it misses some.

## Help text

Two topics are new: **`hooks`** (gathers hook events, file format, locations and Claude Code compatibility in one page) and **`skills`** (discovery order, `SKILL.md` format, invocation). 18 of the 21 earlier topics changed; `limits`, `logging` and `providers` did not. The changes a host is most likely to care about:

| Topic | What it now says |
| --- | --- |
| `permissions` | Session approvals, including URL approvals, survive a resume; `shell(gh pr)` also covers `gh pr merge` and `gh pr close`; a masked password prompt exists in experimental mode |
| `sandbox` | `/sandbox enable` saves the setting (`/sandbox enable session` for one session); `.git/config`, `.git/hooks`, `.git/worktrees` and existing repository settings files, including `.claude/settings.json`, are read-only inside the sandbox; the default policy no longer grants the home directory; Alpine/musl is unsupported |
| `sessions` | `--continue` skips sessions open in another process; `--resume` with no value resumes the only session, or opens the picker only when there is more than one |
| `extensions` | Extensions need launch approval; with `-p`, only already-approved extensions start |
| `mcp` | A section on the built-in GitHub MCP server; its default read-only tool list grew from 21 to 24 (adds `web_search`, `search_repositories`, `get_workflow_run`); repositories whose only remote is Azure DevOps get only web search |
| `acp` | How clients are classified as interactive or automated; the context-size config option; elicitation forms |
| `config`, `environment` | The settings and variables above |

The full per-topic list is in the command-line report.

## JSON-RPC methods

**741 → 1,030 methods.** The handshake itself is unchanged apart from the number: the recorded `connect`, `ping`, `status.get` and `session.list` replies have the same keys, and an unknown method still returns `-32601`. The `connect` schema gained optional `githubClientId`, `githubClientSecret`, `entra.oneAuthApplicationId` and, in the result, `runtimeHostConfiguration`.

| Change | Count | Notes |
| --- | --- | --- |
| Added | 292 | 92 public and 200 internal by the schema's `visibility` flag. Grouped by namespace in the protocol report, appendix B |
| Removed | 3 | `session.accounts.enumerate`, `.get`, `.set`, replaced by `list`, `getActive`, `lastErrors`, `logout`, `setCredentials`, `switchActive` |
| Changed (top-level params) | 31 | Includes `session.options.update`, which went from 67 to 26 top-level params as options moved into groups |
| Changed (nested fields only) | about 30 more by parameter names alone; more if result types and enums are compared (the protocol report counts 61 methods with changed parameter names in total) | Not visible in the manifest diff. Includes `session.permissions.handlePendingPermissionRequest` (+`selectedOptionId`, +`extension-launch` approval), `session.tools.handlePendingToolCall`, `models.list` (two optional price fields removed) and `sessions.open` (87 → 36 option fields) |

**Core methods outside the schema.** `session.create` and `session.resume` changed from about 95 flat keys to 20 groups (What to do). `session.send` is built identically by both SDKs. The 1.0.109 runtime has none of the grouped literals (`hasHandlers`, `localDiscoveryOnly`); the 1.0.118 runtime has them.

**Permissions and hooks.** Permission request kinds 12 → 13 (+`extension-launch`), prompt kinds 13 → 14; result kinds unchanged (16 for the reply, 10 for `permission.completed`). `extension-permission-access` is now marked internal. Hook types are unchanged at 15. CLI → client methods grew from 27 to 30 per session and from 19 to 46 connection-wide; the new SDK also answers `shellAuthentication.request`, opt-in through `interaction.requestShellAuthentication`.

Of the 63 breaking-labelled entries in the protocol sections, the protocol analyst judged 43 "not reachable by a host built to the spec" and 20 "reachable only through the SDK's TypeScript API". None is a certain wire break for such a host beyond the items in What to do.

## Session events

**175 → 186 event types.**

- **Envelope:** one change. Every event gained an optional `occurredAt`. Nothing was removed or retyped. (The spec's envelope also omitted `checkpoint`, which exists in both versions; corrected in the spec.)
- **Added (12), none part of a normal turn:** `ide.add_file_reference`, `ide.connection_changed`, `ide.elicitation_complete`, `ide.selection_changed`, `prompt_cache_prefix_change`, `prompt_cache_tool_update`, `session.feedback_nudge` (new in 1.0.118 itself), `session.permission_grants_recorded` (internal), `session.sandbox_state_changed`, `session.sensitivity_label_observation`, `session.tool_baseline`, `session.tool_update`.
- **Removed (1):** `tool.execution_partial_result`, already deprecated in 1.0.109 in favour of `tool.shell_output`.
- **Payload changes on 46 events** (48 if two enum-only changes are counted). In a normal turn:

| Event | Change |
| --- | --- |
| `user.message` | + `hasSubmittedTask`, `responsesTextFormat`, `agentAuthored` (internal) |
| `assistant.turn_start` | + `toolTurnBudget {limit, used}` |
| `assistant.message`, `assistant.message_delta`, `assistant.usage`, `tool.execution_start`, `tool.execution_complete` | − `parentToolCallId` (was deprecated); + `fusion` details |
| `assistant.usage` | + `afterResume`, `attemptIndex`, `retryIndex`, `logicalRequestId`, `resumeGeneration`; endpoint enum gained `/interactions` |
| `tool.execution_complete` | − the deprecated `terminal` content variant; + `result.toolReferences` |
| `permission.requested` | + kind `extension-launch`; + `assistedApproval.userFeedbackUpload` |
| `session.start`, `session.resume` | + `maxToolTurns`, `providerRouting` |
| `session.error` | + `turnId`, `dlpBlock` (`prompt_dlp_blocked` or `inline_restricted`) |
| `user_input.requested`, `user_input.completed` | + `imageAttachmentConstraints {allowedMimeTypes, maxBytesPerImage, maxCount}` and `attachments[]`: answers to `ask_user` can carry images (SDK `UserInputImageAttachment*`) |
| `elicitation.requested`, `elicitation.completed` | + `_meta` |
| `subagent.started`, `.completed`, `.failed` | + `interactionId` |
| `session.shutdown`, `session.usage_checkpoint` | + `agentInvocationCounts` |
| `session.skills_loaded` | + `errors[]`, `warnings[]` |
| `session.idle`, `assistant.turn_end`, `assistant.intent`, `assistant.idle`, `external_tool.*` | No change |

## SDK

`@github/copilot-sdk` 1.0.31 → `@microsoft/copilot-sdk` 2.0.5 (the package was renamed between 1.0.112 and 1.0.113).

- **Protocol constants:** `MIN_PROTOCOL_VERSION` and `SDK_PROTOCOL_VERSION` are both 3 in 1.0.31 and both 4 in 2.0.5.
- **Default transport:** `resolveDefaultConnection()` returned spawned stdio in 1.0.31; `RuntimeConnection.forDefault()` returns in-process in 2.0.5. `COPILOT_SDK_DEFAULT_CONNECTION=stdio` restores a child process.
- **Renamed connection kinds:** `stdio` → `spawned-stdio`, `tcp` → `spawned-tcp`, `uri` → `tcp(host, port)`.
- **Options regrouped:** flat `SessionConfig` → grouped `CreateSessionOptions`; client `connection` → `runtime`; `mode` is required, and `"copilot-cli"` became `"coding-agent"`.
- **Spawn flags unchanged:** a host that spawns `copilot --headless --stdio` itself changes nothing at launch.
- **Exports:** 1,070 → 1,327; 14 removed: `SessionConfig`, `SessionConfigBase`, `ResumeSessionConfig`, `ModelInfo`, `ProviderConfig`, `StdioRuntimeConnection`, `UriRuntimeConnection`, `extension:JoinSessionConfig`, the three `…ExtensionPermissionAccess` types, and the `ToolExecutionPartial*` and `ToolExecutionCompleteContentTerminal` types. `ModelBilling`, `ModelCapabilities` and `ModelPolicy` are labelled breaking but only moved into `generated/rpc.d.ts` and are still exported.
- **Extensions:** the SDK import is now `@microsoft/copilot-sdk`; the old name still resolves.
- **Usage output:** `--usage-output-file` now writes one `agentMetrics` entry per subagent name, summed over its runs, with `invocationCount` (`help billing`).

## Tools, agents, skills and plugins

- **Built-in tools:** none added, removed or renamed. Schema changes:
  - `exit_plan_mode` lost `showFleet` and the `autopilot_fleet` recommendation;
  - `task` gained an integer wait-seconds parameter (its name is inferred: `timeout`);
  - `run_program` may now call shell and file tools, and child images reach the model;
  - `run_dynamic_workflow`: description change only.
- **Built-in agents and sidekicks:** all 16 definition files are byte-identical.
- **Built-in skills:** the same four; only `customize-cloud-agent` changed (dependency checks and private packages in `copilot-setup-steps`).
- **Plugins: 2 → 3.**
  - `autoimprove` 0.1.0 is new: an extension that adds `/autoimprove`.
  - `browser-use` 0.1.0 → 0.2.1: the `manage_group` MCP tool was removed (6 → 5 tools), task groups were replaced by per-tab keep/release/close, and `preMcpToolCall` and `agentStop` hooks were added.
  - `computer-use` 0.1.97: unchanged.
- **Extensions:** the package now ships `schemas/extension-manifest.schema.json`, and an extension can stay "Dormant" until one of its tools, canvases or commands is first used (`help extensions`).
- **MCP, hooks and instructions:** config files, transports, precedence, the 15 hook events, the hook file format and the instruction files read are unchanged. `.claude/CLAUDE.md` is now listed in the help, but 1.0.109 already read it.

## Runtime behaviour

Only the offline handshake can be recorded today, so no model turn was compared.

- Both handshakes exit 0 with the same reply shapes; only `protocolVersion` (3 → 4) and `version` differ.
- ACP `initialize` returns the same capabilities.
- **Package layout:**
  - 283 → 227 files;
  - `runtime.node` 122 → 184 MB, and `cli-native.node` 10 → 28 MB, while `cli-main.js` shrank by 0.8 MB;
  - Node 24.22.1 → 24.22.3;
  - QuickJS was dropped in favour of a new native JS engine module.
- **Code moving to native:** Claude Code file discovery (`.claude/skills`, `.claude/agents`, `.claude/commands`, `.claude/settings*.json`) now appears in `runtime.node` and has left `cli-main.js` (Inferred).
- **Sign-in libraries:** `libOneAuthInterop.dylib`, `msal-node-runtime.node` and `libmsalruntime_arm64.dylib` were replaced by one `libMicrosoftAuthClientCore.dylib`.
- **Voice moved, it was not removed.** The Node packages `foundry-local-sdk/`, `pvrecorder/` and `voice-*.js` were replaced by a native helper, `copilot-voice`, with its own asset folder.

## Ignorable for most hosts

- 200 internal RPC methods and the internal event `session.permission_grants_recorded`.
- Undocumented environment names: of the 19 labelled removed, about 10 are really gone (old voice server, AHP share binding, test hooks); the rest moved into native code.
- 22 `nativeToolSchemas` diff entries: 4 are real changes (the plan-approval, `run_program`, `task` and `run_dynamic_workflow` schemas); the rest are duplicates or re-titled schemas.
- `package` entries (version, build commit, platform package versions).

## Changelog coverage

The changelog is a user-facing fix log: 988 bullets (932 fixed, 27 improved, 25 added, 3 removed, 1 new). Per release: 110 = 190, 111 = 121, 112 = 95, 113 = 1, 114 = 0, 115 = 379, 116 = 63, 117 = 43, 118 = 96.

- The automatic cross-check matches 338 of 2,244 diff entries. Most matches are weak: only about 204 rest on an identifier a bullet prints, and 175 of those are one bullet (`occurredAt`, 1.0.116).
- **Apart from `extensions.mode` (a 1.0.116 bullet announces the migration to Enabled/Disabled), no breaking-labelled entry is announced.** Silent changes include protocol 3 → 4, the SDK rename, the three removed accounts methods, the removed event, the removed `parentToolCallId`, 14 removed SDK exports, `--plain-diff`, and the new `--decision`, `--choice` and `--sandbox` help flags.
- **Changelog lines the manifest diff does not show:** regular expressions in managed permission rules, the `features.browserUse` managed key, the `AUTO_APPROVAL` and `DECISIONS_API` feature flags (literals in `runtime.node`), and `--no-remote-export` (in `cli-native.node` of both versions). These are extractor gaps: the evidence exists, but no manifest section captures it. The masked password dialog is documented in the new "Passwords for sudo, ssh and git" section of `help permissions`.
- **Behaviour changes announced only in "fixed" bullets** that a host should know:
  - `-p` JSON mode always emits a final result record (1.0.110);
  - a session is locked as soon as `--resume` opens it (1.0.110);
  - an empty `--available-tools` means no tools (1.0.115);
  - read-only third-party MCP tools now prompt (1.0.115);
  - prompt hooks apply to messages sent mid-turn (1.0.115);
  - approving an MCP server's tools no longer approves built-in requests of the same name (1.0.117);
  - autopilot asks before launching each extension (1.0.117).

## Not determined

- Which release between 1.0.110 and 1.0.115 introduced each change. Only 1.0.109, 1.0.116, 1.0.117 and 1.0.118 have manifests; much is already present in 1.0.116.
- Whether 1.0.118 still accepts the flat `session.create` shape, and whether 1.0.109 rejects the grouped one. Needs a live call.
- The real event order in a turn, and whether new optional fields are populated. Needs a recorded model turn (no harness yet).
- The exact name of the new `task` wait parameter; whether `--plain-diff` still has any effect; where `autopilot_fleet` still lives.
- What happened to the 26 `session.options.update` params with no same-named field in a group.
- Platforms other than macOS arm64.

## Evidence

- Analyst reports:
  - [command line](../../research/copilot/analysis-1.0.109-1.0.118-command-line.md)
  - [protocol and SDK](../../research/copilot/analysis-1.0.109-1.0.118-protocol.md)
  - [runtime](../../research/copilot/analysis-1.0.109-1.0.118-runtime.md)
  - [changelog](../../research/copilot/analysis-1.0.109-1.0.118-changelog.md)
- Diff: [diff-copilot-1.0.109-1.0.118.md](../../verification/diff-copilot-1.0.109-1.0.118.md) and `.json`; the 1.0.117 → 1.0.118 step: [diff-copilot-1.0.117-1.0.118.md](../../verification/diff-copilot-1.0.117-1.0.118.md)
- Manifests: [verification/manifests/](../../verification/manifests/) `copilot-1.0.109.json`, `copilot-1.0.118.json`
- Help pages: [verification/runs/copilot-1.0.109/help/](../../verification/runs/copilot-1.0.109/help/), [verification/runs/copilot-1.0.118/help/](../../verification/runs/copilot-1.0.118/help/)
- Handshakes: [verification/runs/copilot-1.0.109/handshake/](../../verification/runs/copilot-1.0.109/handshake/), [verification/runs/copilot-1.0.118/handshake/](../../verification/runs/copilot-1.0.118/handshake/)
- Changelog cross-check: [changelog-copilot-1.0.109-1.0.118.json](../../verification/changelog-copilot-1.0.109-1.0.118.json)
