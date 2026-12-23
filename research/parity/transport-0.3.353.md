# Claude Agent SDK (TypeScript) 0.3.353 vs the 0.3.311 transport reference

What changed on the wire between `@anthropic-ai/claude-agent-sdk` **0.3.311** and **0.3.353** (`claudeCodeVersion` 2.1.353), for a client that copies the SDK. Rules not listed here are the ones in [transport-0.3.311.md](transport-0.3.311.md); item numbers refer to its section (c).

- Source read: `reference/sdk-pkgs/v0.3.353/package/sdk.mjs`, as data. Nothing from the package was executed.
- `@N` is the **byte offset into the minified 0.3.353 `sdk.mjs`**.
- Date: 2026-12-22.

## How the comparison was done

1. Both bundles were pretty-printed with `tools/pretty.cjs`.
2. Read in full in 0.3.353 and compared with 0.3.311: `ProcessTransport.initialize`, exit handling, shutdown and the line reader; option normalisation; and, in `Query`, the constructor, cleanup, `readMessages`, the control-request handlers, `initialize` and `buildInitializeRequest`, `request`, and the prompt stream.
3. The rest of `Query` (its public methods) was compared only by the list of control subtypes it names.
4. The rules in §1–§7 were then run against real binaries through the Go client; see [Checked](#checked).

Not read line by line: the UI host, remote control and session store code. The Go client does not implement them.

## 1. Command line

| Change | Evidence |
| --- | --- |
| External MCP servers are no longer in `--mcp-config` by default. `mcpServersDelivery` defaults to `'initialize'` | default in the options destructuring @1452625; `--mcp-config` guarded by `!this.options.mcpServersViaInitialize` @1348349 |
| `--await-initialize` is pushed after `--add-dir` and before `--plugin-dir` when anything travels in initialize. It no longer replaces the plugin flags | @1349316 |
| `--initialize-fields=<a,b>` after `--no-session-persistence`, naming `settings`, `disallowedTools`, `additionalDirectories` when they travel that way. MCP servers are not named in it | @1350176 |
| `settingsDelivery: 'initialize'` drops `--settings`, but only for inline JSON that parses to an object. A file path stays on the command line. The default is still `'argv'` | @1452531 |
| With `--sdk-url` (in `extraArgs` or `executableArgs`), MCP servers and settings always go on the command line | @1457151 |
| `--await-initialize` is implied on resume or continue only when the SDK runs its **bundled** binary | `readsInitializeAtBoot`; false whenever `pathToClaudeCodeExecutable` is set |
| `argsInEnvironment` can move the arguments to `CLAUDE_CODE_ARGS_FROM_ENV` (undocumented) | `--args-from-env` |

Nothing was removed and the order of the other flags is unchanged.

## 2. Environment

- `CLAUDE_AGENT_SDK_VERSION` is `0.3.353` (@1451545).
- `BUN_ENABLE_CRASH_REPORTING=0` is set unless `BUN_ENABLE_CRASH_REPORTING` or `BUN_CRASH_REPORT_URL` has a non-empty value (@1350986). This applies to a caller-supplied environment too.
- `CLAUDE_SECURESTORAGE_CONFIG_DIR` is set when a session store supplies the config directory.

## 3. The initialize request

- `askWhenAutoModeCannotCheck` comes after `perTaskStopAffordance` and before `rapidFollowupPreempt` (@1399006).
- `managedSettings`, `settings`, `disallowedTools`, `additionalDirectories` and `mcpServers` come last, in that order. `mcpServers` is the bare `{name: config}` object, without the `{"mcpServers": …}` wrapper that `--mcp-config` has.
- Hook matchers can carry `onFailure`. The bundle also sends `contextOnly`, `replacedByFrame`, `observesOnly`, `judgesSaves` and `whenUnanswered`, which `sdk.d.ts` does not declare.
- `offersBypassSwitchBack`, `keepsBypassHeld`, `agentSdkVersion` are new and undocumented.

## 4. What waits for the initialize response

In 0.3.311 nothing waits. In 0.3.353:

| Condition | What waits | Guard timer |
| --- | --- | --- |
| A hook matcher with `onFailure` other than `"continue"` | Prompts, `interrupt`, `cancel_async_message`, `update_queued_message` | 660 s |
| `settings`, `managedSettings`, `disallowedTools` or `additionalDirectories` in initialize | Prompts and **every** control request except `get_binary_version` (@1372241) | 660 s |
| `mcpServers` in initialize | The same | None |

The session then ends, before any prompt is sent, when the response lacks the confirmation:

- `hook_on_failure_supported` must be `true`, and `hooks_applied` must not be `false`.
- `settings_applied` must be `true` (@1394351).
- `mcp_servers_applied` must be a boolean (@1395583). `false` is only a warning: the session may be running without the servers.

## 5. Control replies and stdin

- The error reply to an unknown subtype carries `error_code: "unsupported_request"` (@1392822). The text is unchanged.
- When a prompt stream ends without a message and the client has callbacks, stdin stays open if the response has `resumes_deferred_tool: true`, until that run ends (@1421445). 0.3.311 closed it at once.
- `can_use_tool` passes on more request fields, among them `non_blocking` and `auto_mode_unchecked`.
- A prompt stream that carries a control message is refused.

## 6. Reading stdout and stderr

- A last line without a newline is dropped (@1340066). 0.3.311 parsed it.
- A line over 524,288,000 bytes is dropped (@1339744). 0.3.311 had no limit.
- `cli_exit_cause=` lines are removed from the stderr text in errors (@1354427).
- If the CLI exits with `unknown option '--await-initialize'` and MCP servers were in initialize, the error says the CLI is too old.

## 7. Which exit error is reported

When the CLI exits non-zero after an error result, the SDK reports the result's text (items 62, 63). Later frames make it forget that text. In 0.3.353 fewer of them do:

- `system/session_writes_lost`, `system/plugin_install` and `system/ui_*` with an `op` field leave it alone (@1382136).
- After a turn that did not call the model, `rate_limit_event` and subagent frames (non-null `parent_tool_use_id`) no longer clear the earlier text (@1382481).
- A `success` result that has `errors` uses them instead of `result`.

The error also gains `apiError`, `apiErrorCode`, `startupFailureReason`, `resumeFailed` and `sessionStopped`, all copied from the result frame.

## 8. New control subtypes named in the bundle

`update_queued_message`, `end_session`, `get_spend_tags`, `set_spend_tags`, `set_peer_delivery`, `decide_held_peer_message`, `report_under_notice`, `ask_remote_control`, `prompt_draft_activity`. None is in the `sdk.d.ts` control union, whose only addition is `set_has_subscribers`. No subtype was removed.

`set_permission_mode` now returns the mode in effect, and `interrupt` accepts `cancel_loop_wakeups`.

## Checked

The Go client's integration tests ran against real binaries and the local mock API:

| CLI | Profile chosen | Result |
| --- | --- | --- |
| 2.1.311, 2.1.325 | 2.1.311 | Pass. With the 2.1.353 profile and an MCP server the session is refused: `mcp_servers_applied` is missing |
| 2.1.326, 2.1.331, 2.1.332 | 2.1.311 | Pass. The 2.1.353 profile also works |
| 2.1.353 | 2.1.353 | Pass, including MCP servers and settings sent in initialize |

Tested only with a scripted CLI: `resumes_deferred_tool`, the §7 rules, and a CLI that does not know `--await-initialize`.
