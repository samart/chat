# GitHub Copilot CLI 1.0.117: command line and configuration surface

## Summary

1. **Parsing happens in native code.** Clap-style Rust code in `prebuilds/darwin-arm64/cli-native.node` parses every flag and subcommand (`cliParseHost`) and also produces all help text. `cli-main.js` only reads the parsed result. To diff flags between versions, diff `--help` output and the argument-definition strings in `cli-native.node`.
2. **Flags and subcommands.** `copilot --help` lists 17 subcommands (with 34 nested subcommands below them) and 77 root long flags. Another **43 root flags are hidden**, and 4 renamed or removed flags now fail with a message. Most of them start programmatic or host modes: `--headless`/`--server`, `--stdio`, `--port`, `--ui-server`, `--managed-server`, `--host-ahp`, `--ahp`, `--auth-token-env`, `--no-auto-login`, `--session-idle-timeout`, `--new-session-id`. There is one hidden subcommand, `taskbar-selftest`. The documented programmatic modes are `--acp` and `-p … --output-format json`.
3. **Non-interactive mode** is `-p/--prompt` or piped stdin. It prints text or JSONL (session events plus a final `{"type":"result",…}` line). The exit code is **0 or 1**, or 128+N on a signal (129/130/131/143). Any tool request that would prompt is **denied** unless `--allow-tool` rules, `--allow-all-tools`/`--yolo` or `--assisted-approval` allow it.
4. **Permissions** use `kind(argument)` rules: `shell(git:*)`, `write(path-glob)`, `read(path)`, `url(domain)`, `memory`, `<mcp-server>(tool)`. Deny rules beat every allow, including `--yolo`. Paths are limited to the working directory and temp unless `--add-dir` or `--allow-all-paths` is given. URLs default to `https://`.
5. **Configuration and auth.** Config lives in `$COPILOT_HOME` (default `~/.copilot`): `settings.json` (220-entry settings catalog embedded in the binary), `config.json` (CLI-managed state, trusted folders, accounts), `mcp-config.json`, `lsp-config.json`, `permissions-config.json`, `providers.json`, `session-state/`. Managed policy can come from `/Library/Application Support/GitHubCopilot/managed-settings.json`, MDM or the server. Auth precedence: `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` > `GITHUB_TOKEN` > stored OAuth login (keychain, or plain text in `config.json`) > `gh` CLI token. Login uses a browser loopback flow on desktops and the device-code flow on remote machines and CI. Models come from a server catalog; 33 model IDs appear in `copilot help config`.

Checked 2026-11-30 against npm `@github/copilot` 1.0.117 (darwin-arm64), extracted under `reference/copilot-1.0.117/` (gitignored). The binary was run only for help and version text. Each run used `env -i HOME=<throwaway> PATH=/usr/bin:/bin`, a 20-second alarm and stdin from `/dev/null`. No prompt was sent, no login was attempted, and no user configuration was read.

Related notes: protocol and transports (JSON-RPC, ACP, AHP, event stream) are in [protocol.md](protocol.md). Tools, agents, hooks, MCP and sandbox internals are in [runtime.md](runtime.md). This note does not repeat them.

**Evidence tags.** **Verified** means a quoted literal from help output or a named file, or an observed run. **Inferred** means a reading of surrounding code or naming that no single literal proves.

| Short name | Meaning |
| --- | --- |
| `help` | Output of `copilot --help` (1.0.117) |
| `help <topic>` | Output of `copilot help <topic>` |
| `<cmd> --help` | Output of that subcommand's `--help` |
| CN | `app/package/prebuilds/darwin-arm64/cli-native.node`: clap argument definitions, validation messages, help topics |
| RT | `app/package/prebuilds/darwin-arm64/runtime.node`: agent runtime, settings validation, managed-settings schema |
| CM | `app/package/cli-main.js`: JS launcher and UI that consume the parsed options |
| SEA | `app/package/sea-loader.js`: single-executable loader that unpacks the app |
| SDK | `app/package/copilot-sdk/index.js`: bundled SDK, which shows how a host spawns the CLI |
| API | `app/package/schemas/api.schema.json` |

---

## 1. How the CLI starts

| Step | What happens | Evidence |
| --- | --- | --- |
| npm shim | `@github/copilot` `bin.copilot = npm-loader.js`. It resolves `@github/copilot-<platform>-<arch>` (on Linux it tries `linuxmusl` first), spawns that binary with inherited stdio, and forwards SIGINT, SIGTERM, SIGHUP and SIGQUIT. | Verified: `loader/package/package.json`, `npm-loader.js` (`import.meta.resolve(\`@github/copilot-${r}-${process.arch}\`)`) |
| SEA binary | `bin/package/copilot` is a Node single-executable app. On first run it unpacks the app to `<cache>/pkg/<platform>/<version>/` (on macOS, `~/Library/Caches/copilot/pkg/darwin-arm64/1.0.117/`). `COPILOT_PKG_CACHE_HOME` or `COPILOT_CACHE_HOME` override the location. | Verified: SEA `tl=process.env.COPILOT_PKG_CACHE_HOME?…join(…,"pkg"):process.env.COPILOT_CACHE_HOME?…`; observed in the throwaway HOME after `--help` |
| Version shortcut | `--version` and `--binary-version` are answered by the SEA loader before the app loads. `--binary-version` prints `Copilot binary version: 1.0.117`. | Verified: SEA `process.argv.includes("--binary-version")` |
| Auto-update | A **newer version already in the package cache can run instead of the binary you launched**, unless you pass `--no-auto-update` or `--prefer-version`, or set `COPILOT_AUTO_UPDATE=false`. Updates are off by default in CI (`CI`, `BUILD_NUMBER`, `RUN_ID`, `SYSTEM_COLLECTIONURI`). | Verified: SEA `nn(){return!(process.argv.includes("--no-auto-update")\|\|process.argv.includes("--prefer-version")\|\|pl())}`; `help environment` (`COPILOT_AUTO_UPDATE`) |
| Parse | `index.js`/`app.js` call `cliParseHost` and `cliStaticCommandOutput` in `cli-native.node`. Help, version and static output return `{kind:"output",text,stream,exitCode}`. Otherwise they return `{kind:"run",rootOptions,command:{name,options}}` and the app loads `cli-main.js`. | Verified: `app.js` `x.cliStaticCommandOutput(n)`, `…else await import("./cli-main.js")`; CM `KIt()` |

**Version-tracking note.** Any run used for surface tracking should pass `--no-auto-update` (or set `COPILOT_AUTO_UPDATE=false`) and a throwaway `COPILOT_HOME`/`HOME`. Otherwise the cache can switch which version actually runs. (Inferred from the SEA code above.)

---

## 2. Subcommands

All Verified from `copilot --help` and each `<subcommand> --help`.

