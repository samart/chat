# GitHub Copilot CLI 1.0.127 → 1.0.130-6: changelog analysis

1. **Volume.** The range has 106 bullets, all unique: 17 in 1.0.128, 45 in 1.0.129, 44 across 1.0.130-0 to -5. By type: 72 fixed, 22 improved, 10 added, 2 removed. None is typed deprecated or breaking.
2. **Roll-ups are complete.** Every 1.0.128-K and 1.0.129-K bullet is in its stable entry, and neither stable entry adds one. The cross-check JSON counted the 1.0.130 prereleases correctly.
3. **Coverage is low.** I judged 90 significant diff entries: 18 explained (7 by literal name, 11 by inference), 64 silent, 8 extractor artifacts. So 18 of 82 real changes are explained (22%). 36 of the 64 silent ones are one change, the quota rework.
4. **Silent:** `session.quota.*` and `session.quota_observation` removed, `session.escalate`, the `myna` binary, the SDK decisions API returning, the `host` subcommands. **Announced:** Fusion feedback (1.0.129) and, by inference, `sessionModelSelectionCatalog` (1.0.130-0).
5. **Bullets a host must act on:**
   - `permissionRequest` hooks now name MCP tools `server-tool` (1.0.130-0).
   - Malformed `settings.json` now fails non-interactive runs (1.0.129).
   - Computer Use is off by default under MCP sandboxing (1.0.129).

**Method.** Sources:
- `reference/copilot-1.0.130-6/app/package/changelog.json`
- `verification/diff-copilot-1.0.127-1.0.130-6.{md,json}`
- `verification/changelog-copilot-1.0.127-1.0.130-6.json`
- the two `help/` and `handshake/` folders under `verification/runs/`
- literal counts in `cli-main.js` + `app.js`, `cli-native.node` and `runtime.node` of both bundles

`1.0.129 #7` is a 0-based index. Bullet quotes are Verified; no behaviour was reproduced. 1.0.128, 1.0.129 and 1.0.130-0 to -5 were not extracted, so dates come only from the changelog.

## 1. Bullets per release (Verified)

| Release (npm date) | Bullets | added | fixed | improved | removed |
| --- | --- | --- | --- | --- | --- |
| 1.0.128 (12-16) | 17 | 3 | 7 | 6 | 1 |
| 1.0.129 (12-18) | 45 | 3 | 35 | 7 | 0 |
| 1.0.130-0 (12-21) | 28 | 2 | 21 | 4 | 1 |
| 1.0.130-1 (12-21) | 0 | | | | |
| 1.0.130-2 (12-22) | 7 | 1 | 3 | 3 | 0 |
| 1.0.130-3 (12-22) | 0 | | | | |
| 1.0.130-4 (12-22) | 5 | 1 | 2 | 2 | 0 |
| 1.0.130-5 (12-22) | 4 | 0 | 4 | 0 | 0 |
| 1.0.130-6 (12-23) | 0 | | | | |
| **Total** | **106** | **10** | **72** | **22** | **2** |

- **Empty prereleases:** 1.0.130-1, -3 and -6, plus 1.0.129-5. `unpublished` is also empty. There is no `1.0.130` key.
- **Roll-up:** 1.0.128 = 10 (-0) + 3 (-1) + 4 (-2). 1.0.129 = 11 (-0) + 5 (-1) + 6 (-2) + 21 (-3) + 2 (-4) + 0 (-5). Texts and types match exactly.
- **Duplicates:** none in the range, and none repeated from an earlier release. No entry up to 1.0.127 was edited since the 1.0.127 package.
- **Cross-check JSON:** `counts.releases` is 9 because each 1.0.130-K is its own release, including the three empty ones. For a differential, say "2 stable releases and 7 prereleases". 1.0.130-K bullets have no `firstIn`; their `version` gives the prerelease.

## 2. Behaviour changes for a host

### `-p`, settings, sessions

