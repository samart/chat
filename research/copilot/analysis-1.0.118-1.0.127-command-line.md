# GitHub Copilot CLI 1.0.118 → 1.0.127: command-line analysis

1. **Public surface: 2 root flags, 1 subcommand and 1 help topic added; nothing removed.** `--blind` and `--extension-preload` are new (77 → 79 root long flags). `copilot sessions list` is new (34 → 35 `sub-*` pages), and so is the `agents` help topic (23 → 24 topics). The 17 top-level commands are byte-identical.
2. **The manifest's slash-command and subcommand "removals" are not real.** The slash-command catalogue moved from `cli-main.js` into `cli-native.node`, so the JS extractor lost every definition. That produced 81 diff entries, including "removed" `/find` and `/sessions`. Both still exist as aliases of `/search` and `/session`. `copilot help commands` is byte-identical.
3. **Settings: 18 added, 0 removed, 12 reworded (173 → 191).** The additions are 12 per-OS sandbox path lists, `sandbox.userPolicy.seatbelt.extraMachRegisters`, `reasoningSummary`, `programmaticToolCalling`, `sessionDirectoryTool`, `transparentBackground` and `voice.language`. `permissions.disableBypassPermissionsMode` is now a boolean, and the legacy `"disable"` string is still accepted. Documented env vars go from 88 to 91: 4 added, 1 removed, 3 reworded.
4. **Hidden flags: the `--remote` family is accepted again, and `--binary-version` is gone.** `--remote`, `--no-remote`, `--remote-export` and `--no-remote-export` now have compatibility help text in the parser, and the old "was removed" / "was renamed" errors are gone. `--binary-version` is no longer in any 1.0.127 file. The other 41 hidden flags have their evidence literal in both versions.
5. **Non-interactive mode: three changes.** `--decision` no longer needs `DECISIONS_API`. An empty final answer now first triggers one automatic "summary nudge" prompt, which is billable. A new message covers an empty answer before the last of several queued prompts. The JSON result-line fields are unchanged. Exit-code and event-filter logic moved into native code, so the signal codes could not be re-read as literals.

Checked 2026-12-15. All work is static: no binary was run.

## How this was measured

- **Help pages** (authoritative): `verification/runs/copilot-1.0.118/help/` (76 pages) and `verification/runs/copilot-1.0.127/help/` (78 pages), compared with `diff -rq` and `diff` on each file. Two pages exist only in 1.0.127 (`sub-sessions-list.txt`, `topic-agents.txt`), 23 common pages differ, and the rest are byte-identical. Pages by kind in 1.0.127: 17 `cmd-*`, 35 `sub-*`, 24 `topic-*`, `help.txt`, `version.txt`.
- **Manifest diff**: `verification/diff-copilot-1.0.118-1.0.127.json` (960 entries). My sections and their entry counts: `helpFlags` 19, `helpSubcommands` 1, `helpTopics` 15, `configKeys` 30, `envVars` 38, `cliFlags` 16, `subcommands` 10, `slashCommands` 81. Every entry was checked against help pages or bundles.
- **Bundles**: `reference/copilot-1.0.<N>/app/package/`. **CN** = `prebuilds/darwin-arm64/cli-native.node`, **CM** = `cli-main.js`, **RT** = `prebuilds/darwin-arm64/runtime.node`.
  - CN counts are `LC_ALL=C /usr/bin/grep -a -c -F` (matching lines).
  - CM counts are `grep -o -F … | wc -l` (occurrences).
  - Written "118: n / 127: m".
  - Context was read with a small Python reader (`python3 -I`) kept in the scratchpad.
