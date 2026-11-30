# Claude Desktop 7.37095.0: how it runs Claude Code

**Summary**

1. The app bundles the Agent SDK **0.3.331** and pins Claude Code **2.1.331**. It does not ship the `claude` binary. It downloads a zstd-compressed, SHA-256-checked build from `https://downloads.claude.ai/claude-code-releases` on demand, and keeps it in its own data folder. Newer builds come in through a signed auto-update channel.
2. Every Code-tab session is an SDK `query()` with `canUseTool`, `onUserDialog`, in-process MCP servers and PreToolUse callback hooks. The child gets `CLAUDE_CODE_ENTRYPOINT=claude-desktop`, or `claude-desktop-3p` for third-party-provider builds. Cowork sessions use `local-agent`.
3. The command line is the SDK's standard stream-json line. On top of it the app adds `--thinking=adaptive`, `--effort`, `--managed-settings`, `--setting-sources user,project,local` (or `user` alone for untrusted or launcher-marked folders) and extra args: `--replay-user-messages`, `--thinking-display`, `--project-config-root` and (stripped feature) `--cloud`.
4. The app runs the CLI in five places: on this computer, on an SSH host (it deploys a `claude-ssh` helper and the CLI under `~/.claude/remote/`), in WSL, inside the Cowork Linux VM (`/usr/local/bin/claude`), or in Anthropic's cloud (by teleport / "move to cloud", or as a cloud side session).
5. Compared with VS Code extension 2.1.311, it ships a much newer SDK (two init fields and one control request newer than 0.3.326). It adds many app-owned `ccd_*` MCP tool servers and a dialog-kind set that differs. It manages its own worktrees, forks and rewinds, and it can import and resume terminal-CLI sessions.

Checked 2026-11-30 against the extracted app (`reference/desktop-7.37095.0/app/`, `package.json` `"version": "7.37095.0"`, `build-stamp.json` commit timestamp 2026-11-24). Nothing was executed. All findings are static reads of minified bundles. Unless stated otherwise, file names are relative to `reference/desktop-7.37095.0/app/.vite/build/`, and `@N` is a character offset you can re-find with a Python `str.find`.

Verdict tags: **Verified** means a quoted literal at the cited offset. **Inferred** means a reading of the surrounding code or naming that is not proved by a single literal.

Chunk roles (Verified from log prefixes and exports):

| Chunk | Role |
| --- | --- |
| `index.chunk-Blr25k0l.js` | Bundled Agent SDK 0.3.331 (`ProcessTransport`, `Query`, `query()`) |
| `index.chunk-B7Waj9PP.js` | Code tab: `[LocalSessionManager]`, `buildStartSdkOptions`, the user-dialog broker, fork, rewind and resume |
| `index.chunk-BiRfyQJb.js` | Code-tab permission broker: `createCanUseTool`, `createBaseHooks` |
| `index.chunk-DIoOEPs5.js` | Cowork: `[LocalAgentModeSessionManager]`, `[HostLoop]` |
| `index.chunk-zlLu4KiP.js` | Main-process core: `claudeCodeManager` (binary download and update), env builders `kk`/`Ok`, `[sessions-bridge]` |
| `index.chunk-B7Bx_muK.js` | `InternalMcpServerManager` / `ProxyMcpServerManager` (in-process SDK MCP servers) |
| `index.chunk-DK4QZNf7.js` | CLI bridge code bundled into the app: exports `attachBridgeSession`, `createCodeSession`, `fetchRemoteCredentials` |
| `index.chunk-E_D377Yz.js` | `[ClaudeSSHManager]` (SSH deploy) |
| `index.chunk-DULAfck3.js` | `LocalSessions.*` IPC surface for the renderer (176 methods) |
| `file-index-worker/sdk-DUs7ylS-.js` | **Not** the Agent SDK. It is the CLI's file-index and settings code (`exports.FileIndex`) |

---

## 1. Agent SDK version and how the app gets `claude`

### 1.1 Bundled SDK: 0.3.331 (Verified)

```
index.chunk-Blr25k0l.js @309415  process.env.CLAUDE_AGENT_SDK_VERSION="0.3.331";let{abortController:b=np(),additionalDirectories:x=[],projectConfigRoot:S,…
index.chunk-Blr25k0l.js @312740  R.CLAUDE_CODE_ENTRYPOINT||="sdk-ts",R.CLAUDE_AGENT_SDK_VERSION||="0.3.331",
index.chunk-Blr25k0l.js @264547  clientInfo:{...wm,version:"0.3.331"}
```

The CLI pin also records it: `"sdkWrapperVersion":"0.3.331"` (`index.chunk-zlLu4KiP.js` @761039). The repo tracks SDK 0.3.326 at most. A bundle diff against `reference/sdk-pkgs/v0.3.326/package/sdk.mjs` gives these results (Verified, regex over both files):

| | 0.3.326 | 0.3.331 (desktop) |
| --- | --- | --- |
| `this.request({subtype:…})` subtypes | 55 | 56: adds **`prompt_draft_activity`** (`notePromptDraftActivity()`, @267692) |
| `initialize` fields read from `initConfig` | 23 | adds **`offersBypassSwitchBack`**, **`keepsBypassHeld`**, **`settings`**, **`disallowedTools`** (@262523) |
| CLI args | — | adds `--initialize-fields` (with `settingsViaInitialize` / `disallowedToolsViaInitialize`); the desktop never sets those options (0 hits for `ViaInitialize` outside the SDK) |
| system message the SDK injects | — | `{type:"system",subtype:"mirror_error",…}` (@242119) |

`offersBypassSwitchBack`, `keepsBypassHeld` and `shell_cwd` do not occur in the 2.1.326 binary (byte grep), so they belong to CLI 2.1.327–2.1.331. `prompt_draft_activity` and `mirror_error` do occur in 2.1.326.

### 1.2 Pinned CLI and download (Verified)

The build embeds one manifest (`function nc()`, `index.chunk-zlLu4KiP.js` @761039):

