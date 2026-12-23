# GitHub Copilot CLI 1.0.127 → 1.0.130-6: command-line analysis

1. **Public surface: 4 root flags and 1 slash command added, none removed.** New flags are `--resume-all`, `--service-tier`, `--service-tier-fallback` and `--service-tier-timeout` (79 → 83 long flags in `--help`). `/remove-dir` is new in `help commands` (79 → 80). The help folders hold the same pages; 11 differ. No `cmd-*` or `sub-*` page changed.
2. **Hidden additions: the `copilot host` command family and `--multiplayer`.** `host` manages a standalone shared host and is gated by `STANDALONE_SSH_HOST`. `--multiplayer` is gated by `CLI_MULTIPLAYER_SESSIONS`. The "removed" `--tmux`, `--id`, `--dl`, `--on-conflict` and `init` are all noise.
3. **Two changes can break an existing setup.**
   - MCP `permissionRequest` hook matchers must now use `server-tool` instead of `server/tool`.
   - A non-interactive run now exits 1 when the user `settings.json` can't be parsed.
4. **Settings 191 → 192** (`sandbox.computerUseBypass`). **Model list 36 → 35** (4 added, 5 removed). **Documented env vars: 1 added, 0 removed.**
5. **`sessions list` is unchanged for scripts.** Piped output is still tab-separated and the `--json` fields are the same. Only terminal output became a padded table.

All work is static; no binary was run.

**Sources:**
- "Help diff" means `diff -r verification/runs/copilot-1.0.127/help verification/runs/copilot-1.0.130-6/help`.
- CM = `cli-main.js`, CN = `cli-native.node`, RT = `runtime.node`, all in `reference/copilot-<ver>/app/package/`.
- Counts are byte occurrences, old/new.

## 1. Flags

| Change | Evidence | Tag | Class and action |
| --- | --- | --- | --- |
| **`--service-tier <flex\|default>`** (1.0.130-0). `flex` is lower-cost, lower-priority processing. Models without flex use the standard tier. When flex is unavailable, requests wait and retry until the timeout, then fail or fall back. "a resumed session keeps its saved tier unless this is set" | `help.txt` | Verified | A: offer for batch `-p` runs |
| `--service-tier-timeout <seconds>` (default 300) and `--service-tier-fallback <default>` | `help.txt` | Verified | A: set the fallback if a run must not fail |
| Service-tier rules: "--service-tier is only supported in non-interactive prompt mode." and "--service-tier-timeout and --service-tier-fallback require --service-tier flex." CM passes `inference.serviceTier {tier, timeoutSeconds, fallbackTier}` to the session | CN literals 0/1; CM | Verified | A |
| **`--resume-all`** (1.0.130-4). Reopens the local sessions loaded at the last clean exit in this launch folder, foreground first | `help.txt`, `topic-sessions.txt` | Verified | I for headless hosts |
| `--resume-all` limits: "--resume-all requires an interactive terminal session." Skips sessions in use elsewhere, sessions whose folder changed, and empty journals. The folder must be trusted. If nothing can resume, it starts fresh with "No previously loaded sessions to resume in this folder." An unreadable list gives "Error: The sessions to resume could not be read: …" | CM literals (`DLn`, `r8o`) | Verified | I |
| **`--attachment`** also takes audio and is described as "(repeatable)". It is still refused with `--server`, `--headless`, `--acp` and interactive mode | `help.txt`; CM message 1/1 | Verified | A |
| Audio formats: WAV, MP3, M4A, WebM, Ogg (`help input`). The model and provider must support audio input. Otherwise RT has "Audio omitted: audio input is unavailable for this model or protocol." (also for oversize recordings and rejected requests) | `topic-input.txt`; RT "audio input" 0/1 | Verified; that the run continues without the audio is Inferred | A: check model support first; audio may be dropped, not refused |
| **`--multiplayer`**, hidden: "Make the --cloud session shared: org-owned, unlisted, and joinable by link by members of the repository's org". Without the feature: "Error: --multiplayer is not available for your account yet." | CN 0/1; CM 0/1; not in `help.txt` | Verified | I |
| `/resume` also accepts a "shared session link". The exit message prints `copilot --connect "<share url>"` for shared sessions | `topic-commands.txt`; CM `COr` | Verified | I |
| Other hidden flags: no change. 48 evidence literals rechecked; none disappeared. By the earlier report's count, hidden flags go 44 → 45 | CN count script | Verified (literals); Inferred (total) | none |