- **Caution**: string merging in the Rust binary means some `--name` spellings are not stored as their own literal (see the earlier report's method note).

## 1. Public flags and subcommands

### 1.1 Subcommands

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Top-level command list | No change: 17 commands in both | `Commands:` block of `help.txt` extracted from both and compared with `cmp`: identical | Verified |
| `copilot sessions list` | **New subcommand.** "List local or remote Copilot sessions". Options: `--cwd <path>` (exact working directory), `--json`, `--limit <N>` (1-100, default 20), `--local` (default), `--remote` (Mission Control sessions for the signed-in account), `--repo <owner/name>`. "Never starts an interactive session or login flow." Exit codes 0 (success, including an empty list), 1 (operational or auth error), 2 (invalid usage) | `sub-sessions-list.txt` (new page); `cmd-sessions.txt` gains `list`; CN `sessions list` 118: 0 / 127: 9; manifest `helpSubcommands › sessions list` added, plus 7 `helpFlags › sessions list --*` | Verified |
| `copilot sessions list --json` format | One object `{"sessions":[…]}` with fields `source`, `resumeId`, `taskId`, `name`, `createdAt`, `modifiedAt`, `cwd`, `repository`, `branch` (always present, `null` when absent). Filters apply before `--limit`. Sorted newest `modifiedAt` first (nulls last), then ID. Plain output is a tab-separated table (RESUME ID, TASK ID, MODIFIED (UTC), REPOSITORY, BRANCH, CWD, NAME) with `-` for missing values. Remote `resumeId` is null when no resume route is proven | `copilot help sessions`, new section "Listing sessions for scripts" | Verified |
| `copilot login` | A token is no longer silently written to plain text when no credential store works. Copilot asks first. Without a terminal, the token is not saved and login exits 1. `storeTokenPlaintext: true` writes plain text directly | `diff cmd-login.txt` | Verified (help text) |
| `copilot update [channel]` | Passing a channel now also saves it as `autoUpdatesChannel` for future automatic updates | `diff cmd-update.txt` | Verified |
| `copilot plugin install` | New source form: a local directory (`./path` or `/path`, installed as a copy). Direct installs (owner/repo, git URL, local directory) are **deprecated**; only `plugin@marketplace` will be supported later. Use `--plugin-dir` for development | `diff sub-plugin-install.txt` | Verified |
| `copilot skill remove` | Now removes project skills from `.github/skills/`, `.agents/skills/` or `.claude/skills/`, in the current directory or any parent up to the repository root. Before, only `.github/skills/` at the root | `diff sub-skill-remove.txt` | Verified |
| `copilot workflow run` | Also allowed with "a GitHub App installation token" | `diff sub-workflow-run.txt` | Verified |
| `copilot version` | In offline mode it prints "Offline mode is enabled. Run 'copilot version' after reconnecting to check for updates." instead of "Run 'copilot update' to check for updates." Both pages were collected with `COPILOT_OFFLINE=true` | `diff version.txt`; `tools/collect-copilot-help.sh` line 17 | Verified (text); Inferred (same collection environment) |
| `copilot help` | Topic list gains `agents` ("Custom agents") | `diff cmd-help.txt` | Verified |
| All other `cmd-*` and `sub-*` pages | No change | `diff -rq` lists only the pages above | Verified |
| Manifest `subcommands` (10 entries: `app`, `memories import`, `plugin list`, `sessions import`, `update`, `version`, `workflow run` "removed"; `config`, `help`, `plugin` "changed") | **Not real.** This is a heuristic over the JS bundle, and the dispatch code moved into native code. Every one of these commands still has its help page, and the command list is identical | diff JSON `subcommands` (sources `jsDispatch`/`jsLiteral` only); `cmd-*` pages all present | Verified |

### 1.2 Root flags in `copilot --help`

Root long flags counted from `help.txt` Options: 77 in 1.0.118, 79 in 1.0.127 (added `--blind`, `--extension-preload`; none removed).

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `--blind` | **Added.** "Blind model evaluation: hide model identity and usage details for this launch (requires --model). Disables the Sessions sidebar." | `diff help.txt`; CN "Blind model evaluation" 118: 0 / 127: 1; CM `--blind` 118: 0 / 127: 5 | Verified |
| `--blind` rules | Interactive terminal only. Local sessions only. Cannot resume an existing session. Needs an explicit model: `auto`, `fusion`, `hydrafusion` and `hydrafusion-max` are refused. If the model is unavailable, the run fails rather than falling back. In blind mode, `/model`, `/agent`, `/context`, `/usage`, `/limits`, `/subagents`, `/resume` and `/session` are blocked. The model is told not to name itself. The label defaults to "Model hidden" and can be overridden with the undocumented `COPILOT_BLIND_MODEL_LABEL` | CM 1.0.127 literals: "--blind is only supported for interactive terminal sessions.", "--blind is only supported for local sessions.", "--blind cannot resume an existing session. Start a new session.", "--blind requires an explicitly chosen model; Auto and dynamic routing are not supported.", "Blind evaluation cannot start: the requested model is not available for this account. No other model was selected.", `new Set(["/model","/agent","/context","/usage","/limits","/subagents","/resume","/session"])`, `process.env.COPILOT_BLIND_MODEL_LABEL?.trim()\|\|"Model hidden"` | Verified |
| `--extension-preload <file>` | **Added.** "Load a trusted Node.js module into every extension process before the extension. Use an absolute .cjs or .mjs file path. Repeatable in load order. Granted read-only sandbox access." Errors if the path is missing or not a file. Not usable with a subcommand ("requires a CLI session or server"). Local sessions only | `diff help.txt`; CN `--extension-preload` 118: 0 / 127: 2; CM "error: --extension-preload requires a CLI session or server", "error: --extension-preload must be a file: ", "Error: --extension-preload is only available for local sessions." | Verified |
| `--assisted-approval` | Now says it is "Only for non-interactive runs (-p, piped input, or `copilot workflow run`); in an interactive session use /permissions assisted". The rule itself is not new (the CN/CM message "is only supported in non-interactive prompt mode or direct workflow mode" is in both) | `diff help.txt` lines 83-88 | Verified |
| `--continue` | Reworded from "Resume the most recent session" to "Resume the most recent session from this repository and branch, falling back to this repository, this folder, then any session". The example text changes to match | `diff help.txt` lines 113, 326 | Verified (help); the behaviour was not traced in code |
| `--decision` | The `DECISIONS_API` opt-in through `COPILOT_CLI_ENABLED_FEATURE_FLAGS` is gone from the help and both examples | `diff help.txt` lines 116-117, 310-314; CN `DECISIONS_API` 118: 3 / 127: 0; CM 0 / 0 (RT still 2) | Verified (help); Inferred (CLI no longer gates it) |
| `--bash-env`, `--no-bash-env`, `--mouse`, `--no-mouse`, `--experimental`, `--no-experimental` | Each now says the choice is "saved to your settings for later sessions" | `diff help.txt`; manifest `helpFlags` `@descHash` changes | Verified |
| `--extension-sdk-path` | Adds "Has an effect only when extensions are enabled, which by default needs experimental mode (--experimental)" | `diff help.txt` line 169 | Verified |
| Help topics list in `--help` | Gains `agents` | `diff help.txt` line 293 | Verified |
| Every other root flag (including `-p`, `-s`, `--output-format`, `--stream`, `--share`, `--sandbox`, `--allow-tool`, `--deny-tool`, `--sync-session`, `--mcp-github-auth`) | No change | `diff help.txt` has only the hunks above | Verified |
| Manifest `cliFlags` (16 entries) | Only `--blind` and `--extension-preload` are real root additions. Other kinds of entry: <ul><li>`--cwd`, `--json`, `--limit` and `--remote` (source `helpTopics`) come from `sessions list`.</li><li>`--no-remote` and `--remote` (source `js`) are arguments that 1.0.127's argv rebuilder strips (`a==="--remote"\|\|a==="--no-remote"`).</li><li>`--dl`, `--tmux`, `--on-conflict` and `--id` are string-merge artefacts: CN `TMUXtmux` sits in an unrelated word list; `DLdl` is in binary data; `ON_CONFLICTon-conflict` is the unchanged `memories import --on-conflict`.</li><li>The 6 "changed-shape" entries are only type or source-list changes.</li></ul> | CN context reads; `sub-memories-import.txt` byte-identical | Verified |

## 2. Hidden flags

Each hidden flag in `research/copilot/cli-surface.md` §3.2, plus `--host-allow-session-creation` and `--effort`, was checked in both CN files (or in CM, `app.js` or `sea-loader.js` where that is where the evidence lives).

### 2.1 Changes

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `--remote` | **Reworded, and no longer an error.** 1.0.118 help: "Legacy SDK startup switch: export sessions and enable v1 polling remote steering", plus "error: --remote was removed. Use /remote on in a session". 1.0.127: "Compatibility switch: enable session remote control (SDK servers retain legacy behavior)"; the error message is gone | CN "Legacy SDK startup switch" 118: 1 / 127: 0; "--remote was removed" 1 / 0; "Compatibility switch: enable session remote control" 0 / 1; "SDK servers retain legacy behavior" 0 / 1 | Verified (literals); Inferred (flag→text pairing from the order of the argument blob) |
| `--no-remote` | **Now an accepted hidden switch**: "Disable session remote control for this run". In 1.0.118 it failed with "--no-remote was removed" | CN `NO_REMOTEDisable session remote control for this run` 0 / 1; "--no-remote was removed" 1 / 0; required-argument field `no_remote` 118: absent / 127: present | Verified |
| `--remote-export` | **Now an accepted hidden switch**: "Compatibility spelling for --sync-session on". In 1.0.118 it failed with "--remote-export was renamed to --sync-session." | CN `REMOTE_EXPORTCompatibility spelling for --sync-session on` 0 / 1; "--remote-export was renamed to --sync-session." 1 / 0; field `remote_export` absent / present | Verified |
| `--no-remote-export` | **Now has help text**: "Disable account history sync and session remote control for this run". CM maps it to `sync-session off` | CN text 0 / 1; field `no_remote_export` absent / present; CM `s?.[1]==="no-remote-export"?"sync-session"` and `c.push("off")` (1.0.127) | Verified (literals); Inferred (text pairing) |
| `--binary-version` | **Removed.** The SEA loader no longer has it; no 1.0.127 JS or native file contains the literal (only `changelog.json`, which records when it was added). `--binary-package-identity` disappeared from the same loader | `--binary-version` in `sea-loader.js` 118: 2 occurrences / 127: 0. Flags in `sea-loader.js`: 1.0.118 `--binary-package-identity --binary-version --no-auto-update --prefer-version --version`; 1.0.127 `--no-auto-update --prefer-version --version`. `grep -r` of the 1.0.127 package finds it only in `changelog.json` | Verified (absent); Inferred (no longer accepted) |
| `--internal-restart-capabilities` | Still in CM; no longer in `app.js` | CM 1 / 1; `app.js` 1 / 0 | Verified |
| Renamed/removed messages | `--environment-compute-id was renamed to --host-compute-id.` and `--environment-host was renamed to --host-environment.` are unchanged. The `--remote-export` and `--no-remote` messages are gone (rows above) | CN 1 / 1, 1 / 1, 1 / 0, 1 / 0 | Verified |
| New boolean parser fields | Field names after "the following required argument was not provided: ": 76 in 1.0.118 and 81 in 1.0.127. The only additions are `blind`, `limit` (`sessions list`), `no_remote`, `no_remote_export`, `remote_export`. None removed | Python scan of every occurrence in both CN files | Verified |
| New `--…` literals in CN | `--entra-client-id=`, `--entra-mats-app-name=`, `--entra-one-auth-application-id=`, `--auth-config-dir=`, `--cli-bundle-root=`, `--cli-process-version=`, `--cli-debug-entra-broker-url=` and `--cli-login-sync-integration-id=` sit beside `copilot_runtime_session_host_*` FFI names. They look like arguments passed to a runtime process, not `copilot` root flags. `--expose-gc`, `--max-semi-space-size` and the other V8/Node options are engine flags. `--headless`, `--ui-server`, `--managed-server`, `--cloud`, `--connect` and `--new-session-id` appear in CN only because their validation moved there | CN 118: 0 / 127: 1 each; context read | Inferred |
| Hidden-flag count | 43 → 44: `--no-remote` and `--remote-export` added, `--binary-version` removed. `--no-remote-export` is not counted as new, because its bare name was already in 1.0.118 | Computed from the rows above | Inferred |

### 2.2 Unchanged hidden flags

All counts are CN, "118 / 127".

| Flag | Evidence literal | 118 / 127 | Tag |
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
| `--host-allow-session-creation` | `host-allow-session-creation`; "--host-allow-session-creation requires --host-ahp or --host-environment" | 2 / 2; 1 / 1 | Verified |
| `--environment` | "connect to an existing Mission Control environment"; "environment must be a UUID" | 1 / 1; 1 / 1 | Verified |
| `--cloud` | "Create a cloud sandbox session and connect to it"; CM "--cloud requires the /experimental feature" | 1 / 1; CM 1 / 1 | Verified |
| `-w, --worktree` | "Create or reuse an isolated git worktree" | 1 / 1 | Verified |
| `--effort` | CN `effortlevel`; CM `"--reasoning-effort","--effort"` | 1 / 1; CM 2 / 2 | Verified |
| `--fusion-tier` | "Set the Copilot Fusion tier"; CM `--fusion-tier=` | 1 / 1; CM 1 / 1 | Verified |
| `--enable-reasoning-summaries` | "Deprecated compatibility flag (accepted but ignored)" | 1 / 1 | Verified |
| `--no-sandbox` | "Disable the OS-level sandbox for this run only" | 1 / 1 | Verified |
| `--show-timing` | `SHOW_TIMINGshow-timing` | 1 / 1 | Verified |
| `--plain-diff` | `PLAIN_DIFFplain-diff` | 1 / 1 | Verified |
| `--save-trajectory-output` | "Save execution trajectory to specified file" | 1 / 1 | Verified |
| `--prefer-version` | "Load a specific cached package version"; also in `sea-loader.js` | 1 / 1 | Verified |
| `--config-dir` | "Set the configuration directory (default: ~/.copilot)" | 1 / 1 | Verified |
| `--additional-content-exclusion-policies` | `additional-content-exclusion-policies` | 1 / 2 | Verified |
| `--log-interactive-shells` | "Log raw PTY data from interactive shell sessions" | 1 / 1 | Verified |
| `--print-debug-info` | "Print CLI version, terminal capabilities" | 1 / 1 | Verified |
| `--collect-debug-logs` | `--collect-debug-logs` | 2 / 2 | Verified |
| `--collect-debug-logs-output` | `collect-debug-logs-output` | 1 / 1 | Verified |
| Hidden subcommand `taskbar-selftest` | "Diagnose the Windows taskbar-presence" | 1 / 1 | Verified |

## 3. Settings (`copilot help config`)

Keys counted from `topic-config.txt` (`` `key`: `` at line start): 173 → 191. This agrees with the manifest (173 → 191) and with the diff JSON: 18 added, 0 removed, 12 changed.

### 3.1 Added

All rows: `diff topic-config.txt` and diff JSON `configKeys`; Verified.

| Setting | What it does |
| --- | --- |
| `reasoningSummary` | Reasoning summaries across models: `auto` (model defaults and experiments), `none` (suppress summaries without disabling reasoning), `concise`, `detailed`. An SDK session value overrides it. Restart to apply |
| `programmaticToolCalling` | Lets the agent call tools from a short program with `run_program`. Off by default; overrides feature flags and experiments. Restart to apply |
| `sessionDirectoryTool` | Turns on the `change_session_directory` tool, which moves the session's working directory without reloading instructions, skills, hooks or MCP servers. Off by default |
| `transparentBackground` | Keeps the terminal's own background instead of setting the `github` theme's colours (OSC 11/10). Default `false` |
| `voice.language` | Speech-to-text language hint, such as `en` or `auto` (the default) |
| `sandbox.userPolicy.seatbelt.extraMachRegisters` | macOS: Mach service names, or prefixes ending in `.*`, that sandboxed commands may register globally (such as Chromium IPC endpoints). Managed policy can only shrink it |
| `sandbox.userPolicy.filesystem.platforms.{windows,linux,macos}.{readwritePaths,readonlyPaths,deniedPaths,enumeratePaths}` (12 keys) | Per-OS path lists appended to the common lists on that OS. Native WSL uses `linux`; `enumeratePaths` is ignored except on Windows |

### 3.2 Changed descriptions

All rows: `diff topic-config.txt`; Verified.

| Setting | What the text now says differently |
| --- | --- |
| `model` | Model list goes from 32 to 36 IDs. Added: `gpt-6.3-astra`, `claude-mythos-5`, `claude-mythos-5.1`, `claude-mythos-5.2`. None removed |
| `effortLevel` | If the selected model does not support a configured level other than `none`, the CLI warns and uses the model's default |
| `memory` | Memories belong to the GitHub account, so a separate `COPILOT_HOME` does not isolate them. Use `false` or `--excluded-tools=store_memory,vote_memory` |
| `permissions.disableBypassPermissionsMode` | **Value type changed**: `true` blocks YOLO and `false` adds no restriction (was: the string `"disable"`, which is still accepted). Managed policy can override it for sandboxed execution with `sandbox.permissions.disableBypassPermissionsMode` |
| `sandbox.userPolicy.filesystem.deniedPaths` | An unset variable is an error "even if a path with that literal $ exists"; a literal `$` must be written `$$` |
| `sandbox.userPolicy.seatbelt.extraMachLookups` | Now accepts prefixes ending in `.*` (bare `*`, `.*` and other wildcards are still rejected) |
| `workflows.defaultLimits.maxAiCredits`, `.maxConcurrentSubagents`, `.maxTotalSubagents`, `.timeoutSeconds`, `workflows.logPhaseNames`, `workflows.maxConcurrentRuns` | Each adds "a GitHub App installation token" as a way to qualify |

Settings that help text newly refers to but that already existed in 1.0.118: `storeTokenPlaintext`, `autoUpdatesChannel`, `customAgents.defaultLocalOnly`, `sidebar.exitClosesSession`, `sidebar.ctrlCClosesSession` (each present in both key lists; Verified). `sandbox.permissions.disableBypassPermissionsMode` is not in the config list in either version. It appears only in `copilot help permissions` and in CN (118: 0 / 127: 7), so it looks like a managed-policy key (Inferred).

## 4. Documented environment variables (`copilot help environment`)

Names in backticks at line start in `topic-environment.txt`: 88 → 91.

| Variable | Change | What it does | Evidence | Tag |
| --- | --- | --- | --- | --- |
| `OSC7577_TOKEN` | **Added** | Set by a terminal that supports the OSC 7577 Program Resume Protocol. Copilot then asks the terminal to run `copilot --resume=<session-id>` (keeping tool and permission flags) after a terminal restart. Not reported for custom config directories or session-only sandbox choices. Removed from the environment that child processes inherit | `diff topic-environment.txt`; CN 0 / 2; CM 0 / 1 (with undocumented `COPILOT_OSC7577_OWNER_PID`) | Verified |
| `COPILOT_CLI_POLICY_HELPER_DIAGNOSTICS` | **Added** | `0`/`false` ignores the warnings a Policy Helper reports; its settings still apply | `diff topic-environment.txt` | Verified |
| `COPILOT_OTEL_FILE_EXPORTER_MAX_BYTES` | **Added** | Rollover size for a single-writer OTel file. Archives are `<stem>.<n>.<ext>`; unset, empty or 0 means no rollover. Also listed in `help monitoring` | `diff topic-environment.txt`, `diff topic-monitoring.txt` | Verified |
| `COPILOT_SERVER_TO_SERVER_TRACKING_ID` | **Added** | Hyphenated UUID for installation experiment targeting; invalid values are ignored | `diff topic-environment.txt` (replaces the `COPILOT_INSTALLATION_TELEMETRY` line); CN 0 / 1, RT 0 / 3 | Verified |
| `COPILOT_INSTALLATION_TELEMETRY` | **Removed** from the page | Was the opt-in for installation-token telemetry discovery. No longer in CN, but `runtime.node` still contains it | `diff topic-environment.txt`; CN 1 / 0; RT 2 / 1 | Verified (removed from help); Inferred (may still be read by the runtime) |
| `COPILOT_BACKGROUND_COMPACTION_THRESHOLD` | Changed | For models using Session Memory rollover (such as `mai-code-2`), an explicit value sets the rollover reminder threshold instead of starting background compaction | `diff topic-environment.txt` line 13 | Verified |
| `COPILOT_BUFFER_EXHAUSTION_THRESHOLD` | Changed | Does not apply while Session Memory rollover replaces compaction | `diff topic-environment.txt` line 17 | Verified |
| `COPILOT_NOTIFICATION_BATCH_MAX_WAIT_SECONDS` | Changed | Default 60 → **1**. The sentence about online experiments taking precedence was dropped | `diff topic-environment.txt` line 59 | Verified |
| All other documented variables | No change | `diff topic-environment.txt` has only the hunks above | Verified |

**Ignored manifest entries.** The diff has 38 `envVars` entries. Eight are the documented changes in the table (4 added, 1 removed, 3 reworded).

- **Undocumented, JS-only additions:** `COPILOT_BLIND_MODEL_LABEL` (section 1.2), `COPILOT_OSC7577_OWNER_PID` and three `COPILOT_TEST_*` names.
- **Native-only names:** `COPILOT_PROTECTED_PIDS`, `COPILOT_PROTECTED_PGIDS`, `COPILOT_SDK_AUTH_TOKEN`, `GH_REPO`, the glued token `COPILOT_EDITORVISUALEDITOR`, `COPILOT_CAFE_METRICS_URL` and `COPILOT_NATIVE_HTTP_TIMEOUT_MS`.
- **Source-list-only changes:** `COPILOT_GH_HOST`, `GH_HOST`, `COPILOT_TELEMETRY_DISABLED`, `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` and others.
- **Reported "removed" but still present:** `GITHUB_MCP_SERVER_TOKEN`, `GITHUB_COPILOT_API_TOKEN`, `COPILOT_HMAC_KEY` and `COPILOT_FEEDBACK_API_URL` are flagged breaking only because they left `cli-main.js`. All four are still in `runtime.node` (RT 118 / 127: 17/18, 22/24, 3/3, 3/4; Verified).

## 5. Help topics

`diff -rq`: 1 topic only in 1.0.127 (`agents`), 14 changed, 9 byte-identical (`billing`, `commands`, `hooks`, `logging`, `lsp`, `network`, `providers-env`, `providers-local`, `skills`; checked with `cmp`). The manifest's 15 `helpTopics` entries match this. All bullets below are Verified from `diff topic-<name>.txt`.

### `permissions`
- Allow-all is now blocked when "the effective managed `permissions.disableBypassPermissionsMode` is true" (was: set to `"disable"`).
- New paragraph: `sandbox.permissions.disableBypassPermissionsMode` overrides that default while sandboxing is on. A `false` override of a `true` default requires verified mandatory enforcement, forbidden bypass and no permissive learning. It never turns allow-all on. Only sandbox-mediated requests gain blanket approval, and unavailable required enforcement stops execution.
- The `memory` rule kind now matches requests to "store or vote on" a memory.

### `sandbox`
- New per-OS path lists `userPolicy.filesystem.platforms.{windows,linux,macos}`, and `$VAR` expansion in path entries, with `$$` for a literal `$`.
- New `userPolicy.seatbelt.extraMachRegisters`; `extraMachLookups` accepts `.*` prefixes.
- `/sandbox policy` now shows the runtime OS, the configured inputs (including inactive OS branches), the locked managed floor and the effective paths. `/sandbox policy <command>` scopes the dev-tool paths without running the command. The `/settings` path editor suggests an OS from the path form.
- Sandboxed shells isolate global Git config (`GIT_CONFIG_GLOBAL=/dev/null`, `core.excludesFile`, `core.attributesFile`) and reset `credential.helper`. The host author identity is restored only when `auth.git` is on.
- Windows: Microsoft Store (MSIX) apps cannot run in the sandbox, so such an MCP server fails unless `sandboxMcpServers` is `false`.

### `sessions`
- New section "Listing sessions for scripts" (`copilot sessions list`; see section 1.1).

### `mcp`
- For a confidential OAuth client, press `e` on the authentication failure screen to enter the client secret. It is stored in the credential store, not the config.

### `config`
- See section 3: 18 added, 12 reworded, model list 32 → 36.

### `extensions`
- New section "Approving an extension launch". Copilot asks "Launch extension "<name>"?" before each start. "Yes, and always allow" saves the approval per repository or directory, and falls back to "don't ask again" for the session where it cannot be saved. `--allow-all-tools` or `--yolo` approves every launch without saving. Your own `~/.copilot/extensions` can be approved for every folder under a parent, or everywhere. `/reset-allowed-tools` revokes approvals.

### `acp`
- **Interactive vs automation default flipped.** Only first-party integrations (JetBrains IDEs, Android Studio via the GitHub Copilot plugin), recognised by `clientInfo.name`, are treated as person-driven. Every other client, named or not, is treated as automation unless it sends `_meta["github.com/copilot"].interactive: true`. Before, any client that sent `clientInfo.name` counted as person-driven.
- In manual mode, read-only shell commands ask the ACP client: `kind: "execute"`, one-run approval only, `_meta["github.com/copilot"].readOnly: true`. A client can opt in at `initialize` to auto-approve them with `approveReadOnlyShellCommands: true`, which the response echoes.
- **New `_session/steering` request.** It injects a message into a running `session/prompt` and answers `{ "outcome": "injected" }`. With no running turn it answers `{ "outcome": "promptRequired", "reason": "noRunningTurn" }`. Support is advertised as `_meta.steering.supported`.

### `agents` (new)
- A custom agent is a Markdown file: `.github/agents/<name>.agent.md` (project) or `~/.copilot/agents/<name>.agent.md` (personal; `$COPILOT_HOME/agents`). A plain `<name>.md` also works.
- Frontmatter:
  - `description` is required.
  - `tools` (for example `read`, `edit`, `search`, `shell`, `web`, or an MCP server name) and `model` (a single model, or a list to try in order).
  - `disable-model-invocation: true`, `user-invocable: false` and `name`.
  - Also read: `reasoning-effort`, `model-policy`, `mcp-servers`, `skills`, `hooks`, `include-custom-instructions`, `strict-tools-list`, `deferred-tool-loading`, `github`, and the legacy `infer: false`.
  - Unknown fields are ignored with a warning.
- Use: `/agent`, `/agent <name>`, `copilot --agent <name>`.
- Discovery:
  - Project: `.github/agents/` or `.claude/agents/` in the start folder and its parents up to the repository root. `~/.claude/agents/` is never read.
  - Personal folder.
  - Plugins, named `<plugin>:<file name>`.
  - Organization or enterprise agents on GitHub, which `customAgents.defaultLocalOnly` skips.
  - Agents are not found in subfolders; use `--add-dir`.
  - Agents with the same file name are one agent. The first found wins: personal, then the start folder and its parents (all `.github/agents/` first), then `--add-dir` folders.

### `environment`
- See section 4.

### `input`
- ctrl+d on an empty prompt quits the CLI and every sidebar session.
- `/exit` with another live sidebar session closes only this one, unless `sidebar.exitClosesSession` is off. `sidebar.ctrlCClosesSession` controls the same for ctrl+c.
- Clearer statement that keyboard shortcuts cannot be configured.

### `limits`
- Session rate limit: the advice is now just "Wait." (no longer "or switch to Auto").
- New row: "Copilot received too many requests from your account in a short time": the limit counts all sessions, so no model avoids it.
- The Fusion switch prompt also appears after a burst of requests.

### `monitoring`
- New `COPILOT_OTEL_FILE_EXPORTER_MAX_BYTES`.
- Metric `gen_ai.client.operation.duration` ("Local agent/plan duration") removed from the list.

### `parallel-work`
- New section "Changing the directory the agent works in": `change_session_directory`, gated by `sessionDirectoryTool`.
  - The project (instructions, skills, agents, hooks, MCP servers) stays where the session started.
  - Trusted directories get one move prompt and project file access. Untrusted ones get normal read prompts, and `/diff` and language servers stay with the project.
  - `/cd` ends the move. The move is kept across a resume in the same project.

### `providers`
- Effort changes apply on the next model request. On Sonnet 5.5 and Haiku 5.5, cache-preserving changes wait for new user input.

### `timeline`
- Rows are "phase" rows. alt+↑ / alt+↓ focus an expandable row and alt+enter toggles it.
- ctrl+x then r switches between the phase view and a lossless chronological raw transcript view.

## 6. Slash commands

`copilot help commands` (`topic-commands.txt`) is **byte-identical** in both versions (`cmp`), so the documented list and descriptions did not change.

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| Where commands are defined | **Moved from `cli-main.js` to `cli-native.node`.** In 1.0.118, CM holds objects such as `{name:…,help:"Toggle Vim mode for the input",details:…}`. In 1.0.127 the same data is a packed catalogue in CN (`/vimToggle Vim mode for the input`, JSON arg specs) | CM `help:"Toggle Vim` 118: 1 / 127: 0; CN `/vimToggle Vim` 0 / 1; CN `/search/findSearch` 0 / 1; CN `/session/sessionsView` 0 / 1 | Verified |
| `/find` (manifest "removed") | **Not removed.** It is an alias of `/search`, as before. 1.0.118 CM: `AUt="/find"` and `{name:xye,aliases:[AUt],…help:"Search the conversation timeline"}` (`xye="/search"`). 1.0.127 CN: `[{"type":"value","name":"query"}]/search/findSearch the conversation timeline` | CN `/find` 118: 2 / 127: 3; context reads | Verified |
| `/sessions` (manifest "removed") | **Not removed.** It is an alias of `/session`, as before. 1.0.118 CM: `NUt="/sessions"`, `{name:Gye,aliases:[NUt],…}` (`Gye="/session"`). 1.0.127 CN: `…/session/sessionsView and manage sessions` | CN `/sessions` 13 / 12; context reads | Verified |
| The other 79 `slashCommands` entries | Extractor artefacts. 69 lost `helpHash` and all `objectKeys`, 18 lost their alias list, 10 flipped `inBundle` true → false. All are consequences of the move | Field-by-field comparison of the diff JSON entries | Verified |
| Added or removed commands | None found. Every name in the 1.0.118 CM constant table (85 names) occurs in the 1.0.127 CN catalogue region. The only extra tokens there are existing aliases (`/btw`, `/goal`, `/reset`, `/cd`, `/loop`, `/quit`, `/bug`, `/branch`, `/continue`, `/export`, `/agents`, `/footer`, `/on-air`, `/skill`, `/upgrade`, `/release-notes`, `/caffeinate`, `/extension`, `/yolo`), Vim keys and path fragments | Python scan of the CN catalogue region against the 1.0.118 CM `X="/name"` table | Verified (names); Inferred (completeness of the region scan) |
| `/sandbox policy` | Documented in more detail in `help sandbox` (section 5). The CN catalogue description: "Show effective paths by source/access, network stance, and dev tools; add a command to scope the dev tools to it" | `diff topic-sandbox.txt`; CN catalogue | Verified |
| `--blind` blocks | `/model`, `/agent`, `/context`, `/usage`, `/limits`, `/subagents`, `/resume`, `/session` are unavailable in blind mode | section 1.2 | Verified |

## 7. Non-interactive mode

| Item | Change | Evidence | Tag |
| --- | --- | --- | --- |
| `-p`, `-s`, `--output-format`, `--stream`, `--share`, `--attachment`, `--trust-folder`, `--enable-memory` help text | No change | `diff help.txt` has no hunk for them | Verified |
| `--decision` | Opt-in no longer required (section 1.2). Its validation messages (2-10 choices, the 1-64 character rule, unique values, prompt mode only) moved from CM to CN; the offline and custom-provider refusals stay in CM | CN "--decision choice requires between 2 and 10 --choice values." 0 / 1, CM 1 / 0; CM "--decision is unavailable in offline mode." 1 / 1 | Verified |
| Empty final answer: summary nudge | **New.** When a non-fleet run ends with an empty answer, the CLI first sends one follow-up prompt, "Your previous response was empty. Please provide a concise summary of the work you completed and its result." (`billable:!0`). The run fails only if that also ends without an answer | CM `pr.takeSummaryNudge()&&(await ze.send({prompt:fto,billable:!0,wait:!0})…`, `fto=I.EMPTY_FINAL_ANSWER_SUMMARY_NUDGE`; CN nudge text 118: 0 / 127: 1 | Verified (code); Inferred (runtime effect, not run) |
| Empty answer with several prompts | **New message.** If an earlier prompt of a multi-prompt run ends empty, the run stops with "Error: The model returned an empty response, so the run could not complete all prompts." The single-prompt message is unchanged ("…so the run produced no answer.") and now comes from CN. Exit code is 1 in both cases | CM `xr=!oe&&un<Je.length-1` and the message literal (1.0.127 only); `ot.complete(Qe\|\|He\|\|ns\|\|ia\|\|Ms\|\|Wo\|\|Qi)` (7 terms, as in 1.0.118) | Verified (literals); Inferred (where the multiple prompts come from) |
| Final JSON line | No change: `{type:"result",timestamp,sessionId,exitCode,usage:{premiumRequests,totalApiDurationMs,sessionDurationMs,codeChanges:{linesAdded,linesRemoved,filesModified}}}`, plus `outcome:"blocked",blocker` | CM 1.0.127 `zSe()` body read; `outcome:"blocked"` CM 1 / 1 | Verified |
| JSONL line writer and event filter | **Moved to native.** Each line now goes through `I.cliRenderHostJsonLine` and events through `I.shouldWriteHostJsonEvent`. The JS `new Set([...])` list of 32 filtered types is gone from CM | CM `cliRenderHostJsonLine` 0 / 1, `shouldWriteHostJsonEvent` 0 / 1; CM `"session.snapshot_rewind","session.shutdown"` 1 / 0; CN `should_write_host_json_event` 1.0.127 present | Verified (move); see Not determined for the list |
| Exit-code tracker | **Moved to native** (`CliPromptExitCode`, `cli_native_core::process_exit`). The JS map `{SIGHUP:129,SIGINT:130,SIGQUIT:131,SIGTERM:143}` and `complete(t){return this.code??=t?1:0}` are gone from CM. The handled signals are still Sigterm, Sigint, Sighup and Sigquit, and the restart supervisor still exits `128+signal` | CM literal map 1 / 0; CM `new I.CliPromptExitCode` (1.0.127, 3 sites); CM `I.CliPromptSignal.Sigterm,…Sigint,…Sighup`; CM `t(128+zgn(d))` | Verified (move); Inferred (codes unchanged) |
| Prompt-mode opt-in variables | Still read: `GITHUB_COPILOT_PROMPT_MODE_REPO_HOOKS`, `…_WORKSPACE_MCP`, `…_EXTENSIONS`, `COPILOT_TASK_WAIT_TIMEOUT_SECONDS` (now also in CN) | CM 1/1, 1/1, 3/2, 2/1; CN 0/1, 0/1, 1/3, 1/2 | Verified |
| `--blind` with `-p` | Refused: "--blind is only supported for interactive terminal sessions." | CM and CN literal | Verified |
| `--assisted-approval` | Help now states it is for `-p`, piped input and `workflow run` only (the check already existed) | section 1.2 | Verified |
| Extensions under `-p` | The launch approval prompt (`help extensions`) needs a terminal, so only saved approvals, `--allow-all-tools` or `--yolo` start extensions. This matches the 1.0.117 rule | `help extensions` | Inferred |

## Not determined

- **Which JSONL event types 1.0.127 filters out.** The list moved into `cli-native.node` behind `should_write_host_json_event`, and no contiguous list could be read. A recording with `--output-format json` is needed.
- **Signal exit codes in 1.0.127.** The literal 129/130/131/143 map left the JS; the native `CliPromptExitCode` was not decoded. They are assumed unchanged.
- **The source of the "several prompts" list** in a `-p` run (`[...main prompt, ...a]` in CM). Possibly queued or repeated prompts; not traced.
- **Runtime behaviour in general.** Nothing was run: the summary nudge, `--blind`, `sessions list` output and the reinstated `--remote` family were all read from literals and help text only.
- **Exact pairing of the `--remote` / `--no-remote-export` help texts with their flags.** The pairing is inferred from the order in the packed clap blob, where two IDs are merged with other strings.
- **Whether `--binary-version` survives in the new Rust `prebuilds/darwin-arm64/copilot-launcher`.** The 1.0.127 package adds this file. `strings` on it shows only `--no-auto-update`, `--prefer-version` and `--version` among the lines checked, but it was not analysed further (packaging is out of scope).
- **`--entra-*`, `--auth-config-dir=`, `--cli-bundle-root=`, `--cli-process-version=`, `--cli-debug-entra-broker-url=`, `--cli-login-sync-integration-id=`.** Which process accepts them was not established; they may belong to the protocol/runtime analysis.
- **`--continue` scoping** (repository and branch first). Read from help only; the code path was not traced.
- **`COPILOT_INSTALLATION_TELEMETRY`.** Removed from help and CN but still in `runtime.node`; whether it still has an effect is unknown.
