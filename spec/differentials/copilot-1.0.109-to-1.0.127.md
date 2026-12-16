# GitHub Copilot CLI 1.0.109 → 1.0.127: what changed

This document lists everything found to differ between the GitHub Copilot CLI **1.0.109** (2026-11-10) and **1.0.127** (2026-12-15), on macOS arm64. 1.0.127 is npm's `latest` on 2026-12-16; npm has no `stable` tag for Copilot, and `prerelease` is 1.0.128-2. The range spans 18 releases (1.0.110 to 1.0.127). The CLIs pair with `@github/copilot-sdk` **1.0.31** (protocol 3) and `@microsoft/copilot-sdk` **2.0.14** (protocol 4).

The range was analyzed in two steps:

- **1.0.109 → 1.0.118:** see [copilot-1.0.109-to-1.0.118.md](copilot-1.0.109-to-1.0.118.md), which has full detail. It is summarized here.
- **1.0.118 → 1.0.127:** analyzed for this document, and given in full below.

**Verdict: Ready, with three required changes for a host that drives the CLI programmatically.**

1. **Protocol 3 → 4 with the new SDK** (from 1.0.113). Use `@microsoft/copilot-sdk` 2.0.x; `@github/copilot-sdk` cannot drive 1.0.113 or later. Protocol 4 is unchanged from 1.0.113 through 1.0.127.
2. **`session.create` / `session.resume` regrouped** (by 1.0.116): about 95 flat keys became about 20 named groups. A host built from [the spec](../copilot-cli-spec.md) already sends the grouped shape.
3. **The accounts API moved twice.** 1.0.118 replaced `session.accounts.enumerate/get/set` with `session.accounts.*`, and 1.0.127 removed those again:
   - listing and signing in now use connection-wide `account.list`, `account.authenticate.*` and `account.authProvider.list`;
   - the active account per session uses `session.account.{getActive,lastErrors,logout,setActive}`;
   - `account.logout` now returns `null` and accepts an `accountId` from `account.list`;
   - `account.getCurrentAuth` returns only `authInfo` and `authErrors`, with no token. `account.getAllUsers` entries still carry an optional `token`; their `authInfo` is now an `AuthIdentity`.

Also worth acting on:

- `tool.execution_partial_result` is gone, and `parentToolCallId` was removed from seven events (both by 1.0.116); attribute subagent output by the envelope's `agentId`. `parentToolCallId` remains on `assistant.turn_start` / `turn_end`, `model.call_start` / `call_failure` and `hook.start` / `end`.
- `extensions.mode` became `extensions.enabled` (1.0.116). Extension launches need approval, though built-in, trusted and SDK-host extensions now auto-launch (1.0.124).
- **ACP clients** that name themselves are now treated as automation unless they send `interactive: true` in `clientCapabilities._meta["github.com/copilot"]`. In manual mode, read-only shell commands now ask unless the client opts in there with `approveReadOnlyShellCommands: true` (1.0.127).
- **`copilot -p` empty-answer handling changed three times.** An empty answer exits 1 (1.0.116). From 1.0.120, an empty answer after tool work first triggers one billable summary prompt. From 1.0.127, the run no longer fails just because the final answer is empty after successful tool use.

This is independent analysis of observed behaviour, not a GitHub document. Nearly every RPC method is marked `experimental`, and items marked *internal* can change without notice.

## How this was measured

| Signal | 1.0.109 → 1.0.127 |
| --- | --- |
| Integrity | Loader and darwin-arm64 tarballs for 1.0.109, 1.0.118 and 1.0.127, and SDKs 1.0.31, 2.0.5 and 2.0.14, match `npm view … dist.integrity`. 1.0.127 binary SHA-256 `2336dc53…`. Each bundled SDK equals its npm SDK apart from `cliVersion.d.ts` |
| Manifests | `copilot-1.0.109.json`, `copilot-1.0.118.json`, `copilot-1.0.127.json`, built with `--help-dir`; each extractor run twice gives identical bytes |
| Surface diff | **2,950** changes from 1.0.109 (1,465 additive, 1,358 neutral, 127 labelled breaking); 960 of them in 1.0.118 → 1.0.127 ([full diff](../../verification/diff-copilot-1.0.109-1.0.127.md), [second step](../../verification/diff-copilot-1.0.118-1.0.127.md)) |
| Raw diffs | Help pages 74 → 76 → 78. In 1.0.118 → 1.0.127, 2 pages are new (`agents` topic, `sessions list`) and 23 changed. Schema name lists: methods 741 → 1,030 → 1,125; events 175 → 186 → 191 |
| Runtime | Offline handshakes on 1.0.109, 1.0.118 and 1.0.127 all exit 0; `protocolVersion` 3, 4, 4. ACP `initialize` gains a top-level `_meta` in 1.0.127 |
| Changelog | 1,491 bullets across 18 releases (503 in 1.0.119–1.0.127) |
| Analysts | Four reports per step (command line, protocol and SDK, runtime, changelog), spot-checked by the lead. An independent review of this document found ten errors (method visibility, account credentials, release dating of the `-p` change, counts) and fourteen omissions; each was re-checked against the schemas and changelog and corrected |