## 2. Hidden `copilot host` commands

These are absent from the `Commands:` block of `help.txt` and have no help page. The parser gains 6 structs: `RootHostArgs`, `…InstallArgs`, `…JsonArgs`, `…ResolveArgs`, `…StartArgs`, `…StopArgs`. The manifest misses `status` and `stop`.

| Command | What it does (CN help text) | Tag |
| --- | --- | --- |
| `host status [--json]` | Prints the live host's readiness, identity, endpoint and public keys. Never includes credentials and never starts a host | Verified |
| `host resolve --json [--start-if-needed]` | Also returns the current connection token: "Treat stdout as a credential: do not log or persist it." `--start-if-needed` starts an already configured host only | Verified |
| `host start [--directory <absolute-path>]` | Starts or reuses the host for this Copilot home. First setup needs `--directory` and an existing login. The folder is saved in `standalone-host.json`. "permanently upgrades its private admission format", so older CLIs can't restart that profile | Verified |
| `host stop [--json]` | Graceful stop; running work may be interrupted. Results: `stopped`, `notRunning` or `error`. Already stopped counts as success | Verified |
| `host install <ssh://[user@]host[:port]>` with `--directory`, `--binary`, `--sha256`, `--install-prefix` | Installs or reuses a CLI over SSH, then starts its host. `--install-prefix` is a user-owned folder, used only if `copilot` is not on the target PATH | Verified; the exact spelling `host install` is from CM |

`STANDALONE_SSH_HOST`: CN 0/10, RT 0/2. **Class I** (hidden and gated); worth one line in the spec's hidden-flags row.

## 3. Slash commands

I parsed the JSON command catalogue embedded in CN in both versions: 35 → 37 runtime commands, nothing removed.

| Change | Evidence | Tag | Class and action |
| --- | --- | --- | --- |
| **`/remove-dir <directory>`** (1.0.129). Removes a saved folder for this repository and revokes live access. Warns if another active grant (`/add-dir`, `--add-dir`, the workspace) still covers the path. Allowed while the agent runs | catalogue; RT "Usage: /remove-dir <directory>" | Verified | A |
| **`/add-dir <dir> --save`** (1.0.129). Also saves *file access only* for the repository or directory in `~/.copilot/permissions-config.json`. Later sessions don't load that folder's `.github` skills or agents, and OS sandbox settings don't change. Eligible write and shell path prompts offer the same choice | `topic-permissions.txt` | Verified | A: a saved folder can grant access in a session your host starts |
| `/list-dirs` now shows workspace, saved, session and exact-path entries | `topic-commands.txt` | Verified | I |
| **`/escalate [optional note]`**: "Interrupt and continue the current task with a stronger model or workflow." In the catalogue but not in `help commands`. Not available at session start and not schedulable | catalogue; CM | Verified | A |
| `/escalate` availability comes from the `escalation` field of `session.auto_mode_resolved` and `session.fusion_resolved`, so it applies to Auto and Fusion routing. Disabled texts: "Already using the strongest available model", "Already escalated to a stronger model" | CM `wQt`, `xQt` | Verified (code); Inferred (Auto/Fusion only) | A: leave to the protocol analyst |
| **`/index`** no longer has the experimental flag. `status` now shows local and GitHub indexes. New: `remote` ("Ask GitHub to index this repository for code search") and `diagnostics` (JSON). The old local controls remain, each marked "(experimental)" | catalogue `experimental` true → null; RT usage text | Verified | R (minor): read `/index diagnostics`, not `/index status`, for the local view |

## 4. Settings, models and environment