| Command | Arguments and options | Purpose |
| --- | --- | --- |
| `app` | none | Open the GitHub Copilot desktop app in the current directory |
| `login` | `--device-code`, `--web-flow`, `--with-token` (token on stdin), `--host <host>` | OAuth sign-in (section 7) |
| `help [topic]` | Topics: `acp billing commands config environment extensions hooks input limits logging lsp mcp monitoring network parallel-work permissions providers providers-env providers-local sandbox sessions skills timeline` | Help pages (23 topics) |
| `init` | `--disable-client-telemetry`, `--no-eager-powershell-resolution`, `--no-experimental` | Generate `.github/copilot-instructions.md` using read-only tools |
| `config [key] [value]` | `--global` (default), `--repo` (`.github/copilot/settings.json`), `--local` (`.github/copilot/settings.local.json`), `--list`, `--json`, `--rm` | Read or write settings. An unset key exits 1. List values are appended. Secret values are redacted |
| `update [channel]` | `stable` \| `prerelease` | Download the latest version |
| `version` | none | Show the version and check for updates (makes a network request) |
| `workflow run <name>` | `--args <json\|@path>`, `--output-format text\|json`, `--result-file <path>`, `-s/--silent` | Run a registered dynamic workflow (experimental; needs extensions) |
| `sessions import <transcript.jsonl>` | `--dry-run`, `--name`, `--output json`, `--working-directory <path>` | Import a "semantic session" JSONL |
| `memories import <memories.jsonl>` | `--dry-run`, `--on-conflict skip\|error` (default `error`), `--output json` | Import memories |
| `plugin install [source]` | `source` = `plugin@marketplace` \| `owner/repo` \| `owner/repo:path` \| `https://…` \| `ghapp://air/install?…`; `--from-github <resource@revision>`, `--descriptor-digest`, `--bundle-digest`, `--schema-version` (default 1.0.0) | Install a plugin |
| `plugin uninstall <name>`, `plugin update [name] [--all]`, `plugin list [--json]`, `plugin enable <name>`, `plugin disable <name>` | | Manage plugins. The built-in marketplace is `awesome-copilot` (`github/awesome-copilot`) |
| `plugin marketplace add <source>`, `remove <name> [-f/--force]`, `list [--json]`, `browse <name> [--json]`, `update [name]` | | Manage marketplaces |
| `mcp list [--json]`, `mcp get <name> [--json] [--show-secrets]` | | Show MCP configuration (not live status) |
| `mcp add <name> [url-or-command-and-args]...` | `--transport stdio\|http\|sse` (default `stdio`), `--env KEY=VALUE`, `--header "K: V"`, `--tools <list>` (default `*`), `--timeout <ms>`, `--json`, `--show-secrets` | Add a server to `~/.copilot/mcp-config.json`. Give the command after `--` |
| `mcp remove <name>`, `mcp enable <name>`, `mcp disable <name>` | | Edit user MCP config and `disabledMcpServers` |
| `skill list [--json]`, `skill add <source> [--project]`, `skill remove <name-or-directory>`, `skill enable <name>`, `skill disable <name>` | | Manage skills |
| `instruction list [--json]` | | List the instruction sources a session would load |
| `lsp list [--json]` | | List configured language servers |
| `sandbox ca status\|rotate\|remove\|create\|trust [certificate] [--allow-host <host>]` | | Manage the credential-proxy certificate authority. `status` exits 0 (trusted), 1 (error), 3 (not trusted), 4 (unsupported), 5 (must rotate) |
| `completion <shell>` | `bash` \| `zsh` \| `fish` | Self-contained completion script |

**Hidden subcommand.** `taskbar-selftest` ("Diagnose the Windows taskbar-presence (Forerunner) pipeline … Intended to be launched under package identity"). Verified: CN `taskbar-selftest`, `RootTaskbarSelftestArgs`. A JS launcher list also accepts `workflows` next to `workflow`: CM `JQn=new Set(["app","completion","help","init","login","mcp","plugin","update","version","workflow","workflows"])`. Whether `workflows` is a clap alias is Inferred.

---

## 3. Root flags

### 3.1 Public flags (in `copilot --help`)

All Verified from `help`. The argument column uses the help's value names. "Repeatable" means the help says "can be used multiple times" or the flag takes `[<x>...]`.

| Flag | Argument and default | What it does |
| --- | --- | --- |
| `-p, --prompt <text>` | | Non-interactive run that exits when done (section 4) |
| `-i, --interactive <prompt>` | | Start interactive mode and run this prompt |
| `-s, --silent` | | Print only the agent response, with no stats |
| `--output-format <format>` | `text` (default) \| `json` (JSONL) | Output format |
| `--stream <mode>` | `on` \| `off` | Streaming mode (setting `stream` defaults to true) |
| `--attachment <path>` | repeatable | Attach an image or document to the first prompt. Non-interactive mode only |
| `--decision <kind>` | `boolean` \| `choice` | One-shot decision inference. Needs `-p` and `COPILOT_CLI_ENABLED_FEATURE_FLAGS=DECISIONS_API`. Piped stdin becomes context. A refusal exits nonzero |
| `--choice <value>` | repeat at least twice | Allowed answers for `--decision choice` |
| `--share [<path>]` | default `./copilot-session-<id>.md` | Export the session to Markdown after a `-p` run |
| `--share-gist` | | Export to a secret gist after a `-p` run |
| `--usage-output-file <file>` | | Write final usage JSON (AI credits, premium requests, tokens per model and agent). Rejected with any subcommand except `workflow run` |
| `--enable-memory` | | Turn memory on in prompt mode (off by default) |
| `--trust-folder` | | Trust the working directory's configuration for one new prompt-mode session |
| `--fleet` | | Fleet mode (parallel subagents) for `-i`, `-p` or piped stdin |
| `--model <model>` | `auto` lets Copilot choose | Select the model |
| `--reasoning-effort <level>` | `none minimal low medium high xhigh max` | Reasoning effort |
| `--context <tier>` | `default` \| `long_context` | Context-window tier |
| `--auto-tier <preference>` | advertised profile ID | Auto routing profile |
| `--agent <agent>` | | Custom agent |
| `--mode <mode>` | `interactive` \| `plan` \| `autopilot` | Starting mode |
| `--autopilot` | | Start in autopilot |
| `--plan` | | Start in plan mode (`--plan --mode autopilot` approves the plan and runs it) |
| `--max-autopilot-continues <count>` | default `5` | Maximum autopilot continuations |
| `--max-ai-credits <credits>` | minimum 30 (`help limits`) | Soft AI-credit cap for the session |
| `-r, --resume [<value>]` | session ID, task ID, ID prefix (7+ hex), or exact name | Resume a session. With no value, open the picker |
| `--continue` | | Resume the most recent session |
| `--session-id <id>` | | Resume by ID, or set the UUID of a new session |
| `-n, --name <name>` | | Name a new session |
| `--connect [<sessionId>]` | | Connect directly to a remote session |
| `-C <directory>` | | Change directory before anything else |
| `--add-dir <directory>` | repeatable | Allow access to a directory and trust its `.github/skills` and `.github/agents` |
| `--allow-all-paths` | | Turn off path verification |
| `--disallow-temp-dir` | | Do not allow the system temp directory (or your own `/tmp` files on macOS) automatically |
| `--allow-tool [<tools>...]` | rules | Allow rules for this run (section 5) |
| `--deny-tool [<tools>...]` | rules | Deny rules for this run. They beat every allow |
| `--allow-all-tools` | `[env: COPILOT_ALLOW_ALL=]` | Auto-approve all tools |
| `--allow-url [<urls>...]`, `--deny-url [<urls>...]` | | URL rules. Deny wins |
| `--allow-all-urls` | | Allow every URL |
| `--allow-all`, `--yolo` | | Same as `--allow-all-tools --allow-all-paths --allow-all-urls` |
| `--assisted-approval` | env `COPILOT_ASSISTED_APPROVAL` | An LLM safety judge reviews permission requests. It is not a security boundary |
| `--available-tools [<tools>...]` | | Only these tools are shown to the model |
| `--excluded-tools [<tools>...]` | | These tools are hidden from the model |
| `--no-ask-user` | | Disable the `ask_user` form tool |
| `--secret-env-vars [<vars>...]` | e.g. `--secret-env-vars=MY_KEY,OTHER_KEY` | Remove these variables from shell and MCP environments and mask their values in some output |
| `--sandbox` | | OS sandbox for this run only |
| `--bash-env [<value>]` / `--no-bash-env` | `on` \| `off` | `BASH_ENV` support. The choice is saved to config |
| `--additional-mcp-config <json>` | repeatable; JSON or `@file` | Extra MCP servers for this session |
| `--mcp-github-auth <server=origin>` | repeatable | Send the GitHub credential only to this `--additional-mcp-config` server and origin |
| `--disable-mcp-server <server-name>` | repeatable | Turn one server off |
| `--enable-mcp-server <server-name>` | repeatable | Turn on a server that settings disable, for this run |
| `--disable-builtin-mcps` | | Turn off `github-mcp-server` and `githubiq` |
| `--add-github-mcp-tool <tool>` / `--add-github-mcp-toolset <toolset>` / `--enable-all-github-mcp-tools` | | Widen the built-in GitHub MCP server, which also makes it read-write |
| `--allow-all-mcp-server-instructions` | | Include every MCP server's instructions in the system prompt |
| `--plugin-dir <directory>` | repeatable | Load a local plugin |
| `--dynamic-retrieval <category=on\|off>` | category `skills` | Embeddings-based retrieval. The choice is saved |
| `--extension-sdk-path <directory>` | | Override the SDK injected into extensions |
| `--no-custom-instructions` | | Do not load AGENTS.md and related files |
| `--experimental` / `--no-experimental` | | Experimental features |
| `--acp` | | Run as an Agent Client Protocol server (see [protocol.md](protocol.md)) |
| `--sync-session[=<on\|off>]` | | Read-only account history sync for this run |
| `--log-dir <directory>` | default `~/.copilot/logs/` | Log directory |
| `--log-level <level>` | `none error warning info debug all default` | Log level |
| `--disable-client-telemetry` | | Turn off Copilot-owned GitHub and Entra telemetry |
| `--no-auto-update` | | Do not download updates, and run the bundled version |
| `--banner`, `--screen-reader`, `--mouse [on\|off]`, `--no-mouse`, `--no-color` | | Display options. `--mouse`/`--no-mouse` are saved to config |
| `--no-eager-powershell-resolution` | | Windows only |
| `-h, --help`, `-v, --version` | | |

