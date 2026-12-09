# Protocol surface diff 2.1.326 -> 2.1.332

## cliFlags (5)
- **changed-shape** `--autocompact` [neutral, stable]: descHash: `aa1dece27b…` -> `92002c59ae…`
- **changed-shape** `--effort` [neutral, stable]: descHash: `bb94630413…` -> `2e970639a0…`
- **changed-shape** `--name` [neutral, stable]: descHash: `cf06e3d510…` -> `b71a6a5ca7…`
- **changed-shape** `--restricted` [neutral, stable]: descHash: `8d624f8c7a…` -> `4f39ed3b33…`
- **changed-shape** `--with` [neutral, stable]: descHash: `95cc47a424…` -> `5df29709e0…`

## cliHiddenFlags (5)
- **added** `--hold-repository-while-parked` [additive, observed]: `boolean`
- **added** `--initialize-fields` [additive, observed]: `<names>`
- **added** `--json` [additive, observed]: `boolean`
- **added** `--metadata` [additive, observed]: `<key=value>`
- **added** `--organization-gateway` [additive, observed]: `boolean`

## slashCommands (10)
- **added** `/access` [additive, stable]: `local-jsx`
- **changed-shape** `/clear` [neutral, stable]: descHash: `9143671393…` -> `19ad5dd507…`
- **changed-shape** `/fast` [neutral, stable]: descHash: `8a508f1554…` -> `4bacc6d8cc…`
- **removed** `/loops` [breaking, stable]: `local-jsx`
- **changed-shape** `/status` [neutral, stable]: descHash: `84f6bf6740…` -> `fc30da760f…`
- **changed-shape** `/stickers` [neutral, stable]: descHash: `df66012689…` -> `e3b0c44298…`
- **changed-shape** `/tasks` [neutral, stable]: descHash: `677687fdaa…` -> `1ee9d392bd…`
- **changed-shape** `/teleport` [neutral, stable]: descHash: `e070115012…` -> `44ffd1897a…`
- **changed-shape** `/tui` [neutral, stable]: descHash: `9ad6f5458f…` -> `e4d207ee9a…`
- **changed-shape** `/ultraplan` [neutral, stable]: descHash: `1cd3a26c7a…` -> `fbab3d46db…`

## observedWire (2)
- **changed-shape** `controlRequestsSent` [breaking, observed]: +['prompt_draft_activity'] -['elicitation']
- **changed-shape** `subtypeLiterals` [additive, observed]: +['decide_held_peer_message', 'dictate', 'log_host_events', 'reload_connectors', 'set_peer_delivery', 'shell_cwd', 'task_list_statuses', 'tunnel_dial_failed', 'update_cloud_session', 'update_queued_message'] -[]