| Bullet (first prerelease) | Quote | Surface evidence | Class and action |
| --- | --- | --- | --- |
| 1.0.129 #7 (-3) | "Non-interactive runs now exit with an error instead of silently ignoring malformed JSON." | None. It narrows `1.0.124 #24` ("starts in interactive and prompt modes even when it can't read your settings.json"); that link is Inferred. The exit code isn't stated | **R**: validate settings before `-p`; record the exit code |
| 1.0.130-0 #1 | "Use `--service-tier flex` for lower-cost requests in prompt mode (`-p`)… configurable timeout and optional fallback" | `helpFlags › --service-tier`, `-fallback`, `-timeout`; `api/ServiceTierOptions` +`fallbackTier`. Help: default wait 300 s; a resumed session keeps its saved tier | **A** |
| 1.0.128 #1 (-2) | "Attach WAV, MP3, M4A, WebM, and Ogg recordings to prompts when using GPT-6.3 Astra." | `helpFlags › --attachment`, help topic `input`. ACP `initialize` still says `"audio":false` | **A**, not over ACP |
| 1.0.130-4 #0 | "Use `copilot --resume-all` to reopen the local sessions you had loaded when you last quit in this folder." | `helpFlags › --resume-all`; help `sessions` | A (terminal hosts) |
| 1.0.129 #38 (-3) | "`copilot sessions list` displays a table that fits your terminal" | Help `sessions`: piped output stays tab-separated | I: keep using `--json` or a pipe |
| 1.0.130-0 #4 | "Sessions created with `/new` or `/clear` no longer save Allow All from granular allow flags, so resuming without those flags requires manual approval." | None | **R**: pass allow flags again on resume |
| 1.0.129 #27 (-1) | "The suggested resume command now reflects the permissions active when you exit, without restoring permissions you turned off." | None | I |
| 1.0.128 #3 (-1) | "Switch to an available Copilot model when your current model is retired or disabled for your account." | None | R: read the model from events, don't assume it |
| 1.0.128 #8 (-0) | "Stop recurring schedules after eight consecutive access denials or invalid request bodies" | None | I |
| 1.0.128 #10 (-2) | "Terminal hosts that wait for alternate-screen entry must also handle process exit." (with device policy) | None | **R** for PTY hosts |

### Permissions, hooks, sandbox

| Bullet (first prerelease) | Quote | Surface evidence | Class and action |
| --- | --- | --- | --- |
| 1.0.130-0 #13 | "Update existing MCP permissionRequest matchers and scripts to expect `server-tool` instead of `server/tool`." | Help `hooks`: `preToolUse`, `permissionRequest` and `postToolUse` share `<server>-<tool>`; `preMcpToolCall` still matches `<server>/<tool>`; `permissionRequest` payloads carry raw `serverName` | **R, breaking in effect**: update matchers. A stale matcher would silently stop matching (Inferred) |
| 1.0.130-0 #17 | "Claude-format SendMessage hooks now fire when messaging background agents" | None | R for Claude-format hooks |
| 1.0.129 #0 (-3) | "Save folder access for future sessions… with `/add-dir <dir> --save` or eligible permission prompts… revoke access with `/remove-dir`." | `cliFlags › --save` (a slash-command option), `/remove-dir`, `/list-dirs`; help `permissions` names `permissions-config.json` | A: a session may start with saved folder grants |
| 1.0.130-2 #2 | "Assisted Permissions no longer reuses one-time approvals… Session approvals still apply." (also 1.0.130-0 #22, PowerShell) | None | **R**: expect repeat prompts |
| 1.0.129 #18, #19, #37 (-3, -3, -0) | Ambiguous PowerShell goes "through permission review"; asks before deleting an unrecoverable remote branch or tag | None | R: more prompts |
| 1.0.129 #35, #36 (-0) | Assisted Permissions "can review MCP and custom tool calls that don't match an enterprise permission rule. Explicit ask rules still require your approval." | Possibly `permission.requested` +`approvalPolicy` (Inferred, weak) | A |
| 1.0.130-2 #4-#6, 1.0.130-4 #4 | Fewer prompts for routine actions; reviews commands "up to 48,000 characters"; asks before pushes "through a remote the agent added or changed" | None | R (assisted mode only) |
| 1.0.129 #2 (-0) | "Disable built-in Computer Use by default when MCP sandboxing is enabled, and add `sandbox.computerUseBypass`" | `configKeys › sandbox.computerUseBypass`, `api/SandboxConfig`; help `config`, `sandbox` | **R**: changed default |
| 1.0.129 #32 (-0) | "Prevent sandboxed processes from accessing the host SSH agent and give them a private temporary directory" (Linux, macOS) | None; not in help `sandbox` | **R**: SSH-agent Git in the sandbox stops working (Inferred) |