### 3.2 Hidden root flags

The parser accepts these flags, but `--help` does not list them. Sources: the clap argument blob in CN (`<ID><long-name><help>` packed together, for example `ALLOW_ALL_TOOLSallow-all-tools…`). The list of boolean field names comes from CN `the following required argument was not provided: <field>`. Option uses come from CM. "Verified" requires the exact `--flag` spelling as a literal somewhere. Where only the field name and help text exist, the spelling is Inferred from clap's default kebab-case.

| Flag | Argument | Help text or behaviour (quoted) | Evidence |
| --- | --- | --- | --- |
| `--headless` | | "Enable headless JSON-RPC server mode (alias for --server)" | Verified: CM `new Set(["--server","--headless","--acp"])`; SDK `"--headless"` |
| `--server` | | "Enable headless JSON-RPC server mode" | Verified: CM, CN |
| `--stdio` | | "Use stdio transport for server mode (instead of TCP)". Cannot be combined with `--port` | Verified: CM "Cannot specify both --stdio and --port"; SDK |
| `--port <port>` | | "Port to listen on when in server mode (default: random available port)". `--acp` also accepts it | Verified: CM, SDK `args.push("--port", …)` |
| `--host <host>` | | "Host address to bind server to (default: 127.0.0.1). With --acp, only a loopback host is accepted … a non-loopback host … requires COPILOT_CONNECTION_TOKEN" | Inferred spelling (CN help text, CM `e.host`) |
| `--ui-server` | | "Enable TUI with embedded JSON-RPC server" | Verified: CN `--ui-server` |
| `--managed-server` | | "Bootstrap a managed-server session under headless --server so a controller's attach picker can drive it" | Verified: CN, CM |
| `--new-session-id <uuid>` | | "Create a new local session with the supplied UUID". Requires `--stdio` with `--server`/`--headless` | Verified: CM "--new-session-id requires --stdio when used with --server or --headless" |
| `--auth-token-env <envvar>` | | "Read auth token from specified environment variable (for SDK use)" | Verified: SDK `"--auth-token-env", "COPILOT_SDK_AUTH_TOKEN"` |
| `--no-auto-login` | | "Disable automatic login detection (stored OAuth tokens and gh CLI)" | Verified: SDK, CN `NO_AUTO_LOGINno-auto-login` |
| `--session-idle-timeout <seconds>` | | "Session idle timeout in seconds (0 = disabled)" | Verified: SDK, CN |
| `--disable-remote-sessions` | | "Disable remote session access" | Verified: CN |
| `--remote` | | Help: "Legacy SDK startup switch: export sessions and enable v1 polling remote steering". A CN message also says "error: --remote was removed. Use /remote on in a session" | Verified (CN). The conditions that trigger the error are Inferred |
| `--embedded-host` | | Was "Run as an in-process FFI embedded host". Now exits with "error: option '--embedded-host' is no longer supported; native hosts must load runtime.node through its C ABI" | Verified: CM |
| `--ahp [<url>]` | default `ws://127.0.0.1:8765` | "Experimental: attach to an Agent Host Protocol host and run its sessions" | Verified: CN `--ahp`, help text |
| `--ahp-authenticate <scheme>` | `github` | "Experimental: share your GitHub credential with the --ahp servers … using scheme github … requires --ahp" | Verified: CN "--ahp-authenticate requires --ahp" |
| `--host-ahp` | | "Experimental: serve AHP 1.0 with copilotd's in-process backend". Cannot be used with `--stdio` or `--ahp` | Verified: CM, CN |
| `--host-ahp-listen <host:port>` | | "Address --host-ahp binds, as host:port" | Verified: CN |
| `--host-ahp-token <token>` / `--host-ahp-disable-token` | | Fixed local connection token, or no token (GitHub auth still required) | Verified: CN `AHP_HOST_TOKENhost-ahp-token`, `host-ahp-disable-token` |
| `--host-environment` | | "Start a headless Mission Control environment (no local listener unless --host-ahp is also set)" | Verified: CN |
| `--host-compute-id <id>` | | "Stable environment compute identity override". Requires `--host-environment` | Verified: CN |
| `--host-directory <dir>` | | "Hosted runtime working directory (default: current working directory)" | Verified: CN |
| `--host-allow-session-creation` | | Let remote clients create sessions on this host for this launch | Verified: CN |
| `--environment <uuid>` | | "Experimental: connect to an existing Mission Control environment" | Verified: CN "environment must be a UUID", `--environment` |
| `--cloud` | | "Create a cloud sandbox session and connect to it". Needs experimental mode | Verified: CM "--cloud requires the /experimental feature" |
| `-w, --worktree [<name>]` | | "Create or reuse an isolated git worktree and start the session inside it" | Verified: CM `r==="-w"…r==="--worktree"` |
| `--effort <level>` | | Alias of `--reasoning-effort` | Verified: CM `["--reasoning-effort","--effort"]` |
| `--fusion-tier <tier>` | `standard` \| `high` \| `max` | "Set the Copilot Fusion tier (use with --model fusion or auto)" | Verified: CM `--fusion-tier=` |
| `--enable-reasoning-summaries` | | "Deprecated compatibility flag (accepted but ignored)" | Verified: CN |
| `--no-sandbox` | | "Disable the OS-level sandbox for this run only" | Verified: CN |
| `--show-timing` | | "Show LLM turn duration timing information" | Verified: CN `SHOW_TIMINGshow-timing` |
| `--plain-diff` | | No help text | Verified: CN `PLAIN_DIFFplain-diff` |
| `--save-trajectory-output <file>` | | "Save execution trajectory to specified file" | Verified: CN |
| `--prefer-version <version>` | | "Load a specific cached package version (used by /downgrade)". Also turns off auto-update | Verified: CN, SEA |
| `--config-dir <dir>` | | "Set the configuration directory (default: ~/.copilot). Deprecated: use COPILOT_HOME env var instead." Sets `COPILOT_HOME` | Verified: CN, CM `process.env.COPILOT_HOME=Cy.configDir` |
| `--additional-content-exclusion-policies <json\|@file>` | repeatable | Extra content-exclusion policies | Verified: CN |
| `--log-interactive-shells` | | "Log raw PTY data from interactive shell sessions" | Verified: CN |
| `--print-debug-info` | | "Print CLI version, terminal capabilities, and detection-related env vars, then exit" | Verified: CM |
| `--collect-debug-logs [<sessionId>]` / `--collect-debug-logs-output <path>` | default `copilot-debug-logs-<sessionId>.tgz` | Bundle a session's debug logs | Verified: CN, CM |
| `--binary-version` | | SEA loader prints `Copilot binary version: 1.0.117` | Verified: SEA |
| `--internal-restart-capabilities` | | Restart-supervisor plumbing | Inferred (CM and `app.js` literal only) |

