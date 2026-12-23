# Official VS Code extension 2.1.353: facts the spec relies on

What the reference extension does in 2.1.353, checked when the spec and design baseline moved from 2.1.311. It covers only facts those documents state. For the full 2.1.311 surface see [extension-2.1.311.md](extension-2.1.311.md); for the 2.1.331 → 2.1.353 changes see [the analyst report](claude-code/analysis-2.1.331-2.1.353-extension.md).

- Source: `reference/vsix-2.1.353/x/extension/`, read as text; nothing was executed. **E** is `extension.js`, **W** is `webview/index.js`, and `@N` is a character offset.
- "Since" is the first tracked version (2.1.311, 325, 326, 331, 332, 353) whose bundle contains the code. "353" therefore means "somewhere in 2.1.333–2.1.353".
- Date: 2026-12-22.
- Some behaviour depends on the "new look" (`claudeCode.newLook`, default `false`) or on a remote feature gate. Those are marked.

## Launch

| Fact | Since | Evidence |
| --- | --- | --- |
| Same five fixed `extraArgs` as 2.1.311: `debug`, `debug-to-stderr`, `enable-auth-status`, `no-chrome`, `replay-user-messages`. `safe-mode` is added when `CLAUDE_CODE_SAFE_MODE` is set, for some untrusted launches; `strict-mcp-config` for some probe launches that have no chat | 353 for this form | E@3410724, E@1656272 |
| `includePartialMessages` is always `true`; 2.1.311 turned it off in remote windows | 353 | E@3409388 |
| `settingsDelivery: "argv"` is set. `mcpServersDelivery` is left unset, so the SDK default `'initialize'` applies | 353 | E@3409388, E@2465059 |
| `promptSuggestions` follows the setting `claudeCode.promptSuggestions`, default on | on since 325, setting since 326 | E@3409388 |
| `agentProgressSummaries` unset; `perTaskStopAffordance` and `forwardNestedSubagentToolCalls` on; `forwardSubagentText` and `askWhenAutoModeCannotCheck` not set | unchanged; the last is new in the SDK | E@3409388 |
| Thinking on is `{type: "enabled", budgetTokens: 31999}`, off is `{type: "disabled"}` | unchanged | E@2724447 |
| The model picker writes `model` to user settings and pushes them | unchanged | E@2965903 |
| Host hooks: baseline, save before edit or read, diagnostics (as in 2.1.311); also save before `Bash`, a `Skill` hook, a hook that denies `getOpenEditors` to subagents and one that forces a question before an agent reads the terminal | the additions: 353 | E@3409388, E@3205051, E@3219037 |

Fixed environment (E@3474223): `MCP_CONNECTION_NONBLOCKING=true`, `CLAUDE_CODE_ENABLE_TASKS=0`, `CLAUDE_CODE_EMIT_STARTUP_TIMING=1`, `CLAUDE_CODE_STARTUP_FAILURE_RESULTS=1` (since 325), `BUN_ENABLE_CRASH_REPORTING=0` unless the user set it (since 331), and four variables that describe the extension's own UI (`CLAUDE_CODE_HOST_READS_NO_BASH_EDIT_DIFF`, `CLAUDE_CODE_DESKTOP_RESULT_FIRST`, `CLAUDE_CODE_HOST_HONORS_DEFAULT_TO_NO_IN_DIFF`, `CLAUDE_CODE_HOST_HONORS_DEFAULT_TO_NO_IN_CHROME`). It deletes `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION`, `TRACEPARENT`, `TRACESTATE` and three `CLAUDE_CODE_HOST_*` markers of its own.

## Start and trust

- **Trust is per folder.** A chat starts only when the folder's posture is `trusted`; otherwise the start is refused with a reason (E@1668069). Trusted folders load `user,project,local`; probes in other folders load `user` only and set `CLAUDE_CODE_IGNORE_PERSISTED_TRUST=on` (E@1674484). `workspaceTrust` is sent in `initialize` for trusted folders that carry an attestation. In 2.1.311 there was no per-folder trust.
- `package.json` still declares `untrustedWorkspaces.supported: false`.
- **Initialize timeout.** 60 s by default, longer while `SessionStart` or `Setup` hooks run (E@2373194, E@2474853). After a timeout the start is tried once more, with a 120 s limit (E@622195, E@3379889, E@3412559).

## Chat MCP server

