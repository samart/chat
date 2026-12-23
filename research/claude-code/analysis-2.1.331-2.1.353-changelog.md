# Claude Code 2.1.331 → 2.1.353: changelogs

Analyst report for the [differential spec](../../spec/differentials/claude-2.1.331-to-2.1.353.md), 2026-12-22. Where the two differ, the differential spec is the corrected version.

## Summary
1. **Breaking for headless hosts.**
   - More Bash calls reach `can_use_tool`, or are denied under `dontAsk` (347, 340).
   - An auto-mode action that could not be checked now ends the run with `is_error: true` and exit 1 (337).
   - `claude -p` stops when resuming another account's session (341, 348).
   - `CLAUDE_CONFIG_DIR` stops `~/.claude` instructions from loading (347).
   - `x-api-key` is no longer sent alongside `ANTHROPIC_AUTH_TOKEN` (353).
   - The SDK's `mcpServersDelivery` defaults to `'initialize'` (0.3.333).
2. **353 is a reasonable stop.** It fixes regressions from 348 and 352. It adds a few of its own, which 354 fixes or reverts; the one that matters to hosts is `--json-schema` reporting success after a content-filter stop.
3. **Going to 354 or later is a separate decision.** It moves default Opus and Sonnet to 5.6 on most plans and providers. The changelog text for 355 and 356 is only "Bug fixes and reliability improvements".
4. **The automatic `crossCheck` is unreliable in both directions.** Use the strict lists below.
5. **Some real changes are in no changelog line:** `claude accept-program`, a new meaning for `--strict-mcp-config`, untrusted folders in `claude mcp list`/`get`, 11 sandbox settings and many wire fields.

**Evidence.** Each item cites its version section in `reference/changelogs/CHANGELOG.md` (2.1.N) or `SDK-CHANGELOG.md` (0.3.N). "Verified" means the line exists. I confirmed the behaviour itself only where a recording, help page or type is named.

## Counts (recomputed from the range files)

| | Release sections | Bullets | By kind |
| --- | --- | --- | --- |
| CLI | 18 | 2,155 | Fixed 1,366, Changed 304, Added 254, Improved 212, Removed 7, Updated 7, other 5 |
| SDK | 22 | 159 | Fixed 55, Added 38, Changed 35, Updated 23, Deprecated 5, Removed 2, Breaking 1 |

- 338, 342, 343 and 344 have no CLI section; their SDK sections say only "parity". 350 and 351 say only "Bug fixes".
- 634 CLI bullets carry a bracketed product tag, 474 of them `[VSCode]`. The other 1,521 cover the CLI, platforms, runner, gateway and mods.
- 23 bullets are marked "(breaking…)", 17 of them for the self-hosted runner. 26 name a regression.

## B: breaking for some hosts

| Ver | Change (quote) | Host action |
| --- | --- | --- |
| 347 | "read-only Bash commands with shell syntax, such as `$` or brackets, now need the app's permission". 0.3.347 adds `acceptEdits` commands, comments, assignments, newlines and non-ASCII letters; "`dontAsk` or no callback denies them" | Always answer `can_use_tool`; expect more prompts; add Bash allow rules for unattended runs |
| 347 | `Bash(rm *)`, `Bash(sed *)` "no longer cover those commands when `xargs` runs them" | Review allow lists |
| 340 | "accept edits mode to ask before every `mv`" | Prompt, or add `Bash(mv *)` |
| 337 | Runs "end with `is_error: true` and exit 1 when auto mode could not check an action" | Read `permission_denials[].auto_mode_unchecked`; opt out with `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR=1`. If a person answers, set `askWhenAutoModeCannotCheck` (339) |
| 341, 348 | `claude -p` stops "before continuing another account's or API key's session (rolling out)"; 348 adds a Claude plan's chat continuing on a Console key | Offer a choice, then use `--allow-account-switch` (new in `claude.txt` help) or `--fork-session` |
| 347 | With `CLAUDE_CONFIG_DIR` set, "`~/.claude` instructions stop loading" | If the host sets it, import `@~/.claude/CLAUDE.md` and link `rules` |
| 353 | With `ANTHROPIC_AUTH_TOKEN` and a custom `ANTHROPIC_BASE_URL`, only `ANTHROPIC_API_KEY`, `apiKeyHelper` or a custom header sets `x-api-key` | Set one if the proxy answers 401 |
| 347 | TLS refuses CA certificates not marked as a CA, or limited to another use | Reissue company certificates |
| 0.3.333 | `mcpServersDelivery` defaults to `'initialize'` (`sdk.d.ts` 353: `@default 'initialize'`) | TS hosts: a CLI below 2.1.326 needs `'argv'`; wrappers that filter `--mcp-config` no longer see the servers |
| 333 | `--allowedTools`/`--tools` "stop the launch on some lists given as several values" (old tool names and bare `*` fixed in 337) | Pass one comma-separated value |
| 346 | `claude -p` with text or JSON output exits 1, not 0, when a skill or command can't build its prompt | Handle the exit code |
| 352 | XAA sign-in removed: `--xaa`, `claude mcp xaa`, `oauth.xaa`, `xaaIdp` | Remove. `--issuer` and `--id-token` went too (`diff-bin`; Inferred to be the same change) |
| 339 | Binaries "ignore `BUN_INSPECT` and most `BUN_OPTIONS`" and need a stack limit of at least 540 KB; Linux may fail to start with `vm.overcommit_memory=2` | Check spawn limits and containers |

