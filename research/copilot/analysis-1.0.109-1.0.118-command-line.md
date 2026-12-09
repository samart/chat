# GitHub Copilot CLI 1.0.109 → 1.0.118: command line analysis

> **Note added by the lead after verification (2026-12-09).** This report was written against the first build of `verification/diff-copilot-1.0.109-1.0.118.*` (2,247 entries). Two extractor faults found during review were then fixed: 1.0.118 help topics had empty summaries, so `limits`, `logging` and `providers` showed as changed; and an unindented last entry in `help environment` (`COPILOT_SDK_FILE_LOG_PATH`) was filed as native-only. The regenerated diff has **2,244** entries (1,197 additive, 960 neutral, 87 breaking) and 20 help-topic entries (18 changed, 2 added). Counts below that depend on the diff are from the first build.

1. **Public flags: three added, one hidden, six reworded.** `--decision`, `--choice` and `--sandbox` are new in `copilot --help` (75 → 77 root long flags); `--plain-diff` left the help and its `PLAIN_DIFF` variable was undocumented. The 17 subcommands and all 51 subcommand pages are byte-identical.
2. **Non-interactive mode has one behaviour change.** A `-p` run whose final answer is empty now exits 1 and prints `Error: The model returned an empty response, so the run produced no answer.` (1.0.116+). The JSON result line, the filtered event list and the signal exit codes are unchanged.
3. **Settings: 7 added, 1 removed, 25 reworded.** `extensions.mode` (three values) is replaced by the boolean `extensions.enabled`. New: `env`, `timelineExpansion`, `showTimelineTimestamps` and three sandbox policy keys.
4. **Help topics: 2 new, 18 changed, 3 identical.** New topics are `hooks` and `skills`. The manifest diff reports 21 changed topics, but 3 of them (`limits`, `logging`, `providers`) are byte-identical; only a manifest `summary` field differs.
5. **Hidden flags: one new, none removed.** `--host-allow-session-creation` is new (1.0.116+). `--sandbox` moved from hidden to public and `--plain-diff` from public to hidden. All other 40 hidden flags from the 1.0.117 study have their evidence literal in both binaries.

Checked 2026-12-08. All work is static: no binary was run.

## How this was measured

- **Help pages** (authoritative): `verification/runs/copilot-1.0.109/help/` (74 pages) and `verification/runs/copilot-1.0.118/help/` (76 pages), compared with `diff -rq` and per-file `diff`. Pages by kind in both: 17 `cmd-*`, 34 `sub-*`, 1 `help.txt`, 1 `version.txt`; topics 21 → 23.
- **Manifest diff**: `verification/diff-copilot-1.0.109-1.0.118.json`, sections `helpFlags` (12 entries), `helpSubcommands` (0), `helpTopics` (23), `configKeys` (33), `envVars` (47), `cliFlags` (22), `subcommands` (5), `slashCommands` (19). Each entry was checked against the help pages or the bundles.
- **Bundles**: `reference/copilot-1.0.<N>/app/package/`. Short names used below: **CN** = `prebuilds/darwin-arm64/cli-native.node`, **CM** = `cli-main.js`. Literal counts are `LC_ALL=C /usr/bin/grep -c -a -F -- '<literal>'` (matching lines) for CN and `grep -o … | wc -l` (occurrences) for CM. Written "109: n / 118: m".
- **Dating**: help pages for 1.0.116 and 1.0.117 (`verification/runs/copilot-1.0.116|117/help/`) and the 1.0.116/1.0.117 bundles. "1.0.116+" means the change is already present in 1.0.116; nothing between 1.0.109 and 1.0.116 is tracked, so the exact version is not known.
- **Caution on CN counts**: the Rust linker merges strings, so a flag's `--name` spelling is often not stored as its own literal. For hidden flags the evidence is the help text or the glued `<ID><long-name>` token, as in the 1.0.117 study (`research/copilot/cli-surface.md` section 3.2).

## 1. Public flags and subcommands

### 1.1 Subcommands

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Top-level command list | No change: 17 commands in both | `Commands:` block of `help.txt` extracted from both versions and compared with `cmp`: identical | Verified |
| All 17 `cmd-*` pages except `cmd-help` and `cmd-login` | No change | `diff -rq` of the two help folders lists only `cmd-help.txt` and `cmd-login.txt` among `cmd-*` | Verified |
| All 34 `sub-*` pages except `sub-workflow-run` | No change | `diff -rq`: only `sub-workflow-run.txt` differs | Verified |
| `copilot help` | Topic list gains `hooks` ("Hooks") and `skills` ("Skills and custom slash commands") | `diff cmd-help.txt`: two added lines | Verified |
| `copilot login` | Help now says that without `--host` every login flow uses `COPILOT_GH_HOST`, then `GH_HOST`, then `https://github.com`. `--host` is described as "GitHub host URL (overrides COPILOT_GH_HOST and GH_HOST)" instead of "(default: https://github.com)" | `diff cmd-login.txt` | Verified |
| `copilot workflow run` | A run is now also allowed with "a Microsoft 365 account", next to usage-based billing and BYOK. No flag changed | `diff sub-workflow-run.txt` (lines 8-9 only) | Verified |
| Manifest `subcommands`: `app`, `plugin list`, `taskbar self test` "added"; `config`, `login` "changed" | Not real changes. This section is a heuristic over the JS bundle; the real command list is identical (first row) | `diff-copilot-1.0.109-1.0.118.json`, `subcommands` (sources `jsDispatch`, `jsLiteral`); `taskbar-selftest` CN 109: 1 / 118: 1 | Verified |
| Manifest `helpSubcommands` | No change: 51 entries in both, no diff entries | manifest key sets compared; diff JSON has 0 entries for the section | Verified |

### 1.2 Root flags in `copilot --help`

