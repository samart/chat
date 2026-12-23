# OpenCode 2.6.3: command line, configuration and environment

> **Note added by the lead after verification.** The inline mock-provider config, the hermetic launch and the `run` line types `step_start`, `text`, `reasoning`, `tool_use`, `step_finish` and `error` are confirmed at run time (`verification/runs/opencode-2.6.3/server/run_*`).

1. `opencode run --format json` can hold a multi-turn chat, one process per turn with `--session <id>`. It has no token deltas, no interactive approvals or questions, and no steering. A chat wrapper should use the HTTP API.
2. Best host launch: `opencode serve --stdio --port 0` with `OPENCODE_PASSWORD` set. It prints one JSON line with the URL and lives until stdin closes.
3. A host can inject config without touching user files, through `OPENCODE_CONFIG_CONTENT`, `OPENCODE_CONFIG` or `OPENCODE_CONFIG_DIR`. These must be set on the **server** process, and none appear in the V2 docs.
4. Credentials are rows in the SQLite database (mode 0600), not `auth.json`. With no key and no config, prompts can go to OpenCode's hosted free models unless blocked.
5. The 2.x npm package is `@opencode/cli`, not `opencode-ai`. That explains why `opencode-ai` still shows 1.x.

**Method.** Source reading only; nothing was executed, so all output shapes come from source and tests. Everything is **Verified** (read in source) unless marked **Inferred**. Path prefixes under SRC: `cli/` = `packages/cli/src/`, `core/` = `packages/core/src/`, `schema/` = `packages/schema/src/`, `util/` = `packages/util/src/`, `tui/` = `packages/tui/src/`, `docs/` = `services/site/src/docs/content/`.

## 1. Command tree

All rows are from `cli/commands/commands.ts`; line numbers are in the first column.

**Shared flags**

| Flag | Type, default | Notes |
|---|---|---|
| `--print-logs` | bool, false | Global (8-13). Sets `OPENCODE_PRINT_LOGS=1` (`cli/framework/runtime.ts:98`). Server logs need `--standalone` |
| `--help`, `--version` | built in | From `effect/cli`, which is not vendored |
| **S** = `--standalone` | bool | Private server (15-20) |
| **S** = `--server <url>` | string | (22-28). "--server and --standalone cannot be combined" (`cli/services/server-connection.ts:33`) |
| **P** = `--auto` | bool, false | "Auto-approve permissions that are not explicitly denied" (49-59). Hidden equivalents: `--yolo` (54), `--dangerously-skip-permissions` (55-58) |

**Commands** ("S" and "P" mean the command takes those flags)

