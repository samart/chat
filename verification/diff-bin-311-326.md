# Protocol surface diff 2.1.311 -> 2.1.326

## cliFlags (34)
- **changed-shape** `--add-dir` [neutral, stable]: descHash: `7eafefb67f…` -> `63ecb1ba6c…`
- **changed-shape** `--append-system-prompt` [neutral, stable]: descHash: `53091b8a98…` -> `60b10c97ab…`
- **changed-shape** `--brief` [neutral, stable]: descHash: `0226dd0aa8…` -> `da54571d3e…`
- **changed-shape** `--chrome` [neutral, stable]: descHash: `026303a38…` -> `12c2fac26…`
- **added** `--discard` [additive, stable]: `boolean`
- **changed-shape** `--effort` [neutral, stable]: descHash: `6636fba424…` -> `bb94630413…`
- **changed-shape** `--email` [neutral, stable]: descHash: `2c35132263…` -> `cc0af1a5a4…`
- **added** `--event` [additive, stable]: `<event>`
- **changed-shape** `--fallback-model` [neutral, stable]: descHash: `47b1dd7d41…` -> `c125c2a92e…`
- **changed-shape** `--file` [neutral, stable]: descHash: `26f4f61397…` -> `e9c9b58f01…`
- **changed-shape** `--force` [neutral, stable]: descHash: `15dd235821…` -> `10d0e02737…`
- **changed-shape** `--from-pr` [neutral, stable]: descHash: `a917f3c63…` -> `eea114f47…`
- **changed-shape** `--header` [neutral, stable]: descHash: `89698b2a4…` -> `47adc0a5a…`
- **changed-shape** `--interactive` [neutral, stable]: descHash: `9aaa474c58…` -> `1277c24d10…`
- **changed-shape** `--keep-temp` [neutral, stable]: descHash: `9fb2de3757…` -> `0bcc0d67a9…`
- **changed-shape** `--model` [neutral, stable]: descHash: `ede5567e6b…` -> `cb904b96ca…`
- **changed-shape** `--no-browser` [neutral, stable]: descHash: `64c1fd2c09…` -> `a3aa201a0b…`
- **changed-shape** `--no-chrome` [neutral, stable]: descHash: `c3ba67a0cc…` -> `b6cec1e8b6…`
- **changed-shape** `--no-post` [neutral, stable]: descHash: `18c39485ed…` -> `ee59514344…`
- **changed-shape** `--no-session-persistence` [neutral, stable]: descHash: `8408abe4dd…` -> `a180b31bdb…`
- **added** `--path` [additive, stable]: `<absolute>`
- **changed-shape** `--port` [neutral, stable]: descHash: `0417c187df…` -> `e3c0af9a7c…`
- **changed-shape** `--prompt-suggestions` [neutral, stable]: descHash: `e0a2449494…` -> `de19f07bac…`
- **removed** `--registry` [breaking, stable]: `<url>`
- **changed-shape** `--resume` [neutral, stable]: descHash: `0197671c5b…` -> `ed7b96895a…`
- **changed-shape** `--settings` [neutral, stable]: descHash: `d97cde6cb0…` -> `461825a3f8…`
- **changed-shape** `--sso` [neutral, stable]: descHash: `630384b986…` -> `a1499859a0…`
- **changed-shape** `--text` [neutral, stable]: descHash: `4c3c06e846…` -> `d73dbc9ebb…`
- **changed-shape** `--tools` [neutral, stable]: descHash: `a3ce401af8…` -> `ba8632e1b6…`
- **changed-shape** `--transport` [neutral, stable]: descHash: `a310544e79…` -> `8c0d5e7d2b…`
- **added** `--trusted-folder` [additive, stable]: `<absolute>`
- **changed-shape** `--verbose` [neutral, stable]: descHash: `b4e77cd9ef…` -> `7fb4830faa…`
- **changed-shape** `--with` [neutral, stable]: descHash: `ef46d5e81a…` -> `95cc47a424…`
- **changed-shape** `--worktree` [neutral, stable]: descHash: `d0d4c90980…` -> `1e9a10d013…`