Root long flags counted from `help.txt`: 75 in 1.0.109, 77 in 1.0.118 (added `--choice`, `--decision`, `--sandbox`; removed `--plain-diff`). The three additions are already in the 1.0.116 help.

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `--decision <kind>` | **Added.** "Use one-shot decision inference instead of the agent loop". Values `boolean`, `choice`. Needs `-p` and `COPILOT_CLI_ENABLED_FEATURE_FLAGS=DECISIONS_API`. Piped stdin becomes context. "Refusals exit with a nonzero status." Not in the 1.0.109 parser at all | `diff help.txt`; CN "one-shot decision inference" 109: 0 / 118: 1; CN `DECISIONS_API` 109: 0 / 118: 3 | Verified |
| `--choice <value>` | **Added.** "Allowed answer for --decision choice (repeat at least twice)" | `diff help.txt`; CM `--choice` 109: 0 / 118: 5 | Verified |
| `--decision` / `--choice` rules | Prompt mode only; not with `--interactive`; 2 to 10 choices; each 1-64 characters from letters, digits and `. _ : / @ -`; unique; not offline; not with custom providers | CM 1.0.118 literals: "--decision is only supported in non-interactive prompt mode (-p/--prompt).", "--decision choice requires between 2 and 10 --choice values.", "Each --choice value must be 1-64 letters, digits, or one of . _ : / @ -.", "--choice values must be unique.", "--decision is unavailable in offline mode.", "--decision does not support custom providers." | Verified |
| `--sandbox` | **Now listed** in `--help`: "Run this session's shell commands inside the OS-level sandbox for this run only (does not change your saved sandbox setting)". It was already accepted in 1.0.109 as a hidden flag with the same text | `diff help.txt`; CN "Run this session's shell commands inside the OS-level" 109: 1 / 118: 1; `copilot help sandbox` in 1.0.109 already says "use `--sandbox` for one session" | Verified |
| `--plain-diff` | **Removed from `--help`.** The parser still accepts it, but with no help text, and `cli-main.js` no longer reads it | `diff help.txt`; CN `PLAIN_DIFFplain-diff` 109: 1 / 118: 1; CN "Disable rich diff rendering" 109: 1 / 118: 0; CM `plainDiff` 109: 1 / 118: 0 | Verified (still parsed); Inferred (now has no effect) |
| `--allow-tool` | Description extended: gives rule examples (`'shell(npm:*)'`, `'write'`), says rules last for this run, and points to `copilot help permissions` | `diff help.txt` line 75 | Verified |
| `--deny-tool` | Description extended: examples `'shell(git push)'`, `'write(.env)'`; "Deny rules win over every allow, even --allow-all and --yolo" | `diff help.txt` line 112 | Verified |
| `--assisted-approval` | Fallback condition shortened. Before: falls back to manual approval "when AUTO_APPROVAL is explicitly disabled or managed policy blocks it". Now: only "when managed policy blocks it". The `AUTO_APPROVAL` feature flag is gone from the JS bundle | `diff help.txt` lines 84-85; CM `AUTO_APPROVAL` 109: 10 / 118: 0 | Verified |
| `--disable-mcp-server` | Matching rule now stated: "by name (case-insensitive; exact matches take precedence; repeatable)". This is the only root help change between 1.0.116 and 1.0.117 | `diff help.txt` line 123; `diff` of 1.0.116 and 1.0.117 `help.txt` | Verified |
| `--disallow-temp-dir` | Now also covers "your /tmp files on macOS" | `diff help.txt` line 125 | Verified |
| `--extension-sdk-path` | Package renamed in the text: `@github/copilot-sdk` → `@microsoft/copilot-sdk` | `diff help.txt` line 144 | Verified |
| Help topics list in `--help` | Gains `hooks` and `skills` | `diff help.txt` | Verified |
| Examples in `--help` | Two new examples for `--decision boolean` and `--decision choice` | `diff help.txt` lines 310-315 | Verified |
| `--usage-output-file` (manifest `helpFlags` "changed") | Root flag text is identical. The changed text is the copy in `copilot help billing`: `agentMetrics` now has "one entry per subagent name, summed over its runs with invocationCount" | `help.txt` lines for the flag identical in both; `diff topic-billing.txt` line 50 | Verified |
| `--reasoning-effort`, `--mode`, `-p`, `-s`, `--output-format`, `--share`, `--stream` and every other root flag | No change | `diff help.txt` shows only the hunks listed above | Verified |
| Manifest `cliFlags` (22 entries) | All noise except two. `--host-allow-session-creation` is a real new hidden flag (section 2). `--ahp-host` "removed" is an argument for a spawned AHP host, not a root flag. The rest are source-list changes or flags of subcommands whose pages are identical (`--on-conflict`, `--force`, `--environment-compute-id`) | CN `--environment-compute-id was renamed to --host-compute-id.` 109: 1 / 118: 1; CN `on-conflict` 109: 1 / 118: 1; `sub-memories-import.txt` identical per `diff -rq` | Verified |

## 2. Hidden flags

Each of the 43 hidden flags in `research/copilot/cli-surface.md` section 3.2 was checked in both CN files. Where the exact `--flag` literal is not stored, the row cites the help text or glued token that is.

### 2.1 Changes

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `--host-allow-session-creation` | **New hidden flag** (1.0.116+). "Allow remote clients to create new sessions on this host for this launch only (does not change your saved ahpEnvironment.allowCreatingNewSessions setting)". Requires `--host-ahp` or `--host-environment` | CN `host-allow-session-creation` 109: 0 / 118: 2; CN 1.0.118 "--host-allow-session-creation requires --host-ahp or --host-environment"; present in the 1.0.116 CN | Verified |
| `--sandbox` | Hidden → public (section 1.2) | as above | Verified |
| `--plain-diff` | Public → hidden, help text removed (section 1.2) | as above | Verified |
| `--effort` | Still an alias of `--reasoning-effort`. `cli-main.js` now names it explicitly when it forwards model options | CN `effortlevel` 109: 1 / 118: 1; CM `"--reasoning-effort","--effort"` 109: 0 / 118: 2 | Verified (literals); Inferred (alias existed in 1.0.109) |
| Hidden count | 42 in 1.0.109, 43 in 1.0.118 (one new, one moved in, one moved out) | computed from the rows in this section | Inferred |
| Flags only in 1.0.109 | None found | Field names after "the following required argument was not provided:" in CN: 75 in 1.0.109, 76 in 1.0.118; the only real difference is `host_allow_session_creation` (the others are string-merge artefacts such as `jsonthe` / `json`) | Verified |