**Renamed or removed flags that now fail with a message** (Verified: CN): `--environment-compute-id was renamed to --host-compute-id.`, `--environment-host was renamed to --host-environment.`, `--remote-export was renamed to --sync-session.`, `--no-remote was removed. Use /remote off in a session`.

**Mode-selecting flags.** `--acp`, `--server`/`--headless` (+ `--stdio` | `--port`, `--host`), `--ui-server`, `--managed-server`, `--host-ahp`, `--host-environment`, `--ahp`, `--connect`, `--cloud`, `--environment`, and `-p`/piped stdin. The bundled SDK spawns: `--headless --no-auto-update [--log-level L] (--stdio | --port N) [--auth-token-env COPILOT_SDK_AUTH_TOKEN] [--no-auto-login] [--session-idle-timeout N]` (Verified: SDK `startCLIServer()`). For the wire protocols, see [protocol.md](protocol.md).

**Option conflicts found in code** (Verified: CM, CN):
- `--attachment` works only in prompt mode, not with `--server`, `--headless`, `--acp` or interactive mode.
- `--trust-folder` requires a new local prompt-mode session.
- `--assisted-approval` "is only supported in non-interactive prompt mode or direct workflow mode". `COPILOT_ASSISTED_APPROVAL` refuses an interactive start.
- `--usage-output-file` cannot be used with `--print-debug-info`, `--collect-debug-logs` or any subcommand other than `workflow run`.
- `--resume` without a session ID is rejected in server mode.

---

## 4. Non-interactive mode (`-p` / piped stdin)

| Topic | Behaviour | Evidence |
| --- | --- | --- |
| Entry | `-p <text>`, or a prompt piped on stdin with no `-p` | Verified: CM "(-p/--prompt or piped stdin)" |
| Permissions | A request that would prompt is denied. Use `--allow-tool` rules, `--allow-all-tools`/`--yolo`/`COPILOT_ALLOW_ALL`, or `--assisted-approval` | Verified: `help permissions` "In autopilot and -p runs, a tool permission request that would prompt is denied" |
| Untrusted folder | Workspace MCP servers and repository hooks are skipped. `--trust-folder` trusts the folder for one run. `COPILOT_ALLOW_ALL=true` (exactly `true`) or `GITHUB_COPILOT_PROMPT_MODE_REPO_HOOKS=true` loads repo hooks | Verified: `help permissions`; CM `process.env.GITHUB_COPILOT_PROMPT_MODE_REPO_HOOKS==="true"` |
| Workspace MCP / extensions opt-ins | `GITHUB_COPILOT_PROMPT_MODE_WORKSPACE_MCP`, `GITHUB_COPILOT_PROMPT_MODE_EXTENSIONS=true` | Verified: CM literal; `help extensions` |
| Memory | Off unless `--enable-memory` | Verified: `help config` (`memory`) |
| Settings ignored | `defaultMode` and `defaultPermissionMode` do not apply to `-p`, the SDK server or `--acp` | Verified: `help config` |
| Background work | Waits up to `COPILOT_TASK_WAIT_TIMEOUT_SECONDS` (default 600) for background agents and shells before exiting | Verified: `help environment` |
| Text output | The agent response plus stats. `-s` prints the response only. An empty final answer prints `Error: The model returned an empty response, so the run produced no answer.` and fails the run | Verified: `help`; CM `Yso=` |
| JSON output | JSONL on stdout. Each persisted session event (`session-events.schema.json`) is written as one line, **except** internal `model.*` telemetry events and these types: `session.idle`, `session.title_changed`, `session.usage_info`, `session.snapshot_rewind`, `session.shutdown`, `session.mode_changed`, `session.autopilot_objective_changed`, `session.permissions_changed`, `session.plan_changed`, `session.workspace_file_changed`, `session.context_changed`, `pending_messages.modified`, `assistant.streaming_delta`, `assistant.usage`, `assistant.intent`, `permission.requested`, `permission.completed`, `user_input.requested`, `user_input.completed`, `elicitation.requested`, `elicitation.completed`, `auto_mode_switch.requested`, `auto_mode_switch.completed`, `hook.start`, `hook.end`, `hook.progress`, `system.message`, `skill.invoked`, `skill.invoked_ref`, `skill.context_delivered`, `skill.context_delivered_ref`, `sandbox.decision` | Verified: CM `Rno=new Set([…])`, `Lpn()` |
| Final JSON line | `{"type":"result","timestamp","sessionId","exitCode","usage":{"premiumRequests","totalApiDurationMs","sessionDurationMs","codeChanges":{"linesAdded","linesRemoved","filesModified"}}}`, plus `"outcome":"blocked","blocker":…` when the task is blocked. It is also written after an early exit | Verified: CM `XTe()` |
| JSON hygiene | Each line goes through the secret filter and terminal-control escaping | Verified: CM `processSecretFilterFilterJsonString`, `escapeJsonTerminalControls` |
| Decision mode | `--decision boolean` prints `yes`/`no`/`refused`. `choice` prints the chosen value. With `--output-format json` it prints one JSON object | Verified: CM |
| Exit codes | `0` success. `1` when any of these happen: error, prompt aborted, task blocked, empty final answer, export or share failed, session save failed, or usage-file write failed. On a signal: SIGHUP 129, SIGINT 130, SIGQUIT 131, SIGTERM 143. The npm shim re-raises a forwarded signal (128+N) | Verified: CM `fUr={SIGHUP:129,SIGINT:130,SIGQUIT:131,SIGTERM:143}`, `complete(t){return this.code??=t?1:0}`, `It.complete(Te\|\|Fe\|\|_s\|\|Ai\|\|Cs\|\|rs\|\|Ii)`; `npm-loader.js` |
| Other exits | `copilot config <unset key>` → 1; `sandbox ca status` → 0/1/3/4/5; `workflow run` uses its own `WorkflowCommandError.exitCode` | Verified: `config --help`, `sandbox ca --help`, CM `KF` |

---

## 5. Permissions, trust and pattern syntax

All Verified from `help permissions` unless marked otherwise.