## binaryStrings (1)
- **changed-shape** `envVars` [neutral, internal]: +['CLAUDE_CODE_BRIDGE_CHILD_HELD_TO_AUTO', 'CLAUDE_CODE_CCR_AFFINITY_KEY', 'CLAUDE_CODE_CFC_REFUSED', 'CLAUDE_CODE_CHROME_SIDE_PANEL', 'CLAUDE_CODE_COLD_COMPACT2', 'CLAUDE_CODE_COWORK_SHELL_CHECK', 'CLAUDE_CODE_DESKTOP_RESULT_FIRST', 'CLAUDE_CODE_DISABLE_DEFERRED_TOOL_RESUME', 'CLAUDE_CODE_DISABLE_DESKTOP_SHIP', 'CLAUDE_CODE_DISABLE_LAYOUT_CHECK', 'CLAUDE_CODE_DISABLE_POWERSHELL_LIBRARY_LOAD_GUARD', 'CLAUDE_CODE_DISABLE_PROXY_SCHEME_REPAIR', 'CLAUDE_CODE_DISABLE_REDIRECT_CHECK', 'CLAUDE_CODE_DISABLE_REDIRECT_DENY_RECHECK', 'CLAUDE_CODE_DISABLE_RESPONSE_COMPRESSION', 'CLAUDE_CODE_DISABLE_SHELL_HEAD_START', 'CLAUDE_CODE_DISABLE_SHIP', 'CLAUDE_CODE_ELEGANT_MIST', 'CLAUDE_CODE_EXTRA_', 'CLAUDE_CODE_FETCH_PERSONAL_CLOUD_CONFIGURATION', 'CLAUDE_CODE_FULL_SIGN_IN_LINK', 'CLAUDE_CODE_HOST_ALLOW_RESETS_DENIAL_STREAK', 'CLAUDE_CODE_HOST_AUTH_ASK_AT_START', 'CLAUDE_CODE_HOST_CHECKED_FOLDER', 'CLAUDE_CODE_HOST_HYBRID_ORGANIZATION_UUID', 'CLAUDE_CODE_HOST_READS_NO_BASH_EDIT_DIFF', 'CLAUDE_CODE_HOST_SHORT_SCRATCHPAD', 'CLAUDE_CODE_HOST_SHOWS_CONNECTION_NOTICE', 'CLAUDE_CODE_HOST_STARTED_AHEAD', 'CLAUDE_CODE_INDEXED_SALAMANDER', 'CLAUDE_CODE_LAUNCHER_RUNS_API_KEY_HELPER', 'CLAUDE_CODE_LAZY_WORKTREE', 'CLAUDE_CODE_LINKED_SPINDLE', 'CLAUDE_CODE_MCP_SERVE_MACHINE_PLUGINS', 'CLAUDE_CODE_MODEL_NOBODY_CHOSE', 'CLAUDE_CODE_PEPPY_STARLIGHT', 'CLAUDE_CODE_PROJECTS_FEATURE_FLAGS', 'CLAUDE_CODE_QUEUED_NOTIFICATIONS_BY_POLL', 'CLAUDE_CODE_RELAUNCH_BYPASS_SWITCH', 'CLAUDE_CODE_RELAUNCH_SANDBOX_HOLD', 'CLAUDE_CODE_RELAUNCH_SEAT_LAUNCH', 'CLAUDE_CODE_REMOTE_TOOLS_DESKTOP_APP_HOST', 'CLAUDE_CODE_REPORT_REPO_PROVENANCE', 'CLAUDE_CODE_RUNNER_MODEL_SOCKET', 'CLAUDE_CODE_RUNNER_START_NOTES', 'CLAUDE_CODE_SCRATCHPAD_DIR', 'CLAUDE_CODE_SENDS_VIA_SESSION_SERVICE', 'CLAUDE_CODE_SERVED_PATHS', 'CLAUDE_CODE_SERVED_SCHEMA_VERSION', 'CLAUDE_CODE_SHELL_HANDOVER_KEY', 'CLAUDE_CODE_SHELL_HANDOVER_PATH', 'CLAUDE_CODE_SHELL_MCP_SERVERS', 'CLAUDE_CODE_SHINY_FOUNTAIN', 'CLAUDE_CODE_SPARE_DEFER_ALL_MCP', 'CLAUDE_CODE_SPEND_PROJECT', 'CLAUDE_CODE_STARTER_MAY_HOLD_CONNECTOR_FILE', 'CLAUDE_CODE_STOP_ON_UNUSABLE_PROFILE', 'CLAUDE_CODE_THINKING_RESUMPTION', 'CLAUDE_CODE_USER_DELEGATED_SESSION_ROUTINE_SERVER_CHECK_PROVIDERS', 'CLAUDE_CODE_USER_DELEGATED_SESSION_SERVER_CHECK_PROVIDERS', 'CLAUDE_CODE_WATCHED_SLEEP', 'CLAUDE_CODE_WEBFETCH_MCP_TOOL'] -['CLAUDE_CODE_CCR_SKIP_NEEDLESS_STARTUP_READS', 'CLAUDE_CODE_CONSENT_POINTERLESS', 'CLAUDE_CODE_MCP_SERVE_MEMORY_WALKS_DEADLINE_MS', 'CLAUDE_CODE_MOCK_TRIAL', 'CLAUDE_CODE_SPARE_KEEPS_BOOT_SESSION_ID', 'CLAUDE_CODE_TEST_ALLOW_REAL_NETWORK', 'CLAUDE_CODE_TEST_FIXTURES_ROOT', 'CLAUDE_CODE_TEST_FORCE_DENY', 'CLAUDE_CODE_TEST_NO_GIT_BASH', 'CLAUDE_CODE_TEST_NO_PWSH', 'CLAUDE_CODE_ULTRAREVIEW_PREFLIGHT_FIXTURE', 'CLAUDE_CODE_ULTRAREVIEW_QUOTA_FIXTURE']