**Extractor limits found in 1.0.127**, to read the diff correctly:

- **Slash commands:** the catalogue moved from `cli-main.js` into `cli-native.node`. All 81 `slashCommands` diff entries in the second step are artifacts; no slash command was added or removed, and `/find` and `/sessions` are still aliases of `/search` and `/session`.
- **Subcommands:** the 10 `subcommands` entries are heuristic noise; the `--help` command list is identical.
- **Schemas:** the new `schemas/runtime-contracts.schema.json`, the first published schema for `session.create` / `session.resume`, is not read by the extractor yet. RPC params written as `anyOf` are not expanded either, which gives five false "`sessionId` removed" entries.

## What to do

| Priority | Change | Since | Action |
| --- | --- | --- | --- |
| Must (SDK users) | Protocol 3 → 4; SDK moved to `@microsoft/copilot-sdk` [B] | 1.0.113 | Use `@microsoft/copilot-sdk` 2.0.N, which pairs with CLI 1.0.(113+N) |
| Must (raw-protocol hosts) | Grouped `session.create` / `session.resume` [B] | ≤ 1.0.116 | Send the grouped shape (spec §3.3) |
| Must (account UIs) | Accounts API: `session.accounts.*`, `session.authProviders.list` and `account.deviceCodeLogin.*` removed [B] | 1.0.127 | Use `account.list`, `account.authenticate.begin/advance/cancel` (steps `open-url`, `device-code`, `plaintext-consent-required`), `account.authProvider.list`, `session.account.*`. Don't read `hasMoreUsers` from `account.logout` or a token from `account.getCurrentAuth`. `session.gitHubAuth.lastAuthErrors` and `.logout` are gone too |
| Must | `parentToolCallId` removed from seven events (kept on turn, model-call and hook events); `tool.execution_partial_result` removed [B] | ≤ 1.0.116 | Use `agentId`; read shell output from `tool.shell_output` |
| Should | ACP: named clients default to automation; read-only shell commands ask in manual mode [R] | 1.0.127 | Send `clientCapabilities._meta["github.com/copilot"].interactive: true` for a person-driven client; opt in with `approveReadOnlyShellCommands: true` in the same object, or answer the prompts |
| Should | `copilot -p` empty-answer handling [R] | 1.0.116, 1.0.120, 1.0.127 | Treat exit 1 with "The model returned an empty response…" as no answer; expect one extra billable summary turn after tool work (1.0.120+); after successful tool use an empty answer no longer fails the run (1.0.127+) |
| Should | SDK 2.0.14 no longer sends `permissions.request: true` on resume when no permission handler is given [R] | SDK 2.0.14 | SDK hosts that resume without a handler should check permission prompts; raw-protocol hosts are unaffected |
| Should | `extensions.mode` → `extensions.enabled`; launch approval (`extension-launch`) [R] | 1.0.116, 1.0.117 | Update settings writers; answer the permission kind |
| Should | Built-in `task` agent removed [R] | 1.0.127 | Don't pass `agent_type: "task"`; build and test runs go through `execution_subagent` or `general-purpose` |
| Should | Sandbox `GH_CONFIG_DIR` always isolated; `gh` auth needs `sandbox.auth.gh: true` [R] | 1.0.126 | Set it if sandboxed commands must use `gh` credentials |
| May | `copilot sessions list [--json]` [A] | 1.0.125 | List local or Mission Control sessions from scripts without starting a session |
| May | ACP `_session/steering` [A] | 1.0.125 | Inject a message into a running prompt |
| May | `change_session_directory` tool (`sessionDirectoryTool`), `programmaticToolCalling` / `run_program.description` [A] | 1.0.119, 1.0.123 | Opt-in agent capabilities |
| May | New events `assistant.service_tier_wait`, `session.service_tier_changed`, `next_action_prediction.changed`; `serviceTier` on `session.start`/`resume`/`model_change` [A] | ≤ 1.0.127 | Show service-tier waits |

