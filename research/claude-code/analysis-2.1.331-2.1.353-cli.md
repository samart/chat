# Claude Code 2.1.331 → 2.1.353: CLI command line, environment and settings

Analyst report for the [differential spec](../../spec/differentials/claude-2.1.331-to-2.1.353.md), 2026-12-22. Where the two differ, the differential spec is the corrected version.

> **Lead's note:** the gap reported below in `pool.envVars.new` was real and is fixed: `tools/extract-bundle-pool.py` now checks every readable name directly, and the committed manifest lists 147 confirmed new names instead of 78.

## Summary
1. **Breaking for a host that resumes sessions:** `claude -p --resume` now stops when the session belongs to another account or an API key (2.1.341, "rolling out"; widened in 2.1.348). `--allow-account-switch`, `CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG=1` or `--fork-session` gets past it.
2. The only flags removed are the experimental XAA ones (2.1.352). All 13 "prefixOnly" flags still exist. The Go client uses none of the removed names.
3. No setting was removed. 20 were added and 31 reworded; most of the new ones are admin or sandbox settings.
4. Slash commands: the three `/design-*` commands are gone (2.1.349) and `/release-notes` is now `/changelog` (2.1.345). The recorded headless command list has the same 44 names in both versions.
5. Binaries have been compiled ahead of time since **2.1.339**, and the changelog says so. **`pool.envVars.new` in the 353 manifest misses many new variables. Fix it before it is committed.**

## Command line and help pages

**B: account check on resume.**
- Changelog 2.1.341: "Changed `claude -p` to stop before continuing another account's or API key's session (rolling out)". 2.1.348 adds a Claude plan's chat continuing on a Console API key.
- Help for `--allow-account-switch`: "only works with --print". The binary holds "To continue on the current sign-in, add --allow-account-switch (same session)".
- `SDKStartupFailureReason` in 353 has no value for this case, and neither the SDK nor the extension bundle contains the flag. The form of the stop (stderr or result) is not verified.
- Host: treat an early exit on resume as possibly this case, ask the user, then respawn with the flag or with `--fork-session`. Don't set the variable silently. Verified, except the form of the stop.

**R: `--strict-mcp-config`** now reads "Only use built-in MCP servers and those from --mcp-config" (`claude` and `claude agents`).
- The changelog has no line for it. In the mock recordings, `mcp_servers` in init is the same in both versions (`[]`, or only `probe_stdio`).
- So the wording is Verified, but a runtime change is not shown; it may only describe existing behaviour.
- The Go client passes this flag (`args.go:149`). Don't assume it excludes built-in servers.

**A / I: other help differences (Verified)**

| Change | Version | Class |
| --- | --- | --- |
| New `claude accept-program [path]`: lets Claude Code run a moved or newly installed program such as git or bwrap; no path lists what changed. Binary messages tell users to run it when git, gh or a sandbox helper is refused | not in changelog | A: show the message, link to the command |
| `mcp add --web`: adds the server as a claude.ai connector, not to local config. In 331 it existed as a hidden flag | 2.1.335 | I |
| `mcp list` / `mcp get`: in an untrusted folder, user, plugin and managed stdio servers are not started and show "Not checked" | not in changelog | R if the host parses this output |
| `mcp get` prints `[REDACTED]` for secret headers and env values | 2.1.346 | R if parsed |
| `gateway --check config`: validates the file and exits | 2.1.334 | I |
| `plugin disable --all` leaves default-on built-ins alone | 2.1.353 | I |
| `--teleport` help now says "session ID or link" | 2.1.341 | I |
| `doctor`, `attach`, `plugin test`: wording only | | I |

**I: XAA removed (2.1.352).** From the 331 source:
- `--xaa` was on `claude mcp add`, `--issuer` on `claude mcp xaa setup`, and `--id-token` on the XAA login subcommand.
- `CLAUDE_CODE_ENABLE_XAA` and `MCP_XAA_IDP_CLIENT_SECRET` are also gone from the variable registry.
- The changelog says these servers "now use normal OAuth sign-in in `/mcp`". `--client-id`, `--client-secret` and `--callback-port` remain.
- `inferenceIdpOidc` is for gateway sign-in and does not replace XAA.

**No change: the "prefixOnly" flags.** They were flagged only because the next pool string starts with a letter or `--`.
- In 353 help: `--brief`, `--include-hook-events`, `--exclude-dynamic-system-prompt-sections`, `--no-scaffold`, `--available`.
- Whole literals in the pool: `--plan-mode-required`, `--reply-on-resume`, `--include-unsupported-models`, `--result-format`, `--deep-link-origin`, `--host-auth-is-org-sign-in`.
- `--init` and `--interview`: Inferred, prefix match only.
- The Go client uses only `--include-hook-events`, which is safe.