### 2.2 Unchanged hidden flags

All counts are CN unless marked. "1 / 1" means one matching line in each version.

| Flag | Evidence literal | 109 / 118 | Tag |
| --- | --- | --- | --- |
| `--headless` | "headless JSON-RPC server mode (alias for --server)" | 1 / 1 | Verified |
| `--server` | "Enable headless JSON-RPC server mode" | 1 / 1 | Verified |
| `--stdio` | "Use stdio transport for server mode" | 1 / 1 | Verified |
| `--port` | "Port to listen on when in server mode" | 1 / 1 | Verified |
| `--host` | "Host address to bind server to" | 1 / 1 | Verified |
| `--ui-server` | "Enable TUI with embedded JSON-RPC server" | 1 / 1 | Verified |
| `--managed-server` | "Bootstrap a managed-server session" | 1 / 1 | Verified |
| `--new-session-id` | "Create a new local session with the supplied UUID" | 1 / 1 | Verified |
| `--auth-token-env` | "Read auth token from specified environment variable" | 1 / 1 | Verified |
| `--no-auto-login` | `NO_AUTO_LOGINno-auto-login` | 1 / 1 | Verified |
| `--session-idle-timeout` | "Session idle timeout in seconds" | 1 / 1 | Verified |
| `--disable-remote-sessions` | "Disable remote session access" | 1 / 1 | Verified |
| `--remote` | "Legacy SDK startup switch"; "--remote was removed" | 1 / 1; 1 / 1 | Verified |
| `--embedded-host` | "Run as an in-process FFI embedded host"; CM "option '--embedded-host' is no longer supported" | 1 / 1; CM 1 / 1 | Verified |
| `--ahp` | "attach to an Agent Host Protocol host" | 1 / 1 | Verified |
| `--ahp-authenticate` | "--ahp-authenticate requires --ahp" | 1 / 1 | Verified |
| `--host-ahp` | "serve AHP 1.0 with copilotd" | 1 / 1 | Verified |
| `--host-ahp-listen` | "Address --host-ahp binds" | 1 / 1 | Verified |
| `--host-ahp-token` | `AHP_HOST_TOKENhost-ahp-token` | 1 / 1 | Verified |
| `--host-ahp-disable-token` | `host-ahp-disable-token` | 1 / 1 | Verified |
| `--host-environment` | "Start a headless Mission Control environment" | 1 / 1 | Verified |
| `--host-compute-id` | "Stable environment compute identity override" | 1 / 1 | Verified |
| `--host-directory` | "Hosted runtime working directory" | 1 / 1 | Verified |
| `--environment` | "connect to an existing Mission Control environment"; "environment must be a UUID" | 1 / 1; 1 / 1 | Verified |
| `--cloud` | "Create a cloud sandbox session and connect to it"; CM "--cloud requires the /experimental feature" | 1 / 1; CM 1 / 1 | Verified |
| `-w, --worktree` | "Create or reuse an isolated git worktree" | 1 / 1 | Verified |
| `--fusion-tier` | "Set the Copilot Fusion tier" | 1 / 1 | Verified |
| `--enable-reasoning-summaries` | "Deprecated compatibility flag (accepted but ignored)" | 1 / 1 | Verified |
| `--no-sandbox` | "Disable the OS-level sandbox for this run only" | 1 / 1 | Verified |
| `--show-timing` | `SHOW_TIMINGshow-timing` | 1 / 1 | Verified |
| `--save-trajectory-output` | "Save execution trajectory to specified file" | 1 / 1 | Verified |
| `--prefer-version` | "Load a specific cached package version" | 1 / 1 | Verified |
| `--config-dir` | "Set the configuration directory (default: ~/.copilot)" | 1 / 1 | Verified |
| `--additional-content-exclusion-policies` | `additional-content-exclusion-policies` | 1 / 1 | Verified |
| `--log-interactive-shells` | "Log raw PTY data from interactive shell sessions" | 1 / 1 | Verified |
| `--print-debug-info` | "Print CLI version, terminal capabilities" | 1 / 1 | Verified |
| `--collect-debug-logs` | `--collect-debug-logs` | 1 / 2 | Verified |
| `--collect-debug-logs-output` | `collect-debug-logs-output` | 1 / 1 | Verified |
| `--binary-version` | `--binary-version` in `sea-loader.js` | 2 / 2 occurrences | Verified |
| `--internal-restart-capabilities` | `--internal-restart-capabilities` in CM and `app.js` | CM 1 / 1; `app.js` 1 / 1 | Verified |

### 2.3 Related messages and other literals

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Four renamed or removed flags that fail with a message | No change | CN, 1 / 1 each: "--environment-compute-id was renamed to --host-compute-id.", "--environment-host was renamed to --host-environment.", "--remote-export was renamed to --sync-session.", "--no-remote was removed" | Verified |
| `--assisted-approval` and `--trust-folder` conflict messages | No change | CN/CM "is only supported in non-interactive prompt mode or direct workflow mode" 1 / 1; CM "requires a new local prompt-mode session" 1 / 1 | Verified |
| Hidden subcommand `taskbar-selftest` | No change | CN `RootTaskbarSelftestArgs` 1 / 1; "Diagnose the Windows taskbar-presence" 1 / 1 | Verified |
| `--no-remote-export` | The `--` spelling is no longer a literal in CN; the bare name `no-remote-export` is still there | CN `--no-remote-export` 109: 1 / 118: 0; CN `no-remote-export` present in 1.0.118 next to `taskbar-selftest` | Verified (literals); Inferred (still accepted) |
| `--ahp-host` | Literal gone from CN. In 1.0.109 it sat beside Codespace port-forwarding messages, so it was an argument passed to a spawned AHP host, not a root flag | CN `--ahp-host` 109: 1 / 118: 0; 1.0.109 context "opened]:--ahp-host--host-ahpCOPILOT_LOG_LEVEL" | Inferred |
| `--telemetry-client-type`, `--defer-process-host-telemetry`, `--sdk-host-configuration=` | New literals in the 1.0.118 CN, inside an embedded SDK client ("hosting copilot runtime in-process (FFI)", "spawned transports resolve a CLI program"). They look like arguments the SDK client passes to a runtime process, not `copilot` root flags | CN `--defer-process-host-telemetry` 109: 0 / 118: 2; `--sdk-host-configuration` 109: 0 / 118: 1; `--telemetry-client-type` CN 109: 0 / 118: 2 (in 1.0.109 it is in `runtime.node` and `copilot-runtime` instead) | Inferred |
| `--connection-token` | Not a `copilot` flag. It appears only in an error hint about AHP hosts; the hint moved from CM to CN | CM 109: 1 / 118: 1; CN 109: 0 / 118: 1; "Hosts started with --connection-token expect it in the URL" | Verified |