| Change | Evidence | Tag | Class and action |
| --- | --- | --- | --- |
| **`sandbox.computerUseBypass`** (boolean, default false). Runs the built-in Computer Use MCP server outside the sandbox. While sandboxing and MCP sandboxing are both on, Computer Use is now **disabled by default**. In managed policy, `false` wins (`"strategy": "deny-wins"`) | `topic-config.txt`, `topic-sandbox.txt`; RT schema | Verified | R: set it to `true` if you rely on Computer Use in a sandbox |
| `sandbox.sandboxMcpServers` reworded to say the same | `topic-config.txt` | Verified | none |
| **Model IDs 36 → 35.** Added: `claude-opus-5.6`, `claude-sonnet-5.6`, `gemini-helium`, `kimi-k3.1-pro`. Removed: `claude-fable-5`, `claude-opus-4.8-fast`, `gemini-4-argon`, `gemini-3.8-flash`, `grok-4.6` | `model` list in `topic-config.txt`, counted by script | Verified | R: drop hard-coded removed IDs; query the catalog |
| The removed IDs still occur once each in CN and RT, so removal from the list doesn't prove they are refused | byte counts | Verified | see section 9 |
| **`COPILOT_SERVER_TO_SERVER_TELEMETRY`** added: "true"/"1" "selects default telemetry immediately". `COPILOT_SERVER_TO_SERVER_TRACKING_ID` is **still documented on the same line**; a valid UUID "selects dotcom experiments and identifies configured telemetry" | `topic-environment.txt`; RT 0/1 and 3/4 | Verified | I, unless you run with installation tokens |
| `COPILOT_PLUGIN_ROOT` / `COPILOT_PLUGIN_DATA`: Agent Plugins hooks and stdio MCP servers get `PLUGIN_ROOT` and `PLUGIN_DATA` | `topic-environment.txt` | Verified | A for plugin authors |
| `TGREP_SHARED_CONFIG` and the shared-index text: the per-repository retention target is now sized automatically from at least 4 GiB up to 8 GiB (was a fixed 8 GiB). `/index policy` fixes it | `topic-environment.txt` | Verified | I |

## 5. Hooks: MCP tool naming

| Event | Name the hook sees for an MCP tool (1.0.130-6) |
| --- | --- |
| `preToolUse`, `permissionRequest`, `postToolUse` | `<server>-<tool>`, e.g. `github-mcp-server-get_file_contents` |
| `preMcpToolCall` | `<server>/<tool>` |
| `postToolUseFailure` | `<server>-<tool>` in the payload; no matcher filtering |

- MCP `permissionRequest` payloads also include the raw `serverName`.
- **Evidence:** `topic-hooks.txt` (Verified). Changelog 1.0.130-0 #13: "Update existing MCP permissionRequest matchers and scripts to expect `server-tool` instead of `server/tool`." The 1.0.127 help page didn't state any MCP naming, so the old form is known only from the changelog.
- **Spec comparison:** `spec/copilot-cli-spec.md` (sections 3.5 and 4) and the research notes say nothing about MCP names in matchers. Nothing there is wrong, but the rule is missing.
- **Suggested class: B** for anyone shipping MCP `permissionRequest` file hooks, because an old matcher silently stops matching. **I** for a pure protocol host. Action: change `server/tool` to `server-tool` (or match both), and add the table to the spec.

## 6. `copilot sessions list`

| Output | 1.0.130-6 | Tag |
| --- | --- | --- |
| stdout piped or redirected | **No change.** Same tab-separated header (RESUME ID, TASK ID, MODIFIED (UTC), REPOSITORY, BRANCH, CWD, NAME) and `-` for missing values. CN header literal 1/1 | Verified |
| `--json` | **No change.** The field list in `topic-sessions.txt` is outside the diff hunks; `sub-sessions-list.txt` is identical | Verified |
| stdout is a terminal | **Changed.** Space-padded table sized to the terminal. TASK ID is omitted for local sessions; more columns appear as space permits | Verified |
| Exit codes | No change: 0, 1, 2 | Verified |

**Class R (minor)** only for a host that runs it under a pseudo-terminal. Action: use `--json`.

## 7. Non-interactive mode and exit codes

| Change | Evidence | Tag | Class and action |
| --- | --- | --- | --- |
| **Malformed user `settings.json` now ends the run.** Message: "Error: User settings file <path> could not be parsed (<reason>). Fix <path> so it contains a valid JSON object and try again." Exit code 1. The check is `malformed && !willMountInteractiveApp && !collectDebugLogs`. Interactive runs only warn | CM `ydt`, `c3n(e)` → `P0(1)`; CM `malformedUserSettings` 0/6; same message in CN 0/1; changelog 1.0.129 #7 | Verified | **R** (B if you write the file yourself): surface stderr on exit 1; write `settings.json` atomically |
| In 1.0.127 the file was ignored: non-interactive code only logged the warning | CM `YKo`, `ke` | Verified (code) | none |
| Other settings warnings now go to stderr in non-interactive runs as `Warning: …` | CM | Verified | I: don't treat any stderr as failure |
| Flex timeout: RT has "Flex capacity is unavailable (waited … seconds)." and "Try again later, or turn off the flex service tier to use the standard tier." | RT literal 3/4, so not new | Verified (text); exit code 1 is Inferred from the general error rule | A: treat as retryable |
| Final JSON line: same fields | CM `m0e()` compared with `zSe()` | Verified | none |
| Summary nudge and empty-answer messages: still present | CM 1/1 each | Verified | none |
| **Prompt mode is moving into native code.** New CN modules include `prompt_commands/turn.rs`, `prompt_text_output.rs`, `headless/output.rs`, `headless/session/setup.rs` and `decision_mode.rs`; "Error executing prompt" is CN 0/1. CM still has a full prompt runner | CN module list 110 → 128 | Verified (modules); which path a run takes is not determined | I, but record a `-p` run |