| Command (lines) | Arguments and flags |
|---|---|
| `opencode [directory]` (73-93) S P | Opens the TUI. `--continue/-c`, `--session/-s <id>` (created if unknown), `--prompt/-p` |
| `upgrade [target]`, alias `update` (95-109) | `--method/-m curl\|npm\|pnpm\|bun\|yarn\|vp\|brew\|winget` |
| `uninstall` (110-123) | `--dry-run`, `--force/-f` |
| `acp` (124-132) | `--login`. Always starts its own private server (`cli/commands/handlers/acp.ts:24-25`) |
| `api <operation \| METHOD path>` (133-149) S | `--data/-d`, `--header/-H name:value`, `--param k=v`. Non-2xx gives `HTTP <status>` on stderr and exit 1 (`cli/commands/handlers/api.ts:44-47`). Streams bodies (51-68) |
| `debug agents`, `debug config` (150-188) S | `config` prints redacted config sources |
| `debug heap-dump` | `--directory`; `--server` only |
| `debug paths [db\|home\|data\|config\|cache\|state\|tmp\|bin\|log\|repos]` | Needs no server |
| `auth list` (189-251) S | `--format default\|json` |
| `auth login [target]` S | `--method`, `--answer k=v` |
| `auth logout [target] [credential]`, `auth switch [target] [credential]` S | |
| `auth export [target]`, `auth import [file]` S | Export prints secrets as JSON; import reads stdin if no file |
| `login` (252-257) S | **Hidden** alias of `auth login` |
| `mcp list`, `mcp auth [name]`, `mcp logout <name>` (258-301) S | |
| `mcp add <name> [command…]` | `--url`, `--header k=v`, `--env k=v`, `--global` (false). No S |
| `plugin list` (302-348) S | `--builtin` (false) |
| `plugin add <package>`, `plugin remove <package>` | No S |
| `plugin check [target]`, `plugin update [target]` S | |
| `models` (349-352) S | Sorted `provider/id` lines, no JSON (`cli/commands/handlers/models.ts:20-23`) |
| `stats` (353-383) S | `--days` int>=0, `--year` 1970-9999, `--all`, `--project`, `--models`, `--tools`, `--cost`, `--full`, `--limit` int>=1 (5), `--json` |
| `mini` (384-419) S | `--continue/-c`, `--session/-s`, `--fork`, `--replay`/`--no-replay`, `--replay-limit` int, `--model/-m`, `--agent`, `--prompt/-p`, hidden `--demo` (417) |
| `run [message…]` (420-471) S P | See section 2 |
| `session list` (472-521) S | `--max-count/-n` int>=1 (help says 100), `--format table\|json` |
| `session delete <id>`, `session export [id]`, `session import <file\|URL>` S | `export --sanitize`; `import --directory` |
| `service start\|restart\|status\|stop` (522-563) | `status` prints the URL or "stopped" |
| `service get [key] [name]`, `set <key> <value> [env-value]`, `unset <key> [name]` | Keys: `disabled remote hostname port password cors env` (`cli/services/service-config.ts:41`) |
| `reload` (564-567) S | |
| `machine add <name>` / `list` / `remove <name>` / `update [name]` (568-614) S | `add --url --replace`; `update --all --to --force --wait` |
| `pair` (615-633) | `--url`, `--remote`, `--yes/-y` |
| `serve` (634-650) | `--hostname`, `--port` 0-65535, `--cors` (repeatable), `--service`, `--stdio`. The last two have no description but are not hidden (647-648), and can't be combined (`cli/commands/handlers/serve.ts:9`) |

**Host trap.** Commands that call `ServerConnection.resolve()` with defaults (`models`, `session`, `api`, `auth` and others) **start the persistent background service** if none runs (`cli/services/server-connection.ts:62-65`). Pass `--standalone` or `--server`.

**`serve` output** (`cli/server-process.ts:227-235`):
- Default: `server listening on <url>`, plus `server password <pw>` when no password was supplied.
- `--stdio`: one JSON line containing `url`; exits on stdin EOF (253-266). Password variables are deleted so tools don't inherit them (87-91).
- OpenCode's own standalone mode uses this launch: username `opencode`, random password, SIGTERM then kill after 3 s (`cli/services/standalone.ts:18-53`).
- Hostname defaults to 127.0.0.1 (`cli/server-process.ts:72`). Service mode uses port 49374 (`cli/services/service-config.ts:79-83`).

**TUI commands** (names only, `tui/app.tsx` and siblings): agents btw cd clear connect debug diff editor exit find fork help highlights mcps models new open pair plugins redo reload rename restart sessions settings skills stats status terminal themes timeline undo update usage variants worktrees. There are about 223 keybind definitions, leader `ctrl+x` (`tui/config/keybind.ts`).

## 2. `opencode run`

**Flags** (`commands.ts:420-471`): `--continue/-c`, `--session/-s <id>`, `--fork`, `--worktree/-w[=name]` (value only with `=`, `cli/framework/flag.ts:3-11`), `--model/-m provider/model#variant`, `--agent`, `--format default|json` (default), `--file/-f` (up to 100), `--title`, `--archived`, `--thinking`, plus S and P.

**Server used** (`cli/commands/handlers/run.ts:9-10`, `autostart: false`):
- It uses the background service if one is running (version mismatch ignored), otherwise a private server (`server-connection.ts:55-60`).
- On the background service, `run` sends its environment minus passwords to the session (`cli/run/run.ts:108`, `cli/env.ts:15-22`).
- Config variables are read by the server process (`cli/server-process.ts:104-135`). Inline config is therefore ignored when a service already runs, so **pass `--standalone`** (Inferred).

