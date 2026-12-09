# GitHub Copilot CLI 1.0.109 → 1.0.118: changelog analysis

> **Note added by the lead after verification (2026-12-09).** This report was written against the first build of `verification/diff-copilot-1.0.109-1.0.118.*` (2,247 entries). Two extractor faults found during review were then fixed: 1.0.118 help topics had empty summaries, so `limits`, `logging` and `providers` showed as changed; and an unindented last entry in `help environment` (`COPILOT_SDK_FILE_LOG_PATH`) was filed as native-only. The regenerated diff has **2,244** entries (1,197 additive, 960 neutral, 87 breaking) and 20 help-topic entries (18 changed, 2 added). Counts below that depend on the diff are from the first build.

## Summary

1. The step covers nine stable releases (1.0.110 to 1.0.118) and 988 changelog bullets: 932 fixed, 27 improved, 25 added, 3 removed, 1 new. Two releases carry almost nothing: 1.0.113 has one bullet and 1.0.114 has none.
2. The changelog is a user-facing bug-fix log. It announces 29 feature-level changes (added, new, removed); 20 of them map to a surface-diff entry (8 by inference only), 3 show only as a changed help topic, and 6 have no surface evidence.
3. The surface diff has 2,247 changes. The automatic cross-check marks 339 as explained and 1,908 as silent. Only 204 of the 339 rest on an identifier the changelog actually prints, and 175 of those come from one bullet (`occurredAt`).
4. The changelog says nothing about the changes that break a host: SDK protocol version 3 → 4, three removed `session.accounts.*` RPC methods, the removed `tool.execution_partial_result` event, the removed `parentToolCallId` field, 14 removed SDK exports, and the `--plain-diff` flag dropped from help.
5. About 90 fixed or improved bullets change behaviour a host depends on: exit codes and JSON output of `copilot -p`, permission scope, hook timing, MCP start-up, session locking, and two migrations (`extensions.mode` → `extensions.enabled`, `AUTO_APPROVAL` removed).

## How this was measured

Date checked: 2026-12-08. Nothing was downloaded and the `copilot` binary was not run. Every count below was recomputed from the files with scripts kept outside the repo.

| Short name | File |
| --- | --- |
| changelog | `reference/copilot-1.0.118/app/package/changelog.json` (gitignored), stable keys `1.0.110` … `1.0.118` |
| diff | `verification/diff-copilot-1.0.109-1.0.118.md` and `.json` |
| cross-check | `verification/changelog-copilot-1.0.109-1.0.118.json` |
| help 109, help 118 | `verification/runs/copilot-1.0.109/help/`, `verification/runs/copilot-1.0.118/help/` |
| bundle 109, bundle 118 | `reference/copilot-1.0.109/app/package/`, `reference/copilot-1.0.118/app/package/` (gitignored) |

Conventions:

- A bullet is cited as release and position, for example `1.0.110 #91`: the bullet at 0-based index 91 in the list under the stable key `1.0.110`.
- Quotes are exact; a quote that stops before the end of the bullet, or skips its middle, shows "…" at that point.
- **Verified** means the quoted literal or the named diff entry exists in the named file. **Inferred** means the link was assembled from naming or structure.
- No behaviour was tested. A changelog bullet is the vendor's statement; "Verified" on a behaviour row confirms the bullet and any named help text, not the behaviour.

## 1. Timeline by release

The changelog carries no dates: each entry has only `type`, `description`, `related_pull_requests` and sometimes `related_issues` (Verified: the keys present in the nine lists). The only dates available locally are in `research/copilot/versioning.md` section 1, read from npm on 2026-11-30: 1.0.116 was published on 2026-11-25 and 1.0.117 on 2026-11-27.

| Release | Prereleases in the file | Bullets | added | new | removed | improved | fixed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1.0.110 | -0 to -3 | 190 | 1 | 0 | 1 | 3 | 185 |
| 1.0.111 | -0 | 121 | 2 | 0 | 0 | 2 | 117 |
| 1.0.112 | none | 95 | 0 | 0 | 0 | 3 | 92 |
| 1.0.113 | -0, -1 | 1 | 1 | 0 | 0 | 0 | 0 |
| 1.0.114 | -0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1.0.115 | -0 to -8 | 379 | 11 | 0 | 1 | 9 | 358 |
| 1.0.116 | -0 to -5 | 63 | 6 | 0 | 1 | 5 | 51 |
| 1.0.117 | -0 to -5 | 43 | 2 | 0 | 0 | 2 | 39 |
| 1.0.118 | -0 to -2 | 96 | 2 | 1 | 0 | 3 | 90 |
| **Total** | | **988** | **25** | **1** | **3** | **27** | **932** |

Notes on the counts (all Verified against the changelog and the cross-check file):

- 983 of the 988 bullets are unique. The five repeats are all inside `1.0.116`, each listed twice; one is an "added" bullet ("Warn when a plugin and a standalone MCP server connect to the same endpoint…").
- 351 of the 379 bullets in 1.0.115 first appeared in prerelease 1.0.115-2. All 95 bullets of 1.0.112 and 82 of the 96 in 1.0.118 appear only under the stable key.