- The in-process server `claude-vscode` always registers `getDiagnostics` (E@3466303).
- It adds `getOpenEditors` and `getTerminalCommands` behind feature gates, and a rename-session tool and `suggestSession` in the new look (E@3466303–3467036). Since 353.
- The second server, `claude-vscode-extension` (debugger), is gone. It was in every tracked version up to 2.1.332.

## Terminal IDE server

Five tools: `openDiff`, `getDiagnostics`, `close_tab`, `closeAllDiffTabs`, `executeCode` (E@3783225–3785559). Port range, lockfile, file modes, auth header and close code 1008 are the same as in 2.1.311 (E@3780153, E@3785559). It now tries the previously used port first (E@3786877).

## Dialog kinds

`supportedDialogKinds` holds `refusal_fallback_prompt`, `fable_overage_consent_prompt`, `auto_mode_server_fallback`, `send_to_project_remote_control_offer` (since 325), `blocked_call`, `network_block`, `socket_block` (since 353), plus two internal ones, `acorn_line` and `acorn_line_direct` (E@2746584, E@2522427, E@3385051).

## Control requests

The bundle sends 64 host → CLI subtypes, as SDK 0.3.353 does; 2.1.311 and SDK 0.3.311 send 55. The nine added are `ask_remote_control`, `decide_held_peer_message`, `end_session`, `get_spend_tags`, `prompt_draft_activity`, `report_under_notice`, `set_peer_delivery`, `set_spend_tags`, `update_queued_message`. None was removed. Counted as `request({subtype:"…"})` literals, so `initialize` is not included.

## Slash-command router

Table at W@2030900–2034800. Compared with 2.1.311:

- **Added:** `/workflows` and `/fork` (since 331); `/effort` without an argument, `/focus`, `/tags`, and typed `/context` and `/usage` (since 353).
- **Removed:** `/design-login`.
- **Changed:** `/plugin install <name>` opens an install request; extra text after some commands is kept as a draft.
- The rule for giving way to a user-defined command is unchanged.

## Agent map

W@762600–768000, W@1141100–1147300.

- Same record keys, provisional `call:` ids and wire-status mapping as in 2.1.311.
- **New display state "Waiting on background work"** (`parked`): a finished agent whose id is in `waiting_task_ids` on `system/background_tasks_changed`. The field is not in `sdk.d.ts` and no recording has it.
- **`/clear` keeps agents that are still working**; 2.1.311 emptied the map.
- A restarted agent keeps its earlier rest periods, and its `summary` and `error` are cleared.
- `resolvedModel` comes from the `async_launched` tool result.
- `task_notification.handback` and `handback_report.toolUseId` are read. `summary_is_report` is not.
- The subtitle no longer says "click an agent for details".

## Working indicator and thinking

- The glyph is three pulsing dots (SVG or canvas, 10 steps of 144 ms; W@2123902) instead of the star frames, which 2.1.332 still had.
- Same 82 verbs and the same timing: swapped after 2 s, 3 s, then every 5 s (W@2125527).
- `claudeCode.spinnerVerbs` wins; without it the user or managed Claude setting `spinnerVerbs` is used (W@2123902, since 332).
- Labels unchanged: `Thinking...`, `Thought for Ns`, `Thinking`. The new look writes `Thinking…`, a minimum of 1 s, and `Thought` when untimed (W@1488245).
- `thinking_duration_ms` on a live `assistant` frame is used only in the new look (W@679735).
- The thinking switch depends on `supportsThinkingOff`. All five models in the 2.1.353 probe report `false`, so it stays hidden (`verification/runs/v2.1.353/hermetic/`).

## Context meter

When the reply to `get_context_usage` has `autoWindowAhead`, it replaces `rawMaxTokens`, the percentage becomes `totalTokens / autoWindowAhead`, and the free segment shrinks by the difference (W@2170766).

## Settings, commands, keybindings

| | 311 | 325 | 326 | 331 | 332 | 353 |
| --- | --- | --- | --- | --- | --- | --- |
| Settings | 23 | 23 | 24 | 28 | 28 | 31 |
| Commands | 31 | 30 | 30 | 34 | 34 | 66 |
| Keybindings | 9 | 9 | 9 | 9 | 9 | 32 |

Added since 2.1.311: `promptSuggestions`, `contextUsageThreshold`, `escapeStopsClaude`, `openSessionsInActiveGroup`, `showFixActions`, `transcriptWidth`, `pinPrompt`, `newLook`. `initialPermissionMode` gained `""` (last used).

## Not checked

- Which gates are on for ordinary users.
- The look and wording of the new dialog kinds.
- The thinking-block details in the new look beyond the labels above.