**Input** (`cli/run/run.ts:63-74,148-152`; `cli/util/io.ts:25-51`):
- TTY stdin is ignored. With no message argument, all of stdin is the prompt.
- With a message, a FIFO or file is read fully and appended after a newline. Other stdin, such as a socket, counts only if readable within 1000 ms.
- Empty input: "You must provide a message".
- `--file` takes regular files up to 10 MiB. Text is inlined as `<file name="…">`; images, PDFs and binaries become data URIs (`run.ts:163-195`).
- Text goes only through `session.prompt`, so slash commands don't run.

**Session targeting** (`cli/run/session-target.ts`):

| Flag | Behaviour |
|---|---|
| `--session <id>` | Resumes; an unknown ID is **created with that ID** (62-76, 106-110). With `--fork`, unknown gives "Session not found" |
| `--continue` | Newest non-archived root session for exactly this directory (168-189); otherwise a new one |
| `--fork` | "--fork requires --continue or --session" (`run.ts:60`) |
| `--worktree` | Not with `--continue`/`--session` (`run.ts:61-62`) |
| `--title` / `--archived` | New sessions only / new or forked only (120-125) |

**JSON output.** NDJSON on stdout. Every line is `{type, timestamp, sessionID, ...data}` (`cli/run/noninteractive.ts:383-387`). There are eight types:

| `type` | Payload | Emitted |
|---|---|---|
| `step_start` | `part:{id,sessionID,messageID,type:"step-start",snapshot?}` | Once per assistant message (477-481, 515-520) |
| `text` | `part:{id,sessionID,messageID,type:"text",text,time:{start,end}}` | Block **completed**, not deltas (395-428, 535-546) |
| `reasoning` | As `text`, plus `metadata` | Only with `--thinking` (407) |
| `tool_use` | `part:{partID,sessionID,messageID,type:"tool",id,tool,state}` | Only on completion or failure (430-461) |
| `step_finish` | `part:{id,sessionID,messageID,type:"step-finish",reason,snapshot,cost,tokens}` | Step end (521-525) |
| `retry` | `messageID,attempt,nextRetryAt,error` at top level | Provider retry (500-507) |
| `background_wait` | `jobs:[{id,kind,title}]` | Waiting on background jobs (488-496) |
| `error` | `error:{type,message}`, possibly more fields | Failure (484-486; `cli/run/run.ts:224-236`) |

`tool_use` states: `{status:"completed",input,output,title,metadata,time}` or `{status:"error",input,error,metadata,time}`.

Examples (constructed from source, not recorded):
```json
{"type":"step_start","timestamp":1,"sessionID":"ses_1","part":{"id":"prt_a","sessionID":"ses_1","messageID":"msg_1","type":"step-start"}}
{"type":"text","timestamp":3,"sessionID":"ses_1","part":{"id":"prt_b","sessionID":"ses_1","messageID":"msg_1","type":"text","text":"Hi","time":{"start":2,"end":3}}}
{"type":"reasoning","timestamp":3,"sessionID":"ses_1","part":{"id":"prt_c","sessionID":"ses_1","messageID":"msg_1","type":"reasoning","text":"…","metadata":{},"time":{"start":2,"end":3}}}
{"type":"tool_use","timestamp":5,"sessionID":"ses_1","part":{"partID":"prt_d","sessionID":"ses_1","messageID":"msg_1","type":"tool","id":"call_1","tool":"read","state":{"status":"completed","input":{},"output":"…","title":"read","metadata":{},"time":{"start":4,"end":5}}}}
{"type":"step_finish","timestamp":6,"sessionID":"ses_1","part":{"id":"prt_e","sessionID":"ses_1","messageID":"msg_1","type":"step-finish","reason":"stop","cost":0,"tokens":{"input":1,"output":1,"reasoning":0,"cache":{"read":0,"write":0}}}}
{"type":"retry","timestamp":7,"sessionID":"ses_1","messageID":"msg_1","attempt":1,"nextRetryAt":9,"error":{"type":"unknown","message":"…"}}
{"type":"background_wait","timestamp":8,"sessionID":"ses_1","jobs":[{"id":"job_1","kind":"subagent","title":"…"}]}
{"type":"error","timestamp":9,"sessionID":"ses_1","error":{"type":"unknown","message":"…"}}
```

