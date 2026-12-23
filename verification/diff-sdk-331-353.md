# Protocol surface diff 0.3.331 -> 0.3.353

## sdkMessages (3)
- **changed-shape** `system:api_retry` [additive, stable]: +usage_limit
- **changed-shape** `system:task_notification` [neutral, stable]: +duration_ms; ~reason; +task_type
- **changed-shape** `tool_progress` [additive, stable]: +description

## stdoutWire (3)
- **changed-shape** `system:api_retry` [additive, stable]: +usage_limit
- **changed-shape** `system:task_notification` [neutral, stable]: +duration_ms; ~reason; +task_type
- **changed-shape** `tool_progress` [additive, stable]: +description

## controlRequests (5)
- **changed-shape** `can_use_tool` [additive, stable]: +auto_mode_unchecked; +non_blocking
- **changed-shape** `initialize` [additive, stable]: +askWhenAutoModeCannotCheck; +settings
- **changed-shape** `list_permission_rules` [additive, stable]: +liveReply
- **changed-shape** `rename_session` [neutral, stable]: ~source
- **changed-shape** `update_settings` [neutral, stable]: ~source

## controlResponses (5)
- **changed-shape** `SDKControlGetTaskOutputResponse` [additive, stable]: +task_id
- **changed-shape** `SDKControlGetUsageResponse` [neutral, stable]: ~rate_limits
- **changed-shape** `SDKControlInitializeResponse` [additive, stable]: +resumes_deferred_tool; +settings_applied
- **added** `SDKControlMcpStatusResponse` [additive, stable] (SDKControlMcpStatusResponse: mcpServers)
- **added** `SDKControlSetPermissionModeResponse` [additive, stable] (SDKControlSetPermissionModeResponse: mode)

## tools (21)
- **changed-shape** `ArtifactInput` [additive, stable]: +origin; +search
- **changed-shape** `ArtifactOutput` [additive, stable]
- **changed-shape** `BashInput` [additive, stable]: +allowed_domains
- **changed-shape** `BashOutput` [neutral, stable]: ~gitOperation
- **removed** `ClaudeDesignInput` [breaking, stable]
- **removed** `ClaudeDesignOutput` [breaking, stable]
- **changed-shape** `ExitPlanModeOutput` [additive, stable]: +reportsToCaller
- **changed-shape** `FileReadOutput` [additive, stable]
- **changed-shape** `MonitorInput` [additive, stable]: +allowed_domains
- **changed-shape** `MonitorOutput` [additive, stable]: +endsWithFinalResponse
- **changed-shape** `NotebookEditOutput` [additive, stable]: +old_cell_type
- **changed-shape** `ProjectsOutput` [additive, stable]
- **changed-shape** `ReadMcpResourceDirOutput` [additive, stable]: +leftOut
- **changed-shape** `ReportFindingsInput` [neutral, stable]: ~findings
- **changed-shape** `ReportFindingsOutput` [neutral, stable]: ~findings
- **changed-shape** `ScheduleWakeupOutput` [additive, stable]: +endsTurnWhenAlone
- **removed** `SendFeedbackInput` [breaking, stable]
- **removed** `SendFeedbackOutput` [breaking, stable]
- **changed-shape** `TaskUpdateOutput` [additive, stable]: +openBlockers
- **changed-shape** `ToolInputSchemas` [additive, stable]
- **changed-shape** `ToolOutputSchemas` [additive, stable]

## options (2)
- **added** `askWhenAutoModeCannotCheck` [additive, stable]: `boolean`
- **added** `settingsDelivery` [additive, stable]: `'argv' | 'initialize'`

## queryMethods (1)
- **changed-shape** `setPermissionMode` [neutral, stable]: type: `(mode: PermissionMode): Promise<voi…` -> `(mode: PermissionMode): Promise<SDKControlSetPermissionModeResponse | undefine…`

