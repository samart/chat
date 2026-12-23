# GitHub Copilot CLI 1.0.127 → 1.0.130-6: what changed

This document lists everything found to differ between the GitHub Copilot CLI **1.0.127** (2026-12-15) and **1.0.130-6** (2026-12-23), on macOS arm64. **1.0.130-6 is a prerelease**: npm tags it `prerelease` on 2026-12-23, while `latest` is 1.0.129. The final 1.0.130 may differ. The CLIs pair with `@microsoft/copilot-sdk` **2.0.14** and **2.0.17-preview.6**, both on protocol 4.

The range covers two plain releases (1.0.128 and 1.0.129) and seven prereleases (1.0.130-0 to -6). Only the two ends were extracted, so a change is dated only where the changelog names its release.

**Verdict: Ready, with two things to check before upgrading.**

1. **A malformed user `settings.json` now stops the CLI from starting.** The file is the one in `~/.copilot` or `$COPILOT_HOME`; it must be valid JSON and hold an object. This applies to `--headless --stdio`, `--acp` and `copilot -p`. The process prints an error on stderr and exits 1 without answering `connect` or `initialize`. 1.0.127 ignored the file and started normally. Announced in 1.0.129.
2. **MCP tool names changed in `permissionRequest` hooks**, from `server/tool` to `server-tool` (1.0.130-0). A matcher or script written for `server/tool` stops matching, so a hook that denied or approved an MCP tool would no longer act on it (inferred; no hook was run). `preMcpToolCall` uses `server/tool`.

A host that shows account quota has a third: the `session.quota.*` methods, the `session.quota_observation` event and the `selectionId` parameter of `account.getQuota` were removed. [The spec](../copilot-cli-spec.md) never used them.

Nothing else a host sends or reads was removed or renamed. Every change to `session.create`, `session.resume` and existing events adds optional fields.

This is independent analysis of observed behaviour, not a GitHub document. Every RPC method is marked `experimental`, and items marked *internal* can change without notice.

## How this was measured

| Signal | 1.0.127 → 1.0.130-6 |
| --- | --- |
| Integrity | The loader, darwin-arm64 and SDK tarballs match `npm view … dist.integrity`. Binary SHA-256 `9dce438d…`. The SDK declares `copilotCliVersion` 1.0.130-6 |
| Manifests | `copilot-1.0.127.json`, `copilot-1.0.130-6.json`, built with `--help-dir`; two extractor runs give identical bytes |
| Surface diff | **579** changes: 189 additive, 341 neutral, 49 labelled breaking ([full diff](../../verification/diff-copilot-1.0.127-1.0.130-6.md)) |
| The 49 "breaking" labels | 36 are the quota rework, 5 are background agents, and 8 are extractor artifacts or test-only names |
| Raw diffs | Help pages: 78 in both versions, 11 differ, no per-command page changed. Schemas: methods 1,125 → 1,136, events 191 → 195. With `$ref`s followed and description-only edits ignored, 71 common methods and 18 common events changed; the manifest diff sees 10 and 11 |
| Runtime | Offline handshake and ACP `initialize` pass on both and exit 0. The same runs with a broken `settings.json` pass on 1.0.127 and exit 1 on 1.0.130-6 |
| Changelog | 106 bullets: 17 in 1.0.128, 45 in 1.0.129, 44 in the 1.0.130 prereleases |
| Analysts | Four reports (command line, protocol and SDK, runtime, changelog), spot-checked by the lead. An independent review of this document found 11 errors or overstatements and 17 omissions; the errors were corrected and the omissions that affect hosts were added |

## What to do