## R: host must adapt

**Messages and turn flow**
- **348:** a partial reply's `message_stop` now comes before the interrupt notice (0.3.348). Recorded in `mock/interrupt`: the order is reversed between 331 and 353. Don't depend on either order.
- **352 (Inferred link):** plan mode no longer asks for approval of a blank plan. In `mock/plan_mode`, `ExitPlanMode` with the plan only in its input now returns an error ("The user was not shown your plan…") and sends no `can_use_tool`.
- **333:** SDK sessions end background commands, monitors and wakeups once the host is gone, and send more `keep_alive` lines. Keep stdin open. `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` opts out.
- **345:** tool calls written after `AskUserQuestion` in the same reply are skipped once it is answered.
- **349:** a sandboxed command to a site not yet allowed "fails at once; a card asks after the turn". `can_use_tool.non_blocking` is typed for this kind of late ask (Inferred link). Accept permission requests after a turn ends.
- **346:** `slash_commands` order changed. **341:** `plugin_errors` also lists missing managed plugins.
- **349, 352:** `PostToolUse` hooks see little or no output from commands moved to the background.
- **335:** plugins fetched on a headless first start may not load until a later start.
- **348, 347, 341:** new stderr warnings (managed hook failed, sign-in expiring, managed plugin missing). Don't treat stderr as failure or merge it into stdout.

**Permissions, sandbox and hooks**
- **345:** auto mode checks sandboxed Bash like any other command; `autoAllowBashIfSandboxed` no longer approves it. Auto mode also ignores approvals from skill, command and agent hooks.
- **340:** auto mode can block MCP browser actions even when a rule allows them.
- **341:** sandboxed commands can't read saved SSH or cloud logins by default (`sandbox.credentials.preset: "none"` restores this).
- **349:** `git status`, `diff` and `log` ask when only a folder inside the repository is trusted. Trust the top folder.
- **349:** sandboxed sessions run shell start-up files in an empty folder, so project aliases don't load.
- **346:** the sandbox keeps Claude Code's own program read-only, so `npm ci` in a project that installs the SDK must run outside it.
- **353:** `disableAllHooks` in user settings beats a project's `settings.json`, but not `settings.local.json`.
- **353:** `mcp_tool` hooks can block when their server is lost. 354 changes this to a retry.
- **348:** `!` lines in skills that use piped arguments are left for Claude to run.
- **340:** skills, commands and agents with frontmatter over 64 KB don't load.
- **332:** mid-turn messages count as the user's from Opus 4.8 on where feature flags aren't fetched. Mark relayed text `isSynthetic: true`.