**Ordering.** Live event order, then a reconcile pass prints anything missed (possibly only a text suffix, 412), then a final `error` (317-321). There is no init line, no "done" line and no prompt echo; process exit is the end marker. Subagent events are not printed.

**Default format.** Text goes to stdout; tools, errors and status go to stderr (`cli/run/ui.ts:10-12`).

**Permissions and questions** (`noninteractive.ts`):
- With `--auto`, requests are approved once unless `metadata.required` is true (98). Otherwise they are rejected with "This non-interactive run cannot ask the user for permission…" (58).
- The rejection notice "…; auto-rejecting" (103) goes to **stderr only; there is no JSON line**.
- Questions are cancelled with feedback and the run continues (55). Any other form is cancelled and the run **fails**: "Cancelled a request for input this run cannot answer" (139).

**Exit codes**

| Code | Meaning |
|---|---|
| 0 | First idle marker after the prompt succeeded, and so did any background-job turns (329-345) |
| 1 | Failure (`noninteractive.ts:320`, `run.ts:225`), or a second signal or missed shutdown deadline (`cli/shutdown-deadline.ts:33,38`) |
| 130 / 143 | SIGINT / SIGTERM (`cli/index.ts:122-125,193`; asserted in `packages/cli/test/run/process.test.ts:163,215-218`) |

On a signal, `run` cancels the prompt if not yet promoted, interrupts the session, cancels background jobs and waits for quiet (275-303). No JSON `error` line is written.

**Verdict.** Multi-turn chat **is possible** with one `run --session <id>` process per turn. Compared with the HTTP API, it loses:
- token streaming and running-tool state;
- answering permissions, questions and forms;
- steering, queueing, and interrupting by any means but a signal;
- subagent events and session, model or agent change events;
- a warm server, since each standalone turn starts one.

Treat it as a one-shot or CI mode, not the driver transport.

## 3. Configuration

**Files.** `opencode.json` and `opencode.jsonc`; jsonc loads later and wins (`core/config/discovery.ts:13`). Trailing commas are allowed (`core/config.ts:165`). `$schema` is `https://opencode.ai/config.json` (`docs/config.mdx:10`). TUI settings live separately in `<config dir>/cli.json`, schema `https://opencode.ai/v2/cli.json` (`cli/config/schema.ts:4`).

**Precedence, lowest to highest** (`core/config.ts:423-446`):
1. Console (integration) documents
2. Remote `<origin>/.well-known/opencode`, only for origins the user logged in to (`core/wellknown.ts:13-32,67-68`)
3. Global directory
4. `OPENCODE_CONFIG` file
5. Project `opencode.json(c)`, filesystem root down to cwd
6. Project `.opencode/opencode.json(c)`
7. `<config>/project/<project-id>/` (experimental flag `project_overlay`)
8. `OPENCODE_CONFIG_CONTENT`
9. Managed settings: system directory, macOS MDM `ai.opencode.managed`, Windows registry policy. System directories are `/Library/Application Support/opencode`, `/etc/opencode` and `ProgramData\opencode` (`discovery.ts:31-41`). The CLI has no switch to turn these off.

Managed *policies* load first and carry the highest authority. For scalars the last document wins (34-37); lists and maps merge per domain.

**Behaviour to plan for**
- Malformed JSON and invalid keys are **only logged as warnings**; unknown keys are ignored (`core/config.ts:31,163-196`). A host gets no failure signal.
- `{env:VAR}` and `{file:path}` are substituted; missing values become empty strings (`core/config/variable.ts:27-31,54-95`).
- Files are watched and reloaded, 100 ms debounce (`core/config.ts:505-511`).

**v1 to v2.** v1 keys are converted in memory at load; the file is not rewritten (`core/config/normalize.ts`).