## cliHiddenFlags (14)
- **changed-shape** `--advisor` [neutral, observed]: descHash: `be0c637861…` -> `d8b14209fa…`
- **changed-shape** `--attach-serve` [neutral, observed]: descHash: `7ca306fa69…` -> `0e24bcf7e6…`
- **changed-shape** `--await-initialize` [neutral, observed]: descHash: `44bb06a54c…` -> `73191c3443…`
- **added** `--gateway-json` [additive, observed]: `boolean`
- **added** `--lead-verify-key` [additive, observed]: `<time.key>`
- **added** `--managed-settings-in-initialize` [additive, observed]: `boolean`
- **changed-shape** `--max-turns` [neutral, observed]: descHash: `b0bd628565…` -> `564b9f3fb3…`
- **changed-shape** `--on-branch` [neutral, observed]: descHash: `47fedbfe93…` -> `8561eb430f…`
- **changed-shape** `--plugin-dir-no-mcp` [neutral, observed]: descHash: `cd4c96dc95…` -> `7b2d51a1da…`
- **changed-shape** `--ref` [neutral, observed]: descHash: `112e84608c…` -> `641a9093f3…`
- **changed-shape** `--rewind-files` [neutral, observed]: descHash: `64ce8f2004…` -> `d80b094c50…`
- **added** `--session-began-as-copy` [additive, observed]: `<value>`
- **changed-shape** `--teammate-mode` [neutral, observed]: descHash: `b434993084…` -> `97b7840d05…`
- **added** `--web` [additive, observed]: `boolean`

## slashCommands (18)
- **changed-shape** `/add-dir` [neutral, stable]: descHash: `7dbf7bc429…` -> `b2c451349d…`
- **changed-shape** `/btw` [neutral, stable]: descHash: `bd152ca515…` -> `dea14e5f78…`
- **changed-shape** `/copy` [neutral, stable]: descHash: `9dfc65038e…` -> `2d53ea805b…`
- **changed-shape** `/effort` [neutral, stable]: descHash: `a727becb52…` -> `b1e5d1d141…`
- **changed-shape** `/export` [neutral, stable]: descHash: `7140c5a3ce…` -> `ea5b28f5c8…`
- **changed-shape** `/fast` [neutral, stable]: descHash: `c12c404f18…` -> `8a508f1554…`
- **changed-shape** `/fork` [neutral, stable]: descHash: `8ebf0b2c34…` -> `78ea302ccc…`
- **changed-shape** `/plan` [neutral, stable]: descHash: `ed8e91ab09…` -> `9c8ff4554a…`
- **changed-shape** `/powerup` [neutral, stable]: descHash: `fb74dd691c…` -> `4078f7d469…`
- **added** `/project` [additive, stable]: `local`
- **changed-shape** `/resume` [neutral, stable]: descHash: `165020b969…` -> `9c77772042…`
- **changed-shape** `/setup-bedrock` [neutral, stable]: descHash: `b0a33cf53f…` -> `f20d420b7b…`
- **changed-shape** `/setup-vertex` [neutral, stable]: descHash: `53ad32492a…` -> `34ef85f573…`
- **changed-shape** `/status` [neutral, stable]: descHash: `cde6b3b9b…` -> `84f6bf674…`
- **changed-shape** `/stickers` [neutral, stable]: descHash: `b244d0bd27…` -> `df66012689…`
- **changed-shape** `/ultraplan` [neutral, stable]: descHash: `55bd276e95…` -> `1cd3a26c7a…`
- **changed-shape** `/upgrade` [neutral, stable]: descHash: `7d8adc4a11…` -> `a43e1dc25d…`
- **added** `/use-case` [additive, stable]: `local-jsx`

