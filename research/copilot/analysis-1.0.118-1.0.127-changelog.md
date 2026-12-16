# GitHub Copilot CLI 1.0.118 → 1.0.127: changelog analysis

> **Note added by the lead after verification (2026-12-16).** `/find` and `/sessions` were not removed: they are still aliases of `/search` and `/session`, now defined in `cli-native.node` (`/search/findSearch`, `/session/sessionsView`). The slash-command catalogue moved from `cli-main.js` to native code, which the extractor does not read, so all 81 `slashCommands` diff entries are extractor artifacts. Read the rows below that call them removed with that in mind.

1. The step covers nine stable releases, 1.0.119 to 1.0.127 (npm dates 2026-12-02 to 2026-12-15), with 503 changelog bullets: 432 fixed, 45 improved, 25 added, 1 removed, 0 new. 482 are unique. No bullet is typed "deprecated" or "breaking", and no bullet contains "deprecat".
2. There are 24 unique feature-level bullets (23 added, 1 removed). 18 map to a diff entry outside `helpTopics` (5 of them by inference only), 2 show only in the help pages, and 4 have no surface evidence.
3. The cross-check marks 91 of the 960 diff entries as explained. Checked by hand, 50 of those 91 are right and 41 are word matches or extractor artifacts. I picked out 187 significant entries: 26 of them are extractor artifacts, which leaves 161 real changes. The changelog explains 48 of the 161 (28 name the identifier, 20 by inference); the other 113 are silent, 6 of them test-only.
4. The changelog says nothing about the changes that break a host:
   - 17 RPC methods removed, including all of `session.accounts.*` and `account.deviceCodeLogin.*`;
   - the SDK `CopilotClient.decisions` API removed;
   - the built-in `task` agent removed;
   - `/find` and `/sessions` gone;
   - ACP clients that name themselves are now treated as automation;
   - direct `copilot plugin install` deprecated (help only);
   - 5 new session events and the new `agents` help topic.
5. Fixed and improved bullets carry host-relevant behaviour changes:
   - `-p` exit codes on Ctrl+C or SIGTERM are now 130/143, and an empty final reply after tool use no longer fails the run;
   - ACP manual mode now asks before read-only shell commands;
   - sandbox `GH_CONFIG_DIR` isolation needs `sandbox.auth.gh: true`;
   - remote clients can create sessions on hosts by default;
   - installation-token telemetry is on by default;
   - the default background-notification batch wait is now 1 s (the 1.0.118 help said 60 s).

## How this was measured

Date checked: 2026-12-15. Nothing was downloaded and the `copilot` binary was not run. Scripts are in the scratchpad (in the session scratchpad: `dump.py`, `lit.py`, `rpc.py`, `sig.py`, `judge.py`), all run with `python3 -I`. Every count below was recomputed from the files.

| Short name | File |
| --- | --- |
| changelog | `reference/copilot-1.0.127/app/package/changelog.json` (gitignored), stable keys `1.0.119` … `1.0.127` |
| diff | `verification/diff-copilot-1.0.118-1.0.127.md` / `.json`: 960 entries (521 added, 356 changed-shape, 83 removed; 365 additive, 508 neutral, 87 breaking) |
| cross-check | `verification/changelog-copilot-1.0.118-1.0.127.json` |
| help 118, help 127 | `verification/runs/copilot-1.0.118/help/`, `verification/runs/copilot-1.0.127/help/` |
| bundle 118, bundle 127 | `reference/copilot-1.0.118/app/package/`, `reference/copilot-1.0.127/app/package/` (gitignored), read-only literal counts |

Conventions (same as the 1.0.109 → 1.0.118 report):

- `1.0.123 #98` means the bullet at 0-based index 98 under the stable key `1.0.123`.
- Quotes are exact; "…" marks a cut.
- **Verified** means the literal or diff entry exists in the named file. **Inferred** means the link was assembled from naming or structure.
- No behaviour was reproduced.

## 1. Timeline by release