| v1 | v2 |
|---|---|
| `autoupdate` | `update` (true→auto, false→disable) |
| `autoshare`, `snapshot`, `attachment`, `reference` | `share`, `snapshots`, `media`, `references` |
| `command`, `agent`/`mode`, `provider`, `plugin` | `commands`, `agents`, `providers`, `plugins` |
| `permission` + `tools` | `permissions` |
| `small_model` | `agents.title.model` |
| `mcp.<name>` | `mcp.servers.<name>` |
| `enabled_providers`, `disabled_providers` | `policies` on `provider.use` |
| `logLevel`, `server`, `layout`, top-level `subagent_depth`, several `experimental.*` | Dropped (46-55) |

**Top-level keys** (33, `schema/config.ts:27-126`)

| Key | Type | Purpose |
|---|---|---|
| `$schema` | string | Editor schema |
| `shell` | string | Shell for tools |
| `model` | `"provider/model"` or `{providerID,model,variant}` | Default model. Root `model` currently drops `#variant` (`docs/config.mdx:148-151`) |
| `default_agent` | string | Default agent |
| `update` | `disable\|notify\|auto` | Update policy |
| `share` | `manual\|auto\|disabled` | Sharing |
| `enterprise` | `{url}` | Enterprise URL |
| `username` | string | Accepted but not displayed (`docs/config.mdx:191`) |
| `timezone` | IANA string | Time zone |
| `automations` | bool, true | Scheduled automations |
| `permissions` | Rule[] | Permission rules |
| `policies` | `{action,resource,effect}[]` | Hard allow/deny |
| `agents` | Record | Agents |
| `snapshots` | bool | File snapshots |
| `watcher` | `{ignore[]}` | File watching |
| `formatter` | bool or Record | Formatters |
| `lsp` | bool or Record | Accepted; V2 "does not run language servers" (`docs/migrate-v1.mdx:455`) |
| `media` | `{image:{…}}` | Image resizing limits |
| `tool_output` | `{max_lines,max_bytes}` | Truncation |
| `mcp` | `{timeout,servers}` | MCP |
| `compaction` | `{auto,background,keep:{tokens},buffer}` | Compaction |
| `skills` | string[] | Skill paths or URLs |
| `commands` | Record `{template,description,agent,model,subagent}` | Custom commands |
| `instructions` | string[] | Extra instructions |
| `references` | Record | Reference repos or paths |
| `websearch` | false or `{provider}` | Web search |
| `plugins` | (string or `{package,options}`)[] | Plugins; a `"-target"` string removes one (`core/config/plugin/source.ts:122-124`) |
| `worktree` | `{directory}` | Worktree location |
| `warming` | bool or `{prompt,interval,duration}` | Cache warming |
| `providers` | Record | Providers |
| `identities` | Record (oidc or command) | Workload identity |
| `experimental` | object | Flags, `subagent_depth` (2), `location_idle_timeout` and others |

(That is 32 rows; I counted 33 keys in the schema, so recheck against `schema/config.ts` before publishing the count.)

**Shapes**
- **Permission rule:** `{action, resource, effect: allow|deny|ask}` (`schema/permission.ts:56-67`).
- **Agent:** `model, request{headers,body}, system, description, mode(subagent|primary|all), hidden, color, steps, disabled, permissions` (`schema/config/agent.ts:12-27`).
- **Provider:** `canonical, name, env[], package, compatibility, settings, headers, body, identity, discovery{format,path}, models` (`schema/config/provider.ts:130-145`).
- **Model:** `modelID, type, family, name, package, settings, headers, body, capabilities, variants[], cost, disabled, limit{context,input,output}` and others (91-128).
- **MCP local:** `{type:"local", command[], cwd, environment, disabled, codemode, timeout, protocol, pool}`. **Remote:** `{type:"remote", url, headers, oauth|false, identity, …}` (`schema/mcp.ts:7-78`).
- **Policy actions:** `provider.use`, `tool.use`, `mcp.use`, `skill.use`, `plugin.use`, `websearch.use`, `integration.connect`, `integration.use` and three experimental ones (`schema/config/policy.ts:24-36`).

**Inline injection: yes.**

| Variable | Effect (`cli/server-process.ts`) |
|---|---|
| `OPENCODE_CONFIG_CONTENT` | Inline JSON/JSONC, above everything but managed settings (134) |
| `OPENCODE_CONFIG` | One extra file (133) |
| `OPENCODE_CONFIG_DIR` | Replaces the global config directory (39, 124) |