## observedWire (2)
- **changed-shape** `subtypeLiterals` [additive, observed]: +['late_allow_not_run', 'placed', 'prompt_draft_activity', 'session_writes_lost', 'set_has_subscribers', 'set_message_waiting', 'start_folder', 'start_shell_task', 'ui_notify', 'ui_notify_cancel', 'ui_placed', 'voice_call_talk'] -[]
- **changed-shape** `typeLiterals` [additive, observed]: +['control_closed'] -[]

## binaryStrings (1)
- **changed-shape** `envVars` [neutral, internal]: +['ANTHROPIC_FOUNDRY_', 'CLAUDE_CODE_ARTIFACT_LIVE_WATCH', 'CLAUDE_CODE_AUTOMOUNT_ROOTS', 'CLAUDE_CODE_AUTO_MODE_FULL_CONTEXT', 'CLAUDE_CODE_AUTO_MODE_GIT_STATUSJ', 'CLAUDE_CODE_AUTO_MODE_THREAD_ASK_OWN_WORK', 'CLAUDE_CODE_BRIDGE_CHILD_CLI_ENTRYPOINT', 'CLAUDE_CODE_BRIDGE_CHILD_START_DIR', 'CLAUDE_CODE_BRIDGE_SETTINGS_BINDING', 'CLAUDE_CODE_CCR_LONG_POLL', 'CLAUDE_CODE_CCR_ONE_PLUGIN_LOAD_PER_RELOAD', 'CLAUDE_CODE_CCR_REQUESTS_BY_FETCH', 'CLAUDE_CODE_CCR_SKIP_HYDRATE_ON_CURRENT_TIP', 'CLAUDE_CODE_CCR_SKIP_NEEDLESS_STARTUP_READS', 'CLAUDE_CODE_CCR_SLOW_SKILLS_WATCH', 'CLAUDE_CODE_CHILD_NOTES_DIR', 'CLAUDE_CODE_CLIENT_', 'CLAUDE_CODE_CONFIG_LOCK_WAIT_MS', 'CLAUDE_CODE_COWORK_PLUGIN_SKILL', 'CLAUDE_CODE_CRYPTIC_HORIZON', 'CLAUDE_CODE_DEEP_TWILIGHT', 'CLAUDE_CODE_DESKTOP_MESSAGE_CARD', 'CLAUDE_CODE_DESKTOP_MODE_FROM_RECORD', 'CLAUDE_CODE_DESKTOP_PLUGIN_INSTALL_FRAMES', 'CLAUDE_CODE_DESKTOP_WORKFLOW_LIMIT_WAIT', 'CLAUDE_CODE_DISABLE_AGENT_PROGRESS_SUMMARIES', 'CLAUDE_CODE_DISABLE_EARLY_KEY_GUARD', 'CLAUDE_CODE_DISABLE_EXPORTED_VARIABLE_PROMPT', 'CLAUDE_CODE_DISABLE_FEATURE_FLAGS', 'CLAUDE_CODE_DISABLE_HELD_MESSAGE_RECOGNITION', 'CLAUDE_CODE_DISABLE_HTTPS_AGENT_KEEPING', 'CLAUDE_CODE_DISABLE_LOOPED_CROSS_CERT_DROP', 'CLAUDE_CODE_DISABLE_MCP_INDEX_ROOM_COUNT', 'CLAUDE_CODE_DISABLE_MCP_TASKS', 'CLAUDE_CODE_DISABLE_NESTED_SESSION_ID', 'CLAUDE_CODE_DISABLE_POOLED_CONNECTION_IDLE_LIMIT', 'CLAUDE_CODE_DISABLE_POWERSHELL_ALIAS_SHADOW_CHECK', 'CLAUDE_CODE_DISABLE_RESPONSE_COMPARISON', 'CLAUDE_CODE_DISABLE_RESUME_LOAD_GOODBYE_SKIP', 'CLAUDE_CODE_DISABLE_SELF_NAMED_CERT_DROP', 'CLAUDE_CODE_DISABLE_STOP_OF_HELD_MESSAGES', 'CLAUDE_CODE_DISABLE_SUBAGENT_HANDBACK', 'CLAUDE_CODE_DISABLE_TRANSCRIPT_READ_AHEAD', 'CLAUDE_CODE_DISABLE_ULTRATHINK', 'CLAUDE_CODE_DROP_UNAVAILABLE_DEFERRED_TOOL', 'CLAUDE_CODE_ENABLE_WRAP_UP', 'CLAUDE_CODE_END_', 'CLAUDE_CODE_EXPERIMENTAL_CODE_MODE', 'CLAUDE_CODE_EXPERIMENTAL_CODE_MODE_RESTART', 'CLAUDE_CODE_EXPERIMENTAL_CODE_MODE_RESTARTED_FROM', 'CLAUDE_CODE_FEATURE_FLAGS_KICK_FROM_INIT', 'CLAUDE_CODE_FEATURE_FLAGS_KICK_ON_WARM_CACHE', 'CLAUDE_CODE_FEATURE_FLAGS_REFRESH_INTERVAL_MS', 'CLAUDE_CODE_FIRST_CALL_THINKING_TITLES', 'CLAUDE_CODE_FIZZY_GROVE', 'CLAUDE_CODE_GIT_CHECK_ONLY_IN_REPOSITORY', 'CLAUDE_CODE_HOOK_HEARTBEAT_INTERVAL_MS', 'CLAUDE_CODE_HOST_ARTIFACT_TYPE_COMMANDS', 'CLAUDE_CODE_HOST_GUARDS_ARTIFACTS_MCP', 'CLAUDE_CODE_HOST_OWNED_CONFIG_DIR', 'CLAUDE_CODE_HOST_OWNED_SPAWN_ENV', 'CLAUDE_CODE_HOST_SHORT_TEMP_DIRS', 'CLAUDE_CODE_I_ACCEPT_CROSS_ORG_DATA_RISK', 'CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS', 'CLAUDE_CODE_MAIN_REPLY_HOLD_MS', 'CLAUDE_CODE_MCP_APPS_NO_TOOL_ROUTE', 'CLAUDE_CODE_MCP_NO_REDIAL_AFTER_POLICY_REFUSAL', 'CLAUDE_CODE_MCP_PREWAIT_SERVERS_MS_BY_NAME', 'CLAUDE_CODE_MCP_SERVE_GARBAGE_COLLECTIONS', 'CLAUDE_CODE_MCP_SERVE_MEMORY_WALKS_DEADLINE_MS', 'CLAUDE_CODE_MCP_SERVE_TUNNEL_BINARY_FRAMES', 'CLAUDE_CODE_MCP_SKIP_UNCHANGED_RELIST', 'CLAUDE_CODE_MEMORY_CONTEXT_NO_WAIT', 'CLAUDE_CODE_NATIVE_APP_BUNDLE', 'CLAUDE_CODE_NEW_RENDERER', 'CLAUDE_CODE_NORMALIZE_PREFIX_CACHE', 'CLAUDE_CODE_NORMALIZE_PREFIX_CACHE_VERIFY', 'CLAUDE_CODE_NOTIFICATIONS_HOST', 'CLAUDE_CODE_OFF_PERSONS_MACHINE', 'CLAUDE_CODE_OVERLOADED_RETRY_MAX_WAIT_MS', 'CLAUDE_CODE_PERSONAL_HOOKS_OFF', 'CLAUDE_CODE_PLAIN_DELTA_DIRECT_WRITE', 'CLAUDE_CODE_PLAIN_DELTA_TAKE_AT_SOURCE', 'CLAUDE_CODE_PLUGIN_MCPB_DIR', 'CLAUDE_CODE_PLUGIN_REMOTE_MCP_REACHABLE_HOSTS_HINT', 'CLAUDE_CODE_PROGRAM_USE_CASE_ID', 'CLAUDE_CODE_PROGRAM_USE_CASE_STAMPED', 'CLAUDE_CODE_PROJECT_DOC_LOOK_TIMEOUT_MS', 'CLAUDE_CODE_RELAUNCH_RESUME_HINT_FLAGS', 'CLAUDE_CODE_REMOTE_STALL_CHECK_INTERVAL_MS', 'CLAUDE_CODE_REMOTE_TOOLS_HOST_IDLE_RELEASE_MINUTES', 'CLAUDE_CODE_REPLY_GATE_POLICY', 'CLAUDE_CODE_REQUIRED_PLUGINS_HOLD', 'CLAUDE_CODE_RESUME_CACHE_WARM', 'CLAUDE_CODE_RESUME_HINT_COMMAND', 'CLAUDE_CODE_SDK_MCP_TOOL_IDLE_TIMEOUT', 'CLAUDE_CODE_SESSION_BEGAN_AS_COPY', 'CLAUDE_CODE_SESSION_CREATED_AT_MS', 'CLAUDE_CODE_SHOWN_PLUGINS_DIR', 'CLAUDE_CODE_SHOW_HIDDEN_CHARACTERS', 'CLAUDE_CODE_SORTED_OTTER', 'CLAUDE_CODE_SPARE_KEEPS_BOOT_SESSION_ID', 'CLAUDE_CODE_STREAM_EVENT_HOLD_MS', 'CLAUDE_CODE_STREAM_EVENT_MAX_LINE_BYTES', 'CLAUDE_CODE_STREAM_EVENT_NO_SUBSCRIBER_HOLD_MS', 'CLAUDE_CODE_STREAM_TIMER_SLACK_MS', 'CLAUDE_CODE_SUBAGENT_EFFORT', 'CLAUDE_CODE_SYSTEM_PROMPT_FEATURE_FLAG', 'CLAUDE_CODE_TELEPORT_MOVE', 'CLAUDE_CODE_THREAD_CPU_ONE_IN', 'CLAUDE_CODE_TOOL_PICTURE_SERVERS', 'CLAUDE_CODE_TRANSCRIPT_TAIL_LOAD', 'CLAUDE_CODE_TUI_ASKED', 'CLAUDE_CODE_ULTRAREVIEW_LAUNCH_RECORD', 'CLAUDE_CODE_ULTRAREVIEW_PR_AS_MERGED', 'CLAUDE_CODE_ULTRAREVIEW_REVIEW_MD_FILE', 'CLAUDE_CODE_UPFRONT_TOOLS', 'CLAUDE_CODE_USER_DELEGATED_SESSION', 'CLAUDE_CODE_USER_DELEGATED_SESSION_ALLOWED_CHECK_MODELS', 'CLAUDE_CODE_USER_DELEGATED_SESSION_ALLOWED_PROVIDERS', 'CLAUDE_CODE_USER_DELEGATED_SESSION_ANY_CHECK_MODEL', 'CLAUDE_CODE_USER_DELEGATED_SESSION_DIRECT_API', 'CLAUDE_CODE_WITHHOLD_PRODUCT_EVENTS', 'CLAUDE_CODE_YOU_SHOULD_KNOW_AUTO_SEND'] -['CLAUDE_CODE_ARTIFACT_MCP6', 'CLAUDE_CODE_AUTO_MODE_REMOTE_BROWSERO', 'CLAUDE_CODE_DECSTBM', 'CLAUDE_CODE_DISPATCH_V2SD', 'CLAUDE_CODE_GB_REFRESH_INTERVAL_MS', 'CLAUDE_CODE_LAZY_ENV_GETTERS', 'CLAUDE_CODE_MCP_HANDED_LISTINGS', 'CLAUDE_CODE_MEMORY_API_TOKEN4']