| Rule | Matches | Notes |
| --- | --- | --- |
| `shell` / `shell(cmd)` / `shell(cmd:*)` | Shell commands | Known multi-command tools (git, gh, npm, pnpm, yarn, cargo, go, pip, mvn, gradle, dotnet, …) match on their **first** subcommand: `shell(gh pr)` covers `gh pr merge`. `:*` matches the command and anything after it (`shell(git:*)` matches `git push`, not `gitea`). PowerShell matches the name as typed, not aliases |
| `write` / `write(path)` | Tools that create or modify files | A relative path matches trailing components anywhere (`write(.env)`). Absolute and `~/` paths pin one location. Globs: `*` and `?` match within a segment, `**` across directories, `[*]` matches a literal `*`. There is no `!` negation. An unscoped `write` approves shell redirection into a file, but not the command itself |
| `read` / `read(path)` | File reads by built-in tools | Same path rules as `write` |
| `memory` | Storing a memory | |
| `<mcp-server>` / `<mcp-server>(tool)` | One MCP server's tools | e.g. `MyMCP(my_tool)` |
| `url` / `url(domain-or-url)` | URL access by shell and web-fetch | e.g. `url(https://*.github.com)` |

- **Precedence.** Deny rules (`--deny-tool`, `--deny-url`, `deniedUrls`) beat every allow, including `--allow-all` and `--yolo`.
- **What still prompts or denies in allow-all (yolo) mode:**
  - deny rules;
  - commands that ask to run outside the sandbox;
  - organization `permissions.deny`, `permissions.ask` and `permissions.allow` (managed-only keys);
  - `permissions.disableBypassPermissionsMode: "disable"`, which turns allow-all off.
- **Paths.** Access is limited to the working directory and the temp directory (on macOS also your own `/tmp` files). `--add-dir` adds a directory, `--allow-all-paths` removes the check, and `--disallow-temp-dir` drops the temp directory.
- **URLs.** Matching is protocol-aware and defaults to `https://`. `allowedUrls` takes exact URLs, domains and `*.domain`. A prompt for a subdomain offers `https://*.example.com`.
- **Saved approvals.**
  - "Don't ask again" saves to `~/.copilot/permissions-config.json` for that repository or directory.
  - Permanent URL approvals go to `allowedUrls` in `settings.json`.
  - Session approvals survive a resume.
  - `/reset-allowed-tools` clears them.
  - The API shows the kinds of saved location approval: `commands`, `custom-tool`, `mcp`, `mcp-sampling`, `memory`, `read`, `write`, `workflow`, `extension-*` (Verified: API `PermissionDecisionApproveForLocationApproval*`). The on-disk layout of `permissions-config.json` was not determined.
- **Permission modes.** `defaultPermissionMode`: `manual` (default), `assisted`, `allow-all`. In a session: `/permissions`, `/allow-all`.
- **Folder trust.** The prompt offers Yes / "Yes, and remember" / No. "Remember" saves to `trustedFolders` in `config.json`. Subfolders inherit trust. `COPILOT_ALLOW_ALL=true` (exactly `true`) also trusts the working directory. Other truthy spellings only auto-approve tools (Verified: `help environment`).
- **Tool visibility versus permission.** `--available-tools` and `--excluded-tools` decide what the model can see. `--allow-tool` and `--deny-tool` decide approval.

---

## 6. Environment variables

`help environment` documents 76 `COPILOT_*` names, plus the standard variables below. A scan of CM, CN, RT, SEA and the bundled SDK finds about 400 distinct `COPILOT_*`/`GITHUB_COPILOT_*` tokens. The exact count is uncertain because native strings are packed together. Of those, about 40 are `COPILOT_TEST_*` hooks and about 36 are cloud-agent (`COPILOT_AGENT_*`, `COPILOT_FIREWALL_*`) inputs read by the runtime. The full scan is kept outside the repo. The tables below cover the documented variables and the undocumented ones a host is likely to meet.

### 6.1 Documented (Verified: `help environment`, `help providers-env`, `help config`, `help network`)