### Changes that matter most to a host, per release

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| Remote steering removed: "Remove legacy remote steering; cloud sessions and remote connections now require an AHP environment" | 1.0.110 | changelog `1.0.110 #189` (removed) | Verified |
| JSON mode always ends with a result: "JSON prompt mode emits a final result record when authentication fails or the prompt is blank" | 1.0.110 | `1.0.110 #136` | Verified |
| MCP start failures are reported in `-p`: "`copilot -p` now warns on stderr and in JSON output when it cannot start MCP servers…" | 1.0.110 | `1.0.110 #91` | Verified |
| A prompt plus a subcommand is now an error: "Reject prompt options combined with subcommands instead of silently dropping the prompt and running the subcommand" | 1.0.110 | `1.0.110 #137` | Verified |
| Ignored bypass flags now warn: "Show a warning when --yolo or --allow-all flags are ignored because bypass permissions mode is disabled, including in non-interactive runs" | 1.0.110 | `1.0.110 #45` | Verified |
| Session lock on resume: "A session reopened with `copilot --resume` is marked in use as soon as it opens, so `copilot -p --resume` and a second window no longer write into it…" | 1.0.110 | `1.0.110 #104` | Verified |
| New launch flag: "Add --host-allow-session-creation to let remote clients create sessions on CLI hosts for one launch without changing saved settings" | 1.0.111 | `1.0.111 #1` (added); diff `cliFlags › --host-allow-session-creation` | Verified |
| Managed permission rules accept regular expressions: "Add regular expression support to enterprise-managed Shell, Bash, and PowerShell permission rules" | 1.0.111 | `1.0.111 #0` (added) | Verified (bullet only) |
| `--silent` output is cleaner: "`copilot -p "/compact" --silent` no longer prints the compaction result line to stdout…" | 1.0.111 | `1.0.111 #33` | Verified |
| Notification hook fires less often: "A permission_prompt notification hook no longer runs for a request that Assisted Permissions approves without asking" | 1.0.111 | `1.0.111 #109` | Verified |
| Hook context is merged: "Context from multiple userPromptSubmitted hooks now reaches the model instead of only the last hook's context" | 1.0.111 | `1.0.111 #118` | Verified |
| SDK session delete cancels client tools: "Deleting a session through the SDK while one of its client tools is running now cancels that tool's handler…" | 1.0.111 | `1.0.111 #96` | Verified |
| Default context window changes: "Use each model's recommended context window by default, while preserving explicit context choices" | 1.0.112 | `1.0.112` (improved) | Verified |
| Policy now removes the built-in GitHub MCP server: "The built-in GitHub MCP server is no longer available when your organization's policy disables MCP servers" | 1.0.112 | `1.0.112 #76` | Verified |
| Credit limit covers subagents: "Subagents now respect the session-wide AI credit limit set with --max-ai-credits" | 1.0.112 | `1.0.112 #77` | Verified |
| Prompt mode names skipped MCP config: "Untrusted-folder warnings in prompt mode now identify skipped workspace MCP configuration in parent directories…" | 1.0.112 | `1.0.112 #32` | Verified |
| Managed switch for Browser Use: "Administrators can disable built-in Browser Use with the managed setting features.browserUse, including in running sessions." | 1.0.113 | `1.0.113 #0` (the only bullet) | Verified |
| No changelog entries | 1.0.114 | the `1.0.114` and `1.0.114-0` lists are empty | Verified |
| Feature flag removed: "Remove the AUTO_APPROVAL feature flag: only managed policy can disable Assisted Permissions, and a leftover AUTO_APPROVAL=false is ignored with a deprecation warning" | 1.0.115 | `1.0.115` (removed); help 109 `help.txt` line 84 names `AUTO_APPROVAL`, help 118 does not | Verified |
| New failure exit: "Report an error and exit with code 1 when copilot -p ends with a completely empty model response" | 1.0.115 | `1.0.115 #175` | Verified |
| Empty tool list means no tools: "An empty `--available-tools` value (`--available-tools=` or `--available-tools ''`) now gives the model no tools…" | 1.0.115 | `1.0.115 #43` | Verified |
| `--continue` picks a different session: "Using --continue with -p resumes the most recent session for the current directory or repository instead of an unrelated session" | 1.0.115 | `1.0.115 #176`; see also `1.0.115 #318` in section 3 | Verified |
| MCP read-only tools now prompt: "Read-only tools from third-party MCP servers now follow your permission rules and prompt for approval when needed" | 1.0.115 | `1.0.115 #311` | Verified |
| Hooks apply to steering messages: "Prompt hooks now block, rewrite, and add context to messages sent while the agent is working" | 1.0.115 | `1.0.115 #328` | Verified |
| Usage file is regrouped: "`--usage-output-file` groups subagent usage by configured name instead of invocation ID and reports how many times each subagent was launched." | 1.0.115 | `1.0.115` (improved); diff `schemaTypes › api/UsageMetricsAgentMetric` (+`invocationCount`) | Verified |
| New `env` setting: "Set environment variables for every process Copilot starts (shell commands, local LSP and MCP servers, hooks and extensions) with the env setting…" | 1.0.116 | `1.0.116` (added); diff `configKeys › env` | Verified |
| Extension mode is now a boolean: "Experimental extensions use Enabled/Disabled controls. Existing Load Only settings migrate to disabled with a one-time notice." | 1.0.116 | `1.0.116` (improved); diff `configKeys › extensions.mode` removed, `extensions.enabled` added | Verified |
| Sandbox block ends the attempt: "When the sandbox blocks a command, Copilot now stops and, if your policy allows it, says you could disable the sandbox for the session…" | 1.0.116 | `1.0.116` (improved) | Verified |
| MCP sign-in is no longer automatic: "Summarize MCP server status at startup when attention is needed, and wait for /mcp auth <name> before opening a browser for initial sign-in." | 1.0.116 | `1.0.116` (improved) | Verified |
| New event field: "Sub-agent events in a session's event log now record when they happened (`occurredAt`), not only when they reached the main session." | 1.0.116 | `1.0.116 #16`; diff: 175 `schemaTypes › events/*Event` entries gain `occurredAt` | Verified |
| Startup prompt waits for MCP: "A prompt passed with -i, a repository startup prompt or a restored schedule now waits for the MCP servers that trusting the folder starts, for up to 30 seconds…" | 1.0.116 | `1.0.116 #14` | Verified |
| Tool exposure: "Add explicit tool exposure so custom agents can opt in to tools" | 1.0.117 | `1.0.117` (added); diff `sdkExports › ToolExposure`, `sdkExports › Tool` (+`exposure`) | Verified |
| Approval scope narrowed: "Approving an MCP server's tools for the session or for a location no longer also approves Copilot's built-in requests…" | 1.0.117 | `1.0.117 #3` | Verified |
| Autopilot and extensions: "Starting in autopilot now asks before launching each extension, instead of denying every extension with "no one to approve"" | 1.0.117 | `1.0.117 #4`; diff `schemaTypes › api/UserToolSessionApprovalExtensionLaunch` | Verified (bullet and entry); link Inferred |
| Exit code fix: "Successful non-interactive CLI runs exit with code 0 when a session write fails temporarily but the final save succeeds." | 1.0.117 | `1.0.117 #32` | Verified |
| Hook exit code 2 on Windows: "PowerShell hooks on Windows preserve native program exit codes, so exit code 2 is treated as a warning or denial rather than a hook failure." | 1.0.117 | `1.0.117 #21` | Verified |
| Hook loading with `--trust-folder`: "--trust-folder from a subdirectory no longer runs the repository root's hooks when --add-dir names a folder in the same repository…" | 1.0.117 | `1.0.117 #40` | Verified |
| Process-spawn kill switch: "Set `COPILOT_ALLOW_PROCESS_SPAWN=0` before starting Copilot CLI to prevent its runtime from launching child processes, including shell commands and Git." | 1.0.118 | `1.0.118` (added); diff `envVars › COPILOT_ALLOW_PROCESS_SPAWN`; `copilot help environment` | Verified |
| SDK extension sources: "Add an SDK session option to exclude session-owned extensions while keeping other extension sources available" | 1.0.118 | `1.0.118` (added); diff `sdkExports › ExtensionSources`, `schemaTypes › api/ExtensionSources` (fields `plugins, project, session, user`) | Verified (bullet and entry); link Inferred |
| `-p` output is sanitised: "Prevent streamed and sub-agent replies in `copilot -p` from clearing the terminal, moving the cursor, changing the window title, or writing to the clipboard." | 1.0.118 | `1.0.118 #28` | Verified |
| ACP permission errors: "Keep ACP turns running when the client returns an error instead of a permission decision, so Copilot can try another approach without granting permission." | 1.0.118 | `1.0.118 #63` | Verified |
| Server mode start-up: "Fix CLI server mode startup when settings.json contains integers outside JavaScript's safe integer range." | 1.0.118 | `1.0.118 #46` | Verified |
| Transcript default changes: "Show a concise transcript by default: each run of tool calls folds into one row…" | 1.0.118 | `1.0.118 #0` (new); diff `configKeys › timelineExpansion` | Verified |