**`--allowedTools` / `--tools`:** 2.1.333 stops the launch on some lists given as several values (partly fixed in 2.1.337). The Go client already joins with commas (`args.go:125-134`). No action.

## New hidden flags
- `--args-from-env` with `CLAUDE_CODE_ARGS_FROM_ENV` (Verified in `sdk.mjs`): the SDK puts the argument list as JSON in the variable and passes only this flag. It falls back to normal argv above 120,000 bytes or on a NUL. It is used only when the internal option `argsInEnvironment` is set, which is absent from `sdk.d.ts`. **A**, Observed: it keeps settings and tokens out of the process list.
- `--session-args-file`: "an option that only a self-hosted runner sets". I.
- `--trust-only` (on `workspace-trust`) and `--locked-off` (on list commands): the extension uses both. Observed, I.
- `--include-nits` and `--include-pre-existing` are `/code-review` arguments, not CLI flags.
- `--health-host` and `--hide-token-from-sandbox` are for self-hosted runners. `--only-plugins` and `--dangerously-skip-sandbox` belong to `remote-control`.
- `--commit-format-refused` (an internal git marker) and `--magic-file` (it sits among regex text) are not CLI flags. Inferred.

## Environment variables

**Worth knowing for a host**

| Variable | Meaning | Evidence |
| --- | --- | --- |
| `CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG` | Turns off the account check | changelog 2.1.339, 2.1.341 |
| `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR` | Opts out of `is_error: true` and exit 1 when auto mode could not check an action | 2.1.337 |
| `CLAUDE_CODE_RESTORE_CONFIG_FROM_BACKUP` | `claude -p` restores a damaged `~/.claude.json` | 2.1.348 |
| `CLAUDE_CODE_AWAIT_FIRST_MESSAGE` | Boolean. The process starts no turn of its own until the host's first message | binary log text |
| `CLAUDE_CODE_WEB_SEARCH_MODEL` | Model that runs web searches | 2.1.349 |
| `CLAUDE_CODE_CUSTOM_HEADERS_HELPER_TTL_MS` | Refresh time for `customHeadersHelper` | settings schema |
| `CLAUDE_CODE_ENABLE_BG_SHELL_PRESSURE_REAP` | An idle headless session stops background commands on low memory | SDK changelog |
| `CLAUDE_CODE_SPEND_TAGS`, `..._ORGANIZATION` | The extension sets both together; an empty string clears | `extension.js` |
| `CLAUDE_CODE_HOST_STARTED_TO_SIGN_IN` | The extension sets `1` on a login-only process and removes it otherwise | `extension.js` |
| `CLAUDE_CODE_HOST_HONORS_DEFAULT_TO_NO_IN_CHROME` | The extension always sets `1`; meaning Inferred | `extension.js` |

**Inferred from name and type only; don't set:**
- `CLAUDE_CODE_EXIT_CAUSE_ON_STDERR` (boolean)
- `CLAUDE_CODE_STOP_HOLD_SECONDS` (integer 0-120)
- `CLAUDE_CODE_RESUME_TRANSCRIPT_PATH` and `CLAUDE_CODE_HOST_LANGUAGE` (strings)
- `CLAUDE_CODE_SPEND_PROJECT` (string, since 2.1.332)
- the other `CLAUDE_CODE_HOST_*` names

**R: `CLAUDE_CONFIG_DIR` (breaking, 2.1.347).** When it is set, `~/.claude` instructions stop loading. A host that sets it must import `@~/.claude/CLAUDE.md` and link `rules`.

**R: `x-api-key` (2.1.353).** With `ANTHROPIC_AUTH_TOKEN` and a custom `ANTHROPIC_BASE_URL`, only `ANTHROPIC_API_KEY`, `apiKeyHelper` or a custom header now sets it. Proxies may answer 401.

**Changed default (2.1.349):** concurrent subagents went from 20 to 64 (32 with 4 GB of memory or less). `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` sets it.

**Gone:** the manifest lists 32 names and the readable registry a few more (for example `USE_API_CONTEXT_MANAGEMENT`). None appear in `spec/`, `claude-cli-go/`, `design/` or `proto/`. Some manifest entries (`..._TASKS0`, `..._CAPABILITIES4`) are old-binary extraction noise. No host action.