| Purpose | Variables |
| --- | --- |
| Auth and host | `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN` (that order), `GH_HOST`, `COPILOT_GH_HOST` (overrides `GH_HOST`) |
| Directories | `COPILOT_HOME` (default `~/.copilot`; XDG config/state are **not** used, and old XDG data is migrated), `COPILOT_CACHE_HOME` (macOS `~/Library/Caches/copilot`), `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`, `COPILOT_SKILLS_DIRS`, `COPILOT_PROVIDERS_CONFIG` |
| Permissions and approval | `COPILOT_ALLOW_ALL`, `COPILOT_ASSISTED_APPROVAL`, `COPILOT_CLI_POLICY_HELPER_FAILURE_MODE` (`ignore` \| `failClosed`) |
| Model and BYOK | `COPILOT_MODEL`, `COPILOT_AUTO_TIER`, `COPILOT_OFFLINE`, `COPILOT_PROVIDER_BASE_URL`, `_TYPE` (`openai` \| `azure` \| `anthropic` \| `google`), `_API_KEY`, `_API_KEY_COMMAND`, `_BEARER_TOKEN`, `_WIRE_API` (`completions` \| `responses`), `_TRANSPORT` (`http` \| `websockets`), `_AZURE_API_VERSION`, `_MODEL_ID`, `_WIRE_MODEL`, `_MAX_PROMPT_TOKENS`, `_MAX_OUTPUT_TOKENS`, `_VISION`, `_HEADERS`; `OLLAMA_HOST` (local only) |
| Update and version | `COPILOT_AUTO_UPDATE`, `COPILOT_CLI_VERSION`, `COPILOT_CLI_DIST_DIR`; CI detection `CI`, `BUILD_NUMBER`, `RUN_ID`, `SYSTEM_COLLECTIONURI` |
| Shell and environment | `COPILOT_BASH_PATH`, `COPILOT_DISABLE_LOGIN_SHELL_ENV`, `COPILOT_LOGIN_SHELL_ENV_TIMEOUT_MS`, `COPILOT_CHILD_OOM_SCORE_ADJ`, `COPILOT_EDITOR` > `VISUAL` > `EDITOR` |
| Session behaviour | `COPILOT_TASK_WAIT_TIMEOUT_SECONDS`, `COPILOT_DISABLE_RESUME_AUTO_CD`, `COPILOT_BACKGROUND_COMPACTION_THRESHOLD` (0.8), `COPILOT_BUFFER_EXHAUSTION_THRESHOLD` (0.95), `COPILOT_LLM_RESPONSE_MAX_BYTES`, `COPILOT_NOTIFICATION_BATCH_MAX_WAIT_SECONDS`, `COPILOT_CLI_ENABLED_FEATURE_FLAGS` (e.g. `DECISIONS_API`) |
| MCP, plugins, hooks, web | `COPILOT_MCP_TOOL_CACHE`, `COPILOT_PLUGIN_DIR_ONLY`, `COPILOT_HOOK_ALLOW_HTTP_AUTH_HOOKS`, `COPILOT_HOOK_ALLOW_LOCALHOST`, `COPILOT_WEB_FETCH_ALLOW_LOCALHOST` |
| Network | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` (any case), `COPILOT_SYSTEM_PROXY`, `COPILOT_PAC_EVALUATION_TIMEOUT_MS`, `COPILOT_PROXY_KERBEROS`, `COPILOT_PROXY_KERBEROS_SPN`, `NODE_EXTRA_CA_CERTS`, `SSL_CERT_FILE`, `SSL_CERT_DIR`, `CURL_CA_BUNDLE` |
| Terminal and UI | `NO_COLOR`, `COPILOT_MULTIPLEXER` (`tmux` \| `herdr` \| `none`), `COPILOT_INLINE_IMAGES_TMUX`, `COPILOT_INLINE_IMAGES_HERDR`, `COPILOT_INLINE_IMAGE_LIMIT`, `COPILOT_MASCOT_BLINK`, `COPILOT_DISABLE_DESKTOP_NOTIFICATIONS`, `COPILOT_DISABLE_TERMINAL_TITLE` |
| Search | `USE_BUILTIN_RIPGREP`, `USE_TGREP`, `USE_TGREP_MANAGED`, `USE_TGREP_WARM_START`, `TGREP_SHARED_CONFIG`, `TGREP_FILE_COUNT_THRESHOLD` |
| Telemetry and OTel | `COPILOT_TELEMETRY_DISABLED`, `COPILOT_INSTALLATION_TELEMETRY`, `COPILOT_OTEL_ENABLED`, `COPILOT_OTEL_EXPORTER_TYPE` (`otlp-http` \| `file`), `COPILOT_OTEL_FILE_EXPORTER_PATH`, `COPILOT_OTEL_SOURCE_NAME`, `OTEL_EXPORTER_OTLP_*` (endpoint, protocol, headers, certificates, mTLS), `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT`, `…_CAPTURE_MESSAGE_CONTENT`, `OTEL_LOG_LEVEL` |
| SDK host | `COPILOT_SDK_FILE_LOG_PATH` |
| **Set by the CLI** for children | `COPILOT_CLI=1`, `COPILOT_AGENT_SESSION_ID` (shell); `COPILOT_PROJECT_DIR` (also `CLAUDE_PROJECT_DIR`), `COPILOT_PLUGIN_ROOT` and `COPILOT_PLUGIN_DATA` (also `PLUGIN_ROOT`, `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`), `COPILOT_HOOK_DIR`, `COPILOT_HOOK_DEPTH`, `COPILOT_TRACEPARENT`, `COPILOT_TRACESTATE` (hooks); `COPILOT_SESSION_CWD` (LSP and MCP config expansion) |

### 6.2 Undocumented, relevant to hosts

| Variable | Reading | Evidence |
| --- | --- | --- |
| `COPILOT_SDK_AUTH_TOKEN` | Token env var that the SDK names with `--auth-token-env` | Verified: SDK |
| `COPILOT_CONNECTION_TOKEN` | Shared token for TCP server and ACP connections; required for a non-loopback `--host` | Verified: CN help text, SDK |
| `COPILOT_DISABLE_KEYTAR` | Do not use the OS keychain (the SDK sets it in "empty" mode) | Verified: SDK `env.COPILOT_DISABLE_KEYTAR = "1"` |
| `COPILOT_RUNTIME_PROCESS_FILE_LOGGING` | Turns on runtime process file logging (set by the SDK) | Verified: SDK |
| `COPILOT_SDK_DEFAULT_CONNECTION` | `stdio` makes the SDK spawn the CLI instead of running it in process | Verified: see [protocol.md](protocol.md) |
| `COPILOT_PKG_CACHE_HOME`, `COPILOT_SEA_EXTRACT_ONLY`, `COPILOT_CLI_BINARY_VERSION`, `COPILOT_CLI_RESOLVED_DIST_DIR`, `COPILOT_CLI_RUN_AS_NODE`, `COPILOT_PACKAGE_IDENTITY` | SEA and package-cache plumbing | Verified: SEA, CM |
| `COPILOT_RESTART_SUPERVISOR`, `COPILOT_SUPERVISED`, `COPILOT_RESTART_BOOTSTRAP`, `COPILOT_LOADER_PID`, `COPILOT_LOADER_DEBUG` | `/restart` supervisor | Verified: CM, `restart-supervisor.js` |
| `GITHUB_COPILOT_API_TOKEN` + `COPILOT_API_URL` | Direct Copilot API token auth (`copilot-api-token` auth type) | Verified: API `CopilotApiTokenAuthInfo` description |
| `GITHUB_COPILOT_GITHUB_TOKEN`, `GITHUB_COPILOT_AGENT_GITHUB_TOKEN` | Further token names in the env-token code | Verified literal (CM). Their precedence is Inferred |
| `COPILOT_AGENT_MODEL`, `COPILOT_ENABLE_ALT_PROVIDERS` | Inputs to model selection | Verified: CM `agentModel:process.env.COPILOT_AGENT_MODEL` |
| `COPILOT_PLAN_THEN_AUTOPILOT` | `1/true/yes/on` makes plan mode continue into autopilot | Verified: CM `wXe="COPILOT_PLAN_THEN_AUTOPILOT"` |
| `COPILOT_EVENTS_LOG_DIRECTORY`, `COPILOT_EVENTS_LOG_INCLUDE_SUBAGENTS` | Mirror session events to a directory | Verified: CM |
| `COPILOT_ENABLE_BUILTIN_GITHUB_MCP` | Built-in GitHub MCP toggle for SDK sessions | Verified literal (CM). Meaning Inferred |
| `GITHUB_ASKPASS`, `GH_CONFIG_DIR`, `GH_ENTERPRISE_TOKEN`, `GITHUB_ENTERPRISE_TOKEN` | Credential helpers and `gh` integration (sandbox) | Verified: RT/CN literals, `help sandbox` |
| `COPILOT_DEBUG_*` (e.g. `_GITHUB_API_URL`, `_ENTRA_BROKER_URL`, `_DEVICE_CODE_POLL_INTERVAL_MS`), `COPILOT_HMAC_KEY`, `CAPI_HMAC_KEY` | Internal and debug overrides | Verified literals; Internal |

---

## 7. Authentication

| Item | Behaviour | Evidence |
| --- | --- | --- |
| `copilot login` default | A browser flow with a **local loopback callback** on desktops. The **device-code flow** is used for SSH, Codespaces, dev containers, CI, and non-interactive Linux with no display. `--device-code` and `--web-flow` force one | Verified: `login --help` |
| `--with-token` | Reads a token from stdin, or prompts without echo if stdin is a TTY | Verified: `login --help` |
| Token storage | In the system credential store. If none is available, in plain text under `~/.copilot/` (`config.json`). The `storeTokenPlaintext` setting forces plain text | Verified: `login --help`, `help commands` (`/logout`), settings catalog |
| Env tokens | `COPILOT_GITHUB_TOKEN` > `GH_TOKEN` > `GITHUB_TOKEN`. They beat stored credentials, except Codespaces' automatic `GITHUB_TOKEN` | Verified: `help environment` |
| `gh` CLI fallback | Runs `gh auth token` (auth type `gh-cli`). `--no-auto-login` turns off both stored-token and `gh` detection | Verified: RT "`gh auth token` timed out"; API `GhCliAuthInfo`; CN `no-auto-login` help |
| SDK / host | `--auth-token-env <VAR>`, or in-process `TokenAuthInfo` / `TokenProviderAuthInfo` | Verified: SDK, API |
| Auth types | `hmac`, `env`, `user`, `account`, `gh-cli`, `api-key`, `token`, `token-provider`, `copilot-api-token` | Verified: API `AuthInfoType` |
| Accepted tokens | Fine-grained PATs with "Copilot Requests", OAuth tokens from the Copilot CLI app or the gh app. **Classic `ghp_` PATs are not supported** | Verified: `login --help` |
| Host | `--host` > `COPILOT_GH_HOST` > `GH_HOST` > `https://github.com` (GHE.com data residency supported) | Verified: `login --help` |
| Accounts | Several accounts are allowed (`/user`); `config.json` holds `loggedInUsers` and `lastLoggedInUser` | Key names Verified as RT literals near `config.json` storage code; their location in `config.json` is Inferred |
| `/logout` | Deletes the keychain token or the plain-text token. Does not touch env tokens or `gh` | Verified: `help commands` |
| Managed sign-in | `forceLoginOrgs` (managed settings) pins sign-in to listed organizations | Verified: managed-settings schema |

The OAuth client ID and keychain service name were not confirmed (see open questions).

---

## 8. Configuration files and locations