## 2. Every "added", "new" and "removed" bullet

29 bullets: 25 added, 1 new, 3 removed. The duplicated 1.0.116 bullet is listed once and counted twice.

Mapping result: 20 bullets map to at least one diff entry outside `helpTopics` (8 of them by inference only), 3 show only as a changed help topic, and 6 have no surface evidence.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| added: "Experimental: answer git, ssh, and sudo password prompts from agent commands in a masked dialog (enable with /experimental on)" | 1.0.110 | no surface entry found (searched the diff and help 118 for `password`, `askpass`, `sudo`, `masked`) | Verified absence in the files searched |
| removed: "Remove legacy remote steering; cloud sessions and remote connections now require an AHP environment" | 1.0.110 | no entry names steering as removed. Related entries: diff `envVars › COPILOT_MC_BASE_URL`, `COPILOT_AHP_HOST_BIN`, `COPILOT_AHP_SHARE_BIND` removed; `slashCommands › /ahp` and `/environments` became documented | Inferred |
| added: "Add regular expression support to enterprise-managed Shell, Bash, and PowerShell permission rules" | 1.0.111 | no surface entry found (no `regex` or "regular expression" in the diff; help 118 uses the phrase only for hook matchers, `copilot help hooks`) | Verified absence |
| added: "Add --host-allow-session-creation to let remote clients create sessions on CLI hosts for one launch without changing saved settings" | 1.0.111 | diff `cliFlags › --host-allow-session-creation` (added, observed, source `clap`). The flag is in no saved help page | Verified |
| added: "Administrators can disable built-in Browser Use with the managed setting features.browserUse, including in running sessions." | 1.0.113 | no surface entry found. The literal `features.browserUse` is in bundle 118 `prebuilds/darwin-arm64/runtime.node` and absent from bundle 109 | Verified |
| added: "Enable structured clarification questions in ACP editors that support forms" | 1.0.115 | help only: `copilot help acp` gains a "Clarification forms:" section; diff `helpTopics › acp` (content hash changed) | Verified |
| added: "Enable Windows sandbox package queries by default; set sandbox.userPolicy.capabilities to [] to opt out." | 1.0.115 | diff `configKeys › sandbox.userPolicy.capabilities` (added); `schemaTypes › api/SandboxConfigUserPolicy` (+`capabilities`) | Verified |
| added: "Allow specific macOS Mach service lookups in sandboxed commands with sandbox.userPolicy.seatbelt.extraMachLookups, without enabling Keychain access" | 1.0.115 | diff `configKeys › sandbox.userPolicy.seatbelt.extraMachLookups` (added); `schemaTypes › api/SandboxConfigUserPolicySeatbelt` (+`extraMachLookups`) | Verified |
| added: "Add Ctrl+X then A in /model to add and optionally switch to custom provider models in local sessions" | 1.0.115 | diff `slashCommands › /model` (description hash changed) | Inferred |
| added: "Add Gemini 4 Hydrogen to the model picker with Extra High reasoning support when available for your account" | 1.0.115 | no surface entry found; model names are not a manifest section | Verified absence in the diff |
| added: "/sandbox policy shows the GitHub account sandboxed gh commands use" | 1.0.115 | diff `slashCommands › /sandbox` (description and help hash changed); `helpTopics › sandbox` | Inferred |
| added: "Add the showTimelineTimestamps setting to show start times, end times, and elapsed durations on timeline items" | 1.0.115 | diff `configKeys › showTimelineTimestamps` (added) | Verified |
| added: "Add support for GPT-6.2 Astra" | 1.0.115 | no diff entry. The literal `GPT-6.2` or `gpt-6.2` is in bundle 118 native files and one help 118 page, and in neither for 109 | Verified |
| added: "Manage configured provider models directly from /model" | 1.0.115 | diff `slashCommands › /model` (description hash changed) | Inferred |
| added: "MAI-Code-2-Flash is available in the /model picker under New models" | 1.0.115 | no diff entry; model names are not a manifest section | Verified absence in the diff |
| added: "Allow native extensions to activate lazily when users invoke their declared slash commands" | 1.0.115 | diff `schemaTypes › extension/ProtocolCommandDefinition` and `schemaEnums › extension/ExtensionInitialization` (added) | Inferred |
| removed: "Remove the AUTO_APPROVAL feature flag: only managed policy can disable Assisted Permissions, and a leftover AUTO_APPROVAL=false is ignored with a deprecation warning" | 1.0.115 | diff `helpFlags › --assisted-approval` (description hash changed); help 109 `help.txt` "when AUTO_APPROVAL is explicitly disabled or" is gone in help 118. No `envVars` entry: feature-flag names are not extracted | Verified |
| added: "Add a build-time JSON Schema for extension manifests" | 1.0.116 | diff: 10 `extension/…` entries added to `schemaTypes` and `schemaEnums`, among them `schemaTypes › extension/ExtensionManifest` | Verified |
| added: "Click "Jump to latest" in the fullscreen timeline to return to the newest output and resume following it." | 1.0.116 | help only: diff `helpTopics › input` (content hash changed) | Inferred |
| added: "Choose the context size for supported models in ACP-compatible editors without changing your saved defaults." | 1.0.116 | help only: `copilot help acp` gains a "Context size:" section; diff `helpTopics › acp` | Verified |
| added: "Set environment variables for every process Copilot starts (shell commands, local LSP and MCP servers, hooks and extensions) with the env setting, with or without the sandbox" | 1.0.116 | diff `configKeys › env` (added) | Verified |
| added (listed twice): "Warn when a plugin and a standalone MCP server connect to the same endpoint, and show how to disable one in /mcp" | 1.0.116 | no specific entry. Nearest: diff `slashCommands › /mcp` (gained a `details` key), `helpTopics › mcp` | Inferred |
| removed: "Plan approval no longer offers the fleet option. You can still start fleet mode with /fleet." | 1.0.116 | diff `nativeToolSchemas › Plan ready for review` (`-showFleet`) | Verified |
| added: "Add sandbox.userPolicy.network.extraCaCertificates, in user or managed settings, to trust custom CA certificates for sandboxed commands through TLS-intercepting proxies" | 1.0.117 | diff `configKeys › sandbox.userPolicy.network.extraCaCertificates` (added) | Verified |
| added: "Add explicit tool exposure so custom agents can opt in to tools" | 1.0.117 | diff `sdkExports › ToolExposure` (added), `sdkExports › Tool` (+`exposure`, +`onlyOverridesBuiltInTool`), `schemaTypes › api/ProtocolExternalToolDefinition` | Verified |
| new: "Show a concise transcript by default: each run of tool calls folds into one row. Ctrl+O steps through collapsed, grouped and detailed views; /settings timelineExpansion sets one." | 1.0.118 | diff `configKeys › timelineExpansion` (added), `helpTopics › timeline` | Verified |
| added: "Add an SDK session option to exclude session-owned extensions while keeping other extension sources available" | 1.0.118 | diff `sdkExports › ExtensionSources`, `schemaTypes › api/ExtensionSources` (added) | Inferred |
| added: "Set `COPILOT_ALLOW_PROCESS_SPAWN=0` before starting Copilot CLI to prevent its runtime from launching child processes, including shell commands and Git." | 1.0.118 | diff `envVars › COPILOT_ALLOW_PROCESS_SPAWN` (added, documented) | Verified |