```
{"version":"2.1.331","manifest":{"version":"2.1.331","manifestSignatureEnforcement":"flag",
 "commit":"3c6b6136f768…","buildDate":"2026-11-23T17:22:06Z",
 "platforms":{"darwin-arm64":{"binary":"claude.zst","checksum":"f1293037…6e5a","size":130679755,
   "bundle":{"checksum":"5cdc5c10…25d4","size":130690599}}, … "win32-arm64":{…}},
 "sdkCompat":{"testedWrapperVersions":["0.3.299",…,"0.3.330"],"harnessSchema":1}},
 "baseUrl":"https://downloads.claude.ai/claude-code-releases","sdkWrapperVersion":"0.3.331","sdkCoreHasSessionInfo":true}
```

| Aspect | Behaviour | Evidence |
| --- | --- | --- |
| Shipped in the app? | No. The app resources hold no `claude` binary, and the app explains that "Claude Code will be downloaded to this computer the next time Chat or Cowork needs it." | `zlLu4KiP` @4722446 `cCa="Claude Code will be downloaded…"`; `ls app/resources` |
| Download URL | `${baseUrl}/${version}[/desktop]/${platform}/claude.zst` (`claude.exe.zst` on Windows). The `/desktop` segment is added when `hostPolicy===true` | `zlLu4KiP` @4721784 `function YSa(e,t){return\`${e.baseUrl}/${t}${e.hostPolicy===!0?"/desktop":""}\`}`, `XSa`, `JSa` |
| macOS form | When the manifest has `bundle` (both darwin targets do), it downloads `claude.app.tar.zst` and runs `claude.app/Contents/MacOS/claude` | @4735152 `` `${this.versionUrl(t,i)}/${e.platform}/claude.app.tar.zst` ``; `_Ca=n.default.join(gCa,"Contents","MacOS","claude")` |
| Integrity | Streams to `download.<sha12>.zst.partial` (resumable), checks `expectedSha256` against the manifest `checksum`, decompresses, and writes a `.verified` marker holding the checksum. On macOS a cached binary must also pass a Mach-O architecture check | @4734530 `downloadAndVerifyZst`; `ax({…expectedSha256:a…})`; `.verified marker '${c}' != manifest '${i}'; re-downloading`; `checkCachedBinaryHeader` |
| Cache location | `<userData>/claude-code/<version>/<checksum[0:12]>/…`. The Cowork VM copy (linux-x64/arm64) goes to `<userData>/claude-code-vm/<version>/` | @3718699 `function $4r(){return n.default.join(u.app.getPath("userData"),"claude-code")}`; `r3r` / `n3r` (12-hex folder); @4726744 `getVMTarget(){…platform:QSa…}`, `"claude-code-vm"` |
| Version pinning | `buildPinVersion = nc().version` (2.1.331). Managed settings can name a pinned version; the code reports `pinnedMissing` when it is absent (Inferred: an org pin) | constructor @4724856 `this.buildPinVersion=t.version`; B7Waj9PP @636928 `{path:h,versionIdentity:g,pinnedMissing:v}=await tO(i,t.VZ(e.managedSettings)…` |
| Auto-update | Reads the pointer `${baseUrl}/stable`, then fetches `…/<v>/manifest.zst.json` and `….raw-sig.json`. It verifies an RSA signature (key id `claude-code-release-signing-key`, contexts `"claude-code-manifest-v1\0"` / `"claude-code-desktop-manifest-v1\0"`, `RSASSA-PKCS1-v1_5-SHA512`). Then it gates on floor and ceiling (`requiredMaximumVersion` from managed settings), `harnessSchema===1` and `testedWrapperVersions.includes("0.3.331")`, and spreads the rollout over `spreadHours` | `zlLu4KiP` @4773421 `` owa(`${n.baseUrl}/stable`…) ``; @4774236 `roots:[{id:"claude-code-release-signing-key",pem:OCa}]`; @4770121 `VCa="claude-code-manifest-v1\0"`; @4769368 `BCa` reasons `wrapper_not_tested`, `unsupported_harness_schema` |
| Local override | `initLocalBinary(path)` logs `LOCAL OVERRIDE`, but no caller exists in this build. `CLAUDE_CODE_LOCAL_BINARY` appears only in a list of app-internal variable names (Inferred: dev-only) | @4725408; @5168560 |
| Org launcher | With the managed key `claudeCodeProcessWrapperEnabled` ("Use Claude Code's corporate launcher"), the CLI is started "through the host CLI launcher" instead of the downloaded path | `managedConfigSchemas.js` `flatKey:"claudeCodeProcessWrapperEnabled"`; B7Waj9PP @638275 `Starting it through the host CLI launcher at:` |
| macOS spawn wrapper | The command is wrapped by a helper as `[--pgroup] [--responsible] -- <claude> <args>` that disclaims TCC responsibility (Inferred: the main process uses the same helper as the workers) | `heavy-work-worker/heavyWorkWorker.js` @20259 `args:[...t?["--pgroup"]:[],…,"--",e.cmd,...e.args]` |

A separate pinned manifest (`uRe()`, @762906) points at `https://downloads.claude.ai/claude-ssh-releases` for the `claude-ssh` helper used on SSH hosts.

---

## 2. The spawn

### 2.1 Code-tab SDK options (Verified, `index.chunk-B7Waj9PP.js` @850464, `buildStartSdkOptions`)

```
$={cwd:q, model:…||"default", effort:…, thinking:Pn&&tx(model,effort)?{type:"adaptive"}:void 0,
   managedSettings:rr.settings, settings:{…viewMode…, attributionProject, fastMode, …(y&&{worktree:{baseRef:"head"}}), deniedMcpServers:…},
   agent:i.agent,
   canUseTool:this.deps.permissionBroker().createCanUseTool(r,u,{…}),
   onUserDialog:this.deps.userDialogBroker().createOnUserDialog(r),
   onElicitation:vre(…),
   supportedDialogKinds:this.deps.userDialogBroker().supportedDialogKinds({…}),
   perTaskStopAffordance:!0, …(Ex()&&!D?{rapidFollowupPreempt:!0}:{}), …(Re&&{codeRunningMcpTools:ra}),
   permissionMode:an, allowDangerouslySkipPermissions:Zt,
   settingSources:["user","project","local"], includePartialMessages:!0, env:gn,
   extraArgs:gF({…}), hooks:D?void 0:this.deps.permissionBroker().createBaseHooks(r,{…}),
   stderr:on, toolConfig:{askUserQuestion:{previewFormat:sn.askUserQuestionHtmlPreview?"html":void 0}},
   promptSuggestions:sn.promptSuggestions&&!Se?!0:void 0,
   getOAuthToken:ur, getHostAuthToken:Pt.i({…})}
```