## settings (7)
- **added** `customHeadersHelper` [additive, stable]: `string`
- **added** `inferenceIdpOidc` [additive, stable]: `{ [k: string]: unknown; }`
- **added** `lockedEffortLevel` [additive, stable]: `'low' | 'medium' | 'high' | 'xhigh'`
- **changed-shape** `modelPricing` [neutral, stable]: type: `…t: number; cacheRead: number; cacheWrite: number…` -> `…t: number; cacheRead: number; cacheWrite5m?: number; cacheWrite1h?: number; cacheWrite?: number; longPrompt?: { input: number; output: number; cacheRead: number; abovePromptTokens: number; cacheWrite5…`
- **changed-shape** `permissions` [neutral, stable]: type: `…ble'; denyInsteadOfPrompting?: boolean; …` -> `…ble'; denyInsteadOfPrompting?: boolean; webFetchAllowRulesSkipAsk?: boolean; …`
- **added** `pluginRedirects` [additive, stable]: `{ [k: string]: string; }`
- **changed-shape** `sandbox` [neutral, stable]: type: `…andboxedCommands?: boolean; network?: { allowedDomains?: string[]; deniedDomains?: string[]; strictAllowlist?: boolean; allowManagedDomainsOnly?: boolean; allow…` -> `…andboxedCommands?: boolean; network?: { covers?: 'commands' | 'everything'; allowedDomains?: string[]; deniedDomains?: string[]; allow?: (string | { domain: string | [ string, ...string[] ]; access?: …`

## exports (29)
- **changed-shape** `BaseHookInput` [neutral, stable]
- **changed-shape** `CanUseTool` [neutral, stable]
- **changed-shape** `HOOK_EVENTS` [neutral, stable]
- **changed-shape** `HookEvent` [neutral, stable]
- **changed-shape** `HookInput` [neutral, stable]
- **added** `InterruptHookInput` [additive, stable]
- **changed-shape** `McpServerProvenance` [neutral, stable]
- **changed-shape** `Options` [neutral, stable]
- **changed-shape** `PermissionDecisionClassification` [neutral, stable]
- **added** `PreSkillShellCommandHookInput` [additive, stable]
- **added** `PreSkillShellCommandHookSpecificOutput` [additive, stable]
- **changed-shape** `Query` [neutral, stable]
- **changed-shape** `ResolveSettingsOptions` [neutral, stable]
- **changed-shape** `ResolvedSettings` [neutral, stable]
- **changed-shape** `RewindFilesResult` [neutral, stable]
- **changed-shape** `SDKAPIRetryMessage` [neutral, stable]
- **changed-shape** `SDKContextUsageCategory` [neutral, stable]
- **changed-shape** `SDKControlGetUsageResponse` [neutral, stable]
- **changed-shape** `SDKControlInitializeResponse` [neutral, stable]
- **added** `SDKControlSetPermissionModeResponse` [additive, stable]
- **changed-shape** `SDKPermissionDenial` [neutral, stable]
- **changed-shape** `SDKStartupFailureReason` [neutral, stable]
- **changed-shape** `SDKTaskNotificationMessage` [neutral, stable]
- **changed-shape** `SDKToolProgressMessage` [neutral, stable]
- **changed-shape** `Settings` [neutral, stable]
- **changed-shape** `SyncHookJSONOutput` [neutral, stable]
- **changed-shape** `TerminalReason` [neutral, stable]
- **changed-shape** `Transport` [neutral, stable]
- **changed-shape** `UserPromptSubmitHookInput` [neutral, stable]

## stringEnums (5)
- **changed-shape** `HOOK_EVENTS` [additive, stable]: +['Interrupt', 'PreSkillShellCommand'] -[]
- **changed-shape** `HookEvent` [additive, stable]: +['Interrupt', 'PreSkillShellCommand'] -[]
- **changed-shape** `PermissionDecisionClassification` [additive, stable]: +['config'] -[]
- **changed-shape** `SDKStartupFailureReason` [additive, stable]: +['consumer_terms_accept_on_web', 'consumer_terms_review_in_terminal', 'org_signin_ended', 'resume_target_not_found'] -[]
- **changed-shape** `TerminalReason` [additive, stable]: +['conversation_ended', 'five_hour_line_reached'] -[]