## 3. Behaviour changes announced in "fixed" and "improved" bullets

These are the bullets a host should read. Each row is one vendor statement; none was reproduced.

### Non-interactive mode (`copilot -p`), output and exit codes

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "JSON prompt mode emits a final result record when authentication fails or the prompt is blank" | 1.0.110 | `1.0.110 #136` | Verified |
| "`copilot -p` now warns on stderr and in JSON output when it cannot start MCP servers…" | 1.0.110 | `1.0.110 #91` | Verified |
| "Reject prompt options combined with subcommands instead of silently dropping the prompt and running the subcommand" | 1.0.110 | `1.0.110 #137` | Verified |
| "Once a session limit has blocked a prompt, every later prompt it blocks also reports the limit, instead of ending with no reply; in non-interactive sessions each blocked prompt fails with the session limit error" | 1.0.110 | `1.0.110 #89` | Verified |
| "Shell commands terminated by a signal report the correct exit status, such as 137 for SIGKILL or 139 for a segmentation fault" | 1.0.110 | `1.0.110 #162` | Verified |
| "`copilot help ''` prints the general help and exits successfully, just like `copilot help`." | 1.0.110 | `1.0.110 #183` | Verified |
| "`copilot -p` and other CLI runs that exit within a minute now apply process-log retention, so old logs are removed after 7 days and beyond the newest 50…" | 1.0.110 | `1.0.110 #179` | Verified |
| "`copilot -p "/compact" --silent` no longer prints the compaction result line to stdout…" | 1.0.111 | `1.0.111 #33` | Verified |
| "Report an error and exit with code 1 when copilot -p ends with a completely empty model response" | 1.0.115 | `1.0.115 #175` | Verified |
| "Show a warning on stderr when an MCP server fails to connect in `copilot -p` text output" | 1.0.115 | `1.0.115 #89` | Verified |
| "Show the actual token validation error in `copilot -p` when an unused environment variable contains a classic PAT, and include a failed result in JSON output" | 1.0.115 | `1.0.115 #305` | Verified |
| "An empty `--available-tools` value (`--available-tools=` or `--available-tools ''`) now gives the model no tools…" | 1.0.115 | `1.0.115 #43` | Verified |
| "Honor trusted repository settings for denied URLs, disabled skills, model, reasoning effort, and context tier in copilot -p" | 1.0.115 | `1.0.115 #143` | Verified |
| "`--usage-output-file` groups subagent usage by configured name instead of invocation ID…" (the JSON file's `agentMetrics` shape changes) | 1.0.115 | `1.0.115` (improved); `copilot help billing`: "summed over its runs with invocationCount" | Verified |
| "Successful non-interactive CLI runs exit with code 0 when a session write fails temporarily but the final save succeeds." | 1.0.117 | `1.0.117 #32` | Verified |
| "Prevent streamed and sub-agent replies in `copilot -p` from clearing the terminal, moving the cursor, changing the window title, or writing to the clipboard." | 1.0.118 | `1.0.118 #28` | Verified |

### Permissions

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "Show a warning when --yolo or --allow-all flags are ignored because bypass permissions mode is disabled, including in non-interactive runs" | 1.0.110 | `1.0.110 #45` | Verified |
| "`copilot help permissions` no longer gives `shell(gh pr create)` as a rule example, which never matches; it now uses `shell(gh pr)`…" (only the first subcommand is part of a rule name) | 1.0.110 | `1.0.110 #120`; `copilot help permissions` lines 39-41 in help 118 | Verified |
| "Keep permanently approved URLs approved after /new or /clear without restarting the CLI" | 1.0.110 | `1.0.110 #135` | Verified |
| "Allow your own scratch files under /tmp on macOS without path permission prompts unless --disallow-temp-dir is set" | 1.0.111 | `1.0.111 #47`; diff `helpFlags › --disallow-temp-dir` | Verified |
| "Assisted Permissions can reuse a one-time approval for an identical request in the same session, reducing repeat prompts." | 1.0.115 | `1.0.115` (improved) | Verified |
| "Read-only tools from third-party MCP servers now follow your permission rules and prompt for approval when needed" | 1.0.115 | `1.0.115 #311` | Verified |
| "Shell reads that reach outside approved directories now ask for permission when the path goes through `~`, `~user`, an unset path variable…" | 1.0.115 | `1.0.115 #165` | Verified |
| "Shell permission checks resolve `$PWD` to the directory the command runs in…" | 1.0.115 | `1.0.115 #332` | Verified |
| "Saying No to a foreground sub-agent's permission request now stops the main agent's turn instead of letting it continue and ask again." | 1.0.115 | `1.0.115 #144` | Verified |
| "Pressing Esc on a hook permission prompt stops the turn instead of letting the agent continue." | 1.0.115 | `1.0.115 #68` | Verified |
| "ACP clients respect permissions.disableBypassPermissionsMode when enabling Autopilot or allow-all mode" | 1.0.115 | `1.0.115 #193` | Verified |
| "ACP permission prompts offer "Always allow" only when session-wide approval is permitted; otherwise, approval applies to one run only" | 1.0.115 | `1.0.115 #204` | Verified |
| "Approving an MCP server's tools for the session or for a location no longer also approves Copilot's built-in requests…" | 1.0.117 | `1.0.117 #3` | Verified |
| "Starting in autopilot now asks before launching each extension, instead of denying every extension with "no one to approve"" | 1.0.117 | `1.0.117 #4` | Verified |
| "`copilot help extensions` no longer says your own and plugin extensions load with -p; an extension starts there only if its launch is already approved…" | 1.0.117 | `1.0.117 #18`; `copilot help extensions` line 9 in help 118 | Verified |
| "In plan mode, Assisted Permissions asks before actions like creating a Git branch or installing packages instead of automatically approving them before you approve the plan." | 1.0.117 | `1.0.117 #39` | Verified |
| "Assisted Permissions can skip confirmation for deleting unchanged Git-tracked files and for non-force pushes to eligible non-default branches in the session's repository." | 1.0.118 | `1.0.118` (improved) | Verified |
| "Apply managed MCP deny rules written as patterns to tools whose names are too long to fit in their tool ID." | 1.0.118 | `1.0.118 #36` | Verified |
| "Keep ACP turns running when the client returns an error instead of a permission decision…" | 1.0.118 | `1.0.118 #63` | Verified |

### Hooks

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "A postToolUse hook that rewrites a shell command's output, for example to redact a secret, again changes what the Shell row and copilot -p print, not only what the model receives" | 1.0.110 | `1.0.110 #58` | Verified |
| "copilot -p in a trusted folder no longer sometimes runs without the repository's hooks when plugins finish loading at the same time" | 1.0.110 | `1.0.110 #176` | Verified |
| "Resuming a session by ID or name with `/resume` now keeps the session you leave open in the background, so it still runs its sessionEnd hooks…" | 1.0.110 | `1.0.110 #178` | Verified |
| "copilot -p with --trust-folder, run from a subdirectory of a repository, now warns that the hooks at the repository root were not loaded…" | 1.0.111 | `1.0.111 #41` | Verified |
| "A permission_prompt notification hook no longer runs for a request that Assisted Permissions approves without asking" | 1.0.111 | `1.0.111 #109` | Verified |
| "Context from multiple userPromptSubmitted hooks now reaches the model instead of only the last hook's context" | 1.0.111 | `1.0.111 #118` | Verified |
| "Closing a session before its first prompt skips sessionEnd hooks from your user hooks directory, settings, repositories, and plugins." | 1.0.115 | `1.0.115 #34` | Verified |
| "The `disableAllHooks` setting description now says managed policy hooks still run when it is on…" | 1.0.115 | `1.0.115 #47`; diff `configKeys › disableAllHooks`; `copilot help config` line 260 in help 118 | Verified |
| "Claude Code hooks with an empty matcher now run for every matching event without preventing other repository hooks and settings from loading" | 1.0.115 | `1.0.115 #82` | Verified |
| "Prompt hooks now block, rewrite, and add context to messages sent while the agent is working" | 1.0.115 | `1.0.115 #328` | Verified |
| "Configured HTTP hooks still run when TERM_PROGRAM contains invalid characters, so an invalid terminal name no longer blocks tool calls." | 1.0.116 | `1.0.116 #8` | Verified |
| "PowerShell hooks on Windows preserve native program exit codes, so exit code 2 is treated as a warning or denial rather than a hook failure." | 1.0.117 | `1.0.117 #21` | Verified |
| "--trust-folder from a subdirectory no longer runs the repository root's hooks when --add-dir names a folder in the same repository, including the root itself" | 1.0.117 | `1.0.117 #40` | Verified |
| "Command hooks can find scripts next to their hook file via `COPILOT_HOOK_DIR` even when the global `env` setting defines that variable." | 1.0.118 | `1.0.118 #53` | Verified |

### MCP

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "An mcp-config.json that cannot be read or is not a JSON object now fails with an error that names the file and the actual problem…" | 1.0.110 | `1.0.110 #185` | Verified |
| "MCP tool results that also carry a top-level key such as `skills`, `skill`, `tools` or `messages` now reach the model instead of failing the tool call" | 1.0.110 | `1.0.110 #122` | Verified |
| "The built-in GitHub MCP server is no longer available when your organization's policy disables MCP servers" | 1.0.112 | `1.0.112 #76` | Verified |
| "An MCP tool call that keeps emitting progress notifications is now cancelled once it has run for ten times the server's configured `timeout`…" (30 minutes at the default) | 1.0.115 | `1.0.115 #325` | Verified |
| "Choosing Disable for user in /mcp keeps the server off even when started with --enable-mcp-server" | 1.0.115 | `1.0.115 #109` | Verified |
| "Summarize MCP server status at startup when attention is needed, and wait for /mcp auth <name> before opening a browser for initial sign-in." | 1.0.116 | `1.0.116` (improved) | Verified |
| "Load workspace MCP servers from `.mcp.json` and `.github/mcp.json` even when those files contain comments or trailing commas" | 1.0.116 | `1.0.116 #38` | Verified |
| "Match MCP server names regardless of capitalization in `/mcp` commands and `--disable-mcp-server`, with exact matches taking precedence." | 1.0.117 | `1.0.117 #9`; diff `helpFlags › --disable-mcp-server` | Verified |
| "Keep the MCP tool cache disabled across reloads when `COPILOT_MCP_TOOL_CACHE=false`…" | 1.0.117 | `1.0.117 #34`; diff `envVars › COPILOT_MCP_TOOL_CACHE` | Verified |
| "Show the startup warning for deprecated nested OAuth settings even when your MCP configuration file contains comments or trailing commas." (the only deprecation wording in the range besides `AUTO_APPROVAL`) | 1.0.118 | `1.0.118 #52` | Verified |

### Sessions, storage and resume

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "A session reopened with `copilot --resume` is marked in use as soon as it opens, so `copilot -p --resume` and a second window no longer write into it while it sits idle" | 1.0.110 | `1.0.110 #104` | Verified |
| "/session prune and its dry run skip sessions open in other processes and report how many were skipped" | 1.0.110 | `1.0.110 #18` | Verified |
| "Resuming a session by name with --resume no longer sends the session name in telemetry; only a session ID is reported" | 1.0.110 | `1.0.110 #170` | Verified |
| "A config.json that cannot be read, such as one with an extra closing brace or one cut short by an interrupted write, is no longer replaced at startup by a file holding only firstLaunchAt…" | 1.0.111 | `1.0.111 #100` | Verified |
| "Long-running local sessions take up less disk space and resume faster." | 1.0.115 | `1.0.115` (improved) | Verified |
| "copilot help sessions now says a bare --resume opens the session picker only when there is more than one session, and otherwise resumes the only local session or starts a new one" | 1.0.115 | `1.0.115 #40`; `copilot help sessions` line 14 in help 118 | Verified |
| "Using --continue with -p resumes the most recent session for the current directory or repository instead of an unrelated session" | 1.0.115 | `1.0.115 #176` | Verified |
| "`--continue` skips sessions open in another Copilot process and resumes the next available session, or starts a new one if none is available" | 1.0.115 | `1.0.115 #318` | Verified |
| "`--max-ai-credits` passed with `--resume` or `--continue` now sets the resumed session's limit instead of being ignored…" | 1.0.115 | `1.0.115 #56` | Verified |
| "Deleting or pruning a session now removes the MCP OAuth access tokens it saved in the system keychain or token files…" | 1.0.115 | `1.0.115 #354` | Verified |
| "Single-setting writes now refuse to overwrite malformed settings.json files and report when changes are not saved." | 1.0.115 | `1.0.115 #355` | Verified |
| "Sub-agent events in a session's event log now record when they happened (`occurredAt`)…" | 1.0.116 | `1.0.116 #16`; bundle 118 `schemas/session-events.schema.json`: `occurredAt` is an optional date-time on the event envelope | Verified |
| "Permission prompts and help clarify which approvals stay in effect when you resume the same session." | 1.0.117 | `1.0.117 #36`; `copilot help permissions` line 22 in help 118 | Verified |
| "Keep saved extension approvals when resuming a session in a different folder, so you aren't prompted to approve them again." | 1.0.118 | `1.0.118 #76` | Verified |

### Sandbox

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "A shell command killed because the sandbox settings changed while it ran is now reported as failed instead of as a successful command with no output" | 1.0.110 | `1.0.110 #181` | Verified |
| "`copilot help sandbox` now says that on macOS, sandbox host rules block direct TCP connections to local ports…" | 1.0.112 | `1.0.112 #3`; `copilot help sandbox` line 446 in help 118 | Verified |
| "Sandboxed commands no longer start when a denied-path glob matches more than 100 paths; the error names the glob to narrow." | 1.0.115 | `1.0.115 #58` | Verified |
| "When the sandbox blocks a command, Copilot now stops and, if your policy allows it, says you could disable the sandbox for the session, instead of asking you to hand execution back" | 1.0.116 | `1.0.116` (improved) | Verified |
| "Keep existing repository settings files read-only for sandboxed commands and agent edits in writable Git worktrees on macOS and Linux." | 1.0.117 | `1.0.117 #12` | Verified |
| "Keep Git configuration and hooks read-only in sandboxed repositories granted write access through readwritePaths…" | 1.0.118 | `1.0.118 #88` | Verified |

### Auth, SDK and protocol, updates, telemetry, platform

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "On macOS 13 and earlier, the CLI now says it requires macOS 14 or later instead of exiting with a native addon loading error" | 1.0.110 | `1.0.110 #95` | Verified |
| "A GITHUB_ASKPASS helper that never answers no longer stalls startup for over five minutes; sign-in now fails after one helper timeout" | 1.0.111 | `1.0.111 #97` | Verified |
| "Deleting a session through the SDK while one of its client tools is running now cancels that tool's handler…" | 1.0.111 | `1.0.111 #96` | Verified |
| "Clients using `--ui-server` can attach to the resumed CLI session as soon as the server starts listening." | 1.0.115 | `1.0.115 #22` | Verified |
| "SDK clients connected through --ui-server can resume a session the CLI has not loaded, instead of waiting forever and blocking later session loads" | 1.0.115 | `1.0.115 #352` | Verified |
| "When an allowed-model policy switches a sub-agent to its fallback model, the sub-agent's started, configured and completed events now name that fallback instead of the blocked model." | 1.0.115 | `1.0.115 #37` | Verified |
| "OpenTelemetry exports now set a random `service.instance.id` on the resource for every exporter, including file export…" | 1.0.115 | `1.0.115 #349` | Verified |
| "Retry the package rename during an update when Windows reports a locked file, instead of failing the update after a single immediate retry." (the only update-behaviour bullet besides `1.0.111 #49`, an `/update` error message) | 1.0.115 | `1.0.115 #124` | Verified |
| "Experimental extensions use Enabled/Disabled controls. Existing Load Only settings migrate to disabled with a one-time notice." | 1.0.116 | `1.0.116` (improved); `copilot help extensions` line 45 in help 118: "Saved legacy modes disabled and load_only migrate to `extensions.enabled: false`." | Verified |
| "`--log-dir` puts extension process logs in the same directory as the CLI process log." | 1.0.116 | `1.0.116 #48` | Verified |
| "Stopping Copilot CLI in ACP mode with Ctrl+C no longer reports a false shutdown error or exits with a failure status." | 1.0.117 | `1.0.117 #15` | Verified |
| "Copilot CLI starts without plugins when it cannot read or parse config.json, leaving the file unchanged." | 1.0.117 | `1.0.117 #8` | Verified |
| "CLI subcommands now honor your saved proxy settings when installing plugins, browsing marketplaces, adding skills from URLs, and checking for updates." | 1.0.118 | `1.0.118 #21` | Verified |
| "Keep the current CLI session signed out after /logout instead of automatically signing back in with another available credential." | 1.0.118 | `1.0.118 #91` | Verified |
| "New ACP sessions honor `customAgents.defaultLocalOnly`…" | 1.0.118 | `1.0.118 #49` | Verified |

Breaking and deprecation notices: the changelog has no "breaking" label. The word "deprecat…" appears in two bullets only (`AUTO_APPROVAL`, 1.0.115; nested OAuth settings, `1.0.118 #52`). The three "removed" bullets are listed in section 2. (Verified: text search of the 988 bullets.)

## 4. Changelog coverage of the surface diff

### Totals

The diff has 2,247 entries: 1,298 added, 885 changed, 64 removed; by impact 1,196 additive, 964 neutral, 87 breaking. The cross-check marks 339 explained and 1,908 silent (15.1% explained). (Verified: recomputed from both JSON files; the per-section rows add up to the totals.)

| Section | Diff entries | Explained | Silent |
| --- | --- | --- | --- |
| builtinSkills | 1 | 0 | 1 |
| cliFlags | 22 | 4 | 18 |
| configKeys | 33 | 12 | 21 |
| envVars | 47 | 4 | 43 |
| helpFlags | 12 | 4 | 8 |
| helpTopics | 23 | 10 | 13 |
| nativeToolSchemas | 22 | 0 | 22 |
| package | 3 | 0 | 3 |
| plugins | 2 | 1 | 1 |
| rpcMethods | 326 | 32 | 294 |
| schemaEnums | 74 | 1 | 73 |
| schemaTypes | 946 | 209 | 737 |
| sdkExports | 525 | 13 | 512 |
| sessionEvents | 187 | 44 | 143 |
| slashCommands | 19 | 4 | 15 |
| subcommands | 5 | 1 | 4 |
| **Total** | **2,247** | **339** | **1,908** |

### How much of "explained" is real

The cross-check tool matches any key or field name of eight or more characters against the whole changelog text, including by its separate words. That makes many matches accidental.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| 204 of the 339 matches rest on a distinctive identifier that a bullet prints literally (28 identifiers). 175 of the 204 are the single identifier `occurredAt`, from one bullet | 1.0.116 | cross-check `crossCheck.explained`, suffix `~ occurredAt` (175 rows, all `schemaTypes › events/*Event`) | Verified |
| The other 135 matches (87 tokens) rest on ordinary words. Examples: `completed` (11 session events), `requested` (9), `discover` (5), `warnings` (5), `shutdown` (3) | range | cross-check, for example `sessionEvents:permission.completed changed-shape ~ completed` | Verified |
| A few of the 135 are right by content: `exposure`, `ToolExposure` (tool exposure bullet), `ExtensionManifest` (manifest schema bullet), `ExtensionSources` (SDK option bullet). Most are not: all 32 `rpcMethods` matches and all 44 `sessionEvents` matches are word matches | range | same file; section counts of the word matches: rpcMethods 32, sessionEvents 44, schemaTypes 29, sdkExports 13 | Verified counts; judgement Inferred |
| 174 session events changed shape, and every one has a changed envelope hash; 136 changed in the envelope only. The envelope change matches the new optional `occurredAt` field, so the `occurredAt` bullet probably explains these 136 too, although the cross-check lists most of them as silent | 1.0.116 | diff `.json`, `sessionEvents` entries with `@envelope`; two envelope hash pairs (88 and 86 entries) | Verified counts; cause Inferred |
| All 11 breaking entries marked explained are word matches, not announcements. Example: `sdkExports › ProviderConfig` (removed) is matched on the words "provider config" | range | cross-check rows for the 11 keys | Verified rows; judgement Inferred |
| Two announced changes are listed as silent because the wording differs: `configKeys › extensions.mode` (removed) and `extensions.enabled` (added), covered by the 1.0.116 "Enabled/Disabled controls" bullet; `nativeToolSchemas › Plan ready for review` (`-showFleet`), covered by the 1.0.116 fleet bullet | 1.0.116 | cross-check `crossCheck.silent`; changelog bullets in section 2 | Verified |

### The most significant silent changes

For each item the 988 bullets were searched for the names involved; "not mentioned" means no bullet contains them.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| **SDK protocol version 3 → 4.** Not mentioned in the changelog (no bullet contains "protocol"). It is also not in the surface diff: the manifest does not record it | first seen locally in 1.0.116; exact release not determined | bundle 109 `copilot-sdk/sdkProtocolVersion.d.ts`: `SDK_PROTOCOL_VERSION = 3`, `index.js`: `MIN_PROTOCOL_VERSION = 3`; bundle 118: `= 4` and `= 4`; `reference/copilot-1.0.116` also 4 and 4 | Verified |
| **Bundled SDK package renamed** from `@github/copilot-sdk` to `@microsoft/copilot-sdk`. Not mentioned | range | help `help.txt`, `--extension-sdk-path`: "Override the bundled @github/copilot-sdk" → "@microsoft/copilot-sdk"; diff `helpFlags › --extension-sdk-path` | Verified |
| **Three RPC methods removed:** `session.accounts.enumerate`, `session.accounts.get`, `session.accounts.set` (experimental), with 13 `Auth*`, `Accounts*`, `AccountStatus` and `ProviderDescriptor` types. Not mentioned | range | diff `rpcMethods › session.accounts.enumerate`, `.get`, `.set`; `schemaTypes › api/AuthReadValue` and others | Verified |
| **`session.options.update` lost most of its flat parameters** (for example `autopilot`, `availableTools`, `contextTier`) in favour of grouped objects. Not mentioned | range | diff `rpcMethods › session.options.update` (breaking); `schemaTypes › api/SessionUpdateOptionsParams`, `api/SessionOpenOptions` | Verified removals; "grouped objects" Inferred |
| **Session event removed:** `tool.execution_partial_result`. Not mentioned | range | diff `sessionEvents › tool.execution_partial_result` (removed, stable) | Verified |
| **`parentToolCallId` removed** from `assistant.message`, `assistant.message_delta`, `tool.execution_start`, `tool.execution_complete` (7 events in all). Not mentioned | range | diff `sessionEvents › assistant.message` and the others (`-parentToolCallId`) | Verified |
| **Enum values renamed:** `AccountKind` and `LoginProviderKind` drop `githubDotCom`, `proxima` (and `loki`) for `gitHub`, `gitHubEnterpriseCloud`, `microsoft365Copilot`. Not mentioned | range | diff `schemaEnums › api/AccountKind`, `api/LoginProviderKind` | Verified |
| **14 SDK exports removed,** among them `SessionConfig`, `SessionConfigBase`, `ResumeSessionConfig`, `ModelInfo`, `ProviderConfig`, `StdioRuntimeConnection`, `UriRuntimeConnection`, `extension:JoinSessionConfig`; `CopilotClientOptions` lost `baseDirectory` and other fields. Not mentioned | range | diff `sdkExports › SessionConfig` and the others | Verified |
| **`--plain-diff` and `PLAIN_DIFF` dropped from help.** Not mentioned. The string `plain-diff` is still in bundle 118 `cli-native.node`, so the flag may still parse | range | diff `helpFlags › --plain-diff` (removed), `envVars › PLAIN_DIFF` (removed); help 109 `help.txt` line 199 | Verified removal from help; "may still parse" Inferred |
| **New flags in help:** `--decision <kind>`, `--choice <value>`, `--sandbox`. Not mentioned. (The cross-check marks `--decision` explained; that is a word match.) | range | diff `helpFlags › --decision`, `--choice`, `--sandbox`; help 118 `help.txt` | Verified |
| **New help topics** `hooks` and `skills`. Not mentioned | range | diff `helpTopics › hooks`, `skills`; help 118 `topic-hooks.txt`, `topic-skills.txt` | Verified |
| **RPC surface grew from 741 to 1,030 methods** (292 added, 3 removed, 31 changed). Not mentioned; 200 of the additions are internal | range | diff `rpcMethods`; manifest `counts` in `verification/manifests/copilot-1.0.109.json` and `copilot-1.0.118.json` | Verified |
| **Session events added:** `ide.add_file_reference`, `ide.connection_changed`, `ide.elicitation_complete`, `ide.selection_changed`, `session.sandbox_state_changed` (stable), plus 2 experimental and 5 internal. Not mentioned | range | diff `sessionEvents` (12 added) | Verified |
| **New plugin `autoimprove`** and new subcommands `app`, `taskbar self test`. Not mentioned | range | diff `plugins › autoimprove`, `subcommands › app`, `subcommands › taskbar self test` | Verified |
| **19 observed environment variables removed,** for example `COPILOT_ENABLE_BUILTIN_GITHUB_MCP`, `COPILOT_MC_BASE_URL`, five `COPILOT_VOICE_*`. Not mentioned by name | range | diff `envVars` (19 removed with impact breaking, 1 internal) | Verified |
| **`sandbox.userPolicy.experimental` removed from the schema** (the `keychainAccess` setting keeps its `sandbox.userPolicy.seatbelt.keychainAccess` name in help on both sides). Not mentioned | range | diff `schemaTypes › api/SandboxConfigUserPolicyExperimental` (removed); `copilot help config` in both versions | Verified |

Three "removed" flags in the diff are not confirmed removals and need no changelog entry:

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| `--on-conflict` is reported removed but is still in `copilot memories import --help` in both versions | range | diff `cliFlags › --on-conflict`; help 109 and 118 `sub-memories-import.txt` line 11 | Verified |
| `--force` is reported removed but is still in `copilot plugin marketplace remove --help` in both versions | range | diff `cliFlags › --force`; `sub-plugin-marketplace-remove.txt` line 13 | Verified |
| `--ahp-host` is reported removed, but the string is still in bundle 118 `cli-native.node` and `runtime.node`. It is in no help page on either side | range | diff `cliFlags › --ahp-host`; text search of both bundles | Verified strings; "still accepted" not determined |

## 5. Changelog claims with no matching entry in the diff or help pages

These are candidates for extractor gaps: the changelog names a surface, and neither the diff nor the saved help pages show it.

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| Managed setting `features.browserUse`. Managed-policy keys are not a manifest section | 1.0.113 | not in the diff, not in help 118; literal present in bundle 118 `runtime.node` only | Verified |
| Regular expressions in enterprise-managed Shell, Bash and PowerShell permission rules. `copilot help permissions` does not describe them | 1.0.111 | no `regex` or "regular expression" in the diff or in `topic-permissions.txt` | Verified |
| JSON output records of `copilot -p`: "emits a final result record", "warns on stderr and in JSON output", "include a failed result in JSON output". The `--output-format json` record shapes are not a manifest section | `1.0.110 #136`, `1.0.110 #91`, `1.0.115 #305` | no diff section covers them | Verified absence; whether these records are session events is not determined |
| Process exit codes: "exit with code 1" on an empty reply, "exit with code 0" after a recovered write failure, ACP Ctrl+C exit status. Nothing static records exit codes | `1.0.115 #175`, `1.0.117 #32`, `1.0.117 #15` | no diff section; needs a runtime scenario | Verified absence |
| Feature-flag names. `AUTO_APPROVAL` is removed, and help 118 requires `DECISIONS_API` for `--decision`; neither has an `envVars` or other entry, because only `COPILOT_*`, `GH_*` and `GITHUB_*` names are collected | 1.0.115 | diff has no entry for either name; help 109 and 118 `help.txt` | Verified |
| `--no-remote-export`: "Shell completion works after --effort, --no-remote-export, and bare --sync-session flags…". The flag is in neither manifest and no help page; the string is in `cli-native.node` of both bundles | `1.0.110 #46` | manifests `cliFlags`; text search of both bundles | Verified |
| Masked password dialog for git, ssh and sudo prompts (experimental) | 1.0.110 | no diff or help entry found | Verified absence |
| AI-credit top-up offer at 90% usage: "Offer a session AI-credit limit top-up at 90% usage, before the agent loses access to tools" | 1.0.110 | no diff or help entry found (`topUp`, `top-up`) | Verified absence |
| Model catalogue: Gemini 4 Hydrogen, GPT-6.2 Astra, MAI-Code-2-Flash. Model names are not a manifest section | 1.0.115 | no diff entry; `GPT-6.2` is new in bundle 118 native files | Verified |
| Status-line input fields: "the status line's displayed_context_limit now use the window of the model Auto routed to" and "(context_window.current_usage)". The status-line JSON is not extracted | `1.0.111 #113`, `1.0.118 #42` | not in the diff or help; `displayed_context_limit` is in `cli-native.node` of both bundles | Verified |
| OpenTelemetry resource attribute `service.instance.id`. Telemetry attributes are not extracted | `1.0.115 #349` | not in the diff or help; literal in `runtime.node` of both bundles | Verified |
| MCP tool-call hard limit of ten times `timeout` | `1.0.115 #325` | no diff or help entry found | Verified absence |
| Remote steering removal: no removed RPC method, event or documented flag names it | 1.0.110 | diff has no removed entry containing `steer` | Verified absence |

Two further claims do have partial evidence but expose a gap between the diff and the help pages:

| Item | Release | Evidence | Verified or Inferred |
| --- | --- | --- | --- |
| "`copilot workflow run --help` now lists a Microsoft 365 account among the sign-ins that can run workflows…" The help page confirms it, but the diff does not compare the prose of per-command help pages | `1.0.112 #4` | help 118 `sub-workflow-run.txt` lines 8-9 differ from help 109; no diff entry | Verified |
| `--host-allow-session-creation` has a diff entry from native code but appears in no help page, so the help-derived flag list misses it | 1.0.111 | diff `cliFlags › --host-allow-session-creation`; no match in help 118 | Verified |

## Not determined

- **Release dates.** The changelog has none. Only 1.0.116 and 1.0.117 have dates in this repo, from an npm reading on 2026-11-30.
- **Which release raised the protocol version to 4.** Bundles exist locally only for 1.0.109 (3), 1.0.116, 1.0.117 and 1.0.118 (4). `research/copilot/protocol.md` says `@github/copilot-sdk` 1.0.34 targets CLI 1.0.112 with protocol 3, which would place the change in 1.0.113 to 1.0.116; that is Inferred.
- **Which release made each silent surface change.** The diff is one step from 1.0.109 to 1.0.118; attributing a change to a release needs the intermediate manifests.
- **Whether `--plain-diff` and `--ahp-host` are still accepted.** Their strings remain in native code; only running the binary would tell.
- **Whether any announced behaviour is real.** No bullet was reproduced. The exit-code, JSON-output, hook-timing and permission-scope rows in section 3 are the ones worth a runtime scenario.
- **What "legacy remote steering" covered on the wire**, and whether the removed `COPILOT_MC_BASE_URL` and `COPILOT_AHP_*` variables belong to it.
- **Whether the 136 envelope-only session-event changes are only `occurredAt`.** The hashes changed and the field was added; no other envelope difference was looked for.
- **How many of the 135 word-based "explained" matches are correct.** A handful were checked by hand; the rest were not judged one by one.
- **The content of the private pull requests** linked from the bullets (`github/copilot-agent-runtime`); they were not consulted.