## 8. Remaining help text

| Topic | Change | Class |
| --- | --- | --- |
| `input` | Paste an image, document or recording path to attach it. Backspace right after the paste restores plain text | I |
| `permissions` | Only the saved-folder text from section 3 | A |
| `providers-env` | **Custom-provider requests now carry `X-Client-Session-Id`** with the session ID; it is stable on resume. Your own header of that name overrides it. The example model is now `gemini-4-hydrogen` | A: a session identifier reaches your provider |
| `sandbox` | On Windows, sandboxed Azure CLI commands can read account-broker account records ("identity details, not tokens"). Computer Use text as in section 4 | I |
| `sessions` | `--resume-all` and the `sessions list` output text | see above |
| `version` | Version string only | none |

All Verified from the help diff.

## Extractor artifacts

| Diff entries | Why they are not real |
| --- | --- |
| `--tmux`, `--id`, `--dl` "removed" | Packed strings in 1.0.127: `TMUXtmux` in a word list, `…INTEGRATION_IDid` + `disconnecting`, `DLdl` in binary data |
| `--on-conflict` "removed" | `sub-memories-import.txt` is identical. Only the literal's packing changed |
| `init` "removed", `login` "changed" | Both are in the command list; `cmd-init.txt` and `cmd-login.txt` are identical |
| `--host-environment` "added" | Hidden in both versions. New only in a JS list of launch flags |
| `--save` "added" | An argument of `/add-dir`, not a root flag |
| `--sandbox`, `--output-format`, `--session-idle-timeout` "changed" | Placeholder or source-list shifts; help unchanged |
| `--install-prefix`, `--start-if-needed` | Real, but belong to `host install` and `host resolve` |
| `COPILOT_SERVER_TO_SERVER_TRACKING_ID` "no longer documented" | Now the second name on a shared line |
| `COPILOT_AGENT_REASONING_EFFORT` "added"; `COPILOT_AGENT_MODEL`, `COPILOT_MANAGED_SETTINGS_CACHE` source changes | Present in both versions (RT 1/1, 8/8, 11/3) |
| `COPILOT_SESSION_CWDMCP`, `COPILOT_SUBCONSCIOUSNESTED_BACKGROUND_AGENTS` | Glued strings |
| `COPILOT_SSH_INSTALL_V1` | An output marker in the `host install` probe script, not an environment variable |

## Spec lines to update (`spec/copilot-cli-spec.md`)

- **Section 2.2:** "77 root flags" → 83; "43 more that are hidden" → 45 (Inferred total).
- **Section 2.2, already out of date at 1.0.127:** "Four old flags now fail with a message". The earlier report found `--remote-export` and `--no-remote` accepted again.
- **Section 2.1:** says 23 help topics; there are 24 (`agents` is missing).
- **Section 2.3:** add the `settings.json` exit and the service-tier flags.
- **Section 2.4:** add saved folders.
- **Section 2.5:** model count 35.
- **Hooks:** add the MCP naming table.

## Not determined

- **Settled by the lead after this report:** `--headless --stdio` and `--acp` also exit 1 on a malformed `settings.json`, before any reply; 1.0.127 starts normally. Recording: `verification/runs/copilot-1.0.130-6/malformed-settings/`. `--server` was not run.
- **Whether `-p` runs through the native or the JS path**, and whether text output differs.
- **The exit code after a flex timeout**, not observed.
- **Whether the removed model IDs are refused.** The server catalog decides.
- **How `--resume-all` combines with `--resume` or `--continue`.** No conflict message was found.
- **What "default telemetry" means** for `COPILOT_SERVER_TO_SERVER_TELEMETRY`, beyond the help line.
- **The on-disk shape of saved folders** in `permissions-config.json`.