Set after construction (Verified unless noted):

| Option | Value | Evidence |
| --- | --- | --- |
| `pathToClaudeCodeExecutable`, `executableArgs` | Downloaded binary, through the wrapper or the host CLI launcher. On SSH it is the deployed remote path, or the placeholder `/nonexistent/claude-code-not-deployed`, together with a custom `spawnClaudeCodeProcess` | @638275; @2511249 |
| `systemPrompt` | `{type:"preset",preset:"claude_code",append:<app text>,snapshot:…}`. When the user gives a custom prompt it becomes `{type:"custom",prompt:…,snapshot:!1}` | @877884 `$.systemPrompt=M?{type:"custom",…}:{type:"preset",preset:"claude_code",append:Aa.append\|\|void 0,snapshot:We}` |
| `enableFileCheckpointing` | `true` unless managed settings turn checkpointing off | @875470 `$.enableFileCheckpointing=!wa` |
| `settingSources` | Reset to `["user"]` when the folder is not trusted, or is worktree- or launcher-marked | @873252 `&&($.settingSources=["user"])` |
| `workspaceTrust` | Attestation sent **only to a remote (SSH) CLI** | @871944 `$.workspaceTrust=y.attestation` "Sending the remote Claude Code the trust attestation" |
| `resume` / `resumeSessionAt` / `forkSession` | See section 4 | @862603 |
| `additionalDirectories`, `disallowedTools` | Added folders. `AskUserQuestion` is disallowed for scheduled tasks; other app-gated tools are disallowed too | @854269 `i.scheduledTaskId&&($.disallowedTools=["AskUserQuestion"])` |
| `mcpServers` | Built by `setupMcpAndPlugins` (section 2.4) | @871329 |

### 2.2 Resulting CLI flags (Verified from the bundled SDK arg builder, `Blr25k0l` @221866)

| Flag | When the desktop triggers it | Evidence |
| --- | --- | --- |
| `--output-format stream-json --verbose --input-format stream-json` | always | `let A=["--output-format","stream-json","--verbose","--input-format","stream-json"]` |
| `--thinking=adaptive` | `thinking:{type:"adaptive"}` for models that support it | `case"adaptive":A.push("--thinking=adaptive")` |
| `--effort <level>` | effort chosen | `this.options.effort&&A.push(Q("--effort",…))` |
| `--model <id>` | always (`"default"` when unset) | |
| `--agent <name>` | custom agent picked | |
| `--permission-prompt-tool=stdio` | `canUseTool` is set | |
| `--resume <id>`, `--resume-session-at <uuid>`, `--fork-session` | resume, rewind, fork | |
| `--setting-sources user,project,local` (or `user`) | always | |
| `--permission-mode <mode>`, `--allow-dangerously-skip-permissions` | section 2.6 | |
| `--include-partial-messages` | always (`includePartialMessages:!0`) | |
| `--add-dir <dir>` | extra folders | |
| `--disallowedTools …`, `--allowedTools …` | as above | |
| `--managed-settings <json>` | `managedSettings` set (it usually is) | `A.push(...Pp("--managed-settings",this.options.managedSettings))` |
| `--settings <json>` | `settings` object set (it always is) | `M.settings=this.options.settings` → `--${e}` |
| `--mcp-config <json>` | only for non-SDK servers | |
| `--replay-user-messages` | always (`gF`) | B7Waj9PP @831540 `n["replay-user-messages"]=null` |
| `--thinking-display summarized\|omitted` | the CLI supports it and a gate is on | `n["thinking-display"]=…?"omitted":"summarized"` |
| `--project-config-root <dir>` | worktree sessions that name a project config root | @874847 `($.extraArgs??={})[Ev]=ya`; `"project-config-root"` |
| `--cloud` | "violin bow" / `cloudRun` sessions. This build ships the module as an empty stub (`index.chunk-B1YuodB1.js` is 358 bytes), so it is effectively inert. In CLI 2.1.326, `--cloud` is a public flag treated like `--remote` | `gF`: `e.violinBow){n.cloud=null…`; CLI 2.1.326 `e==="--cloud"\|\|e==="--remote"` |

Not passed (unlike the extension): `--debug`, `--debug-to-stderr`, `--enable-auth-status`, `--no-chrome`.

### 2.3 Environment (Verified)

The child environment is built in layers: `Ok`=`bdo` (`zlLu4KiP` @5341188) → base `kk`=`Ndo` (@5345295) → `getBaseQueryConfig` (B7Waj9PP @2706985) → `buildSessionEnv`=`SE` (B7Waj9PP @554507) → per-start additions in `buildStartSdkOptions` → the SDK (`Blr25k0l` @312740).