### ACP

| Bullet | Quote | Class and action |
| --- | --- | --- |
| 1.0.130-0 #5 | "Copilot offers only one-time approval when enterprise policy requires approval for each request." | **R**: build choices from the options sent; don't assume an "always" option |
| 1.0.130-0 #23 | "automatically generates short titles for new conversations in ACP-compatible editors like Zed." | A. `session_info_update` is in `runtime.node` of both versions; using it for this is Inferred |
| 1.0.130-5 #1 | "Keep built-in GitHub MCP tools available when an editor connected through ACP supplies an MCP server with the same name" | R: a client's same-name server no longer hides the built-in tools |

`topic-acp.txt` is byte-identical in both versions, and the `initialize` reply differs only in version and path. The changelog is the only evidence for these three.

### MCP, models, remote

| Bullet (first prerelease) | Quote | Surface evidence | Class |
| --- | --- | --- | --- |
| 1.0.129 #1 (-1) | "Load project skills from `.copilot/skills/` and MCP servers from `.copilot/mcp-config.json` in trusted workspaces." | None; MCP and skills help pages unchanged | **R**: extra servers may load; update the spec's MCP config-file list |
| 1.0.130-0 #15 | "Load workspace MCP servers from .mcp.json… when Copilot CLI starts in a trusted VS Code workspace." | None | A |
| 1.0.129 #10 (-3) | "support custom callback paths via `auth.redirectPath` for remote MCP servers" | `api/McpServerAuthConfigRedirectPort`, `session.mcp.oauth.authenticate` (+`redirectPath`) | A |
| 1.0.129 #42 (-3) | "time out unanswered sign-in requests sooner" | None; duration not stated | R: answer sign-in promptly |
| 1.0.128 #2 (-0) | "Let organizations configure new CLI sessions to prefer a user's saved model over the organization's default." | `api/ManagedModelDefaultMode` (`enforced`, `soft`, `last-used`), `api/ManagedSettingsValues` (+`modelDefaultMode`) (link Inferred) | A |
| 1.0.130-2 #0 | "Add support for Claude Opus 5.6 and Claude Sonnet 5.6" | Help `config` only | A |
| 1.0.128 #9 (-0) | "Remote CLI sessions follow the host's approval and plugin policies" | None | R for remote hosts |
| 1.0.130-0 #27 (removed) | "The model picker no longer falls back to local models when an attached session's CLI is too old." | See section 3 | R when attaching to older owners |

## 3. Explained and silent changes

### The items you asked about

| Change | Changelog | Evidence | Class |
| --- | --- | --- | --- |
| `session.quota.get`, `.refresh`, `.takeWarnings` and the `session.quota_observation` event removed | **Silent** (no bullet contains "quota") | Verified: diff; literals `session.quota` 5/8/10 → 0/0/0 (js/cli/runtime). Likely replacements (Inferred): `session.account.getQuota`, `account.getQuota` with `cachePolicy` (`default`, `cacheOnly`, `refresh`), and `quota` on `assistant.usage` and `model.call_failure` | Not in `spec/copilot-cli-spec.md`, so **I** for a spec-built host; **B** for any host that adopted it |
| `session.escalate`, `session.escalated`, `session.escalation_reset`, `/escalate` | **Silent** (no "escalat") | `/escalate` is gated: "/escalate is disabled; enable the ESCALATE_COMMAND feature flag to use it." Whether the RPC is gated isn't shown | A, wait |
| Fusion feedback: 2 RPC methods, 3 events, `requestFusionFeedback` | **Explained**, 1.0.129 #40 (-3): "Copilot Fusion can ask for feedback when you switch tiers, and you can add written feedback after giving a thumbs-down." | Link Inferred from names and schema text | A |
| `myna/bin/darwin-arm64/myna` (16.4 MB) | **Silent** | Its strings: "Fast grep for directories and repositories, backed by a background index", "myna daemon stopped". `runtime.node` has `myna_*` search metrics. `1.0.129 #44` is about GitHub code search, not this | I; note the possible extra daemon |
| SDK `decisions.d.ts`, `CopilotDecisions`, `DecisionError`, `CopilotClient.decisions`, `listDecisionModels()` | **Silent**, as was the removal in the previous step | New SDK README section "Decision models", marked experimental; the 2.0.14 `dist` has no `decisions` files | A; the previous differential's "removed" line needs a follow-up |
| `host`, `host install`, `host resolve`, `host start` | **Silent** | `host` and `host resolve` text: "Requires STANDALONE_SSH_HOST." Not in the help listing | I/A. `host resolve` prints a connection token: "Treat stdout as a credential" |
| `sessionModelSelectionCatalog` in the `connect` reply | **Explained by inference**, 1.0.130-0 #27 | Schema: "True when authenticated SDK peers can read session.model.getSelectionCatalog. If absent, probe older owners before using the local cached catalog." It is in the 1.0.130-6 handshake | I (internal) |