## Command line

**1.0.109 → 1.0.118** (detail in the earlier differential):

- **Flags:** `--decision` and `--choice` added, `--sandbox` made public, `--plain-diff` dropped from the help. Hidden `--effort` and `--host-allow-session-creation` added.
- **Settings:** 7 added, `extensions.mode` replaced.
- **Help:** new topics `hooks` and `skills`.

**1.0.118 → 1.0.127:** long flags in the root `--help` go 74 → 76 → 78 across the range (manifest `helpFlags`).

| Change | Item | Notes |
| --- | --- | --- |
| Added | `--blind` | Blind model evaluation: hides model identity and usage (requires `--model`; interactive, local, new sessions only; blocks `/model`, `/usage` and similar) |
| Added | `--extension-preload <file>` | Loads a trusted Node module into every extension process first (absolute `.cjs`/`.mjs`, repeatable) |
| Added | `copilot sessions list` | `--local` (default), `--remote`, `--json`, `--cwd`, `--repo`, `--limit` (1–100, default 20). Exit codes 0 / 1 / 2. Never starts a session or login. `--json` prints one object `{"sessions":[…]}`; each row has `source`, `resumeId`, `taskId`, `name`, `createdAt`, `modifiedAt`, `cwd`, `repository` and `branch`, always present and `null` when absent. Rows sort newest `modifiedAt` first |
| Added | Help topic `agents` | Custom agents: `<name>.agent.md` (or plain `.md`), discovery order, frontmatter keys |
| Reworded | `--continue` | "from this repository and branch, falling back to this repository, this folder, then any session" |
| Reworded | `--decision` | No longer needs the `DECISIONS_API` feature flag |
| Reworded | `--assisted-approval` | Non-interactive runs only |
| Reworded | `--bash-env`, `--mouse`, `--experimental` | The choice is saved to settings |
| Hidden, accepted again | `--remote`, `--no-remote`, `--remote-export`, `--no-remote-export` | Compatibility switches; the 1.0.118 "was removed" errors are gone |
| Hidden, removed | `--binary-version` | Gone from the SEA loader |
| Per-command help | `copilot login`, `update`, `plugin install`, `skill remove`, `workflow run` | `login`: without a terminal the token is not saved and login exits 1. `update <channel>`: also saves the channel. `plugin install`: local-directory installs added, but direct installs (owner/repo, git URL, local directory) are deprecated in favour of `plugin@marketplace`. `skill remove`: also searches `.agents/skills` and `.claude/skills` up to the repository root |

- **Slash commands:** none added or removed in this step (see the extractor limits above). `copilot help commands` is byte-identical.
- **Non-interactive mode:** the final JSON line is unchanged. The JSONL event filter and the exit-code logic moved into native code, so they couldn't be re-read as literals; the signal codes (130, 143) are assumed unchanged.

## Settings and environment

**Settings: 167 → 173 → 191.** Added in 1.0.118 → 1.0.127:

- `reasoningSummary` (`auto`, `none`, `concise`, `detailed`);
- `programmaticToolCalling`, `sessionDirectoryTool`;
- `transparentBackground`, `voice.language`;
- `sandbox.userPolicy.seatbelt.extraMachRegisters`;
- 12 per-OS sandbox path lists (`sandbox.userPolicy.filesystem.platforms.{windows,linux,macos}.{readwritePaths,readonlyPaths,deniedPaths,enumeratePaths}`).

**Changed:**

- `permissions.disableBypassPermissionsMode` is now a boolean (the string `"disable"` is still accepted), with a managed sandbox-only override.
- The model list went 32 → 36 IDs.

**Documented environment variables: 83 → 88 → 91.**