| Variable | Value | Layer / evidence |
| --- | --- | --- |
| `CLAUDE_CODE_ENTRYPOINT` | `claude-desktop`; `claude-desktop-3p` for third-party-provider configs | `Ndo`; `function M7a(e){return e==="3p"?"claude-desktop-3p":"claude-desktop"}` @5179195 |
| `CLAUDE_CODE_ENTRYPOINT_ON_REQUESTS` | `""` | `Ndo` |
| `CLAUDE_CODE_DESKTOP_APP_VERSION` | app version (`""` in 3p) | `Ndo` |
| `CLAUDE_CODE_HOST_GUARDS_ARTIFACTS_MCP` | `"1"` (set to `"0"` in some cases) | `Ndo`; B7Waj9PP @860146 |
| `ANTHROPIC_BASE_URL` | the app's API host | `Ndo` |
| `CLAUDE_CODE_OAUTH_TOKEN` | the app's OAuth token; the app refreshes it through `getOAuthToken` | `Ndo` |
| `CLAUDE_CODE_OAUTH_SCOPES`, `CLAUDE_CODE_SUBSCRIPTION_TYPE`, `CLAUDE_CODE_RATE_LIMIT_TIER` | from the account | `Ndo` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_SESSIONS_OAUTH_TOKEN`, `USE_STAGING_OAUTH`, `USE_LOCAL_OAUTH` | `""` (blanked) | `Ndo` |
| `ANTHROPIC_CUSTOM_HEADERS` | inherited value with `authorization` / `x-api-key` lines removed | `Mdo` |
| `DISABLE_AUTOUPDATER` | `"1"` | `zAi` @4117714 |
| `ANTHROPIC_DEFAULT_MODEL` | first valid managed `availableModels` entry | `zAi` |
| `CLAUDE_CODE_ENABLE_ASK_USER_QUESTION_TOOL` | `"true"` | `Ndo` |
| `CLAUDE_CODE_EMIT_TOOL_USE_SUMMARIES` | `"false"` | `Ndo` |
| `CLAUDE_CODE_DISABLE_TERMINAL_TITLE` | `"1"` | `Ndo` |
| `CLAUDE_CODE_SIMPLE`, `CLAUDE_AGENT_SDK_MCP_NO_PREFIX` | `"0"` | `Ndo` |
| `MCP_CONNECTION_NONBLOCKING` | `"true"` | `Ndo` |
| `MCP_SERVER_CONNECTION_BATCH_SIZE` | `"8"` unless already set | `bdo`, `mdo=8` |
| `API_TIMEOUT_MS` | `"900000"` | `Ndo`, `pdo=9e5` |
| `PYTHONDONTWRITEBYTECODE` | `"1"` | `Ndo` |
| `BUN_ENABLE_CRASH_REPORTING` | `"0"` | `Xxa` |
| `CLAUDE_CODE_DISABLE_CRON` | `"1"` or `""` | `Ndo` |
| `CLAUDE_CODE_HOST_SHORT_TEMP_DIRS` | `"1"` | `bdo` `x1(r,{[axt]:"1"})` |
| `DISABLE_MICROCOMPACT` | `"1"` | `getBaseQueryConfig` |
| `NODE_USE_SYSTEM_CA` | `"1"` | `getBaseQueryConfig` |
| `CLAUDE_CODE_TERMINAL_MCP_TOOLS` | the app's terminal tool list appended | `getBaseQueryConfig` |
| `CLAUDE_CODE_EAGER_FLUSH` | `"1"` | `SE` |
| `CLAUDE_CODE_EMIT_STARTUP_TIMING` | `"1"` (`??=`) | `SE` |
| `CLAUDE_CODE_HOST_SESSION_ID` | the app's own session id | `SE` `g.CLAUDE_CODE_HOST_SESSION_ID=n` |
| `CLAUDE_CODE_ORGANIZATION_UUID`, `CLAUDE_CODE_ACCOUNT_UUID`, `CLAUDE_CODE_USER_EMAIL` | when the sessions bridge is enabled | `SE` → `kdo` |
| `CLAUDE_CODE_CLASSIFIER_SUMMARY=0`, `CLAUDE_CODE_REPORT_FINDINGS=1`, `CLAUDE_PREVIEW_CLASSIFIER_FLOOR=1`, `CLAUDE_CHROME_CLASSIFIER_FLOOR=1` (3p), `CLAUDE_CODE_ENABLE_BG_SHELL_PRESSURE_REAP=1` (gate), `CLAUDE_CODE_ENABLE_FINE_GRAINED_TOOL_STREAMING=1` (provider) | conditional | `SE` |
| `CLAUDE_CODE_NOTIFICATIONS_HOST` | `"1"` (local, gate) | B7Waj9PP @845818 |
| `CLAUDE_CODE_HARBOR_KITE` | `"0"` for unattended sessions | @845862 |
| `CLAUDE_CODE_SDK_READS_STARTUP_MARKS` | `"1"` | @846788 and the SDK |
| `CLAUDE_CODE_MCP_APPS_HOST` / `CLAUDE_CODE_MCP_APPS_NO_TOOL_ROUTE` | `"1"` (gates) | `AA` @720033 |
| `CLAUDE_CODE_ENABLE_FUNCTION_HOOKS` | `"1"` when the app adds its function-hook plugin | @676153 |
| `CLAUDE_CODE_STREAM_EVENT_HOLD_MS` | `"100"` (SSH using OpenSSH engine) | @688200 |
| `CLAUDE_CODE_OVERLOADED_RETRY_MAX_WAIT_MS=1800000`, `…_MAX_DELAY_MS=64000` | SSH | `vF` @832231 |
| `CLAUDE_CODE_DISABLE_FAST_MODE` | `"1"` on SSH/WSL when org policy says off | @853799 |
| `CLAUDE_CODE_INLINE_TOOLS=0`, `CLAUDE_CODE_RESUME_INTERRUPTED_TURN=0` | sessions imported from a CLI transcript over SSH | `BP` @826243 |
| `CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST`, `CLAUDE_CODE_HOST_AUTH_ENV_VAR`, `CLAUDE_CODE_DESKTOP_SKILL_SWITCHES`, `CLAUDE_CODE_ENABLE_AUTO_MODE`, `CLAUDE_CODE_AUTO_MODE_SERVER`, `DISABLE_GROWTHBOOK` (3p), … | provider and managed config | `rbn` |
| `CLAUDE_AGENT_SDK_VERSION=0.3.331`, `CLAUDE_CODE_SDK_READS_SESSION_STATE=1`, `CLAUDE_CODE_ENABLE_SDK_FILE_CHECKPOINTING=true`, `CLAUDE_CODE_SDK_HAS_OAUTH_REFRESH=1`, `CLAUDE_CODE_SDK_HAS_HOST_AUTH_REFRESH=1`, `CLAUDE_CODE_QUESTION_PREVIEW_FORMAT=html` (when set) | added by the SDK | `Blr25k0l` @312740 |

Removed from the inherited environment (Verified, `bdo` and `Sdo`/`Cdo`/`wdo` @5343733): `CLAUDE_AGENT_SDK_VERSION`, `CLAUDECODE`, `CLAUDE_CODE_CHILD_SESSION`, `CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS`, `CLAUDE_CODE_OFF_PERSONS_MACHINE`, `CLAUDE_CODE_LAZY_WORKTREE`, `CLAUDE_CODE_REMOTE`, `CLAUDE_CODE_REMOTE_SESSION_ID`, `CLAUDE_CODE_CONTAINER_ID`, `CLAUDE_CODE_PLUGIN_ATTRIBUTION` and most `BUN_*`. Inherited `CLAUDE_CODE_ENTRYPOINT`, `…_ON_REQUESTS`, `CLAUDE_CODE_SIMPLE` and `CLAUDE_AGENT_SDK_MCP_NO_PREFIX` are replaced by the app's values. `PATH` is rebuilt from the login shell with Homebrew directories added, and `SSH_AUTH_SOCK` is filled in when it is missing. The SDK also deletes `NODE_OPTIONS`, and deletes `DEBUG` unless `DEBUG_CLAUDE_AGENT_SDK` is set.

Of the `CLAUDE_CODE_DESKTOP_*` family, the app sets only `…_APP_VERSION` and `…_SKILL_SWITCHES` as literals. `…_CONNECTOR_NAMES`, `…_MESSAGE_CARD`, `…_MODE_FROM_RECORD`, `…_PLUGIN_INSTALL_FRAMES`, `…_RESULT_FIRST`, `…_SKILLS_PLUGIN_DIR` and `…_WORKFLOW_LIMIT_WAIT` appear as names (Verified by listing). Their assignment sites were not traced.

### 2.4 MCP servers injected (Verified names; which are active depends on gates)

The app's tools are **in-process SDK servers**: `{type:"sdk",name:e,instance:r}` (`index.chunk-B7Bx_muK.js` @9149). They are built by `InternalMcpServerManager.createProxyServers`, which calls the SDK's `createSdkMcpServer` (@71741). Claude.ai connectors are also proxied as `type:"sdk"` servers keyed by connector UUID (@132031). Tool names seen as `mcp__<server>__<tool>` constants:

| Server | Tools (literals) | Evidence |
| --- | --- | --- |
| `ccd_session` | `spawn_task`, `dismiss_task`, `mark_chapter`, `hand_off_to_session`, `list_start_targets`, `move_to_cloud`, `start_session` | `DBynjRhc` @364478; `zlLu4KiP` @7160231 |
| `ccd_session_mgmt` | `delete_session`, `set_session_permission_mode`, `read_cloud_session` | `zlLu4KiP` @7160313 |
| `ccd_turn` | `wrap_up`, `update_plan` | `zlLu4KiP` @3737178 |
| `ccd_pr` | `get_status`, `set_monitor`, `set_auto_merge`, `bind_pr`, `unbind_pr` | `DBynjRhc` @250034 |
| `ccd_view` | `show_pane`, `close_pane`, `get_layout`, `set_transcript_view` | `DBynjRhc` @318779 |
| `ccd_window` | `open_session_in`, `close_split`, `set_sidebar_collapsed`, `get_window_layout` | `DBynjRhc` @331996 |
| `ccd_directory` | `request_directory`, `change_directory`, `propose_branch` | `DBynjRhc` @107144 |
| `ccd_host` | `get_storage_usage`, `clean_up_worktrees`, `discard_kept_worktree` | `zlLu4KiP` @7159697 |
| `ccd_settings` | `get_settings`, `set_setting` | `zlLu4KiP` @7160231 |
| `ccd_sidebar` | `list_groups`, `create_group`, `rename_group`, `delete_group`, `move_sessions`, `set_pinned`, `set_unread`, `mark_completed`, `set_view`, `list_sections`, `create_section`, `rename_section`, … | `DBynjRhc` @295734 |
| `ccd_connectors` | `session_connectors_status`, `set_session_connector_enabled`, `reconnect_session_connector` | `index.chunk-dy-e7mgu.js` @907 |
| Others referenced | `terminal`, `scheduled-tasks`, `computer-use`, `Claude_Browser` / `Claude_in_Chrome` / `claude-in-chrome`, `remote-devices`, plus device simulator servers (`deviceServerDefinitions`) | prefix counts; `B7Bx_muK` `kn()` |

The Code tab does **not** use an IDE-style `openDiff` server.

### 2.5 Hooks and `canUseTool` (Verified)

- **Hooks**: `createBaseHooks` (`index.chunk-BiRfyQJb.js` @301152) returns SDK callback hooks for **`PreToolUse` only**:
  - deny `SendMessage` from unattended sessions;
  - force `ask` for some tools;
  - the allowed-workspace-folders guard (`AWF_GUARDED_TOOLS_MATCHER`, returns `{decision:"block"}`);
  - the worktree write guard;
  - more guards for plugin and connector tools.

  No `PostToolUse` diagnostics hook as in VS Code. Remote (SSH) sessions also get `holdPluginCallsIn(…PreToolUse…)`.
- **`canUseTool`**: `createCanUseTool` (@240388) reads these options from the SDK: `suggestions`, `signal`, `decisionReason`, `decisionReasonType`, `decisionReasonCode`, `matchedAskRule`, `requiresUserInteraction`, `description`, `blockedPath`, `agentID`, `toolUseID`, `mcpServer`, `serverPolicyAskOnly`, `cardCause`, `suppressAlwaysAllowRule`, `defaultToNo`, `plugin`. It shows a card in the renderer; the answer comes back through IPC `LocalSessions.respondToToolPermission`.
- **`onElicitation`** is passed. MCP elicitations become host notice rows.

### 2.6 Permission mode (Verified, B7Waj9PP @835000–@848500)

1. The requested mode comes from the session record, the folder's default (`getDefaultPermissionMode(cwd)`, reading `defaultMode`), or the start options, in that order of precedence.
2. `bypassPermissions` is downgraded to `acceptEdits` unless bypass is allowed: `rn=en?t.EGt.AcceptEdits:tn?t.EGt.Default:Kt`.
3. `auto` starts as `default` while the org auto-mode answer is pending (`tn=qt!==!1&&Kt===t.EGt.Auto`). Inferred: the app switches the mode later with `set_permission_mode`, since `permissionModeSwitch` and many `setPermissionMode` call sites exist.
4. `allowDangerouslySkipPermissions` is set from the policy check `Zt=t.lv()&&!W.E()`.

The mode enum is `default`, `acceptEdits`, `plan`, `bypassPermissions`, `dontAsk`, `auto` (`zlLu4KiP` @892569).

### 2.7 Working directory

The cwd is the chosen folder, or the session's worktree path, optionally plus a subfolder: `q=Ne?(0,Z.join)(u,Ne.subfolder):u` (Verified). A folder-less "scratch workspace" exists (`createScratchWorkspace` IPC).

### 2.8 Other `query()` callers (Verified)

| Purpose | Notable options | Evidence |
| --- | --- | --- |
| Config / list probe | `settingSources` `user,project,local` or `user`, `permissionMode:"default"`, `canUseTool` → deny "Config loading only", `settings.disableAllHooks` | B7Waj9PP @2709914 |
| Side chat (`/btw`-style) | `resume:<parent>`, `forkSession:true`, `persistSession:false`, `settingSources:[]`, limited `tools`, deny-only `canUseTool` | B7Waj9PP @2225673 |
| Usage probe | `usage_EXPERIMENTAL…()` → `get_usage`, `persistSession:false`, `CLAUDE_CODE_TAGS=usage_probe` | `index.chunk-KKG-iB2q.js` |
| One-shot sampler (Cowork / Chat helpers) | `settingSources:[]`, `persistSession:false`, `CLAUDE_CODE_ENTRYPOINT:"local-agent"` | `index.chunk-WjPGGso2.js` @6794, `index.chunk-C9oc3T9s.js` |
| Plugin MCP sign-in run | `plugins:[{type:"local",…}]`, `settingSources:[]`, `disableAllHooks` | `index.chunk-BeahNrN5.js` |

### 2.9 Cowork ("local agent") spawn (Verified, `index.chunk-DIoOEPs5.js` @347730–@380200)

- `pathToClaudeCodeExecutable:"/usr/local/bin/claude"`, `cwd:` `` `/sessions/${processName}` ``. The process runs inside the Linux VM through `spawnClaudeCodeProcess`. In **host-loop mode** the CLI runs on the Mac instead (`[HostLoop] Starting Claude Code through…`, @293434).
- An explicit `tools` list and an `allowedTools` list (`Task`, `Bash`, `Read`, …, `mcp__mcp-registry__…`, `mcp__plugins__…`, `mcp__skills__…`, `mcp__scheduled-tasks__list_scheduled_tasks`).
- `permissionMode:"default"` (or the session's mode), `settingSources:["user"]` (@371428), `extraArgs:{"replay-user-messages":null}`.
- Hooks: `PreToolUse` on `Task` (blocks `run_in_background`), on `Skill`, and an `ask` hook; plus `UserPromptSubmit`.
- Environment adds:
  - `CLAUDE_CODE_ENTRYPOINT:"local-agent"`, `CLAUDE_CODE_IS_COWORK:"1"`, `CLAUDE_CODE_HIDE_SETTINGS_HINT:"1"`;
  - `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS:"1"`, `CLAUDE_CODE_DISABLE_AGENTS_FLEET:"1"`, `CLAUDE_CODE_ENABLE_TASKS:"true"`;
  - `CLAUDE_CODE_PROMPT_CACHE_TTL:"1h"`, `ENABLE_PROMPT_CACHING_1H:"1"`;
  - `CLAUDE_CODE_TAGS:"lam_session_type:<type>"`, `CLAUDE_CODE_WORKSPACE_HOST_PATHS`, `CLAUDE_CODE_BRIEF*` (agent sessions), `CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST:"1"`, `TZ`, …

---

## 3. Control protocol

### 3.1 Host → CLI requests

All 56 SDK methods are available (section 1.1). Call sites found by a method-name search across the app's chunks (the SDK chunk excluded; a name match is not proof of a live call):

| Called | Subtype |
| --- | --- |
| `interrupt`, `stopTask`, `backgroundTasks`, `cancelAsyncMessage` | `interrupt`, `stop_task`, `background_tasks`, `cancel_async_message` |
| `setPermissionMode`, `setModel`, `setMaxThinkingTokens`, `applyFlagSettings`, `getSettings` | `set_permission_mode`, `set_model`, `set_max_thinking_tokens`, `apply_flag_settings`, `get_settings` |
| `getContextUsage`, `getHooksListing`, `getTaskOutput`, `listPermissionRules`, `getSandboxDialog` | matching `get_*` / `list_*` |
| `rewindFiles` | `rewind_files` |
| `mcpServerStatus`, `setMcpServers`, `reconnectMcpServer`, `toggleMcpServer`, `readMcpResource`, `mcpAuthenticate`, `mcpClearAuth`, `mcpSubmitOAuthCallbackUrl` | `mcp_status`, `mcp_set_servers`, `mcp_reconnect`, `mcp_toggle`, `mcp_read_resource`, `mcp_authenticate`, `mcp_clear_auth`, `mcp_oauth_callback_url` |
| `reloadPlugins({refuseIfBusy:true})`, `reloadSkills` | `reload_plugins` (with `refuse_if_busy`), `reload_skills` |
| `enableRemoteControl(true,…,{refreshWorkSecret})` | `remote_control` |
| `generateSessionTitle`, `submitFeedback`, `launchUltrareview` | `generate_session_title`, `submit_feedback`, `ultrareview_launch` |
| `usage_EXPERIMENTAL…` | `get_usage` (usage probe) |
| `supportedCommands`, `supportedAgents`, `initializationResult` | from the `initialize` response |

No call sites were found for `notePromptDraftActivity`, `setMcpPermissionModeOverride`, `setChromeBrowserHints`, `setPromptSuggestionsPaused`, `claimSession`, `seedReadState`, `setCwd`, `askSideQuestion`, `exportConversation`, `getMemoryDialog`, `getSkillsDialog`, `getChromeDialog`, `getPlan`, `enableChannel`, `messageRated`, `renameSession` or `claudeAuthenticate`.

### 3.2 `request_user_dialog` kinds declared (Verified, B7Waj9PP @2068392)

```
supportedDialogKinds(e={}){…return["refusal_fallback_prompt",
  ...e.autoModeServerFallbackPrompt?["auto_mode_server_fallback"]:[],
  ...e.sendToProjectRemoteControlOffer?["send_to_project_remote_control_offer"]:[],
  ...this.lanyardDialog?[this.lanyardDialog.dialogKind,…offerDialogKind]:[],
  ...e.violinBowPrompts?[…violinBowDialogs…dialogKind]:[]]}