Paths are under `$COPILOT_HOME` (default `~/.copilot`) unless shown otherwise. Verified from `help config` ("Files and directories"), `help mcp`, `help lsp`, `help hooks`, `help sessions` and `help permissions`. CM `aBo=["config.json","config","mcp-config.json","mcp-config","lsp-config.json","lsp-config","permissions-config.json",…,"copilot-instructions.md","instructions","agents","skills","mcp-oauth-config","hooks"]` lists the files migrated from XDG locations.

| File or directory | Contents |
| --- | --- |
| `settings.json` | User settings (section 8.1). Repository settings: `.github/copilot/settings.json` and `.github/copilot/settings.local.json` (only repo-overridable keys). Hooks, `disableAllHooks`, `enabledPlugins`, `extraKnownMarketplaces` and `companyAnnouncements` are also read from `.claude/settings.json` and `.claude/settings.local.json` |
| `config.json` | State the CLI manages: `trustedFolders`, signed-in accounts, plain-text tokens, installed plugins, marketplaces. "Put settings in settings.json, not here." `copilot config` cannot edit it |
| `mcp-config.json` | `{"mcpServers":{name:{…}}}`, read as JSONC. Local (`local`/`stdio`): `command`, `args`, `env`, `cwd`. Remote (`http` default, or `sse`): `url`, `headers`. Common: `tools` (default `["*"]`), `timeout`, `disableToolCache`. The API config types add `excludeTools`, `deferTools`, `displayName`, `oauthClientId`, `oauthScopes`, `oauthPublicClient`, `oauthGrantType`, `headersRefreshTtlMs`, `auth` (Verified: API `McpServerConfigStdio`/`McpServerConfigHttp`; that users may set them is Inferred). Workspace files `.mcp.json` and `.github/mcp.json` are read only in trusted folders. Precedence: user < workspace < plugins < `--additional-mcp-config`. `.vscode/mcp.json` is **not** read |
| `mcp-oauth-config/` | MCP OAuth tokens when no keychain is available |
| `lsp-config.json` | `{"lspServers":{name:{command\|bash\|powershell, fileExtensions, args, env, cwd, rootUri, initializationOptions}}}`. Project file: `.github/lsp.json` |
| `permissions-config.json` | Per-repository or per-directory "don't ask again" approvals |
| `providers.json` | Saved BYOK and local model providers (path from `COPILOT_PROVIDERS_CONFIG`) |
| `copilot-instructions.md`, `instructions/*.instructions.md` | Personal instructions |
| `agents/`, `skills/`, `hooks/`, `extensions/` | Personal custom agents, skills, hook files (`*.json`) and extensions |
| `installed-plugins/` | Plugins |
| `session-state/<id>/` | `events.jsonl`, `workspace.yaml`, `plan.md`, `session.db` (SQLite with `todos`, `todo_deps`), `checkpoints/`, `files/`. Not encrypted |
| `session-store.db` | Session index |
| `command-history-state.json` | Prompt history (Verified: CM `sBo` list) |
| `logs/process-<timestamp>-<pid>.log` | Kept 7 days and at most 50 files. `--log-dir` overrides the location |
| `~/Library/Caches/copilot/` (`COPILOT_CACHE_HOME`) | Unpacked versions `pkg/<platform>/<version>/` and other disposable data |
| `/Library/Application Support/GitHubCopilot/managed-settings.json` | Device-managed policy on macOS (Verified: RT literal). It can also come from MDM (plist/registry) or the server (`/copilot_internal/managed_settings`) |