The changelog carries no dates; the dates below come from npm and were supplied with the task. Every bullet of 1.0.119 to 1.0.126 first appears in a prerelease. Only 3 of the 15 bullets of 1.0.127 appear under the stable key alone (#0 to #2).

| Release (npm date) | Prereleases | Bullets | added | removed | improved | fixed |
| --- | --- | --- | --- | --- | --- | --- |
| 1.0.119 (12-02) | -0 to -4 | 68 (65 unique) | 2 | 0 | 1 | 65 |
| 1.0.120 (12-03) | -0 to -2 | 46 | 3 | 1 | 1 | 41 |
| 1.0.121 (12-04) | -0 to -2 | 55 | 2 | 0 | 4 | 49 |
| 1.0.122 (12-07) | -0, -1 | 51 | 2 | 0 | 4 | 45 |
| 1.0.123 (12-08) | -0 to -2 | 104 | 2 | 0 | 7 | 95 |
| 1.0.124 (12-09) | -0 to -3 | 63 | 6 | 0 | 7 | 50 |
| 1.0.125 (12-11) | -0 to -5 | 64 (46 unique) | 6 | 0 | 15 | 43 |
| 1.0.126 (12-14) | -0 to -4 | 37 | 2 | 0 | 5 | 30 |
| 1.0.127 (12-15) | -0, -1 | 15 | 0 | 0 | 1 | 14 |
| **Total** | | **503 (482 unique)** | **25** | **1** | **45** | **432** |

Where the 21 duplicates come from (Verified):

- They all sit inside a single release: 3 pairs in 1.0.119 and 18 in 1.0.125.
- In both cases a later prerelease repeats an earlier prerelease's bullets: all 18 bullets of `1.0.125-3` are also in `1.0.125-2`, and 3 bullets of `1.0.119-2` reappear in `1.0.119-3`. The stable roll-up then contains both copies.
- Two "added" bullets are among the duplicates: `1.0.125 #1`/`#3` (Mach) and `#2`/`#4` (Connector `i`).
- 22 bullets carry `related_issues`.

### Changes that matter most to a host, per release

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| New opt-in tool: "Enable the Change session directory tool in Settings…" | 1.0.119 | `1.0.119 #0`; diff `configKeys › sessionDirectoryTool`, `nativeToolSchemas › Change session directory`; `copilot help parallel-work` | Verified |
| Terminal auto-resume via OSC 7577 | 1.0.119 | `1.0.119 #1`; diff `envVars › OSC7577_TOKEN`, `COPILOT_OSC7577_OWNER_PID`; `copilot help environment` names `OSC7577_TOKEN` | Verified |
| Plugin hooks run again in untrusted folders: "Hooks from installed plugins and `--plugin-dir` plugins run again in a folder that is not trusted…" | 1.0.119 | `1.0.119 #52` | Verified |
| Assisted Permissions no longer auto-approves "an explicit enterprise `permissions.ask` rule" | 1.0.119 | `1.0.119 #66` | Verified |
| ACP: reports session mode before control updates; honors `--max-ai-credits` | 1.0.119 | `1.0.119 #24`, `#42` | Verified |
| New flags `--extension-preload` and `--blind` | 1.0.120 | `1.0.120 #0`, `#1`; diff `helpFlags › --extension-preload`, `--blind`; help 127 `help.txt` | Verified |
| Classic transcript removed; `CONCISE_TRANSCRIPT=false` ignored | 1.0.120 | `1.0.120 #45` (removed) | Verified (bullet) |
| "Restore the --remote, --no-remote, --remote-export, and --no-remote-export CLI launch flags." | 1.0.120 | `1.0.120 #21`; diff `cliFlags › --no-remote` (added, js) | Verified |
| Ctrl+C or SIGTERM during start or resume "no longer reports a launch error with exit status 1" | 1.0.120 | `1.0.120 #15` | Verified |
| `copilot -p --silent` "prints only the agent's response, no longer a sub-agent's reply ahead of it" | 1.0.120 | `1.0.120 #14` | Verified |
| `-p` exits "with status 130 or 143, respectively, instead of exiting 1…" | 1.0.121 | `1.0.121 #35` | Verified |
| "Saved MCP tool approvals no longer count as sampling approvals. The CLI asks before unapproved sampling and declines it in Autopilot." | 1.0.121 | `1.0.121 #34`; diff `rpcMethods › session.permissions.checkSamplingApproval` (added) | Verified bullet; link Inferred |
| Git branch and tag commands "follow normal shell approval rules instead of being treated as read-only" | 1.0.121 | `1.0.121 #14` | Verified |
| "Show a usage error instead of crashing when a global option has an invalid value before a subcommand…" | 1.0.121 | `1.0.121 #41` | Verified |
| Allow-all permitted only with mandatory sandbox (managed) | 1.0.122 | `1.0.122 #0`; `copilot help permissions` (`sandbox.permissions.disableBypassPermissionsMode`); diff `configKeys › permissions.disableBypassPermissionsMode` (description) | Verified |
| `workspaceIndependent: true` for local MCP servers | 1.0.122 | `1.0.122 #1`; diff `schemaTypes › api/McpServerConfigStdio` (+`workspaceIndependent`) | Verified |
| Policy-restricted actions stay blocked when a managed-settings refresh fails | 1.0.122 | `1.0.122 #43` | Verified |
| Hosted sessions: "If the host stops unexpectedly, the CLI exits with an error so a supervisor can restart it." | 1.0.123 | `1.0.123 #20`, `#21` | Verified |
| Sandbox add-path without re-running steps | 1.0.123 | `1.0.123 #98` (improved); diff `rpcMethods › session.sandbox.grantPathWithoutRerunForRequest` | Verified bullet; link Inferred |
| Programmatic tool calling setting (off by default) | 1.0.123 | `1.0.123 #1`; diff `configKeys › programmaticToolCalling`, `sdkExports › SessionToolOptions` (+`programmaticToolCalling`) | Verified |
| "Apply normal permission checks when Copilot accesses internal session files…" | 1.0.123 | `1.0.123 #12` | Verified |
| Per-OS sandbox filesystem rules (`sandbox.userPolicy.filesystem.platforms`) | 1.0.124 | `1.0.124 #2`; diff: 12 `configKeys › sandbox.userPolicy.filesystem.platforms.*` | Verified |
| ACP launch with `--fusion-tier` or `--auto-tier` | 1.0.124 | `1.0.124 #5`; no diff entry | Verified bullet |
| "Auto-launch built-in, trusted project, repository-enabled plugin, managed, and SDK-host extensions without a launch prompt" | 1.0.124 | `1.0.124 #61` (improved) | Verified |
| `copilot` "starts in interactive and prompt modes even when it can't read your settings.json" | 1.0.124 | `1.0.124 #24` | Verified |
| ACP steering: follow-up messages during an active turn | 1.0.125 | `1.0.125 #0`; `copilot help acp` "Steering a running prompt" (`_session/steering`) | Verified |
| New subcommand `copilot sessions list` with `--json` | 1.0.125 | `1.0.125 #5`; diff `helpSubcommands › sessions list`, 7 `helpFlags › sessions list --*`; help 127 `sub-sessions-list.txt` | Verified |
| "Authenticated remote clients can create sessions on Copilot CLI hosts by default. Existing opt-outs stay in effect." | 1.0.125 | `1.0.125 #49` (improved); no diff or help entry | Verified bullet |
| Telemetry on by default for GitHub App installation tokens; opt out with `--disable-client-telemetry` | 1.0.125 | `1.0.125 #51`; diff `envVars › COPILOT_INSTALLATION_TELEMETRY` (removed from help) | Verified |
| Stalled MCP tool calls time out (also `1.0.126 #11`); repository-plugin MCP servers lose access to stored secrets | 1.0.125 | `1.0.125 #17`, `#21` | Verified |
| `reasoningSummary` setting | 1.0.126 | `1.0.126 #1`; diff `configKeys › reasoningSummary` | Verified |
| `GH_CONFIG_DIR` isolation: "Users who previously relied on a readable `GH_CONFIG_DIR` with `sandbox.auth.gh` off must enable `sandbox.auth.gh: true`…" | 1.0.126 | `1.0.126 #35` (improved) | Verified |
| `--yolo` auto-approval stays off when a required managed-settings refresh fails | 1.0.126 | `1.0.126 #12` | Verified |
| "Copilot CLI in headless server mode reuses MCP OAuth sign-ins across processes that share the same COPILOT_HOME." | 1.0.126 | `1.0.126 #2` | Verified |
| ACP manual mode asks before read-only shell commands unless the client opts in with `approveReadOnlyShellCommands: true` | 1.0.127 | `1.0.127 #4`; `copilot help acp`; diff `rpcMethods › session.permissions.configure` (+`approveReadOnlyShellPermissionRequests`), `schemaTypes › events/PermissionRequestShell` (+`readOnly`) | Verified |
| "Non-interactive runs no longer fail just because the model returns an empty final response after successfully using tools." | 1.0.127 | `1.0.127 #10` | Verified |
| `--host-environment` restart keeps project IDs; pending `run_program` calls resume | 1.0.127 | `1.0.127 #1`, `#7`; diff `nativeToolSchemas › Run program` (+`description`) | Verified |

## 2. Every "added" and "removed" bullet

The step has 26 bullets of these types: 25 added and 1 removed. Two added pairs are duplicates, which leaves 24 unique. No bullet is typed "new" or "deprecated", and there is no "breaking" label.

Mapping result:

- 18 map to a diff entry outside `helpTopics`; 5 of these by inference only.
- 2 show only in the help pages.
- 4 have no surface evidence.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| added: "Enable the Change session directory tool in Settings…" | 1.0.119 #0 | diff `configKeys › sessionDirectoryTool`, `nativeToolSchemas › Change session directory`; `copilot help parallel-work`, `copilot help config` | Verified |
| added: "Automatically resume saved local Copilot CLI sessions when a terminal that supports the Program Resume Protocol (OSC 7577) restarts." | 1.0.119 #1 | diff `envVars › OSC7577_TOKEN`, `COPILOT_OSC7577_OWNER_PID`; `copilot help environment` | Verified |
| added: "Add the repeatable `--extension-preload` flag…" | 1.0.120 #0 | diff `cliFlags › --extension-preload`, `helpFlags › --extension-preload` | Verified |
| added: "Use `--blind` with `--model` to hide the selected model…" | 1.0.120 #1 | diff `cliFlags › --blind`, `helpFlags › --blind`; related `envVars › COPILOT_BLIND_MODEL_LABEL` (`1.0.124 #58`) | Verified |
| added: "Approve a user-installed extension once for all repositories and folders, or only for folders under the current location's parent." | 1.0.120 #2 | diff `schemaTypes › events/PermissionPromptRequestExtensionLaunch` (+`rememberedConsent`); `helpTopics › extensions` ("in any repository or folder") | Inferred (entry); help Verified |
| removed: "Remove the option to switch back to the classic interactive transcript… even if CONCISE_TRANSCRIPT is set to false." | 1.0.120 #45 | no surface entry found (feature-flag names are not extracted). Literal `CONCISE_TRANSCRIPT`: 7 in bundle 118 `cli-main.js`, 0 in bundle 127 `cli-main.js` | Verified literal counts; link Inferred |
| added: "Use the new `transparentBackground` setting…" | 1.0.121 #0 | diff `configKeys › transparentBackground` | Verified |
| added: "Install marketplace plugins from HTTPS ZIP archives, with optional SHA-256 verification." | 1.0.121 #1 | no surface entry found (no `zip` or `sha-256` in help 127 or in the diff) | Verified absence |
| added: "Allow organizations to permit allow-all mode only with mandatory sandbox enforcement…" | 1.0.122 #0 | diff `configKeys › permissions.disableBypassPermissionsMode` (description), `sdkExports › ManagedSettings` (+`sandbox`); `copilot help permissions` | Help Verified; SDK link Inferred |
| added: "Set `workspaceIndependent: true` in your MCP config…" | 1.0.122 #1 | diff `schemaTypes › api/McpServerConfigStdio` (+`workspaceIndependent`) | Verified |
| added: "Copilot CLI warns when skill information is shortened… points to `SKILL_CHAR_BUDGET`…" | 1.0.123 #0 | diff `sessionEvents › session.skills_loaded` (+`truncation`). `SKILL_CHAR_BUDGET` has no `envVars` entry (not a `COPILOT_*` name; in `runtime.node` of both bundles) | Inferred |
| added: "Opt in to programmatic tool calling in /settings…" | 1.0.123 #1 | diff `configKeys › programmaticToolCalling`, `schemaTypes › api/SessionUpdateToolOptions`, `sdkExports › SessionToolOptions` | Verified |
| added: "Use voice dictation to answer free-text prompts…" | 1.0.124 #0 | no surface entry found | Verified absence |
| added: "Set `voice.language`…" | 1.0.124 #1 | diff `configKeys › voice.language` | Verified |
| added: "Set sandbox filesystem rules separately for Windows, Linux, and macOS using `sandbox.userPolicy.filesystem.platforms`…" | 1.0.124 #2 | diff: 12 `configKeys › sandbox.userPolicy.filesystem.platforms.{linux,macos,windows}.*`, `schemaTypes › api/SandboxConfigUserPolicyFilesystem` (+`platforms`) | Verified |
| added: "Set `oauthScopes` for remote MCP servers without specifying an `oauthClientId`." | 1.0.124 #3 | diff `sessionEvents › mcp.oauth_required` (+`configuredScope`), `rpcMethods › session.mcp.oauth.authenticate` (+`configuredScope`, internal) | Inferred |
| added: "Computer Use is available on Linux…" | 1.0.124 #4 | diff `plugins › computer-use` (version 0.1.97 → 0.1.102) | Inferred |
| added: "Choose a Copilot Fusion tier when launching the CLI in ACP mode with `--fusion-tier` or `--auto-tier`." | 1.0.124 #5 | no surface entry found. `--fusion-tier` is in no help page of either version; the literal is in `cli-main.js` of both bundles (4 each). `--auto-tier` is in help on both sides | Verified |
| added: "Let ACP clients send follow-up messages to Copilot during an active turn…" | 1.0.125 #0 | help only: `copilot help acp` "Steering a running prompt"; diff `helpTopics › acp`. `_session/steering` is in bundle 127 `cli-native.node` only | Verified |
| added (×2): "On macOS, sandbox settings let you allow Mach service lookups by prefix and global Mach service registration…" | 1.0.125 #1/#3 | diff `configKeys › sandbox.userPolicy.seatbelt.extraMachRegisters` (added), `…extraMachLookups` (description) | Verified |
| added (×2): "Press `i` on a Connector in `/config mcp` to view its documentation and upstream MCP endpoints…" | 1.0.125 #2/#4 | diff `schemaTypes › api/ConnectorCatalogEntry` and `api/ConnectorDiscoveryCatalogEntry` (+`documentation`, +`endpoints`) | Inferred |
| added: "Add `copilot sessions list`…with `--json` output for scripts." | 1.0.125 #5 | diff `helpSubcommands › sessions list`; `helpFlags › sessions list --cwd/--help/--json/--limit/--local/--remote/--repo`; `cliFlags › --cwd/--json/--limit/--remote`; `copilot help sessions` | Verified |
| added: "Add GPT-6.3 Astra to the model picker…" | 1.0.126 #0 | help only: `copilot help config` lists `"gpt-6.3-astra"`. No diff entry (models are not a manifest section). `gpt-6.3` is in bundle 127 native files only | Verified |
| added: "Use the `reasoningSummary` setting…" | 1.0.126 #1 | diff `configKeys › reasoningSummary` | Verified |

## 3. Behaviour changes announced only in "fixed" and "improved" bullets

### Non-interactive mode (`copilot -p`), output and exit codes

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Restore OpenTelemetry trace and metric exports from `copilot -p`…" | 1.0.119 | `1.0.119 #57` | Verified |
| "`copilot -p --agent` can select custom agents provided by CLI extensions when extensions are enabled" | 1.0.119 | `1.0.119 #40` | Verified |
| "Non-interactive runs with --remote now warn on stderr…without changing stdout." | 1.0.120 | `1.0.120 #4` | Verified |
| "copilot -p --silent prints only the agent's response…" | 1.0.120 | `1.0.120 #14` | Verified |
| Ctrl+C or SIGTERM while creating, finding or resuming a session "no longer reports a launch error with exit status 1" | 1.0.120 | `1.0.120 #15` | Verified |
| "Prevent `copilot -p` from exiting before it delivers the final reply when a background agent finishes…" (also `1.0.121 #47`) | 1.0.120 | `1.0.120 #17` | Verified |
| "In non-interactive mode, ask the model once for a summary if it completes tool work but returns an empty final answer." | 1.0.120 | `1.0.120 #37` | Verified |
| "`copilot -p` reports background agent failures before exiting…" | 1.0.121 | `1.0.121 #25` | Verified |
| "Ctrl+C or SIGTERM while `copilot -p` is starting up exits with status 130 or 143…" | 1.0.121 | `1.0.121 #35` | Verified |
| "Show a usage error instead of crashing when a global option has an invalid value before a subcommand…" | 1.0.121 | `1.0.121 #41` | Verified |
| "Show failed tool calls and their error messages in `copilot -p` output and the raw transcript…" | 1.0.123 | `1.0.123 #11` | Verified |
| "`copilot -p` and sessions resumed with `--resume` now leave the skills listed in `disabledSkills` out…" | 1.0.123 | `1.0.123 #49` | Verified |
| "`copilot --version` no longer fails with `Resource temporarily unavailable (os error 11)`…" | 1.0.123 | `1.0.123 #56` | Verified |
| "Copilot CLI starts in interactive and prompt modes even when it can't read your settings.json…" | 1.0.124 | `1.0.124 #24` | Verified |
| "Show model refusals and content filter notices in `copilot -p` even after blank streamed output…" | 1.0.124 | `1.0.124 #39` | Verified |
| "Keep enforcing your organization's Copilot policy in prompt mode when a policy refresh fails…" | 1.0.125 | `1.0.125 #34` | Verified |
| "Warn in sessions, prompt mode and `copilot mcp list` when a plugin's MCP config is skipped as invalid…" | 1.0.125 | `1.0.125 #41` | Verified |
| "Non-interactive runs no longer fail just because the model returns an empty final response after successfully using tools." This relaxes the 1.0.115 "exit with code 1" rule | 1.0.127 | `1.0.127 #10` | Verified bullet; relation to 1.0.115 Inferred |
| "Show why Assisted Permissions automatic reviews fail…in non-interactive prompt mode (`-p`)." | 1.0.127 | `1.0.127 #12` | Verified |

### Permissions

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Assisted Permissions no longer auto-approves actions that match an explicit enterprise `permissions.ask` rule." | 1.0.119 | `1.0.119 #66` | Verified |
| "Commands that create, modify, or delete Git branches or tags follow normal shell approval rules…" | 1.0.121 | `1.0.121 #14` | Verified |
| "Saved MCP tool approvals no longer count as sampling approvals…declines it in Autopilot." | 1.0.121 | `1.0.121 #34` | Verified |
| "On short terminals, permission prompts…require scrolling to the end before approving." | 1.0.122 | `1.0.122 #46` | Verified |
| "Copilot CLI keeps policy-restricted actions blocked when a required managed-settings refresh fails…" | 1.0.122 | `1.0.122 #43` | Verified |
| "Apply normal permission checks when Copilot accesses internal session files…" | 1.0.123 | `1.0.123 #12` | Verified |
| "Auto-launch built-in, trusted project, repository-enabled plugin, managed, and SDK-host extensions without a launch prompt" | 1.0.124 | `1.0.124 #61` | Verified |
| "Assisted Permissions no longer treats approval to list files outside allowed directories as permission to delete them." | 1.0.125 | `1.0.125 #20` | Verified |
| "Tightened automatic read-only shell approval so Bash heredocs, `case` statements…now go through permission review." | 1.0.125 | `1.0.125 #53` | Verified |
| "Directories added with /add-dir stay allowed across /clear, /new, /resume, and /restart" | 1.0.126 | `1.0.126 #10` | Verified |
| "Keep automatic tool approval with --yolo disabled when a required managed settings refresh fails before any policy is loaded." | 1.0.126 | `1.0.126 #12` | Verified |
| ACP manual mode: read-only shell commands ask, "unless a rule approves them or the client opts in with `approveReadOnlyShellCommands: true`" | 1.0.127 | `1.0.127 #4`; `copilot help acp` | Verified |
| "Approving a tool for the session or a location dismisses other pending permission prompts covered by that approval." | 1.0.127 | `1.0.127 #8` | Verified |

### Hooks

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Hooks from installed plugins and `--plugin-dir` plugins run again in a folder that is not trusted; folder trust still gates repository hooks" | 1.0.119 | `1.0.119 #52` | Verified |
| "Repository hooks run when you use /cd to switch from a folder trusted for the current session only to one you've already saved as trusted…" | 1.0.119 | `1.0.119 #43` | Verified |
| "Recover an unsent prompt…when /clear or /reset closes the session while a prompt hook is running." | 1.0.119 | `1.0.119 #10` | Verified |
| "Prompts blocked by a hook stay visible with their warning…" | 1.0.120 | `1.0.120 #30` | Verified |
| The bundled `browser-use` plugin drops hook events `agentStop` and `preMcpToolCall`. Not mentioned: the bullets only give its version (0.3.0, 0.4.0) | range | diff `plugins › browser-use` (`@hookEvents -['agentStop','preMcpToolCall']`); `1.0.122 #47`, `1.0.126 #32` | Verified |

### MCP

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "MCP servers allowed by a recent registry policy stay available when GitHub API rate limits prevent the CLI from refreshing that policy." | 1.0.120 | `1.0.120 #12` | Verified |
| "After you trust a folder, automatic MCP reloads no longer retry failed servers with unchanged configurations…" | 1.0.123 | `1.0.123 #13` | Verified |
| "Prompts sent after `/cd` wait for slow-starting MCP servers instead of failing after 30 seconds" | 1.0.123 | `1.0.123 #52` | Verified |
| "MCP tool calls no longer hang indefinitely…Stalled waits time out" (also "Stalled MCP tool calls now time out…") | 1.0.125, 1.0.126 | `1.0.125 #17`, `1.0.126 #11`, `#28` | Verified |
| "Prevent MCP servers from repository plugins and project agents from accessing your stored MCP secrets. User-configured servers keep access." | 1.0.125 | `1.0.125 #21` | Verified |
| "Show the MCP sign-in URL when the CLI cannot open the browser at startup…" | 1.0.125 | `1.0.125 #36` | Verified |
| "Copilot CLI in headless server mode reuses MCP OAuth sign-ins across processes that share the same COPILOT_HOME." | 1.0.126 | `1.0.126 #2` | Verified |

### Sessions and resume

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Keep messages in order when you send a follow-up before the first prompt starts. Enter steers…, and Ctrl+Q queues…" | 1.0.120 | `1.0.120 #7` | Verified |
| "`/resume` accepts a short session ID even if you haven't sent a message in that session yet." | 1.0.122 | `1.0.122 #21` | Verified |
| /resume no longer lists unnamed sessions closed without a message (started with `--allow-url`, or that ran a session-start hook) | 1.0.124 | `1.0.124 #17`, `#46` | Verified |
| "/resume opens a session whose last model was added by an extension…" | 1.0.126 | `1.0.126 #8` | Verified |
| `--continue` description: "Resume the most recent session from this repository and branch, falling back to this repository, this folder, then any session". The bullet announces only the help text ("now describe what `--continue` resumes") | 1.0.125 | `1.0.125 #40`; help 127 `help.txt`; diff `helpFlags › --continue` | Verified text; whether behaviour changed Inferred |
| "Pending `run_program` calls with a description resume correctly after restarting Copilot CLI." | 1.0.127 | `1.0.127 #7` | Verified |

### Sandbox

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Path approval now reports sandbox startup failures immediately and keeps the current session's sandbox policy unchanged." | 1.0.121 | `1.0.121 #6` | Verified |
| "When the sandbox blocks a command partway through, you can add the path and let Copilot continue without re-running the steps…" | 1.0.123 | `1.0.123 #98` | Verified |
| "With sandboxing enabled, Copilot can now read text reference files bundled with active plugin skills." | 1.0.126 | `1.0.126 #5` | Verified |
| "On macOS, local Git commands such as `git status` work in the sandbox…". Help adds `GIT_CONFIG_GLOBAL=/dev/null` isolation | 1.0.126 | `1.0.126 #25`; `copilot help sandbox` | Verified |
| `GH_CONFIG_DIR` always isolated; `sandbox.auth.gh: true` required for gh auth; on Windows, launching from `%USERPROFILE%` "now fails closed" | 1.0.126 | `1.0.126 #35` | Verified |
| Denied paths fail closed on unset or empty variables; a literal `$` must be written as `$$` | 1.0.126 | `1.0.126 #34`; `copilot help config`, `copilot help sandbox` | Verified |

### Auth, ACP, server mode, telemetry

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Copilot CLI automatically recovers from authorization errors caused by a plan change…" (also `1.0.121 #18`) | 1.0.120 | `1.0.120 #10` | Verified |
| "Requests no longer fail with "GitHub CLI token lookup timed out after 5 seconds"…the request is retried instead." | 1.0.122 | `1.0.122 #11` | Verified |
| Hosted, shared and SDK-host sessions no longer go offline under bursty output; "the CLI exits with an error so a supervisor can restart it" | 1.0.123 | `1.0.123 #20`, `#21` | Verified |
| "In ACP clients, Copilot shows clear labels when listing shell sessions…and marks PowerShell output reads as read operations." | 1.0.123 | `1.0.123 #85` | Verified |
| "/delegate…now use the account that --auth-token-env selects." | 1.0.125 | `1.0.125 #11` | Verified |
| "/user switch lists only saved accounts and uses the selected account's saved credentials instead of an environment token." | 1.0.125 | `1.0.125 #18` | Verified |
| "Authenticated remote clients can create sessions on Copilot CLI hosts by default." | 1.0.125 | `1.0.125 #49` | Verified |
| "Enable authorized telemetry by default for GitHub App installation tokens. To opt out, use --disable-client-telemetry instead of COPILOT_INSTALLATION_TELEMETRY=false." | 1.0.125 | `1.0.125 #51` | Verified |
| "Background task notifications have a 1-second batching limit by default." The 1.0.118 help gave a default of 60 | 1.0.125 | `1.0.125 #63`; `copilot help environment` in both versions | Verified |
| "When you hit an account-wide request limit, Copilot CLI asks you to wait instead of offering to switch or automatically switching to Auto." | 1.0.126 | `1.0.126 #3`; `copilot help limits` | Verified |
| "Restarting `copilot --host-environment` keeps projects added by connected clients available under the same IDs…" | 1.0.127 | `1.0.127 #1` | Verified |

## 4. Changelog coverage of the surface diff

### Totals and the automatic cross-check

The cross-check marks 91 entries explained and 869 silent (9.5%).

| Section | Entries | Tool explained | Tool silent |
| --- | --- | --- | --- |
| builtinAgents | 2 | 1 | 1 |
| builtinSkills | 2 | 0 | 2 |
| cliFlags | 16 | 3 | 13 |
| configKeys | 30 | 10 | 20 |
| envVars | 38 | 4 | 34 |
| helpFlags | 19 | 4 | 15 |
| helpSubcommands | 1 | 1 | 0 |
| helpTopics | 15 | 5 | 10 |
| nativeToolSchemas | 18 | 2 | 16 |
| package | 3 | 0 | 3 |
| plugins | 2 | 2 | 0 |
| rpcMethods | 152 | 10 | 142 |
| schemaEnums | 38 | 0 | 38 |
| schemaTypes | 366 | 23 | 343 |
| sdkExports | 148 | 6 | 142 |
| sessionEvents | 19 | 4 | 15 |
| slashCommands | 81 | 13 | 68 |
| subcommands | 10 | 3 | 7 |
| **Total** | **960** | **91** | **869** |

All 91 tool matches were judged by hand. 50 are right by content and 41 are wrong.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| Right (50), by section: 9 `configKeys` (all except `workflows.defaultLimits.maxAiCredits`); all 4 `envVars`; all 4 `helpFlags`; `helpSubcommands › sessions list`; 5 `helpTopics` (environment, extensions, permissions, sessions, timeline); both `nativeToolSchemas`; both `plugins`; 15 `schemaTypes`; 3 `sdkExports`; `--extension-preload` and `--no-remote`; `session.managed_settings_resolved`; and 2 RPC methods (below) | range | cross-check `crossCheck.explained`, each row against the bullets in sections 1-3 | Verified rows; judgement Inferred |
| Two RPC matches are right only by accident: `session.permissions.configure` (matched on "configure"; the real content is `1.0.127 #4`) and `session.mcp.oauth.authenticate` (matched on "authenticate"; content `1.0.124 #3`) | range | same | Inferred |
| Wrong, and an artifact: 13 `slashCommands` (command objects no longer parsed) and 3 `subcommands` | range | same | Inferred |
| Wrong, a real but unannounced change: `agent:task` (matched on "agent"/"task"); `/sessions` removed; `session.start`, `session.resume` and `session.model_change` (+`serviceTier`) | range | same | Inferred |
| Wrong, matched on common words: `sessionId` (7 rows: 5 RPC methods, `ahp.connections.create`, `api/AhpConnectionCreateRequest`), `workspaces` (3), `description` (2), `complete`, `settings`, `activity`, `metadata`, `filesystem`, `CopilotSession`, `McpTools`, `maxAiCredits`, `--reasoning-effort` | range | same | Verified tokens; judgement Inferred |
| The tool misses `--blind`: the key is 7 characters and the tool matches only keys of 8 or more (Inferred from `research/copilot/analysis-1.0.109-1.0.118-changelog.md` §4). `1.0.120 #1` prints it literally | 1.0.120 | cross-check lists `cliFlags:--blind added` and `helpFlags:--blind added` as silent | Verified |

### Strict count for the significant entries

**Significant** means:

- every entry labelled breaking;
- every removed RPC method;
- every added or removed non-internal entry outside `schemaTypes`, `schemaEnums`, `sdkExports`, `nativeToolSchemas` and `package`;
- every added session event, internal ones included;
- every non-internal additive shape change in `sessionEvents` and `rpcMethods`.

That gives 187 entries. Each was judged by hand.

| Class | Count | Of which the tool marks explained |
| --- | --- | --- |
| Explained, the bullet prints the identifier or the same name (V) | 28 | 13 |
| Explained by feature-level inference (I) | 20 | 3 |
| Silent, a real change | 107 | 7 |
| Silent, test-only (`COPILOT_TEST_*`, 2 added and 4 removed) | 6 | 0 |
| Extractor artifact, not a real change | 26 | 8 |
| **Total** | **187** | **31** |

So 48 of 161 real significant changes are explained (30%), and 113 are silent. Per section, as (explained V+I / silent / artifact):

| Section | V+I / silent / artifact |
| --- | --- |
| configKeys | 18 / 0 / 0 |
| helpFlags | 9 / 0 / 0 |
| cliFlags | 7 / 3 / 1 |
| envVars | 6 / 7 / 10 |
| helpSubcommands | 1 / 0 / 0 |
| sessionEvents | 4 / 15 / 0 |
| rpcMethods | 3 / 40 / 5 |
| schemaTypes, schemaEnums, sdkExports | 0 / 43 / 0 |
| subcommands | 0 / 0 / 10 |
| slashCommands, builtinAgents, helpTopics, plugins | 0 / 5 / 0 |

(Verified: `judge.py` output. The class of each entry is a judgement: Inferred.)

### Extractor artifacts among the significant entries (26)

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| 10 `subcommands` entries (7 "removed": `app`, `update`, `version`, `workflow run`, `plugin list`, `memories import`, `sessions import`; 3 with sources changed). All are still documented | range | help 127 `cmd-app.txt`, `cmd-update.txt`, `cmd-version.txt`, `sub-workflow-run.txt`, `sub-plugin-list.txt`, `sub-memories-import.txt`, `sub-sessions-import.txt` | Verified |
| 5 RPC methods reported as losing `sessionId` (`session.suspend`, `session.model.getCurrent`, `session.model.getSelectionPolicy`, `session.extensions.reconcile`, `session.extensions.reload`). In 1.0.127 their `params` became `anyOf: [{not:{}}, {object…}]`; `sessionId` is still required inside. The extractor also misses the new fields (`preservePendingPermissions`, `snapshot`, `hostOptions`, `hostReadiness`, `applyManagedDefaults`) | range | bundle 127 `schemas/api.schema.json` (read with `rpc.py`) | Verified |
| 10 `envVars` "removed" or "@sources −js" entries. Examples: `GITHUB_COPILOT_API_TOKEN` and `GITHUB_MCP_SERVER_TOKEN` (24 and 18 hits in bundle 127 `runtime.node`), `COPILOT_FEEDBACK_API_URL`, `COPILOT_HMAC_KEY`. They moved from JS to native code | range | `lit.py` counts on both bundles | Verified |
| `--on-conflict` "added", after being reported removed in the previous step. It is in `copilot memories import --help` on both sides | range | `sub-memories-import.txt` in both help sets | Verified |
| Outside the significant set: 79 of the 81 `slashCommands` entries are changed-shape with `objectKeys`/`helpHash` → None (69) or `inBundle` True → False (10). In 1.0.127 command objects are built with a spread (`{...Ki(Vpe), …}`), so the extractor no longer reads their keys | range | diff `slashCommands`; bundle 127 `cli-main.js` | Verified counts; cause Inferred |

### The significant silent changes

For each item, the 503 bullets were searched for the names involved; "not mentioned" means no bullet contains them.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| **17 RPC methods removed.** 11 are experimental and labelled breaking: `session.accounts.getActive`, `.lastErrors`, `.list`, `.login.advance`, `.login.begin`, `.login.cancel`, `.logout`, `.setCredentials`, `.switchActive`, plus `session.authProviders.list` and `session.tools.getBuiltinAgentFlagOverrides`. 6 are internal: `account.deviceCodeLogin.advance`, `.begin`, `.cancel`, `.openBrowser`, and `session.gitHubAuth.lastAuthErrors`, `.logout`. Not mentioned | range | diff `rpcMethods` (removed). Manifest `counts.rpcMethods`: 1,030 → 1,125 (112 added: 91 internal, 21 experimental) | Verified |
| **Accounts API rebuilt.** It now uses `session.account.getActive`, `.lastErrors`, `.logout` and `.setActive` (singular), plus `account.list`, `account.authProvider.list` and `account.authenticate.begin`, `.advance` and `.cancel`. `account.logout` gains `accountId` and returns `null`. `api/Account` loses `active` and `switchable`. Enums `AuthLoginMethod` and `AuthLoginMode` are removed, and 17 `Accounts*`, `AuthLogin*` and `SessionAccountsLogoutResult` SDK exports are removed. Not mentioned. The "replacement" reading is Inferred from naming | range | diff `rpcMethods`, `schemaTypes › api/Account`, `schemaEnums`, `sdkExports` | Verified entries; mapping Inferred |
| **SDK decisions API removed.** `CopilotClient.decisions`, class `CopilotDecisions`, `YesNoOptions`, `YesNoResult`, `DecisionCallOptions`, `DecisionsAskResultWithNames`, `decisionErrorData` and `decisionErrorKind` are gone, and `copilot-sdk/decisions.d.ts` is absent from bundle 127. Meanwhile `--decision` no longer needs the `DECISIONS_API` opt-in. Not mentioned (no bullet contains "decision") | range | diff `sdkExports › CopilotClient` (−`decisions`), `CopilotDecisions`…; help 118 vs 127 `help.txt` (`--decision`, examples); bundle file listing | Verified |
| **Built-in `task` agent removed.** `definitions/task.agent.yaml` is gone from bundle 127, `removeTaskSubagent` (3 hits in 1.0.118 `runtime.node`) is gone, and `session.tools.getBuiltinAgentFlagOverrides` was removed. Not mentioned | range | diff `builtinAgents › agent:task`, `schemaTypes › api/ToolsGetBuiltinAgentFlagOverridesResult`; bundle listings | Verified; whether native code still provides a task agent not determined |
| **Slash commands `/find` and `/sessions` removed.** Both were undocumented constants (`AUt="/find"`, `NUt="/sessions"` in bundle 118 `cli-main.js`) and are absent from bundle 127 JS and native code. Not mentioned | range | diff `slashCommands › /find`, `/sessions`; `lit.py` | Verified |
| **New flags.** `--blind` and `--extension-preload` are announced. `--tmux`, `--dl` and `--id` are not; they come from clap only and are in no help page | range | diff `cliFlags`; help 127 | Verified |
| **New help topic `agents`** (custom agents: file locations, frontmatter fields, discovery order). Not mentioned | range | diff `helpTopics › agents`; help 127 `topic-agents.txt`, `cmd-help.txt` | Verified |
| **5 new session events:** `assistant.service_tier_wait`, `session.service_tier_changed`, `next_action_prediction.changed` (experimental), and `session.fusion_follow_up_started`, `session.fusion_route_context_prepared` (internal). Not mentioned (no "service tier" or "next action"). Manifest `counts.sessionEvents`: 186 → 191 | range | diff `sessionEvents` (added) | Verified |
| **Session-event fields with no bullet:** `serviceTier` on `session.start`, `session.resume` and `session.model_change`; `user.message` +`hostInstructionsBefore`/`After`; `assistant.usage` +`routedAutoTier`; `session.compaction_complete` +`reasoningPruned`; `session.info` +`reasoningReplayRemovals`; `session.sandbox_state_changed` +`choiceRevision`; `session.error` +`retryAfterSeconds`; `session.fusion_resolved` +`routerArm` | range | diff `sessionEvents` (changed-shape) | Verified |
| **Experimental RPC additions with no bullet:** `session.model.setServiceTier`, the four `session.nextActionPrediction.*` methods, `sandbox.checkRequirements` and `sandbox.verifyRequirements`, `session.mcp.getThirdPartyPolicy`, `session.providers.models.listDiscovered`; plus `session.shutdown` +`recordFirst`, `session.sandbox.resetSessionChoices` +`expectedChoice`, `llmInference.httpRequestStart` +`traceparent`/`tracestate`, `host.start` +`workspaces`/`homeWorkingRoots`, `plugins.builtin.set` +`requireLaunchApproval` | range | diff `rpcMethods` | Verified |
| **ACP person-or-automation classification flipped.** 1.0.118: a client naming itself in `clientInfo.name` counts as person-driven. 1.0.127: only "first-party Copilot integrations, such as JetBrains IDEs and Android Studio" do, and "Every other client, named or not, is treated as automation". The example now sets `"interactive": true`. Not mentioned (no "clientInfo", "interactive:" or "automation") | range | `copilot help acp`, help 118 vs 127; diff `helpTopics › acp` | Verified text; runtime effect not tested |
| **Direct plugin installs deprecated:** "Direct installs (owner/repo, a git URL or a local directory) are deprecated: only plugin@marketplace installs will be supported in a future release". Local-directory install is new. Not mentioned | range | help 127 `sub-plugin-install.txt`; no diff entry (per-command help prose is not diffed) | Verified |
| **`copilot login` without a terminal:** "the token is not saved and login exits with status 1"; new `storeTokenPlaintext` setting text. Only the help text is announced (`1.0.125 #40`: "the plaintext token prompt") | 1.0.125 | help 127 `cmd-login.txt` | Verified |
| **Smaller unannounced help changes:** | range | `copilot help environment`, `monitoring`, `input`, `permissions`, `config` | Verified |
| `COPILOT_SERVER_TO_SERVER_TRACKING_ID` is new | | | |
| the `gen_ai.client.operation.duration` metric is dropped from the monitoring help | | | |
| on an empty prompt, Ctrl+D quits every sidebar session | | | |
| the memory permission now covers "store or vote on a memory" | | | |
| Session Memory rollover changes the compaction thresholds for `mai-code-2` | | | |
| `claude-mythos-5`, `-5.1` and `-5.2` appear in the model list | | | |

## 5. Changelog claims with no matching entry in the diff or help pages (extractor-gap candidates)

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `--remote-export` and `--no-remote-export` "restored". Neither has a diff entry or appears in a help page; `no-remote-export` is in `cli-native.node` of both bundles and in 1.0.127 `cli-main.js` (2). (`--no-remote` does get an entry.) | `1.0.120 #21` | diff `cliFlags`; `lit.py` | Verified |
| `--fusion-tier` for ACP launch: no entry and no help page; the literal is in `cli-main.js` of both bundles | `1.0.124 #5` | same | Verified |
| `CONCISE_TRANSCRIPT` removal: feature-flag names are not extracted | `1.0.120 #45` | literal 7 → 0 in `cli-main.js` | Verified |
| `SKILL_CHAR_BUDGET`: env names outside `COPILOT_*`, `GH_*` and `GITHUB_*` are not collected; it is in no help page | `1.0.123 #0` | `runtime.node` of both bundles | Verified |
| `oauthScopes` without `oauthClientId`: no MCP-config schema entry or help text | `1.0.124 #3` | `oauthScopes` in `runtime.node` of both bundles; diff shows only `configuredScope` | Verified |
| HTTPS ZIP plugin installs with SHA-256 verification: no help or diff entry | `1.0.121 #1` | help 127 `sub-plugin-install.txt`, `sub-plugin-marketplace-*.txt` | Verified absence |
| Remote clients can create sessions on hosts by default: no setting, flag or help text changed | `1.0.125 #49` | no "session creation" text in either help set | Verified absence |
| ACP steering (`_session/steering`) and the `_meta` capabilities `approveReadOnlyShellCommands` and `steering.supported`: the ACP surface is not a manifest section, so only the help page shows them | `1.0.125 #0`, `1.0.127 #4` | `copilot help acp`; `cli-native.node` literals | Verified |
| Model catalogue (GPT-6.3 Astra): models are not a manifest section | `1.0.126 #0` | `copilot help config` only | Verified |
| Voice dictation for free-text prompts | `1.0.124 #0` | no diff or help entry | Verified absence |
| Exit codes 130/143, removal of the empty-response failure, launch-error status 1: nothing static records exit codes | `1.0.121 #35`, `1.0.127 #10`, `1.0.120 #15` | needs a runtime scenario | Verified absence |
| `1.0.124 #61` says extensions of several kinds auto-launch "without a launch prompt", but help 127 `extensions` says "Copilot asks "Launch extension "<name>"?" before it starts each extension". The help does not list the auto-launch cases | 1.0.124 | `copilot help extensions` | Verified text; which one is current not determined |
| Help changes the diff does not see because per-command help prose is not compared: `sub-plugin-install.txt`, `cmd-login.txt`, `cmd-update.txt` (channel saved, which `1.0.125 #40` announces) and `sub-skill-remove.txt` (`1.0.121 #42`) | range | `diff -r` of the two help sets | Verified |

## Not determined

- Whether the removed `task` agent, `/find` and `/sessions` were replaced by native implementations or aliases. The literals are gone from the JS, but only running the binary would show it.
- Whether the `--continue` order "repository and branch, then repository, then folder, then any" is new behaviour or only new help text (`1.0.125 #40`).
- Whether the ACP classification flip in `copilot help acp` changes behaviour for existing named clients (no bullet; not tested).
- Which release made each silent surface change. The diff is one step from 1.0.118 to 1.0.127.
- Whether `--tmux`, `--dl` and `--id` are user-facing flags. They are in no help page.
- Whether `1.0.124 #61` (auto-launch) or `copilot help extensions` (always asks) describes current behaviour.
- How the 5 RPC methods whose params became `anyOf` changed beyond the new optional fields: the extractor does not read `anyOf` params.
- The content of the private pull requests linked from the bullets; they were not consulted.
- No announced behaviour was reproduced. The exit-code, ACP read-only-shell, sandbox `GH_CONFIG_DIR` and remote-session-creation rows are the ones most worth a runtime scenario.