| Priority | Change | Since | Action |
| --- | --- | --- | --- |
| Must | Malformed `settings.json` stops headless, ACP and `-p` runs [R] | 1.0.129 | Treat an exit before the `connect` reply as a start failure and show stderr. If your program writes the file, write it atomically |
| Must (hook authors) | MCP tools in `permissionRequest` hooks are named `server-tool` [B] | 1.0.130-0 | Change matchers and scripts. To support both versions, match both forms. Use the raw `serverName` field instead of splitting the name |
| Must (quota displays) | `session.quota.get`, `.refresh`, `.takeWarnings` and `session.quota_observation` removed; `selectionId` removed from `account.getQuota` [B only if used] | ≤ 1.0.130-6 | Use `session.account.getQuota` or `account.getQuota` with `cachePolicy`, and the `quota` field on `assistant.usage`. Nothing replaces `takeWarnings` |
| Should | `approvalPolicy` on `permission.requested` [A] | ≤ 1.0.130-6 | Apply your own auto-approval only if `hostAutoApprovalAllowed` is true. If `canAcceptAssistedApproval` is true, you may accept the CLI's recommendation instead. If both are false, ask a person |
| Should | `sandboxed` on `tool.execution_complete` is now described as a session setting [R] | ≤ 1.0.130-6 | Don't show it as "this call ran in a sandbox". Use `sandboxEnforcement` |
| Should | Built-in Computer Use is off while MCP sandboxing is on [R] | 1.0.129 | Set `sandbox.computerUseBypass: true` if you need it, or explain why it is missing |
| Should | Sandboxed processes can't reach the host SSH agent, and get a private temp directory when none is configured (Linux, macOS) [R] | 1.0.129 | Expect Git over SSH to fail in the sandbox if it relied on the agent, and don't pass files through the shared temp folder (both inferred) |
| Should (terminal hosts) | With device policy, the CLI enters the alternate screen only after settings load [R] | 1.0.128 | If you wait for the alternate screen, also handle the process exiting first |
| Should | Different permission prompts: Assisted Permissions no longer reuses one-time approvals, and "Allow All" from granular flags isn't saved by `/new` and `/clear`. Other changes make Assisted Permissions ask less often [R] | 1.0.130-2, 1.0.130-0 | Answer repeated requests; pass the allow flags again on resume |
| Should | Unanswered MCP sign-in requests time out sooner [R] | 1.0.129 | Show sign-in requests at once. The new limit isn't stated |
| Should | ACP offers only one-time approval when enterprise policy requires it [R] | 1.0.130-0 | Build the choices from the options in the request; don't assume an "always" option |
| Should | Five model IDs dropped from `copilot help config` [R] | ≤ 1.0.130-6 | Don't hard-code model IDs; read `models.list` |
| May | `--service-tier flex` with a timeout and fallback [A] | 1.0.130-0 | Lower-cost batch runs with `-p` |
| May | Audio attachments [A] | 1.0.128 | Needs a model and provider with audio input; not offered over ACP |
| May | Project config in `.copilot/skills/` and `.copilot/mcp-config.json` [A] | 1.0.129 | List them in configuration views: a trusted workspace can now load servers from there |
| May | `session.escalate`, `trustedRoots`, `disabledExtensions`, `authorityGrants`, `sessions.readBinaryAsset` [A] | ≤ 1.0.130-6 | See the sections below |

"≤ 1.0.130-6" means the change arrived somewhere after 1.0.127 and the changelog doesn't say where.

## Command line

Long flags in the root `--help` go 79 → 83. No public flag or subcommand was removed.

| Change | Item | Notes |
| --- | --- | --- |
| Added | `--service-tier <flex\|default>` | Prompt mode only. `flex` is lower-cost, lower-priority processing. Models without it use the standard tier. A resumed session keeps its saved tier unless the flag is given |
| Added | `--service-tier-timeout <seconds>` | How long a request waits for flex capacity (default 300). Requires `--service-tier flex` |
| Added | `--service-tier-fallback <default>` | Use the standard tier after the timeout instead of failing. Requires `--service-tier flex` |
| Added | `--resume-all` (1.0.130-4) | Interactive terminals only. Reopens the local sessions that were loaded at the last clean exit in this folder |
| Changed | `--attachment` | Also takes audio: WAV, MP3, M4A, WebM, Ogg. Still for non-interactive mode only. The runtime has a message for leaving audio out when the model can't take it, so don't rely on an error |
| Hidden, added | `--multiplayer` | Makes a `--cloud` session joinable by link. Behind the `CLI_MULTIPLAYER_SESSIONS` feature flag |
| Hidden, added | `copilot host status`, `resolve`, `start`, `stop`, `install` | Manage a standalone shared host, including installing one over SSH. Behind `STANDALONE_SSH_HOST`. `host resolve` prints a connection token: "Treat stdout as a credential: do not log or persist it." |

**Non-interactive mode**

- **Malformed settings.** The error reads "User settings file … could not be parsed (…). Fix … so it contains a valid JSON object and try again." The exit code is 1. Valid JSON that isn't an object, such as `[]`, fails the same way. Recorded for `--headless --stdio` and `--acp`; for `-p` it comes from reading the code and from the changelog. Interactive runs only warn.
- **Final JSON line.** Its fields are unchanged.
- **`copilot sessions list`.** Piped output, `--json` and the exit codes are unchanged. Only output to a terminal became a fitted table, which leaves out the task ID for local sessions.