**Defaults and limits**
- **334:** auto-compact is near 400K on most 1M models (rolling out). Override with `modelSettings.<model>.autoCompactWindow`.
- **349:** concurrent subagents go from 20 to 64 (32 with 4 GB of memory or less). Set `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` to cap cost.
- **347:** the first-response wait on gateways and clouds ends at 5 minutes (`CLAUDE_STREAM_IDLE_TIMEOUT_MS`), and one more beta header is sent.
- **352:** proxy rules should match the `/v1/messages` prefix.
- **332:** on Foundry the default model and `sonnet` are Sonnet 5.5; `sonnet` on Vertex is too.
- **340:** an expired Team or Enterprise login usually stops, with no fallback to a saved Console sign-in.

**Scripts and TypeScript SDK**
- **346:** `claude mcp get` prints `[REDACTED]` for secrets. **345:** `claude login`/`logout` only point to `claude auth …`.
- **0.3.346:** prompt streams refuse control messages with a `TypeError`.
- **0.3.347:** a last output line without a newline is ignored; the `SendFeedback*` types are gone.
- **0.3.339:** the `ClaudeDesign*` types are gone.
- **0.3.332:** `setPermissionMode()` returns `{ mode }`.
- **0.3.340:** deprecates the MCP SDK v1 peer dependency.

## A: worth adopting
- 353: `earlier_results` in `-p --output-format json`.
- 335: `Interrupt` hook. 348: `attachments` in `UserPromptSubmit`. 345: `model` and `context_window` in hook input.
- 337: `reason: "unfinished_at_resume"` on `task_notification`. 334: `duration_ms`, and startup failure `resume_target_not_found`. 333: `description` on `tool_progress`.
- 348: `usage_limit` on `api_retry`. 347: `skippedForFailedBackup` from `rewindFiles()`.
- 0.3.345: `settingsDelivery: 'initialize'`, which keeps settings off the command line and will become the default.
- **For your UI:** the extension fixed prompts approved by accident, by a double Enter (345) or by a typed number or Enter in Find (348). Since 341 it leaves keyboard focus in the message box. Check your UI for the same faults.

## Security-relevant reasons to upgrade
- 347: refuses `rm` of the home folder, disk or system folders, even in scripts (not on self-hosted runners or with a temporary config folder). 353: refuses `find` with both `-prune` and `-delete`, which deleted files in the pruned folder.
- 341: credential stores hidden from sandboxed commands; MDM and `managed-settings.json` rules no longer ignored when server settings hold nothing valid; asks before using an untrusted repository's worktree.
- 345: invalid managed `sandbox` values are no longer ignored.
- 347: auto mode no longer ignores what the user says when it decides what to allow.
- 346: Linux sandbox uses the system `bwrap`/`socat`, not whatever is first on `PATH`.
- 348: stopping a command no longer risks killing an unrelated process with a reused ID.
- 336: a finished tool call no longer re-runs when its permission answer is repeated (transcripts over 5 MB). Relevant to hosts that resend answers.

**Reliability fixes hosts may have worked around**
- Lost history on headless resume (352).
- `-p` result holding only the last text block (352), or empty after a model fallback (353).
- `-p` losing the end of piped output (333).
- Transcript missing a tool result after SIGTERM (335).
- Stop not ending a running Bash command after a message interrupted the turn (353).

## Silent changes (no changelog line)
- **`claude accept-program [path]`** (new help page): "Let Claude Code run a moved or newly installed program, such as git or bwrap." Pool strings suggest Claude Code avoids programs in folders a session could write to (Inferred). **U:** test hosts that put their own `git`, `gh` or `bwrap` on `PATH`.
- **`--strict-mcp-config`** help now says "Only use built-in MCP servers and those from `--mcp-config`". **R:** expect built-in servers.
- **`claude mcp list`/`get`** (help): in untrusted folders, user, plugin and managed stdio servers are not started and show "Not checked".
- **Settings (11):** `sandbox.limits`; `sandbox.filesystem.{allow,deny}`; `sandbox.network.{allow,ask,covers,deny,trustGitOverSsh}`; `sandbox.network.tlsTerminate.{excludeDomains,extraCaCertPaths,onlyWhereNeeded}`. Also `sandbox.enabled` (description): where the host does not trust the folder, project settings can't loosen the sandbox.
- **SDK types:**
  - terminal reasons `conversation_ended`, `five_hour_line_reached`; startup failure `org_signin_ended`;
  - `can_use_tool.non_blocking`; `initialize` reply `resumes_deferred_tool` (keep stdin open until that result);
  - `list_permission_rules.liveReply`; Bash and Monitor `allowed_domains`.