## 3. Settings (`copilot help config`)

Keys counted from `topic-config.txt` (lines of the form `` `key`: ``): 166 in 1.0.109, 172 in 1.0.118. The manifest counts one more in each (167 → 173) because it also lists `subagents.agents.<agent-name>`. My extraction and the manifest diff agree: 7 added, 1 removed, 25 changed.

### 3.1 Added and removed

| Setting | Change | What it does | Evidence | Tag |
| --- | --- | --- | --- | --- |
| `extensions.mode` | **Removed** | Was "Extension loading mode (disabled, load_only, load_and_augment)" | `diff topic-config.txt` line 489 | Verified |
| `extensions.enabled` | **Added** (replaces `extensions.mode`) | Boolean: load extensions and let the agent manage them. Old `disabled` and `load_only` migrate to `false`, `load_and_augment` to `true` | `diff topic-config.txt`; `copilot help extensions` "Legacy settings" | Verified |
| `env` | **Added** (1.0.116+) | Environment variables added to every process Copilot starts: shell commands, `!` commands, local MCP and LSP servers, hooks and extensions. Literal values, no expansion. Stored as plain text | `diff topic-config.txt` line 547 | Verified |
| `timelineExpansion` | **Added in 1.0.118** | Saves how far ctrl+o has opened the timeline: `collapsed`, `groups` or `details`. Used at the next start | `diff topic-config.txt`; absent from the 1.0.117 page (`diff` 117 → 118) | Verified |
| `showTimelineTimestamps` | **Added** (1.0.116+) | Shows start time, end time and duration on assistant replies, tool calls and sub-agents. Off by default; needs 120 columns | `diff topic-config.txt` line 611 | Verified |
| `sandbox.userPolicy.network.extraCaCertificates` | **Added in 1.0.117** | PEM files of extra CA certificates to trust for sandboxed traffic through the local proxy | `diff topic-config.txt`; added in the 116 → 117 diff | Verified |
| `sandbox.userPolicy.capabilities` | **Added** (1.0.116+) | Windows only: extra capabilities for sandboxed processes. Default `["packageQuery"]`; `[]` opts out | `diff topic-config.txt` line 514 | Verified |
| `sandbox.userPolicy.seatbelt.extraMachLookups` | **Added** (1.0.116+) | macOS only: exact Mach service names that sandboxed commands may look up | `diff topic-config.txt` line 520 | Verified |

### 3.2 Changed descriptions

All rows: `diff topic-config.txt`, Verified.