### Strict count, 90 significant entries

This uses the previous report's rule, except that internal shape changes are excluded throughout. Classification is a judgement (Inferred).

| Class | Count | Entries |
| --- | --- | --- |
| Named literally | 7 | `--resume-all` ×2, `--service-tier` ×2, `--save`, `/remove-dir`, `sandbox.computerUseBypass` |
| Explained by inference | 11 | `--service-tier-fallback` ×2, `--service-tier-timeout` ×2, 2 Fusion feedback RPCs, 3 Fusion feedback events, `session.index.request` (1.0.129 #44), `permission.requested` (`commandSummary` only, 1.0.128 #14) |
| Silent | 64 | 36 quota; 5 sidekick agents; 4 `host`; 5 other RPC; 8 other events; `--multiplayer`, `--install-prefix`, `--start-if-needed`; `/escalate`; 2 env vars (1 test-only) |
| Artifact | 8 | See below |

### Other silent changes

| Change | Class |
| --- | --- |
| `permission.requested` +`approvalPolicy` (`hostAutoApprovalAllowed`, `canAcceptAssistedApproval`), SDK `acceptAssistedApproval()`, `PermissionHandlerInvocation` | **A, the most useful silent addition**: it says when a host may approve without a person |
| `session.permissions.configure` +`authorityGrants` | A |
| `session.extensions.setDisabled` | A |
| `sessions.readBinaryAsset`, `session.eventLog.read` +`binaryReferences` (perhaps related to 1.0.130-0 #8; weak) | A |
| Event fields: `tool.execution_complete` +`sandboxEnforcement`, `user.message` +`actorLogin`, `abort` +`originatingMessageId`, `human_response.recorded` +`predicted`, `model.call_failure` +3 transport fields, `session.fusion_resolved` +`escalation` | A/I |
| `sidekick:github-context-memory` removed; four other sidekicks drop `claude-haiku-4.5` | I |
| Hidden `--multiplayer`, cloud multiplayer RPC | I |
| `COPILOT_SERVER_TO_SERVER_TELEMETRY`: help says "true"/"1" "selects default telemetry immediately" | A for installation tokens |
| Help `config` model list drops `claude-fable-5`, `claude-opus-4.8-fast`, `gemini-4-argon`, `gemini-3.8-flash`, `grok-4.6`; adds `gemini-helium`, `kimi-k3.1-pro` | **R** if a host pins one of these |
| Help `providers-env` now documents the `X-Client-Session-Id` header; the literal was already in 1.0.127 | I |

### Automatic cross-check: 21 explained, 558 silent

- **Wrong (2):** `session.permissions.configure` (matched "configure"; the real change, `authorityGrants`, is silent) and `api/AccountGetQuotaRequest` (matched "GitHub token").
- **Right by content (19)**, several only through a common word (`helpTopics:commands`, `session.mcp.oauth.authenticate`, `plugins:computer-use`). `helpTopics:environment` is only partly explained.
- **Missed:** `--save`, `--service-tier-*`, all Fusion feedback entries, `ConnectorSso*` (1.0.129 #43), `ManagedModelDefaultMode`.

### Extractor artifacts

| Entry | Evidence |
| --- | --- |
| `subcommands › init` "removed", `login` "breaking" | `cmd-init.txt` and `cmd-login.txt` exist in the new help |
| `--on-conflict` "removed" | Still in `sub-memories-import.txt` |
| `--host-environment` "added" | Already in 1.0.127 `cli-native.node` and in the spec |
| `COPILOT_AGENT_MODEL` sources −native | 8 hits in both `runtime.node` files |
| `--dl`, `--id`, `--tmux` "removed" | In no 1.0.127 help page; types such as `<disconnectingconnection>` are joined strings (Inferred) |
| Outside the 90: `COPILOT_MANAGED_SETTINGS_CACHE` "removed" | Still in the new `runtime.node` |
| Outside the 90: `COPILOT_SESSION_CWDMCP`, `COPILOT_SUBCONSCIOUSNESTED_BACKGROUND_AGENTS` "added" | Two adjacent strings joined |
| Outside the 90: `COPILOT_AGENT_REASONING_EFFORT` "added" | Already in 1.0.127 |

## 4. U candidates: bullets with no surface entry

Of the 12 added or removed bullets, 7 map to a diff entry, 2 show only in help (1.0.128 #0 Agent Plugins 1.1; 1.0.130-2 #0 models) and 3 have nothing:

| Bullet | Note | Class |
| --- | --- | --- |
| 1.0.129 #1 `.copilot/skills/`, `.copilot/mcp-config.json` | Changes what loads in a trusted workspace | **U → R** |
| 1.0.130-0 #0 `/workiqmcp` bundled skill | Literal is in neither bundle; may be delivered remotely (Inferred) | U |
| 1.0.128 #16 (removed) `RUNNER_LOG_LEVEL_*` → "RunnerLogLevel values" | The names are not in the schemas or the SDK, and the shipped `cli-main.js` still uses the old ones. Internal native exports | I |

Fixed or improved bullets that change defaults or permissions and have no static evidence, in order of value for a runtime scenario:
1. 1.0.129 #7: `-p` with malformed `settings.json`
2. 1.0.130-0 #5: ACP one-time approval only
3. 1.0.130-0 #4: Allow All not saved
4. 1.0.129 #32: SSH agent and temp directory
5. 1.0.130-2 #2: one-time approvals not reused
6. 1.0.129 #42: sign-in timeout
7. 1.0.128 #9: host policies for remote sessions

## 5. First appearance, for dating the differential

| Release | Changes the changelog dates |
| --- | --- |
| 1.0.128 | Managed model default mode (-0); remote sessions follow host policy (-0); long-command summaries (-0); audio attachments, Agent Plugins 1.1, alternate-screen timing (-2) |
| 1.0.129 | Computer Use default and `sandbox.computerUseBypass`, sandbox SSH-agent isolation, on-demand code search indexing, Connector SSO recovery (-0); `.copilot/` project config (-1); `/add-dir --save`, `/remove-dir`, malformed-settings error, `auth.redirectPath`, Fusion feedback, sign-in timeout (-3) |
| 1.0.130-0 | `--service-tier*`; `permissionRequest` MCP naming; ACP one-time approval and titles; Allow All not saved; model-picker fallback removed |
| 1.0.130-2 | Claude Opus 5.6 and Sonnet 5.6; Assisted Permissions changes |
| 1.0.130-4 | `--resume-all`; Assisted Permissions push rules |
| 1.0.130-5 | ACP same-name GitHub MCP fix |
| Not datable from the changelog | Everything marked silent above. Write "between 1.0.127 and 1.0.130-6" |

## Not determined

- The release of each silent change; that needs the 1.0.128 and 1.0.129 packages.
- Whether an unreadable `settings.json` still only warns. (The malformed case was settled by the lead: exit 1, see `verification/runs/copilot-1.0.130-6/malformed-settings/`.)
- Whether `session.escalate` works while `ESCALATE_COMMAND` is off.
- Whether `myna` is on by default or behind a flag.
- Whether the `server-tool` name also applies to `hooks.invoke` payloads sent to an SDK host; the bullet and help cover file hooks only.
- Whether 1.0.130 stable will keep these bullets. The linked pull requests are in a separate repository and were not consulted.