```

- Always declared: `refusal_fallback_prompt`.
- Conditional: `auto_mode_server_fallback` and `send_to_project_remote_control_offer` (gate `1065131635`, not for launcher or remote-control spawns).
- "Lanyard" consent and "violin bow" consent/offline/unattended-consent kinds come from optional modules. In this build those modules are an empty stub (`index.chunk-B1YuodB1.js`, 358 bytes), so they are never declared.
- **`fable_overage_consent_prompt` (declared by VS Code 2.1.311) is not declared.**
- Undeclared kinds are answered `{behavior:"cancelled"}`, and an unanswered dialog times out to `cancelled`.

### 3.3 CLI → host messages handled specially (Verified, `subtype ===` tests)

- **Code tab (B7Waj9PP)** — system subtypes:
  - `init`, `status`, `compact_boundary`, `commands_changed`, `background_tasks_changed`, `session_title_changed`, `session_metadata`;
  - `hook_started`, `hook_progress`, `hook_response`, `api_retry`, `bridge_state`;
  - `model_refusal_fallback`, `post_turn_summary`, `task_summary`, `per_turn_effort_changed`, `vcs_state_changed`, `code_change_published`;
  - `peer_message_hold`, `dev_intent`, `plugin_install`, `notification`;
  - `ui_invalidate`, `ui_notify`, `ui_notify_cancel`;
  - **`shell_cwd`** (absent from the 2.1.326 binary).

  It also checks types `assistant`, `user`, `result`, `stream_event`, `tool_progress`, `prompt_suggestion` and `control_request`.
- **Cowork (DIoOEPs5)**: `init`, `status`, `informational`, `compact_boundary`, `commands_changed`, `background_tasks_changed`, `model_refusal_fallback`, `dev_intent`, `plugin_install`, `thinking_tokens`.
- **Handled inside the SDK** and served through options: `can_use_tool` (`canUseTool`), `hook_callback`, `mcp_message` (SDK servers), `elicitation` (`onElicitation`), `request_user_dialog` (`onUserDialog`), `oauth_token_refresh` (`getOAuthToken`), `host_auth_token_refresh` (`getHostAuthToken`), `remote_control_work_secret` (`refreshWorkSecret`), `ui_prompt_*`, `ui_copy`, `ui_read_selection`.

---

## 4. Sessions

| Topic | Behaviour | Evidence |
| --- | --- | --- |
| App session records | The app keeps its own records under `<userData>/claude-code-sessions/` (Code) and `<userData>/local-agent-mode-sessions/` (Cowork), with `archived-sessions.idx` and `session-load-order.idx`. App ids start with `local_` | `zlLu4KiP` @1296470 `Cmt="claude-code-sessions",wmt="local_"…Bd="archived-sessions.idx"`; @1663339 `gv="local-agent-mode-sessions"` |
| CLI transcripts (Code tab, local) | Left where the CLI writes them: `<config dir>/projects/<sanitised cwd>/<cliSessionId>.jsonl`. The app reads and copies them for fork, with the same 200-character sanitising limit | B7Waj9PP @965692 `e=(0,Z.join)(t.m9(),"projects",n)` and the warning "sanitized cwd >200 chars" |
| Resume | `resume: cliSessionId`, or `unarchivedCliSessionId` as a fallback | B7Waj9PP @862603 |
| Rewind | `resume` + `resumeSessionAt:<message uuid>` + `forkSession:true` | `[Rewind] resumeSessionAt=… + forkSession` |
| Fork | The app copies the parent transcript (and subagent transcripts) itself into a new file. It clears inherited Remote Control bridge pointers and worktree bindings, then resumes the copy | B7Waj9PP @959192 `forkSession`, "cleared … inherited Remote Control bridge pointer(s)" |
| Terminal-CLI sessions | `CliSessionDiscovery` lists resumable sessions from the CLI config dir, checks whether a writer is still running (`writerLivenessFor`), and can tail, rename or archive them. `resumeCliSession` adopts one into the Code tab. `enableCliRemoteControl` throws in this build | B7Waj9PP @2833179; `index.chunk-CN58uvT7.js` |
| Worktrees | The app's `GitWorktreeManager` creates `<repo>/.claude/worktrees/<name>` and records them in `<userData>/git-worktrees.json`. A "lazy worktree" mode passes `settings.worktree.baseRef:"head"` and lets Claude enter the worktree on first edit (it needs a newer CLI and warns when the CLI is too old) | `index.chunk-VAL8lozd.js` @75840 `_o=".claude/worktrees"`, @118343; B7Waj9PP @850464 `y&&{worktree:{baseRef:"head"}}` |
| Concurrency | Many sessions at once, each with its own `query()` and process, kept in a `sessions` map. Hidden **prewarm / spare** processes are started ahead of typing (`prewarmLocal`, `spare?.mode==="prewarm"`, `warmSession`) | B7Waj9PP; `DULAfck3` `prewarmLocal` |

---

## 5. Where the CLI runs, and how the app chooses

| Mode | How | Evidence |
| --- | --- | --- |
| Local | Downloaded binary, spawned by the SDK | section 1–2 |
| SSH | `backend.kind==="ssh"`. The app deploys the `claude-ssh` server (pinned manifest, `downloads.claude.ai/claude-ssh-releases`) and the CLI to `~/.claude/remote/` on the host, downloading on the host or uploading from the Mac. It spawns the CLI through a custom `spawnClaudeCodeProcess` over that helper, can reattach to a surviving remote process, and sends `workspaceTrust` | `E_D377Yz` "Deploying Claude Code server to ~/.claude/remote/...", "Uploading Claude Code CLI to remote"; B7Waj9PP @2522367 `[SSH] Using remote spawn function` |
| WSL | `remoteTarget.kind==="wsl"` (Windows) | B7Waj9PP counts: `local` 152, `ssh` 89, `wsl` 4 |
| Cowork VM | Linux VM bundle (`claudevm.bundle`). The CLI sits at `/usr/local/bin/claude`, with folder mounts under `/sessions/<name>/mnt/` | DIoOEPs5 @347730 |
| Cloud | (a) **Teleport / Move to cloud**: snapshots the git state (WIP commit "WIP: uncommitted changes, moved to the cloud"), pushes the branch, creates a cloud session in a chosen environment, and posts a summary (`teleportToCloud(sessionId, environmentId, {skipPush})`). (b) Cloud **side sessions** from `ccd_session.start_session` with `target "cloud"`. (c) Outbound mirroring of a local session to a claude.ai code session through the bundled bridge (`createCodeSession` → `POST /v1/code/sessions`, `attachBridgeSession`) | `index.chunk-SWQ0f_ua.js` `[TeleportToCloud]`; `C3h2QNFO` `runMoveToCloud`; `C5ZSG8hL` `initOutboundOnlyCCRClient` |
| Remote Control / Dispatch (app as worker) | The app registers itself as a Remote Control environment, `registerEnvironment({machineName,directory:"/cowork",metadata:{worker_type:"cowork"}})`, polls `/v1/environments/{id}/work/poll`, and runs dispatched work as local Cowork sessions | `zlLu4KiP` `[sessions-bridge]` |

How the UI chooses (Inferred from the IPC surface): the renderer's start request carries `sshConfig`, `wslConfig` or `remoteTarget`, `useWorktree` and `violinBow`. `LocalSessions.start`, `prewarmLocal`, `teleportToCloud`, `testSSHConnection` and `checkRemoteTargetTrust` are separate IPC methods. The renderer itself (`ion/`) was not traced.

---

## 6. Differences from VS Code extension 2.1.311

| Aspect | VS Code extension 2.1.311 | Claude Desktop 7.37095.0 |
| --- | --- | --- |
| Embedded SDK | 0.3.311 | **0.3.331** (adds `prompt_draft_activity`; init fields `offersBypassSwitchBack`, `keepsBypassHeld`, `settings`, `disallowedTools`) |
| CLI binary | Bundled in the VSIX (2.1.311) | **Downloaded on demand**, pinned 2.1.331, SHA-256 checked, signed auto-update gated on `testedWrapperVersions` |
| Entry call | `bl1({options}).query(prompt)` (warm start) | SDK `query({prompt, options})` (Inferred: through `X9.sdk()` / `sdkFuture()`) |
| `CLAUDE_CODE_ENTRYPOINT` | `claude-vscode` | `claude-desktop` / `claude-desktop-3p` (Code), `local-agent` (Cowork) |
| `settingSources` | always `user,project,local` | `user,project,local`; **`user`** for untrusted or launcher-marked folders; `[]` for probes and side chats; Cowork `["user"]` |
| Trust | none in 311 | The app checks trust itself before start, fork and warm; it sends `workspaceTrust` only to SSH CLIs |
| `extraArgs` | `debug`, `debug-to-stderr`, `enable-auth-status`, `no-chrome`, `replay-user-messages` | `replay-user-messages`, `thinking-display`, `project-config-root`, (`cloud`, stub) |
| Thinking | `{type:"enabled",budgetTokens:31999}` | `{type:"adaptive"}` + `effort` |
| `managedSettings` / `settings` | not passed | both passed (`--managed-settings`, `--settings`) |
| `promptSuggestions` | `void 0` | `true` behind a gate |
| `includePartialMessages` | `!remoteName` | always `true` |
| `toolConfig.askUserQuestion.previewFormat` | `markdown` | `html` behind a gate, else unset |
| Hooks | `PreToolUse` (baseline, save) + `PostToolUse` (diagnostics) on Edit/Write | `PreToolUse` guards only (workspace folders, worktree fence, `SendMessage`, asks) |
| MCP servers | `claude-vscode` (`getDiagnostics`) | many in-process `ccd_*` servers plus terminal, browser, computer-use and scheduled-tasks servers; connectors proxied as SDK servers |
| Dialog kinds | `refusal_fallback_prompt`, `fable_overage_consent_prompt`, `auto_mode_server_fallback` | `refusal_fallback_prompt` (+ `auto_mode_server_fallback`, `send_to_project_remote_control_offer` when gated); **no `fable_overage_consent_prompt`** |
| Env differences | `CLAUDE_CODE_ENABLE_TASKS=0`, `MCP_CONNECTION_NONBLOCKING=true`, `CLAUDE_CODE_EMIT_STARTUP_TIMING=1` | No `ENABLE_TASKS` in the Code tab (Cowork sets `true`). Adds `DISABLE_AUTOUPDATER=1`, `API_TIMEOUT_MS=900000`, `CLAUDE_CODE_HOST_SESSION_ID`, `CLAUDE_CODE_EAGER_FLUSH`, `CLAUDE_CODE_DESKTOP_APP_VERSION`, `CLAUDE_CODE_OAUTH_TOKEN` (app-supplied credential), blanks `ANTHROPIC_API_KEY` |
| Auth | CLI's own login (`claude_authenticate` flow) | The app supplies the OAuth token by env and refreshes it through `getOAuthToken` / `getHostAuthToken` |
| Model change | writes user settings | `setModel` call sites exist (`LocalSessions.setModel`), plus `applyModelByRestart` |
| Fork and rewind | SDK options | The app copies transcripts itself, then uses `resume` + `resumeSessionAt` + `forkSession` |
| Remote | VS Code remote windows | SSH (deployed helper), WSL, Cowork VM, cloud teleport, outbound CCR mirror, Dispatch worker |
| Terminal sessions | IDE lockfile and WebSocket MCP for `claude` in a terminal | Imports and resumes terminal-CLI transcripts. No IDE lockfile or WebSocket server: `CLAUDE_CODE_SSE_PORT` appears only in an env-name list (`zlLu4KiP`), and `x-claude-code-ide-authorization` only in bundled CLI code |

---

## Open questions

1. The exact on-disk paths of Cowork CLI transcripts (inside the VM, or a staged config dir in host-loop mode) were not traced.
2. Which `ccd_*` servers are on by default, and under which gates, needs a runtime capture.
3. Whether `set_permission_mode` is sent right after `initialize` for `auto` starts (Inferred, not proved).
4. The renderer side (`ion/`) of the local, SSH and cloud choice was not read.
5. "Violin bow" (`--cloud`) and "Lanyard" dialogs are stubs in this public build; their dialog kind names are unknown.
6. CLI 2.1.327–2.1.331 are not tracked in this repo. `shell_cwd`, `offersBypassSwitchBack`, `keepsBypassHeld` and `--initialize-fields` should be confirmed when 2.1.331 is analysed.