Avoid `PATCH /api/experimental/config` for this: it **writes the user's global file** and covers few keys (`packages/protocol/src/groups/config.ts:35`, `schema/config.ts:132-139`).

## 4. Environment variables

**Search.** `grep -rhoE '\bOPENCODE_[A-Z0-9_]+\b'` over non-test `.ts`/`.tsx` in cli, server, core, client, util, tui, schema, plugin, protocol, sdk, ai and process-daemon. It found **69 names**. A second scan for real read sites (`process.env`, `Config.*`) confirmed **54 read at runtime**: 46 outside the TUI and 8 more only in the TUI. The other 15 are 11 build constants or non-reads and 4 set only for child processes (`OPENCODE_SESSION_ID`, `OPENCODE_TERMINAL`, `OPENCODE_WORKTREE_BASE`, `OPENCODE_WORKTREE_PATH`).

"D" = in the V2 docs (12 names). The other 42 are undocumented there. **H** = use for hermetic hosting.

| Variable | Purpose | Read at |
|---|---|---|
| `OPENCODE_CONFIG`, `_CONFIG_CONTENT`, `_CONFIG_DIR` **H** | Config injection | `cli/server-process.ts:133,134,39` |
| `OPENCODE_DISABLE_PROJECT_CONFIG` (D) **H**, `OPENCODE_CONFIG_PROJECT_DISABLE` | Skip project config | `:126` |
| `OPENCODE_DISABLE_CLAUDE_CODE` (D) **H**, `…_SKILLS`, `…_PROMPT` (D) | Ignore `.claude` skills and CLAUDE.md | `:130,131,138,139` |
| `OPENCODE_DISABLE_MODELS_FETCH` **H** | No catalog fetch | `:121` |
| `OPENCODE_MODELS_PATH`, `OPENCODE_MODELS_URL` | Catalog file / host | `:120,119` |
| `OPENCODE_DISABLE_FILEWATCHER`, `OPENCODE_FILEWATCHER_DISABLE` | No file watching | `:146` |
| `OPENCODE_DISABLE_FFF`, `OPENCODE_GIT_BASH_PATH`, `OPENCODE_SIMULATE`, `OPENCODE_CLIENT` | File finder; Git Bash; simulation; client name | `:148,143,114,105` |
| `OPENCODE_DB` (D) **H** | Database path or `:memory:` | `cli/database-path.ts:6` |
| `OPENCODE_DISABLE_CHANNEL_DB` | Shared DB name | `cli/database-path.ts:8` |
| `OPENCODE_PASSWORD` (D) **H**, `OPENCODE_SERVER_PASSWORD` (D, legacy) | Server password | `cli/env.ts:10,11` |
| `OPENCODE_DISABLE_AUTOUPDATE` **H** | No update check | `cli/services/updater.ts:608` |
| `OPENCODE_DISABLE_FREE_MODELS` (D) **H** | Hide hosted free models | `core/model.ts:150`, `core/plugin/provider/opencode.ts:213` |
| `OPENCODE_API_KEY` (D) | Hosted provider key | `opencode.ts:502` |
| `OPENCODE_FLAGS` (D) | Experimental flags: `a,-b,all` | `core/flag/resolve.ts:13-19` |
| `OPENCODE_LOG_LEVEL` (D), `OPENCODE_PRINT_LOGS` | Logging | `util/observability/logging.ts:165,160` |
| `OPENCODE_TEST_HOME` **H** | Overrides home, but not the XDG roots | `util/global.ts:17` |
| `OPENCODE_CLI_CONFIG_CONTENT` (D) | Inline `cli.json` | `cli/config/config.ts:32` |
| `OPENCODE_CLAUDE_PATH` (D) | Claude Code binary | `core/plugin/provider/claude-agent/claude/io.ts:23` |
| `OPENCODE_DISABLE_GZIP`, `OPENCODE_REPO_CLONE_GITHUB_BASE_URL`, `OPENCODE_WEB_DIR`, `OPENCODE_TUI_CHANNEL` | Request gzip; clone base; web assets; TUI channel | `core/model-resolver.ts:362`, `core/repository.ts:165`, `cli/app-assets.ts:25`, `cli/commands/handlers/default.ts:110` |