Instruction files read from the repository root and working directory: `CLAUDE.md`, `.claude/CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, `.claude/rules/**/*.md`, `.github/instructions/**/*.instructions.md`, `.github/copilot-instructions.md`. Personal `~/.claude/*` is not read (Verified: `help config`). Details are in [runtime.md](runtime.md).

### 8.1 `settings.json` keys

CN embeds a settings catalog with 220 entries. Each entry has `path`, `leafKind`, `audience` and `description`. Audiences: 187 `public`, 14 `internal`, 10 `staff`, 9 `experimental` (Verified: CN `{"path":"storeTokenPlaintext","leafKind":"boolean",…"audience":"public"…}`). `help config` describes the public ones. Grouped by area, with enum values from the catalog:

| Area | Keys |
| --- | --- |
| Model | `model`, `modelProviderId`, `effortLevel`, `contextTier` (`default`\|`long_context`), `autoTier` (`efficiency`\|`balance`\|`intelligence`), `fusionTier` (`standard`\|`high`\|`max`), `planModel`, `planModelProviderId`, `planEffortLevel`, `planContextTier`, `continueOnAutoMode`, `subagents.agents.<name>` (`model`/`effortLevel`/`contextTier`, or `"inherit"`), `subagents.disabledSubagents`, `subagents.maxConcurrency`, `subagents.maxDepth`, `subagents.contextManagementTools` |
| Modes and permissions | `defaultMode` (`interactive`\|`plan`\|`autopilot`), `defaultPermissionMode` (`manual`\|`assisted`\|`allow-all`), `stayInAutopilot`, `assistedApprovalInstructions`, `allowedUrls`, `deniedUrls`, `permissions.disableBypassPermissionsMode`; managed-only: `permissions.defaultMode`, `.deny`, `.ask`, `.allow`, `.limitTo`, `.disableAssistedPermissionsMode` |
| MCP, skills, plugins, hooks | `disabledMcpServers`, `enabledMcpServers`, `githubMcpToolsets`, `githubMcpTools`, `enableAllGithubMcpTools`, `githubMcpInsiders`, `skillDirectories`, `ignoredSkillsLocations`, `disabledSkills`, `disabledHooks`, `disableAllHooks`, `hooks.<event>` (15 events: `sessionStart`, `sessionEnd`, `userPromptSubmitted`, `userPromptTransformed`, `preToolUse`, `preMcpToolCall`, `postToolUse`, `postToolUseFailure`, `errorOccurred`, `agentStop`, `subagentStop`, `subagentStart`, `preCompact`, `permissionRequest`, `notification`), `enabledPlugins`, `extraKnownMarketplaces`, `strictKnownMarketplaces`, `extensions.enabled`, `extensions.disabledExtensions`, `dynamicRetrieval.skills` |
| Sandbox and env | `sandbox.enabled`, `sandbox.userPolicy.filesystem.{readwritePaths,readonlyPaths,enumeratePaths,deniedPaths}`, `sandbox.userPolicy.network.{allowOutbound,allowLocalNetwork,allowedHosts,blockedHosts,extraCaCertificates,proxy.url,proxy.username,proxy.password}`, `sandbox.userPolicy.capabilities`, `sandbox.userPolicy.seatbelt.{keychainAccess,extraMachLookups}`, `sandbox.{addCurrentWorkingDirectory,sandboxMcpServers,sandboxLspServers,sandboxExtensions,allowBypass,allowDevToolAccess}`, `sandbox.auth.{git,gh}`, `sandbox.credentials.envVars`, `env` |
| Session and tools | `memory`, `askUser`, `toolSearch`, `contextManagementTools`, `sessionManagementTools.{enabled,scope,list,create,message,close}`, `imageGeneration`, `imageGenerationWatermark`, `includeCoAuthoredBy`, `remoteExport`, `worktreeBaseRef` (`head`\|`defaultBranch`), `worktreePathTemplate`, `mergeStrategy` (`rebase`\|`merge`), `customAgents.defaultLocalOnly`, `workflows.*` (experimental) |
| Update, network, auth | `autoUpdate`, `autoUpdatesChannel` (`stable`\|`prerelease`), `proxyUrl`, `proxyKerberosServicePrincipal`, `storeTokenPlaintext`, `logLevel` (only via the /settings dialog or by editing the file) |
| Telemetry | `telemetry.capture.{identity,prompts,responses,toolArguments,toolOutput,policyDetail}`, `telemetry.captureContent`, `telemetry.headersProvider` |
| UI | `theme` (`default`\|`github`\|`dim`\|`high-contrast`\|`colorblind`; legacy alias `colorMode`), `banner` (`always`\|`once`\|`never`), `bannerStyle`, `stream`, `renderMarkdown`, `renderHexColors`, `inlineImages`, `inlineImageLiveWindow`, `mouse`, `copyOnSelect`, `copyOnCodeBlockClick`, `compactPaste`, `commandHistoryMaxSize`, `respectGitignore`, `screenReader`, `scrollbar`, `pinnedPrompts`, `editorMode` (`normal`\|`vim`), `statusLine.{type,command,padding,refreshInterval}`, `footer.show*` (15 keys), `tabs.{enabled,sort,hide}`, `sidebar.*` (9), `showReasoning`, `showTimestamps`, `showTimelineTimestamps`, `showToolDurations`, `terminalProgress`, `updateTerminalTitle`, `beep`, `beepOnSchedule`, `notifications`, `terminalNotifications`, `keepAlive` (`on`\|`off`\|`busy`), `bashEnv`, `powershellFlags`, `shellShortcut`, `companyAnnouncements`, `ide.{autoConnect,openDiffOnEdit,codeProduct}`, `voice.*`, `experimental` |
| Internal / staff | `enabledFeatureFlags`, `feature_flags.enabled`, `copilotUrl`, `remoteSessions`, `connectors`, `taskbarPresence`, `showTipsOnStartup`, `builtInAgents.rubberDuck*`, `extensions.mode`, `dynamicRetrieval.mcp`, `ahpEnvironment.*`, `aiSecretDetection`, `streamerMode`, `timelineExpansion`, `assistedApprovalShareFeedback` |

### 8.2 Managed settings

RT embeds a JSON Schema (`$id` `https://github.com/schemas/copilot/managed-settings/v0`, "Managed Settings for Copilot Clients"). It has 26 top-level keys (Verified: RT): `allowedMcpServers`, `deniedMcpServers`, `strictPluginOnlyCustomization`, `allowManagedMcpServersOnly`, `allowManagedHooksOnly`, `features`, `vscode`, `communication`, `model`, `copilotInferenceUrl`, `effortLevel`, `contextTier`, `autoTier`, `fusionTier`, `permissions`, `remoteControl`, `enabledPlugins`, `pluginAssignments`, `extraKnownMarketplaces`, `strictKnownMarketplaces`, `forceRemoteSettingsRefresh`, `policyHelper`, `forceLoginOrgs`, `policyHelperFailureMode`, `telemetry`, `sandbox`. Locked versus overridable values use `{"overridable": …}`. The schema says its MCP allow and deny semantics are "aligned with Claude Code semantics".

---

## 9. Models

| Item | Detail | Evidence |
| --- | --- | --- |
| Selection order | `--model` (or `/model`) > `COPILOT_MODEL` > `model` setting. A managed `model` sets the default. `auto` (shown as "Copilot Fusion"; `fusion` is accepted as a name) lets the service route | Verified: `help environment`, `help config`, managed schema |
| Per-run knobs | `--reasoning-effort`/`--effort`, `--context`, `--auto-tier`, hidden `--fusion-tier` | Verified: section 3 |
| Plan-mode model | `planModel`, `planEffortLevel`, `planContextTier` | Verified: `help config` |
| Catalog | Comes from the server at run time (`/model` shows credits per 1M tokens, or legacy multipliers). There is no fixed default in the help | Verified: `help billing`; RT `cli_startup_model_catalog` |
| Model IDs in `help config` (33) | `auto` plus `claude-sonnet-5.5`, `claude-sonnet-5`, `claude-fable-5.2`, `claude-fable-5.1`, `claude-fable-5`, `claude-opus-5.5`, `claude-opus-4.8`, `claude-opus-4.8-fast`, `claude-sonnet-4.6`, `claude-haiku-5.5`, `claude-haiku-4.5`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-sol`, `gpt-6-luna`, `gpt-6-astra`, `gpt-5.6-sol`, `gpt-5.6-luna`, `gpt-5.3-codex`, `mai-code-2`, `mai-code-2-flash`, `mai-code-1.1-flash`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-carbon`, `gemini-4-argon`, `gemini-3.8-flash`, `grok-4.7`, `grok-4.6`, `kimi-k3` | Verified: `help config` (`model`) |
| Known-model table | RT also holds a larger table of known model IDs (older Claude, GPT, Gemini, open-weight and BYOK names) for token limits and per-model behaviour | Verified: RT string run around `claude-opus-4.8-fast` |
| Hard-coded agent model | The built-in `research` agent uses `gpt-6.1-terra` under one condition | Verified: CM `qe==="research"&&F?[qe,"gpt-6.1-terra"]` |
| BYOK | `providers.json` or the `COPILOT_PROVIDER_*` variables. Auto is unavailable with your own provider. `COPILOT_OFFLINE=true` requires a local provider | Verified: `help providers-local`, `help providers-env` |

---

## 10. Interactive slash commands

These are listed for completeness, as the surface a terminal user sees (Verified: `help commands`). The list: `/init /agent /skills /mcp /plugin /model /delegate /fleet /autopilot /tasks /ide /diff /pr /review /security-review /rubber-duck /lsp /terminal-setup /permissions /allow-all /sandbox /add-dir /list-dirs /cwd /reset-allowed-tools /resume (/continue) /rename /fork /worktree /move /context /usage /session /compact /share /remote /copy /rewind (/undo) /help /changelog /feedback /diagnose /theme /statusline /footer /update /version /experimental /memory /clear /instructions /app /after /ahp /ask /chronicle /collect-debug-logs /computer /config /env /environments /every /exit /index /keep-alive /limits /login /logout /new /plan /refine /research /restart /search /settings /subagents /user /vim /voice`. Every skill also becomes `/<name>`. `/extensions` and `/index` are mentioned in other topics.

---

## Open questions

1. **Exact spelling of `--host`.** The clap ID `HOST` and the help text exist in CN, but no `--host <…>` literal for server mode was found. Confirm with `copilot --headless --help` or a clap error message on a hermetic run.
2. **Hidden flags in clap versus JS-only handling.** `--binary-version` and `--internal-restart-capabilities` are handled before or outside clap. `--remote` has both a help string and a "removed" error. Which input paths trigger the error was not traced.
3. **On-disk shape of `config.json` and `permissions-config.json`.** Only the key names (`trustedFolders`, `loggedInUsers`, `lastLoggedInUser`, `installedPlugins`, `marketplaces`, `firstLaunchAt`, `askedSetupTerminals`) were seen, and only as literals near storage code. A hermetic login-free run that answers the trust prompt would show the shape.
4. **Keychain service and account names, and the OAuth client ID** used by `copilot login`. They were not isolated from the packed native strings.
5. **Precedence of `GITHUB_COPILOT_GITHUB_TOKEN`, `GITHUB_COPILOT_AGENT_GITHUB_TOKEN` and `GITHUB_COPILOT_API_TOKEN`** relative to the three documented token variables.
6. **Count of environment variables.** The native string tables pack names together, so the scan yields about 400 candidate tokens, some of them merged (for example `COPILOT_EDITORVISUALEDITOR`). A per-version diff should use the same tokeniser on both sides, not treat the number as exact.
7. **JSON output event set.** The excluded types are known. The full included set is "every other type in `session-events.schema.json`". A recorded `-p --output-format json` run against a mock endpoint (BYOK `COPILOT_PROVIDER_BASE_URL` with `COPILOT_OFFLINE=true`) would confirm what actually appears.
