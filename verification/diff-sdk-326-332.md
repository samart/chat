# Protocol surface diff 0.3.326 -> 0.3.332

## controlRequests (1)
- **changed-shape** `mcp_call` [additive, stable]: +soft_error_result

## controlResponses (1)
- **added** `SDKControlSetPermissionModeResponse` [additive, stable] (SDKControlSetPermissionModeResponse: mode)

## tools (5)
- **changed-shape** `ArtifactOutput` [additive, stable]
- **changed-shape** `CronCreateOutput` [additive, stable]: +maxAgeMs; +otherOneShots
- **changed-shape** `MonitorOutput` [additive, stable]: +keptInSandboxByCheck
- **changed-shape** `ReportFindingsInput` [neutral, stable]: ~findings
- **changed-shape** `ReportFindingsOutput` [neutral, stable]: ~findings

## queryMethods (1)
- **changed-shape** `setPermissionMode` [neutral, stable]: type: `(mode: PermissionMode): Promise<voi…` -> `(mode: PermissionMode): Promise<SDKControlSetPermissionModeResponse | undefine…`

## settings (5)
- **added** `allowNestedModelAccessUnderForceLogin` [additive, stable]: `boolean`
- **added** `desktopMcpServersListScope` [additive, stable]: `string`
- **added** `downloadsMirrorUrl` [additive, stable]: `string`
- **changed-shape** `hooks` [neutral, stable]: type: `…nown; }; if?: string; timeout?: number; …` -> `…nown; }; if?: string; timeout?: number; onFailure?: 'continue' | 'block'; …`
- **changed-shape** `permissions` [neutral, stable]: type: `…; workingDirectoriesAsGiven?: string[]; …` -> `…; workingDirectoriesAsGiven?: string[]; workingDirectoriesExclude?: string[]; …`

## exports (13)
- **changed-shape** `HOOK_EVENTS` [neutral, stable]
- **changed-shape** `HookEvent` [neutral, stable]
- **changed-shape** `HookInput` [neutral, stable]
- **added** `PreSkillShellCommandHookInput` [additive, stable]
- **added** `PreSkillShellCommandHookSpecificOutput` [additive, stable]
- **changed-shape** `Query` [neutral, stable]
- **changed-shape** `ResolveSettingsOptions` [neutral, stable]
- **changed-shape** `ResolvedSettings` [neutral, stable]
- **added** `SDKControlSetPermissionModeResponse` [additive, stable]
- **changed-shape** `SDKMessageOrigin` [neutral, stable]
- **changed-shape** `SDKStartupFailureReason` [neutral, stable]
- **changed-shape** `Settings` [neutral, stable]
- **changed-shape** `SyncHookJSONOutput` [neutral, stable]

## stringEnums (3)
- **changed-shape** `HOOK_EVENTS` [additive, stable]: +['PreSkillShellCommand'] -[]
- **changed-shape** `HookEvent` [additive, stable]: +['PreSkillShellCommand'] -[]
- **changed-shape** `SDKStartupFailureReason` [additive, stable]: +['initialize_fields_not_delivered', 'sideload_flags_disabled'] -[]