- **Added in this step:** `OSC7577_TOKEN` (terminals that can restart Copilot with `--resume`), `COPILOT_CLI_POLICY_HELPER_DIAGNOSTICS`, `COPILOT_OTEL_FILE_EXPORTER_MAX_BYTES`, `COPILOT_SERVER_TO_SERVER_TRACKING_ID`.
- **Removed from the help:** `COPILOT_INSTALLATION_TELEMETRY`. Installation-token telemetry is now on by default; opt out with `--disable-client-telemetry`.
- **Changed:** `COPILOT_NOTIFICATION_BATCH_MAX_WAIT_SECONDS` now defaults to 1 second (was 60).

## Help text

The topics whose changes matter most in 1.0.118 → 1.0.127:

| Topic | What it now says |
| --- | --- |
| `acp` | Only first-party integrations (JetBrains IDEs, Android Studio) recognised by `clientInfo.name` count as person-driven; every other client is automation unless it states otherwise. Read-only shell commands ask in manual mode unless the client sets `approveReadOnlyShellCommands: true`. New `_session/steering` request (`{outcome: "injected"}` or `"promptRequired"`) |
| `permissions` | Allow-all is blocked when the managed `permissions.disableBypassPermissionsMode` is true. A sandbox-only override exists. The `memory` rule covers storing and voting |
| `sandbox` | Per-OS path lists; `$$` for a literal `$`; global Git config isolated in sandboxed shells; Microsoft Store apps can't run sandboxed on Windows |
| `extensions` | "Approving an extension launch": per repository or directory; your own extensions can be approved everywhere |
| `sessions` | "Listing sessions for scripts" (`copilot sessions list`) |
| `parallel-work` | "Changing the directory the agent works in" (`change_session_directory`) |
| `limits` | On an account-wide request limit Copilot asks you to wait instead of offering Auto |
| `agents` (new) | Custom agent files, frontmatter (`description` required; `tools`, `model`, `disable-model-invocation`, `user-invocable`, `reasoning-effort`, `mcp-servers`, `skills`, `hooks`, …), discovery (`.github/agents/`, `.claude/agents/`, personal, plugin, organization; `~/.claude/agents/` never read) |

## JSON-RPC methods

**741 → 1,030 → 1,125.** All methods are still `experimental`. 506 are internal in 1.0.127.

| Block (1.0.127) | Methods | Internal |
| --- | --- | --- |
| `server` | 534 | 309 |
| `session` | 513 | 159 |
| `clientSession` | 30 | 7 |
| `clientGlobal` | 48 | 31 |

**1.0.118 → 1.0.127:**

- **Added:** 112 methods (21 public, 91 internal).
- **Removed:** 17: 14 from the accounts API (see What to do), plus `session.gitHubAuth.lastAuthErrors`, `session.gitHubAuth.logout` and `session.tools.getBuiltinAgentFlagOverrides`.
- **Changed:** 147 with `$ref` expanded; the manifest diff sees 23.
- **Spec-named methods:** of those spec §3 names, only `session.mode.set`, `session.model.switchTo` and `models.list` changed, and only by adding fields.
- **Removed with no replacement:** `session.tools.getBuiltinAgentFlagOverrides`.
- **New public methods** include `session.model.setServiceTier`, `session.nextActionPrediction.*`, `sandbox.checkRequirements` / `verifyRequirements`, `session.mcp.getThirdPartyPolicy`, `session.providers.models.listDiscovered`, `session.eventLog.evict`, `session.permissions.checkSamplingApproval` and `session.sandbox.grantPathWithoutRerunForRequest`.
- **New internal:** `hooks.listResources` and the `account.authChanged` notification (pushed after `connect` when the account state is known).
- **New parameters on existing methods:**
  - `account.logout`: `accountId`;
  - `session.permissions.configure`: `approveReadOnlyShellPermissionRequests`;
  - `session.suspend`: `preservePendingPermissions` (keep pending permission requests for a later resume);
  - `session.model.getCurrent`: `applyManagedDefaults` (internal).

  The last two are written as `anyOf`, which the extractor does not expand; they are what the five false "`sessionId` removed" diff entries hide.
- **Across the whole range (1.0.109 → 1.0.127):** 393 methods added (287 internal), 9 removed.

**Handshake:** unchanged through 1.0.127. `connect` returns the same shape; only the number moved 3 → 4 (at 1.0.113). The SDK still accepts exactly one protocol version.

**Core requests outside `api.schema.json`:**

- **New schema file:** 1.0.127 ships `schemas/runtime-contracts.schema.json` (305 definitions), the first published schema for `session.create`, `session.resume` and the `session.event` notification.
- **SDK 2.0.14:** adds a few keys to create and resume.
- **`session.send`:** unchanged.