**Slash commands**

| Command | Change |
| --- | --- |
| `/add-dir <dir> --save` | Also saves file access for this repository or directory in `~/.copilot/permissions-config.json`. Later sessions get file access only, not the folder's skills or agents (1.0.129) |
| `/remove-dir <dir>` | New. Removes a saved folder and revokes its live access (1.0.129) |
| `/list-dirs` | Shows workspace, saved and session folders |
| `/index` | No longer marked experimental. `status` now covers local and GitHub indexes; the local JSON view moved to `/index diagnostics` |
| `/resume` | Also accepts a shared session link |
| `/escalate` | New but not in the help. Continues the task with a stronger model. Behind the `ESCALATE_COMMAND` feature flag |

## Settings and environment

- **Settings: 191 → 192.** Added `sandbox.computerUseBypass` (default `false`; a managed `false` wins). While sandboxing and `sandbox.sandboxMcpServers` are both on, the built-in Computer Use server is now disabled unless this is `true`.
- **Models in `copilot help config`: 36 → 35.**
  - Added: `claude-opus-5.6`, `claude-sonnet-5.6`, `gemini-helium`, `kimi-k3.1-pro`.
  - Removed: `claude-fable-5`, `claude-opus-4.8-fast`, `gemini-4-argon`, `gemini-3.8-flash`, `grok-4.6`. Whether the service still accepts them was not tested.
- **Environment:**
  - `COPILOT_SERVER_TO_SERVER_TELEMETRY` is new. It selects default telemetry immediately for installation tokens. `COPILOT_SERVER_TO_SERVER_TRACKING_ID` is still documented, on the same line.
  - Hooks and stdio MCP servers from Agent Plugins get `PLUGIN_ROOT` and `PLUGIN_DATA`.
  - The shared search index sizes its per-repository target automatically, from 4 GiB up to 8 GiB.

## Help text

Eleven pages differ, one of them only by the version string. The changes not covered above:

| Topic | What it now says |
| --- | --- |
| `hooks` | How MCP tools are named in each hook event (see [Hooks](#hooks)) |
| `permissions` | Saved folders, and that eligible write and shell prompts can offer to save a folder |
| `providers-env` | Requests to a custom provider carry `X-Client-Session-Id` with the session ID, unless you configure that header yourself. The header name was already in the 1.0.127 binary; only the text is new |
| `input` | Pasting the path of an image, document or recording attaches it |
| `sandbox` | On Windows, sandboxed Azure CLI commands can read the account broker's account records (identity details, not tokens) |

`copilot help acp` is byte-identical.

## JSON-RPC methods

**1,125 → 1,136**, of which 513 are internal (was 506). All are still `experimental`.

| Block | 1.0.127 | 1.0.130-6 | Internal (1.0.130-6) |
| --- | --- | --- | --- |
| `server` | 534 | 539 | 313 |
| `session` | 513 | 519 | 162 |
| `clientSession` | 30 | 30 | 7 |
| `clientGlobal` | 48 | 48 | 31 |

**Added:** 14 (7 public, 7 internal). The public ones:

| Method | Purpose |
| --- | --- |
| `session.account.getQuota {cachePolicy?}` | Quota for the session's account |
| `session.escalate {userMessage?}` → `{fromModel, target, messageId?}` | Escalates the current or most recent Auto or Fusion turn: stops it if it is running, then starts a follow-up turn on a stronger model or plan. The escalation lasts until `session.escalation_reset`. Whether it works while the slash command's feature flag is off is unknown |
| `session.extensions.setDisabled {ids}` | Replaces the session's list of disabled extensions, without saving it to user settings. Session owner only |
| `session.index.request {index: "remote"}` | Asks GitHub to index the repository for code search |
| `sessions.readBinaryAsset {sessionId, assetId}` | Reads an image or resource by ID |
| `session.ui.handlePendingFusionFeedback`, `session.ui.submitFusionFeedbackDetail` | Answer the optional Fusion feedback prompts |

**Removed:** 3, all public: `session.quota.get`, `session.quota.refresh`, `session.quota.takeWarnings`.

### Quota

| | 1.0.127 | 1.0.130-6 |
| --- | --- | --- |
| Read | `session.quota.get` | `session.account.getQuota` or `account.getQuota`, with `cachePolicy: "cacheOnly"` for a local read (inferred mapping) |
| Refresh | `session.quota.refresh` | The same methods with `cachePolicy: "refresh"` (inferred mapping) |
| Live updates | `session.quota_observation` event | `quota` on `assistant.usage` and `model.call_failure` |
| Warnings | `session.quota.takeWarnings` | None found |
| `account.getQuota` parameters | `accountId?`, `selectionId?`, `gitHubToken?` | `accountId?`, `gitHubToken?`, `cachePolicy?`. Don't combine the first two |

- **New shape.** `Quota` is `{meters, details?}`. Each meter has `id`, `percentRemaining` (a number or `null`), `unlimited`, and optional window and reset fields. An empty list does not mean the quota is used up.
- **Old shape.** `account.getQuota` still returns `quotaSnapshots`, now deprecated.

### Changed

71 existing methods changed (48 public). Requests only gained optional fields, apart from the lost `selectionId`. The ones most useful to a host:

- **`session.eventLog.read`** and `sessions.readPersistedEvents`: `binaryReferences: "keep"` returns asset IDs instead of inline base64.
- **`session.permissions.configure`**: `authorityGrants`, a set of typed grants that expire. Each call replaces the whole set, and an empty list clears it. Check `session.permissions.getCapabilities` for support first.
- **`session.permissions.pendingRequests`**: items also carry `approvalPolicy` and `commandSummary`, for a client that reconnects.
- **Sandbox settings** on `sessions.open`, `session.options.update`, create and resume: `computerUseBypass`.
- **Status and lists:** connectors gained `ssoRequirement` and `payerSelectionRequirement`; plugins gained `displayName`.
- **`session.sendMessages`**: `lifetime` and `position` for system and developer messages.
- **`session.mode.set`, `models.list`, `session.abort`** and `session.permissions.handlePendingPermissionRequest` did not change.

### ACP

The `initialize` reply and `copilot help acp` are unchanged. The changelog adds three behaviours, none of them tested: only one-time approval where enterprise policy requires it (1.0.130-0), automatic short conversation titles (1.0.130-0), and built-in GitHub MCP tools that stay available when the editor supplies a server of the same name (1.0.130-5).

### `connect`, `session.create` and `session.resume`

- **`connect`** has one new reply key, `sessionModelSelectionCatalog: true`. It says that the internal method `session.model.getSelectionCatalog` can be read, and the SDK doesn't use it. Ignore unknown keys.
- **`session.create` and `session.resume`** gained optional keys and lost none:

| Group | New key | Meaning |
| --- | --- | --- |
| `filesystem` | `trustedRoots: [{path, scope: "session"}]` | Trusts a folder for this session. It grants no file access and no tool permission. Send the same set again on a cold resume. Changing the set on a warm resume is rejected with `session_filesystem_trust_rejected`. Not supported for cloud sessions or host-provided filesystems |
| `extensions` | `disabledExtensions` | Extensions to leave off |
| `permissions` | `parkOnAutopilotBlock` | Experimental. Leaves a request that Autopilot blocked pending, so a person can answer it later |
| `state` | `maxImagesRetained` | Experimental. Keeps at most this many images; older ones are replaced by a short text note |
| `instructions` | `includeAdditionalDirectories` | Also use the added directories for instructions |
| `interaction` | `requestFusionFeedback` | Opt in to the Fusion feedback events |
| service tier options | `fallbackTier` | As `--service-tier-fallback`. The runtime reports each fallback as a live-only `session.info` with `infoType: "service_tier_fallback"`. Without it, the request fails with a `capacity` error |

## Session events

**191 → 195.** The envelope is unchanged, and no event changed between saved and live-only.

- **Added (5):** `session.escalated` and `session.escalation_reset` (saved), plus `session.fusion_feedback_requested`, `_completed` and `_detail_submitted` (live-only, for clients that opted in).
- **Removed (1):** `session.quota_observation`.
- **Changed (18).** All new fields are optional:

| Event | New fields | Use |
| --- | --- | --- |
| `permission.requested` | `approvalPolicy {hostAutoApprovalAllowed, canAcceptAssistedApproval}`, `commandSummary` | Decide whether the host may approve alone. The summary is for display only; don't parse it |
| `tool.execution_complete` | `sandboxEnforcement` | Counts of what the sandbox did for this call |
| `assistant.usage`, `model.call_failure` | `quota` | Live quota |
| `model.call_failure` | `transportErrorOrigin`, `transportFailureOperation`, `transportProtocolReason` | Diagnostics |
| `user.message` | `actorLogin` | Who sent the message in a shared session. It is a GitHub login, so treat it as personal data |
| `abort` | `originatingMessageId` | Match an abort to its message |
| `session.auto_mode_resolved`, `session.fusion_resolved` | `escalation` | Whether a stronger model is available |
| `human_response.recorded` | `predicted` | The answer came from a prediction |

- **Reworded:** `sandboxed` on `tool.execution_complete` used to read "Whether this tool execution ran inside a sandbox container". It now says it describes the session, and "does not mean the call ran in a sandbox".

## SDK

`@microsoft/copilot-sdk` 2.0.14 → 2.0.17-preview.6.

- **Unchanged:** the protocol version (4), transports, spawn flags and startup code.
- **Removed:** the `session.quota` wrappers and 13 quota types.
- **Back again:** `CopilotClient.decisions`, present in 2.0.5 and absent in 2.0.14, returns with a smaller set of exports (`CopilotDecisions`, `DecisionError`) and a new `listDecisionModels()`.
- **Permission handlers** now get `hostAutoApprovalAllowed`, `canAcceptAssistedApproval`, `requiresHumanApproval` and `commandSummary`. The new `acceptAssistedApproval()` builds the reply that accepts the CLI's own recommendation. A plain `approve-once` is recorded as a person's decision, so for automatic approvals use `createAttributedPermissionResult` with `source: "host_policy"`.
- **Older CLIs** send no `approvalPolicy`. The SDK then allows host auto-approval only if neither `managedApprovalRequired` nor `requestSandboxBypass` is set. A host that speaks the protocol directly should do the same.
- **Tool option `isTerminal`** is now described in the schemas as ending the agent's turn after a successful call, not as running commands in a terminal. The SDK's own text already said so in 2.0.14. Don't set it on shell-like tools.
- **Exports: 1,374 → 1,403.** Of 240 changed entries, 213 are cosmetic (the type files now share base interfaces) and 27 are real.

## Tools, agents, skills and plugins

- **Tools:** none found removed. New ones appear to be behind a feature flag, an experiment or a trusted skill (gating text was found for `catalog_offer`; flag names for the others): `catalog_offer`, `copilot_edit`, and a set for working with a second "helper" model (`delegate_to_helper`, `decide_helper_answer`, `brief_helper`, `request_critique`, `read_helper_tool_call`).
- **Agents:** the seven agents a user can pick are the same, and the six defined in YAML are byte-identical. The background agent `github-context-memory` was removed. Four other background agents lost `claude-haiku-4.5` from their model lists.
- **Skills:** the four built-in skills are unchanged. Project skills are also read from `.copilot/skills/` in trusted workspaces (1.0.129).
- **MCP:** servers are also read from `.copilot/mcp-config.json` in trusted workspaces (1.0.129). Remote servers can set `auth.redirectPath` for sign-in. `copilot help mcp` and `copilot help skills` don't mention the new locations, so their precedence is unknown.
- **Plugins:** `computer-use` 0.1.102 → 0.1.104; `browser-use` and `autoimprove` are functionally unchanged. Agent Plugins can now ship portable hooks (1.0.128).
- **Search:** a new 16.4 MB binary, `myna`, provides indexed search next to `tgrep` and ripgrep. The changelog doesn't mention it, and what turns it on is unknown.
- **Package:** 225 → 226 files. `runtime.node` 194 → 184 MB; `cli-native.node` 32 → 36 MB. Node 24.22.3 → 24.24.0.

### Hooks

There are still 15 events. The help page now states how MCP tools are named:

| Event | Name for an MCP tool |
| --- | --- |
| `preToolUse`, `permissionRequest`, `postToolUse` | `<server>-<tool>`, for example `github-mcp-server-get_file_contents` |
| `preMcpToolCall` | `<server>/<tool>` |
| `postToolUseFailure` | `<server>-<tool>` in the payload; matchers don't apply |

The changelog names only `permissionRequest` as changed. The 1.0.127 help gave no MCP names at all, so it is inferred that the other rows are unchanged. `permissionRequest` payloads for MCP tools also carry the raw `serverName`. Hooks written in Claude's format for `SendMessage` now run when the agent messages a background agent.

## Runtime behaviour

Only offline runs can be recorded today, so no model turn was compared.

- **Handshake:** both versions report protocol 4 and exit 0. The replies differ only in version, timestamps and the new `connect` key. The ACP `initialize` reply differs only in version and the path of the binary.
- **Malformed user `settings.json`:** with `{ "model": "x", broken` as the user settings, 1.0.127 completes both handshakes and exits 0. 1.0.130-6 sends no reply, prints the parse error and exits 1 ([recordings](../../verification/runs/copilot-1.0.130-6/malformed-settings/)).
- **OpenTelemetry:** the metric name `gen_ai.client.operation.duration` is still absent, as in 1.0.127. `gen_ai.client.inference.duration` is present in both.

## Ignorable for most hosts

- The 7 new internal methods and the 23 changed internal ones.
- The Fusion feedback methods and events, unless you opt in.
- The hidden `host` commands and `--multiplayer`.
- `github-context-memory` and the other background-agent changes.
- The 213 cosmetic SDK entries.
- **Extractor artifacts:**
  - flags `--dl`, `--id`, `--tmux`, `--on-conflict` ("removed"), `--host-environment` ("added"), and the changes to `--sandbox`, `--output-format` and `--session-idle-timeout`;
  - `--save`, which belongs to `/add-dir`;
  - subcommands `init` ("removed") and `login`;
  - `session.prAuto.stop` ("`sessionId` removed");
  - five `nativeToolSchemas` entries, which are retitled or duplicate copies.

## Changelog coverage

106 bullets: 72 fixed, 22 improved, 10 added, 2 removed. 1.0.130-1, -3 and -6 have no entries.

- **Counted by hand:** the changelog explains 18 of 82 significant changes (22%). "Significant" follows the rule in the [previous step's changelog report](../../research/copilot/analysis-1.0.118-1.0.127-changelog.md), leaving out extractor artifacts and internal shape changes. Which entries count as explained is a judgement. 36 of the 64 silent ones are the quota rework.
- **Not announced:**
  - the quota removal;
  - `session.escalate`;
  - `approvalPolicy`;
  - the `myna` binary;
  - the return of the SDK decisions API;
  - the `host` commands;
  - the dropped model IDs.
- **Announced only as fixes, but they change behaviour:** the settings error (1.0.129), the hook tool names (1.0.130-0), the SSH agent (1.0.129), and one-time approvals (1.0.130-2).
- **Announced, with nothing found in the package:** the bundled `/workiqmcp` skill, "MCP profiles" in Agent Plugins 1.1, and the replacement of the `RUNNER_LOG_LEVEL_*` names, which the shipped code still uses.

## Not determined

- **The final 1.0.130.** It isn't released; anything here may change.
- **Release dating** for everything marked "≤ 1.0.130-6".
- **Hook names over the protocol:** whether `hooks.invoke` payloads sent to a host also use `server-tool` for `permissionRequest`. The help and changelog cover file hooks.
- **Malformed settings with `--server`, and an unreadable file:** neither was run.
- **Quota:** whether the server rejects or ignores the old `selectionId`.
- **`approvalPolicy`:** whether every live request carries it.
- **Flex timeout:** the `copilot -p` exit code when no fallback is set.
- **Real event order and field values in a model turn:** no recording harness yet.
- **Platforms:** only macOS arm64 was studied.

## Evidence

- Analyst reports:
  - [command line](../../research/copilot/analysis-1.0.127-1.0.130-6-command-line.md)
  - [protocol and SDK](../../research/copilot/analysis-1.0.127-1.0.130-6-protocol.md)
  - [runtime](../../research/copilot/analysis-1.0.127-1.0.130-6-runtime.md)
  - [changelog](../../research/copilot/analysis-1.0.127-1.0.130-6-changelog.md)
- Diff: [diff-copilot-1.0.127-1.0.130-6.md](../../verification/diff-copilot-1.0.127-1.0.130-6.md)
- Changelog cross-check: [changelog-copilot-1.0.127-1.0.130-6.json](../../verification/changelog-copilot-1.0.127-1.0.130-6.json)
- Manifests: [verification/manifests/](../../verification/manifests/) `copilot-1.0.127.json`, `copilot-1.0.130-6.json`
- Help pages and recordings: [copilot-1.0.127/](../../verification/runs/copilot-1.0.127/), [copilot-1.0.130-6/](../../verification/runs/copilot-1.0.130-6/)