**Manifest gap (for the lead).** `sdk.mjs` and `extension.js` both contain a readable registry, `NAME:()=>`.
- Comparing versions gives 222 new names, a few of them code constants. Well over 100 are missing from the 353 manifest's `envVars`, including `CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG`, `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR` and `CLAUDE_CODE_RESTORE_CONFIG_FROM_BACKUP`.
- A byte search finds those three in 353 and not in 331.
- Likely cause: `added()` in `extract-bundle-pool.py` drops a glued candidate that starts with an old name, before it tries the registry.

## Settings (`claude-code-settings.schema.json`)

**New**
- `customHeadersHelper` (2.1.341): a command that prints headers as JSON for model requests. Managed and user settings only; it overrides `ANTHROPIC_CUSTOM_HEADERS`. **A** for gateway users.
- `lockedEffortLevel` (2.1.340, managed only): overrides `/effort`, `--effort`, `CLAUDE_CODE_EFFORT_LEVEL` and skill or agent effort. **R**: the effort picker may have no effect.
- `pluginRedirects` (2.1.352, managed): moves users to a new plugin id.
- `inferenceIdpOidc` (2.1.347, managed): gateway sign-in through an identity provider.
- `permissions.webFetchAllowRulesSkipAsk` (2.1.345, managed): allowed sites are fetched without asking even when "WebFetch" is in the ask rules.
- Sandbox, general: `allowManagedExcludedCommandsOnly` (2.1.345), `allowNewRepositories` (macOS), `limits` (`all`, or `network` on macOS only), `filesystem.allow` and `filesystem.deny`.
- `sandbox.credentials.preset`: **the default, `standard`, stops sandboxed commands reading SSH, AWS, gcloud, Azure, GnuPG and similar stores. R** for sandbox users: such commands can start failing. `none` turns it off.
- Sandbox, network: `allow`, `ask`, `deny`, `covers` (macOS; `everything` also holds WebFetch and turns the sandbox on), `allowLocalPorts`, `trustGitOverSsh`, `tlsTerminate.{excludeDomains,extraCaCertPaths,onlyWhereNeeded}`.

**Changed meaning**
- `modelPricing`: separate `cacheWrite5m` and `cacheWrite1h` (the old `cacheWrite` fills either) plus `longPrompt`. It changes `total_cost_usd`.
- `feedbackDrafts`: deprecated.
- `precomputeCompactionEnabled`: default stated as true, false on Enterprise.
- `sandbox.enabled`: in a non-interactive session in a folder the host doesn't trust, project settings can't loosen the sandbox.
- `sandbox.autoAllowBashIfSandboxed`: approves nothing in auto mode.
- `permissions.blockReadsOutsideWorkingDirectories`: in auto mode the classifier may decide instead of asking.
- `crossSessionInbound`: SDK sessions with `CLAUDE_CONFIG_DIR` and no user settings refuse messages from other config directories.
- The rest is wording, mostly Claude Desktop scope. `desktopMcpServersListScope` changed since 2.1.332.

## Slash commands
- **R:** `/design-login`, `/design consent` and `/design revoke` were removed in 2.1.349. The webview bundle had 7 `design-login` literals in 331 and has none in 353. Drop it from spec line 449.
- `/daemon`: its description "Manage background services and routines" is gone and the changelog doesn't mention it. Removed or reworded; Inferred.
- `/release-notes` is now `/changelog` (2.1.345); the old name works.
- New: `/access` (2.1.335), `/eval-builder` (2.1.347), `/code-review --stack` (2.1.352). `/remote-control <message>` now sends the message (2.1.347).
- Initialize replies: the same 44 names. Command entries can now carry `menuDescription` (short text), `hostLineRunsOwn`, `source` and `descriptionEnding`. **A:** show `menuDescription` in the picker.

## Binary packaging
- Changelog 2.1.339: "Changed the binaries for every platform to be compiled ahead of time; they ignore `BUN_INSPECT` and most `BUN_OPTIONS` flags, and on Linux and macOS need a stack limit of at least 540 KB".
- Size went from 381 MB (331) to 337 MB (353). There was no 2.1.338 changelog entry.
- **R** for a host that reads strings from the binary: names can be tested for presence, but there is no code and there are no reliable string ends. Use help pages, `sdk.d.ts`, the initialize reply and the bundle registry.
- Host: don't rely on `BUN_OPTIONS`, and check `ulimit -s` in containers.

## Not determined
- How the account stop appears on stream-json. A two-account recording is needed.
- The first version of the `--strict-mcp-config` wording, `accept-program` and "Not checked".
- Whether `/daemon` still exists in the terminal.
- Runtime effect of the "Inferred" variables.
- The local privacy hook refused three of my searches as possible email exposure. They held no email address and used no network. I got most of the facts with narrower commands. The per-bundle count for each prefixOnly flag was not done, so that claim rests on help pages and pool text.