## Session events

**175 → 186 → 191.**

- **Envelope:** `occurredAt` was added (≤ 1.0.116); unchanged since.
- **Added in 1.0.118 → 1.0.127 (5):**
  - `assistant.service_tier_wait`;
  - `session.service_tier_changed`;
  - `next_action_prediction.changed`;
  - `session.fusion_follow_up_started` and `session.fusion_route_context_prepared` (both internal).

  Four of the five are live-only (101 live-only types in all).
- **Removed:** none in this step (`tool.execution_partial_result` went before 1.0.116).
- **Payload changes on 22 events** (24 counting stability-only changes; the manifest sees 14). All add optional fields. Turn events affected:
  - `user.message`: `hostInstructionsBefore` / `After`;
  - `assistant.usage`: `routedAutoTier`;
  - `tool.execution_complete`, `permission.requested` and `permission.completed`. Shell permission prompts can carry `readOnly`, `fullCommandText`, `intention`, `rememberedConsent`, `args` and `rerunMayRepeatSideEffects`;
  - `session.start` and `session.resume`: `serviceTier`;
  - `session.error`: `retryAfterSeconds`;
  - `tool.execution_complete`: `sensitivityLabel` on the result; `session.skills_loaded`: `truncation`.
- **Promoted:** `programToolCallId` lost its `experimental` stability marker.

## SDK

`@github/copilot-sdk` 1.0.31 → `@microsoft/copilot-sdk` 2.0.14.

- **The SDK switch** (protocol, default in-process transport, grouped options, renamed connection kinds) happened by 1.0.118; see the earlier differential.
- **2.0.5 → 2.0.14:**
  - protocol constants, transports, spawn flags, client options and FFI symbols are unchanged;
  - **`CopilotClient.decisions` removed** (`CopilotDecisions`, `YesNoOptions` and related types; `decisions.d.ts` is gone), while the CLI's `--decision` flag no longer needs a feature flag;
  - **startup errors:** `CliExitedBeforePortError` with the CLI's exit code; the stderr capture is capped;
  - **shutdown:** for spawned stdio, the SDK now waits for `runtime.shutdown` before marking the connection closed;
  - **exports:** 1,327 → 1,374; 17 `Accounts*` / `AuthLogin*` exports removed with the accounts API.

## Tools, agents, skills and plugins

- **Tools, 1.0.118 → 1.0.127:** none removed.
  - **New:** `change_session_directory` (opt-in) and `call_deferred_tool` (tool-search variant).
  - **`run_program`:** gained an optional `description` and a user setting.
  - **Search and edit:** one semantic code-search variant was dropped, and the `edit` description was shortened.
- **Agents:**
  - **`task` removed in 1.0.127**, from both the YAML definitions and the code-defined list. Built-in `agent_type`s are now `general-purpose`, `explore`, `code-review`, `rubber-duck`, `research`, `security-review` and `rem-agent`.
  - **`research`:** now tries `gpt-6.1-terra` first.
  - **Code-review plugin:** a new built-in one sits behind a feature flag (`code-review:main`, `/review --effort`).
- **Skills:** the same four built-in skills; small text changes.
- **Plugins:**
  - `browser-use` 0.1.0 → 0.4.0. It is now a built-in plugin you enable. Its `preMcpToolCall` and `agentStop` hooks were added in 1.0.118 and removed again in 1.0.127. Its MCP tools stay at 5 (`manage_group` went in 1.0.118).
  - `computer-use` 0.1.97 → 0.1.102 (now also on Linux).
  - `autoimprove` added in 1.0.118.
- **Unchanged:** hooks (15 events), instruction files, MCP config and the Claude Code compatibility files read.
- **Package:**
  - Files: 283 → 227 → 225.
  - Sizes: `runtime.node` 122 → 184 → 194 MB; `cli-native.node` 10 → 28 → 32 MB.
  - Node 24.22.3.
  - New: a native `copilot-launcher` (nothing references it yet) and the `runtime-contracts` schema.

## Runtime behaviour

Only the offline handshake can be recorded today, so no model turn was compared.