- **Internal (12):** `OPENCODE_` + `PTY_HANDOFF`, `PTY_BIN`, `NODE_PTY_PATH`, `PARCEL_WATCHER_PATH`, `PHOTON_WASM_PATH`, `RIPGREP_PATH`, `NODE_ASSETS_DIR`, `SSH_ASKPASS_PORT`, `SSH_ASKPASS_TOKEN`, `SERVICE_BIND_TIMEOUT_MS`, `SERVICE_REGISTRATION_INTERVAL_MS`, `DIRECT_TRACE`.
- **TUI or development (8):** `SHOW_TTFD`, `DRIVE`, `STORY`, `STORY_MEDIA`, `ROUTE`, `FAST_BOOT`, `ZED_DB`, `EDITOR_SSE_PORT`.
- **Other:** `XDG_{DATA,CACHE,CONFIG,STATE}_HOME` (`util/global-roots.ts:5-8`), `NO_PROXY` (`cli/index.ts:24-33`), `HTTP(S)_PROXY`, `NODE_EXTRA_CA_CERTS`, `OTEL_EXPORTER_OTLP_ENDPOINT`/`_HEADERS` (`cli/index.ts:169-170`), `SHELL`, `EDITOR`, `VISUAL`, `NO_COLOR`, and AWS, Google, Azure, Cloudflare, GitLab, Databricks, Snowflake and AI Core variables. Provider key names come from the catalog, so that list is open-ended.
- I found no variable that disables plugins or MCP; use config.

**Hermetic recipe** (Inferred from the reads above, not run): temporary `HOME` and all four `XDG_*_HOME`; `OPENCODE_DB` in the temp directory; set to `1`: `OPENCODE_DISABLE_MODELS_FETCH`, `_AUTOUPDATE`, `_FREE_MODELS`, `_PROJECT_CONFIG`, `_CLAUDE_CODE`; plus `OPENCODE_CONFIG_CONTENT` and `OPENCODE_PASSWORD`; no provider keys; `serve --stdio` or `--standalone`. Managed system config still applies.

## 5. Files on disk

XDG layout on every OS, including macOS and Windows (`util/global-roots.ts:5-8`, `util/global.ts:15-27`).

| Root | Default | Contents |
|---|---|---|
| Data | `~/.local/share/opencode` | Database, `log/`, `repos/`, `snapshot/`, `worktree/`, artifacts, tool output |
| Config | `~/.config/opencode` | `opencode.json(c)`, `cli.json`, `service.json` (0600; can hold a password), `project/<id>/` |
| State | `~/.local/state/opencode` | `service.json` registration (0600), `locks/`, `pty/` |
| Cache | `~/.cache/opencode` | `npm/`, `skills/`, `bin/` |
| Temp | `<os tmp>/opencode` | Scratch |

- **Database:** `opencode.db` for release channels, otherwise `opencode-<channel>.db` (`cli/database-path.ts:4-13`). The file, `-wal` and `-shm` are set to 0600 (`core/database/database.ts:86-99`); Windows relies on ACLs.
- **Credentials:** `credential` table in that database (`core/credential.ts:12,110-116`). Values look like unencrypted JSON (Inferred).
- **v1 import:** v1's `auth.json` is imported once (`core/database/migration/20260805200742_import_legacy_credentials.ts:39`), and v1 sessions too (`core/database/v1-migration.bun.ts:826-831`). Never point tests at a real data directory.
- **Log:** `log/opencode.log`, trimmed from 50 to 25 MiB (`util/observability/logging.ts:9-10,59-62`).

## 6. Models and providers