- **Recorded only (the shape diff):** `written_at` on most messages; `work_in_flight`, `host_worded_asks`, `host_worded_ask_rules` in the `initialize` reply; `tool_result_meta[]` `stop_kind`, `remedy`, `call_ended`, `parts`, `write_kind`; `task_notification.failure` and `report_message_uuids`; `result.tool_calls`.
- **Hidden flags:** `--args-from-env`, `--commit-format-refused`, `--locked-off`, `--magic-file`, `--trust-only`.
- **Wire literals:** all 9 new `subtypeLiterals` in `diff-bin`, such as `ask_remote_control` and `subagent_file_changes`. `decide_held_peer_message` and `set_peer_delivery` date from 2.1.332.
- **Environment variables:** the changelogs name only 4 of the 78 added in `diff-bin` (some of the 78 are guessed names).

**`crossCheck` errors:** it calls `--xaa` silent, though 352 explains it. It calls `--trust-only` and `/daemon` explained, though no line mentions either.

## Named in a changelog but missing from the diffs
Mostly gaps in the extractors, not missing features. These are in the 353 binary and not in 331's:
- `earlier_results`: also not in `sdk.d.ts`, and not recorded. **U** for its shape.
- `allowedAdminConsoleOrgUUIDs` (336): not in the settings schema or `sdk.d.ts`. **U** for hosts that validate settings.
- `BASH_DEFAULT_BACKGROUND_TIMEOUT_MS`, `OTEL_LOG_SYSTEM_PROMPTS`, `OTEL_LOG_TOOL_NAMES`.
- `rewritten_by_plugin` (since 2.1.332).

## Regressions: is 353 a good stop?

**Broken and fixed inside the range**

| Broken in | Fixed in | What |
| --- | --- | --- |
| 333 | 337 | launches stopped by old tool names or `*` in `--allowedTools` |
| 333 | 352 | `X=1; ls` refused with `-p` early in a session |
| 335 | 336 | session stops answering |
| 347 | 348 | HTTP MCP servers lose tools; gateway failures on a new beta header; repeated sends |
| 347 | 349 | long heredoc commands blocked |
| 348 | 353 | subagents start in an empty folder after a rename |
| 352 | 353 | an invalid managed `sandbox` value such as `false` blocks all sites on macOS |

353 is therefore better than npm `stable` (352) for the 348 and 352 regressions.

**Introduced in 353, fixed or reverted in 354**
- `-p --json-schema` reports success when the content filter stopped the reply. **Host: validate structured output yourself.**
- `SubagentStop` hooks could block structured output (reverted). Don't build on it; use a `PreToolUse` hook on `StructuredOutput`.
- The second confirmation for MCP sign-ins that Claude starts (reverted).
- npm updates fail when the home path contains a backslash; self-hosted git reads fail on a split index.

**Older regressions still in 353, fixed in 354**
- `/code-review --base` reviews the wrong branch (349).
- Read-only subagents receive the user's recent messages in auto mode (347).
- Windows "EMFILE" errors with hundreds of worktrees (348).

**Other 354 headless fixes that 353 lacks (origin version not stated)**
- `-p` exits before a background subagent reports, or stops background agents after 10 minutes while a wakeup is pending.
- `-p` exits 1 with "No messages returned from query" when a usage-limit update follows the result. **Host: trust a `result` already received over the exit code.**
- `--json-schema` returns nothing when `--agent` names an agent with a `tools` list.
- Every later message fails behind some gateways after a command prints NUL bytes.

**Cost of going to 354 or later:** Opus and Sonnet 5.6 become the defaults on most plans and providers, starting at medium effort, and the default Opus requires data retention. To hold the models, set `ANTHROPIC_DEFAULT_OPUS_MODEL` and `ANTHROPIC_DEFAULT_SONNET_MODEL`.

## Not determined
- Which account states the "rolling out" items (account-switch stop, 400K auto-compact) already reach.
- What 350, 351, 355 and 356 changed; what 338 and 342–344 contained.
- When `accept-program` blocks a program in headless mode.
- Exit code and output of the account-switch stop: no recording covers it.