- 1.0.109 reports protocol 3; 1.0.118 and 1.0.127 report protocol 4. Reply shapes and the unknown-method error are identical, and every run exits 0.
- ACP `initialize` in 1.0.127 adds a top-level `_meta` with `steering.supported: true` and `github.com/copilot.approveReadOnlyShellCommands: false`.
- **OpenTelemetry:** the metric name `gen_ai.client.operation.duration` (announced in an earlier release) appears in the 1.0.118 native binaries but in neither 1.0.127 binary. *Unverified* whether the metric was removed or its name is now built at run time; it needs an OTel recording.

## Ignorable for most hosts

- 287 internal RPC methods added across the range.
- The internal fusion events.
- Undocumented environment names that moved between JS and native code.
- The `--blind` evaluation mode.
- Hidden compatibility flags.
- `nativeToolSchemas` re-titling.
- `package` entries.

## Changelog coverage

1,491 bullets across 18 releases (988 in 1.0.110–1.0.118; 503 in 1.0.119–1.0.127: 432 fixed, 45 improved, 25 added, 1 removed; 482 of the 503 are unique, the rest repeat across releases).

- **Counted by hand for 1.0.118 → 1.0.127:** 48 of 161 significant real changes are explained (30%); 113 are silent.
- **Not announced at all:**
  - protocol 3 → 4;
  - both accounts-API rewrites;
  - the removed `task` agent;
  - the removed SDK decisions API;
  - the ACP person-or-automation flip;
  - the deprecation of direct plugin installs;
  - the new `agents` help topic;
  - the new session events.
- **Behaviour changes announced only in fixed or improved bullets:**
  - `-p` exits 130 / 143 on Ctrl+C or SIGTERM during start (1.0.121);
  - plugin hooks run again in untrusted folders (1.0.119);
  - Git branch and tag commands are no longer treated as read-only (1.0.121);
  - saved MCP tool approvals no longer approve sampling (1.0.121);
  - repository-plugin MCP servers lose access to stored secrets (1.0.125);
  - authenticated remote clients can create sessions on hosts by default (1.0.125).

## Not determined

- **Release dating:** which release between 1.0.119 and 1.0.126 made each change; only 1.0.118 and 1.0.127 were compared in the second step.
- **Live acceptance:** whether 1.0.127 still accepts the flat `session.create` shape, and how it reacts to removed account methods. Needs live calls.
- **Native internals:** the JSONL event filter and the signal exit codes, now in native code.
- **Real event order and populated fields in a model turn:** no recording harness yet.
- **Code-review plugin:** who gets it, and what starts `copilot-launcher`.
- **Help vs changelog:** whether 1.0.124's auto-launch of trusted extensions or the `extensions` help ("asks before each start") describes current behaviour.
- **Platforms:** only macOS arm64 was studied.

## Evidence

- Analyst reports, 1.0.118 → 1.0.127:
  - [command line](../../research/copilot/analysis-1.0.118-1.0.127-command-line.md)
  - [protocol and SDK](../../research/copilot/analysis-1.0.118-1.0.127-protocol.md)
  - [runtime](../../research/copilot/analysis-1.0.118-1.0.127-runtime.md)
  - [changelog](../../research/copilot/analysis-1.0.118-1.0.127-changelog.md)
- Analyst reports, 1.0.109 → 1.0.118: `research/copilot/analysis-1.0.109-1.0.118-*.md`.
- Diffs:
  - [diff-copilot-1.0.109-1.0.127.md](../../verification/diff-copilot-1.0.109-1.0.127.md)
  - [diff-copilot-1.0.118-1.0.127.md](../../verification/diff-copilot-1.0.118-1.0.127.md)
  - [diff-copilot-1.0.109-1.0.118.md](../../verification/diff-copilot-1.0.109-1.0.118.md)
- Changelog cross-checks:
  - [changelog-copilot-1.0.109-1.0.127.json](../../verification/changelog-copilot-1.0.109-1.0.127.json)
  - [changelog-copilot-1.0.118-1.0.127.json](../../verification/changelog-copilot-1.0.118-1.0.127.json)
- Manifests: [verification/manifests/](../../verification/manifests/) `copilot-1.0.109.json`, `copilot-1.0.118.json`, `copilot-1.0.127.json`.
- Help pages and handshakes:
  - [verification/runs/copilot-1.0.109/](../../verification/runs/copilot-1.0.109/)
  - [verification/runs/copilot-1.0.118/](../../verification/runs/copilot-1.0.118/)
  - [verification/runs/copilot-1.0.127/](../../verification/runs/copilot-1.0.127/)