- **Syntax:** `provider/model#variant`. The first `/` splits, so model IDs may contain `/` (`schema/model.ts:28-42`).
- **Default model** (`core/model.ts:360-382`): configured `model`, then the model of the most recently updated root session **in any project**, then the first available text model. Always pass a model.
- **Free tier:** without a key, the `opencode` provider is enabled with `apiKey: "public"` (`core/plugin/provider/opencode.ts:502-506`).
- **Catalog** (`core/models-dev.ts`): `https://models.opencode.ai` + `/experimental/v2.0/api.json` (900, 904), refreshed every 5 minutes, cached in the database, bundled snapshot as fallback (1192). `OPENCODE_MODELS_PATH` alone does not stop the refresh (1060).
- **Keys:** a stored credential wins, then the provider's `env` variables (`core/integration.ts:441-460`). Either replaces `settings.apiKey` (`core/model-resolver.ts:402`). Keyless is allowed (636-645).

Custom provider for a local mock server (checked against the schema and `docs/providers.mdx:99-117`; **not executed**):
```json
{"$schema":"https://opencode.ai/config.json","model":"mock/test-model","share":"disabled","snapshots":false,
 "policies":[{"action":"provider.use","resource":"*","effect":"deny"},{"action":"provider.use","resource":"mock","effect":"allow"}],
 "providers":{"mock":{"name":"Mock","package":"@opencode/ai/providers/openai-compatible",
  "settings":{"baseURL":"http://127.0.0.1:PORT/v1","apiKey":"test"},
  "models":{"test-model":{"name":"Test","limit":{"context":200000,"output":32000}}}}}}
```
The package is bundled, so no npm install (`core/provider-packages.ts:21-25,61`). The mock should serve `POST <baseURL>/chat/completions` (Inferred from `packages/ai/src/protocols/openai-chat.ts:37`).

## 7. Updates, telemetry and startup traffic

- **Update check:** started only by the TUI (every 10 minutes, `cli/commands/handlers/default.ts:83-100`) and `upgrade`, not by `run`, `serve`, `acp` or `mini`. The policy comes only from the global config files (`cli/services/updater.ts:198-206`), so `OPENCODE_CONFIG_CONTENT` can't change it. Default is `notify`. URL: `https://opencode.ai/update/api/…` (324).
- **Telemetry:** my grep found no analytics client in cli, core, server or util. OpenTelemetry exports only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set (`util/observability.ts:36`).
- **Server startup or background:**
  - the model catalog;
  - localhost probes for Ollama (11434), LM Studio (1234) and vLLM (8000) every 30 s (`core/plugin/provider/local.ts:44-54,154-166`; polling when unconfigured is Inferred);
  - npm installs and daily checks for package plugins (`core/plugin/update.ts:10`);
  - well-known and Console config if signed in, and configured remote MCP, skill and instruction URLs;
  - ripgrep from GitHub if none is found (`core/ripgrep/binary.ts:92-150`).

## 8. Release channels

- **npm:** `@opencode/cli`, version 2.6.3, binaries `opencode` and `opencode2` (`packages/cli/package.json:3-4`). Platform packages are `@opencode/cli-<os>-<arch>` (`packages/cli/script/pack.ts:24-32,101-121`).
- **`opencode-ai`:** I found no reference in the 2.x release scripts or installer. V1 lives on branch `v1` (`script/release.ts:65,170-174`).
- **README installs:** `curl -fsSL https://opencode.ai/v2/install | bash`, `npm i -g @opencode/cli@latest`, Homebrew, pacman, AUR, mise, nix.
- **Channels** (`.github/release/plan-release.sh`): stable → npm tag `latest`, git tag `v<ver>`; dev → `0.0.0-dev-<run>`, npm tag `dev`.
- **GitHub releases:** CLI archives, desktop builds and `SHA256SUMS` (`.github/release/publish-github-release.sh`).
- `packages/cli-rs` is a Rust client that "does not ship yet".

## Not determined

- Runtime confirmation of any output, exit code, the config snippet or the hermetic recipe.
- Whether `@opencode/cli` 2.6.3 is actually on npm (no network).
- Other `effect/cli` built-in flags (such as completions or log level), and the format and exit code of argument errors.
- Whether `username`, `enterprise` and `share` have any effect. A narrow grep of core, server and cli found no consumer of the config keys.
- Exact mapping of v1 provider options (`v1/config/migrate.ts` not read).
- Web UI asset sourcing, the full `cli.json` key list, and semantics of the remaining `experimental` keys.
- Credential encryption: none seen, but not exhaustively traced.