| Setting | What the text now says differently |
| --- | --- |
| `model` | Model list goes from 27 to 32 IDs. Removed: `claude-opus-5`, `gpt-5.6-terra`. Added: `gpt-6.2-sol`, `gpt-6.2-astra`, `mai-code-2`, `mai-code-2-flash`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon` |
| `contextTier` | New line: when unset, a model starts on the tier its catalog entry prefers, else `default` |
| `continueOnAutoMode` | Now also covers "other Copilot rate limits"; the exclusion of "generic 429s" was dropped |
| `disableAllHooks` | Scope spelled out: in the primary repository's settings it disables user, repository and plugin hooks, but managed policy hooks still run; in an additional trusted repository it disables only that repository's hooks |
| `compactPaste` | In shell mode, or when the prompt starts with a slash command, pasted text is inserted in full |
| `imageGeneration` | "Takes effect in new sessions" → "Takes effect only after Copilot restarts" |
| `renderHexColors` | Swatches need a 24-bit terminal; with 256 or 16 colours, `NO_COLOR` or `--no-color` the codes stay plain text |
| `footer.showQuota` | Clarified: account-wide plan usage, not this session's AI credits. Off by default; hidden with custom providers |
| `footer.showCodeChanges` | Clarified: lines added and removed by Copilot's edits in this session, not uncommitted git changes |
| `showTimestamps` | Now refers to `showTimelineTimestamps` for assistant replies and tool calls |
| `sandbox.userPolicy.filesystem.readwritePaths`, `readonlyPaths`, `enumeratePaths` | Entries no longer have to be absolute: `~/...`, paths relative to the working directory, and `$VAR`, `${VAR}`, `${VAR:-default}` are accepted. An unset variable with no default is an error |
| `sandbox.userPolicy.filesystem.deniedPaths` | Same path forms, plus globs. A glob matching more than 100 paths is refused and sandboxed commands do not run |
| `sandbox.userPolicy.network.allowedHosts`, `blockedHosts` | CIDR ranges (`10.0.0.0/8`, `fd00::/8`) accepted. Explains matching when the proxy connects directly versus through an upstream proxy |
| `sandbox.sandboxMcpServers` | Rewritten: on by default when sandboxing is on; remote MCP servers are reached only at allowed hosts; no per-server choice; policy can force it |
| `sandbox.sandboxLspServers` | Rewritten in the same way for language servers |
| `sandbox.allowDevToolAccess` | Cargo's whole home is now granted, including config, `credentials.toml` and `bin` (before: registry and git stores only, credentials not granted) |
| `workflows.defaultLimits.maxAiCredits`, `.maxConcurrentSubagents`, `.maxTotalSubagents`, `.timeoutSeconds`, `workflows.logPhaseNames`, `workflows.maxConcurrentRuns` | Each now lists "a Microsoft 365 account" as a third way to qualify for dynamic workflows |

One more change on the page, outside any setting: custom instructions are now also read from `.claude/CLAUDE.md` (`diff topic-config.txt` line 648, Verified).

## 4. Documented environment variables (`copilot help environment`)

Entries counted from `topic-environment.txt` (names in backticks at line start): 83 in 1.0.109, 88 in 1.0.118. The manifest marks 83 → 87 as documented; it misses `COPILOT_SDK_FILE_LOG_PATH`, which is on the last line of the 1.0.118 page without indentation.

| Variable | Change | What it does | Evidence | Tag |
| --- | --- | --- | --- | --- |
| `COPILOT_ALLOW_PROCESS_SPAWN` | **Added in 1.0.118** | `0`, `false`, `no` or `off` stops the runtime from starting any child process (shell, Git, sandboxed commands). Read once | `diff topic-environment.txt`; the only change to this page between 1.0.117 and 1.0.118 | Verified |
| `COPILOT_CLI_POLICY_HELPER_FAILURE_MODE` | **Added** | `ignore` (default) or `failClosed` when a registered Policy Helper fails | `diff topic-environment.txt` | Verified |
| `COPILOT_MCP_TOOL_CACHE` | **Added** | `false` turns off loading and saving MCP tool snapshots. Per server: `disableToolCache` | `diff topic-environment.txt` | Verified |
| `COPILOT_PAC_EVALUATION_TIMEOUT_MS` | **Added** | Time limit for evaluating a proxy auto-configuration script. Default 10000 ms | `diff topic-environment.txt` | Verified |
| `COPILOT_INSTALLATION_TELEMETRY` | **Added** | `true` enables installation-token telemetry discovery. Off by default | `diff topic-environment.txt` | Verified |
| `COPILOT_SDK_FILE_LOG_PATH` | **Added** | For SDK hosts using the experimental `logging.file` API: grants one exact output file on an owned stdio connection | `diff topic-environment.txt` line 199 | Verified |
| `PLAIN_DIFF` | **Removed** from the page | Was "disables rich diff rendering". `cli-main.js` no longer reads it | `diff topic-environment.txt` line 109; CM `PLAIN_DIFF` 109: 1 / 118: 0 | Verified |
| `COPILOT_PROVIDER_TYPE` | Changed | New value `google` (experimental, Google's native Gemini Interactions API) | `diff topic-environment.txt` line 63 | Verified |
| `COPILOT_PROVIDER_BEARER_TOKEN` | Changed | `google` joins `openai` and `azure`: the bearer token takes precedence over the API key | `diff topic-environment.txt` line 69 | Verified |
| All other documented variables | No change | `diff topic-environment.txt` has only the hunks above | Verified |

**Ignored.** The manifest diff has 47 `envVars` entries. 8 are documented changes (5 added, 1 removed, 2 reworded) and are in the table; `COPILOT_SDK_FILE_LOG_PATH` is a ninth entry that the manifest files as native-only. The other 38 were ignored: 4 native-only tokens (added `COPILOT_EDITORVISUALEDITORSHELL`, which is a glued token, `COPILOT_LOG_LEVEL`, `COPILOT_MANAGED_SETTINGS_CACHE`; removed `COPILOT_LARGE_OUTPUT_THRESHOLD_BYTES`), 29 undocumented names found only in JS or in JS and native code (11 added, 18 removed, mostly test, voice and hand-off internals), and 5 entries where only the source list changed.

## 5. Help topics

`diff -rq` of the two help folders: 2 topics only in 1.0.118, 18 changed, 3 byte-identical.

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `limits`, `logging`, `providers` | **No change.** The manifest diff lists them as changed only because its `summary` field is empty for every 1.0.118 topic; `contentHash` is equal | `cmp` of each pair: identical; diff JSON `helpTopics › limits` field `@summary` only | Verified |
| `hooks`, `skills` | New topics (present from 1.0.116) | `diff -rq`: "Only in runs/copilot-1.0.118/help"; both exist in the 1.0.116 folder | Verified |

All bullets below are Verified from `diff topic-<name>.txt` unless marked.

### New: `hooks`

- A hook runs your script on a session event and gets the event as JSON on stdin.
- Hook files are any `*.json` in `~/.copilot/hooks/` (`$COPILOT_HOME/hooks`) for all repositories, or `.github/hooks/` for one. The `hooks` key of `settings.json` takes the same events, including in `.github/copilot/settings.json` and Claude Code's `.claude/settings.json`. Repository hooks run only in a trusted folder.
- File format: `{"version": 1, "hooks": {"<event>": [{"type": "command", "bash": …, "powershell": …, "matcher": …}]}}`. Other fields: `command` (both shells), `windows` / `linux` / `osx` overrides, `cwd`, `env`, `timeoutSec` (default 30).
- Events named: `sessionStart`, `sessionEnd`, `userPromptSubmitted`, `preToolUse`, `postToolUse`, `agentStop`. Claude Code names (`PreToolUse`, `Stop`, …) also work and then get Claude Code field names (`session_id`, `tool_name`, `tool_input`).
- Input fields: `sessionId`, `timestamp`, `cwd`, plus event fields such as `toolName`, `toolArgs`, `prompt`; subagent calls add `agentId`, `agentType`, `parentAgentId`.
- Output: exit 0 and print JSON. `preToolUse` can return `{"permissionDecision": "deny" | "ask", "permissionDecisionReason": …}`. `userPromptSubmitted` and `postToolUse` can add `additionalContext`.
- Failure rule: a `preToolUse` hook that fails denies the call; one that times out lets it run.
- `$COPILOT_HOOK_DIR` is the hook file's folder. `/env` lists loaded hooks.

### New: `skills`

- A skill is a folder with `SKILL.md`. Every skill is also a slash command `/<name>`.
- Frontmatter: `name` (defaults to the folder name), `description`, `disable-model-invocation: true`, `user-invocable: false`.
- Arguments: text after `/<name>` replaces `$ARGUMENTS`; `$0`, `$1`, … are its words. A plugin's skill is `/<plugin>:<name>`.
- Search order: project `.github/skills/`, then `.agents/skills/`, then `.claude/skills/` (current folder up to the repository root); personal `~/.copilot/skills/` and `~/.agents/skills/`; plugins; directories from `copilot skill add`, `skillDirectories` or `COPILOT_SKILLS_DIRS`. First match wins.
- A Markdown file in `.claude/commands/` is a slash command named after the file. A built-in command with the same name wins.
- VS Code prompt files (`.github/prompts/*.prompt.md`) are not read.
- Plugin agents are named `<plugin>:<agent>` and can be started with `copilot --agent <plugin>:<agent>`.

### `permissions`

- **Session approvals survive a resume** (changed in 1.0.117). The prompt option reads "Yes, and approve <command> for this session (including after resume)" instead of "for the rest of the running session". Session URL approvals are not saved to settings but still apply after a resume.
- **Shell rule scope clarified with a warning.** Only the first subcommand is part of the rule name: `shell(gh pr)` covers `gh pr create --fill`, and also `gh pr merge` and `gh pr close`. `shell(gh pr create)` does not match. Shell rules cannot allow only `gh pr create`.
- **New section "Passwords for sudo, ssh and git".** Agent commands have no terminal, so password prompts fail. With experimental mode on, the interactive CLI shows a masked prompt; the agent never sees the answer. Not in autopilot or for sandboxed commands.
- A URL prompt for `docs.example.com` now also offers to approve `https://*.example.com`.
- New paragraph on `--allow-tool` and `--deny-tool` for a single run, and "Yes, and don't ask again" for a repository.
- On macOS, your own files under `/tmp` are allowed unless `--disallow-temp-dir` is set.
- Allow-all wording: "Even in allow-all (yolo) mode, Copilot still prompts or denies in these cases".
- Timeline text is now "Making best guess" (was "Making best guess on autopilot").

### `sandbox`

- **`/sandbox enable` now saves the setting for new sessions.** `/sandbox enable session` or `--sandbox` enables it for one session only.
- **Git config, hooks and repository settings files are read-only inside the sandbox** (new section). `.git/config`, `.git/hooks`, the `core.hooksPath` directory, and existing `.github/copilot/settings.json`, `settings.local.json`, `.claude/settings.json`, `.claude/settings.local.json` cannot be written. `git remote add`, `git config <name> <value>` and `git worktree add/remove/prune` fail; `git push -u` pushes but cannot save the upstream. No setting lifts this. (Settings files and worktrees were added to this text in 1.0.117.)
- **Default filesystem policy is narrower.** Before: read-only access to PATH directories and "your user profile". Now: PATH directories and developer-tool locations only while `allowDevToolAccess` is on; the home directory is not granted as a whole.
- **Policy sources matter on unsupported hosts.** A requirement delivered on the device (managed settings, MDM, policy helper) makes every sandboxed command fail. A requirement delivered through GitHub is skipped, so the session runs unsandboxed, unless `forceRemoteSettingsRefresh` is set and the fetch fails. `failIfUnavailable: true` blocks the session.
- macOS needs version 15 or later; the probe is now `sandbox_init`, not `sandbox-exec`. Alpine and other musl Linux are not supported. The Linux prerequisites list is longer (`ip`, `nf_conntrack`, unprivileged user namespaces).
- Windows: a build number does not prove support; `E_NOTIMPL` means the OS capability is off.
- New: `/sandbox enable session` is the way to check host support.
- New: the `env` setting applies to sandboxed processes too.
- New section "Signing in to tools": browser sign-in may fail inside the sandbox; use device-code sign-in.
- Developer-tool grants: Cargo's whole home and pnpm's home are granted; commands that run `az` get read/write access to the Azure CLI configuration directory.
- macOS loopback: direct TCP to local ports works only when outbound is allowed and no host rules apply.
- New `userPolicy.seatbelt.extraMachLookups`; from 1.0.118 it can be edited in `/settings` as well as `settings.json`.
- `/sandbox policy` shows which credential source sandboxed `gh` uses.
- CA subcommand name in the text corrected from `install` to `trust`.

### `sessions`

- `--continue` now skips any session that is open in another Copilot process.
- `--resume` with no value opens the picker only when there is more than one session; otherwise it resumes the only local session, or starts a new one if there is none.
- `/resume` with no value always opens the picker.

### `mcp`

- **New section "Built-in GitHub MCP server".** `github-mcp-server` starts when you are signed in, is read-only by default and offers a subset of tools. `githubMcpToolsets`, `githubMcpTools`, `enableAllGithubMcpTools` or the matching flags widen it and make it read-write. In a repository whose only remote is Azure DevOps it offers only web search. It stays off when organisation policy disables MCP servers.
- Turn it off with `/mcp disable github-mcp-server`, `--disable-mcp-server github-mcp-server` or `--disable-builtin-mcps`. A server added under that name replaces it.
- To reuse VS Code's `.vscode/mcp.json`: copy it to `.mcp.json` and rename `servers` to `mcpServers`. Workspace files and `mcp-config.json` are read as JSONC.
- OAuth: you sign in again also when "the server asks for access your saved sign-in does not cover".
- New opening paragraph pointing to `/mcp add` and `copilot mcp add`.

### `config`

- See section 3 for every setting. In short: 7 added, 1 removed, 25 reworded; model list 27 → 32 IDs; `.claude/CLAUDE.md` is read as custom instructions.

### `extensions`

- **`extensions.mode` is replaced by `extensions.enabled`.** `/extensions mode` now opens an Enabled/Disabled control. A "Legacy settings" section explains the migration; SDK readouts return `disabled` or `load_and_augment`, never `load_only`.
- **Launch approval** (1.0.117). Interactive: extensions load once you trust the folder "and approve the launch". With `-p`, an extension starts only if its launch is already approved by `--allow-all-tools`, `--yolo` or a saved approval. The 1.0.109 sentence "your own and plugin extensions load" is gone.
- **Dormant extensions.** An extension with an `extension.json` that declares tools, canvases or slash commands is not started until one of them is used.
- SDK package name: `@github/copilot-sdk` → `@microsoft/copilot-sdk`, including the import path `@microsoft/copilot-sdk/extension`.

### `acp`

- New section "Interactive and automated clients": a client that sends `clientInfo.name` at `initialize` is treated as person-driven; one that sends none is treated as automation. `clientCapabilities._meta["github.com/copilot"].interactive` overrides this.
- New section "Context size": eligible models advertise a `contextTier` select option named `Context Size`; change it with `session/set_config_option`.
- New section "Clarification forms": advertise `clientCapabilities.elicitation.form` to let the agent use `ask_user`; the CLI then sends `elicitation/create` with `mode: "form"`. URL elicitation is not supported.

### `environment`

- See section 4: six variables added, `PLAIN_DIFF` removed, two reworded for the `google` provider type.

### `commands`

- See section 6: four commands newly listed, six descriptions changed.

### `input`

- With sandboxing on, a `!` command runs inside the sandbox, and on macOS and Linux as `bash --norc --noprofile -c` instead of `$SHELL`.
- Up takes back a steering message "in an empty prompt" (was "on the first line"), local sessions only, not shell mode.
- Pasted text is inserted in full in shell mode or after a slash command.
- Scrolling up pauses auto-scroll; a "Jump to latest" chip or End resumes it (1.0.117).
- On Windows with no PowerShell, an unsandboxed `!` command runs in `%COMSPEC%`.

### `monitoring`

- `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE` and `CURL_CA_BUNDLE` are now trusted by the OTLP exporter. The 1.0.109 note saying `NODE_EXTRA_CA_CERTS` does not affect it is gone.
- The OTLP TLS variables moved into their own section "TLS Certificates for the OTLP Endpoint"; the variables themselves are the same.
- New section "Measuring skill usage": count the `github.copilot.skill.invoked` span event; attributes `gen_ai.skill.name`, `github.copilot.skill.source`, `github.copilot.skill.invocation_trigger`.
- New: per-class content capture settings `telemetry.capture.prompts`, `responses`, `toolArguments`, `toolOutput`, `policyDetail`, and `telemetry.captureContent`.

### `providers-env`

- New provider type `google` (experimental) for the Gemini Interactions API, with an example and the `x-goog-api-key` header. It ignores `COPILOT_PROVIDER_WIRE_API`.
- Vision: some well-known model IDs (such as `gpt-4o`, `o3`) accept images by default; `COPILOT_PROVIDER_VISION=true` or `false` overrides.
- Examples use `gpt-4.1` instead of `gpt-4`.

### `providers-local`

- New: how to use a local server Copilot does not detect, such as llama.cpp's `llama-server`, through `providers.json`.
- New: `/model` hides query parameters and other secret-bearing parts of saved provider URLs.

### `timeline`

- A run of tool calls now folds into one row, such as "Read 2 files" (changed in 1.0.118).
- ctrl+o steps through three levels (collapsed, groups, details), saved as `timelineExpansion` (1.0.118).
- A todo update that changes several todos is one entry.
- New paragraph on `showTimelineTimestamps`.

### `network`

- The certificate error example is now platform-worded ("certificate verify failed", "unable to get local issuer certificate") instead of "invalid peer certificate: UnknownIssuer". Adds how to find the error with `--log-level debug`.

### `parallel-work`

- The sentence about "Accept plan and continue in Autopilot execution mode + /fleet" was removed.
- Subagent limits "are ignored on Copilot plans without usage-based billing" (was "on usage-based billing only").

### `billing`

- `agentMetrics` in the usage file has one entry per subagent name, summed over its runs, with `invocationCount`.

### `lsp`

- `--plugin-dir <directory>` loads a plugin's language servers for that run; `/lsp list` shows them, `copilot lsp list` does not. Replaces "No command-line flag adds a language server."

## 6. Slash commands

The manifest has 91 slash commands in both versions with the same names (key sets compared: no additions or removals). `copilot help commands` lists 75 in 1.0.109 and 79 in 1.0.118.

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `/after` | Newly listed in help. One-shot scheduled prompt, skill or slash command. No longer marked experimental in the bundle | `diff topic-commands.txt`; diff JSON `slashCommands › /after` (`experimental` key dropped, `documented` false → true) | Verified |
| `/every` | Newly listed in help. Recurring schedule; omit the time to let the model pace itself. No longer marked experimental | `diff topic-commands.txt`; diff JSON `slashCommands › /every` | Verified |
| `/ahp` | Newly listed in help: "Agent Host Protocol: manage the hosts your sessions run on, and the sessions on them" | `diff topic-commands.txt` | Verified |
| `/environments` | Newly listed in help: "Open the Environments screen to manage incoming and outgoing connections." | `diff topic-commands.txt` | Verified |
| `/model` | Description extended: switching keeps the chat history; if the conversation is over the new model's prompt limit, Copilot offers to summarise, switch to a long-window tier or keep the current model | `diff topic-commands.txt` line 11 | Verified |
| `/sandbox` | Description changed: "enable/disable are saved for new sessions; add session for this session only" | `diff topic-commands.txt` line 30 | Verified |
| `/copy` | Description extended: copies markdown plus formatted HTML in a local terminal; latest response only | `diff topic-commands.txt` line 48 | Verified |
| `/tasks` | Description shortened to "View subagents, background shells, and workflow runs". The longer text moved to a new `details` field | `diff topic-commands.txt`; CM 1.0.118 `help:"View subagents, background shells, and workflow runs",details:"Check task status…` | Verified |
| `/vim` | Description shortened to "Toggle Vim mode for the input". The key list moved to `details` | `diff topic-commands.txt`; CM 1.0.118 `help:"Toggle Vim mode for the input",details:"Vim keys in the input:` | Verified |
| `/security-review` | Reworded: "Scan uncommitted changes (staged and unstaged)" | `diff topic-commands.txt` line 22 | Verified |
| `/mcp`, `/move`, `/skills` | Command objects gain a `details` field; help row unchanged | diff JSON `slashCommands` `objectKeys` | Verified |
| `/clear`, `/new`, `/resume` | Command objects gain `switchesForegroundSession` | diff JSON `objectKeys`; CM `switchesForegroundSession` 109: 0 / 118: 4 | Verified |
| `/settings` | Bundle help string was empty and is now set; help row unchanged | diff JSON `slashCommands › /settings` `helpHash` | Verified |
| `/chronicle`, `/research` | Manifest flag `inBundle` true → false. Help rows are unchanged, so this is not a user-visible change | diff JSON; no hunk for either in `diff topic-commands.txt` | Verified (no help change); Inferred (definition moved out of the scanned JS) |
| Slash commands removed | None | manifest key sets identical; `diff` of command names from `topic-commands.txt` shows only 4 additions | Verified |

## 7. Non-interactive mode

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Empty final answer | **New failure case** (1.0.116+). In a `-p` run that did not otherwise fail, an empty final answer prints `Error: The model returned an empty response, so the run produced no answer.` to stderr and the exit code becomes 1. In 1.0.109 the same run exits 0 | CM "so the run produced no answer" 109: 0 / 116: 1 / 118: 1; CM `endedWithEmptyAnswer` 109: 0 / 118: 2; exit expression has 6 terms in 1.0.109 (`.complete(Le\|\|st\|\|ws\|\|Ia\|\|na\|\|ss)`) and 7 in 1.0.118 (`.complete(Ce\|\|je\|\|li\|\|Fo\|\|yo\|\|to\|\|Ti)`, where `Fo=e.kind==="prompt"&&…endedWithEmptyAnswer()`) | Verified (literals); Inferred (1.0.109 exits 0, read from the missing term, not from a run) |
| Decision mode | **New** (1.0.116+): `-p … --decision boolean\|choice` replaces the agent loop with one inference; "Refusals exit with a nonzero status" | section 1.2 | Verified |
| `-p`, `-s`, `--output-format`, `--stream`, `--share`, `--share-gist`, `--attachment`, `--trust-folder`, `--enable-memory` help text | No change | `diff help.txt` has no hunk for these flags | Verified |
| Final JSON line | No change: `{type:"result",timestamp,sessionId,exitCode,usage:{premiumRequests,totalApiDurationMs,sessionDurationMs,codeChanges:{linesAdded,linesRemoved,filesModified}}}` plus `outcome:"blocked"` and `blocker` | CM `{type:"result",timestamp` function body read in both versions: same fields; CM `outcome:"blocked"` 1 / 1 | Verified |
| Event types filtered out of JSONL | No change: 32 types in both, same names | The `new Set([…])` just before the result function extracted from both CM files and compared: no differences | Verified |
| Signal exit codes | No change: 129, 130, 131, 143 | CM `SIGHUP:129,SIGINT:130,SIGQUIT:131,SIGTERM:143` 1 / 1 | Verified |
| Base exit rule | No change: 1 if any failure term is true, else 0 | CM `return this.code??=t?1:0` 1 / 1 | Verified |
| JSON hygiene | No change: secret filter and terminal-control escaping still applied to each line | CM `escapeJsonTerminalControls` 2 / 2; `processSecretFilterFilterJsonString` 2 / 1 (still called in the 1.0.118 line writer) | Verified |
| Prompt-mode opt-in variables | No change | CM `GITHUB_COPILOT_PROMPT_MODE_REPO_HOOKS` 1 / 1, `…_WORKSPACE_MCP` 1 / 1, `…_EXTENSIONS` 3 / 3; `COPILOT_TASK_WAIT_TIMEOUT_SECONDS` 2 / 2 | Verified |
| Extensions with `-p` | **Changed** (1.0.117): an extension starts only if its launch is already approved (`--allow-all-tools`, `--yolo` or a saved approval). 1.0.109 said your own and plugin extensions load | `copilot help extensions` (section 5) | Verified |
| `--assisted-approval` in `-p` | Falls back to manual approval only when managed policy blocks it; the `AUTO_APPROVAL` feature-flag condition is gone | section 1.2 | Verified |
| `--usage-output-file` content | `agentMetrics` has one entry per subagent name with `invocationCount` | `copilot help billing` | Verified (help text); the file itself was not produced |

## Not determined

- **Exact versions between 1.0.109 and 1.0.116.** Every change marked "1.0.116+" happened somewhere in 1.0.110 to 1.0.116; those versions are not tracked.
- **Runtime behaviour.** Nothing was run. The empty-answer exit code, the `--decision` output format and refusal exit code, and the extension launch approval in `-p` mode are read from literals and help text only.
- **Whether `--plain-diff` still does anything.** It is still parsed, but no reader was found in `cli-main.js`; `runtime.node` was checked for the literals `plainDiff` and `PLAIN_DIFF` (0 lines) but not otherwise analysed.
- **`--telemetry-client-type`, `--defer-process-host-telemetry`, `--sdk-host-configuration=`.** Which program accepts them was not established. They may belong to the protocol or SDK analysis.
- **`--effort` in 1.0.109.** The alias is inferred from the token `effortlevel` in the argument blob; the `--effort` spelling is not a literal in either CN file.
- **`--no-remote-export`.** Whether it is still an accepted alias in 1.0.118 is not known; only the bare name remains.
- **Hidden flags outside the 1.0.117 list.** The search for new ones used required-argument field names and `--name` literals in CN and CM. A hidden option that takes a value and whose name is merged into another string could be missed.
- **The manifest `summary` field for help topics** is empty for all 1.0.118 topics. This looks like an extractor problem and causes three false "changed" topics; the extractor was not examined.
- **Model list size.** `copilot help config` lists 32 model IDs in 1.0.118 by my count; `spec/copilot-cli-spec.md` section 2.5 says 33. The difference was not traced.
