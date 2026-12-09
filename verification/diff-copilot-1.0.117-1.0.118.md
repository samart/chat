# Protocol surface diff 1.0.117 -> 1.0.118

## cliFlags (11)
- **changed-shape** `--auto-tier` [neutral, stable]: hash: `d48e7a234ebe…` -> `ce29c24f939a…`; type: `unknown…` -> `<preference>…`
- **removed** `--credits` [breaking, observed]: `unknown`
- **removed** `--head` [breaking, observed]: `<movenoopdiskshowspec>`
- **added** `--managed-server` [additive, observed]: `unknown`
- **changed-shape** `--max-ai-credits` [neutral, stable]: hash: `9f6250fb6ef7…` -> `11cde2e51a3c…`; type: `unknown…` -> `<credits>…`
- **changed-shape** `--max-autopilot-continues` [neutral, stable]: hash: `9f6250fb6ef7…` -> `51ed5a140769…`; type: `unknown…` -> `<count>…`
- **removed** `--on-conflict` [breaking, observed]: `unknown`
- **changed-shape** `--session-id` [neutral, observed]: hash: `143903900861…` -> `d6cc72a90168…`; type: `unknown…` -> `<id>…`
- **changed-shape** `--session-idle-timeout` [neutral, observed]: hash: `41d9add3cde0…` -> `3824a0524a5a…`; type: `unknown…` -> `<seconds>…`
- **added** `--ui-server` [additive, observed]: `unknown`
- **added** `--working-directory` [additive, observed]: `unknown`

## configKeys (1)
- **added** `timelineExpansion` [additive, stable]: `setting`

## envVars (11)
- **removed** `COPILOT_AHP_HOST_SETTLE_MS` [neutral, internal]: `env`
- **added** `COPILOT_ALLOW_PROCESS_SPAWN` [additive, observed]: `env`
- **removed** `COPILOT_EDITORVISUALEDITOR` [neutral, internal]: `env`
- **added** `COPILOT_EDITORVISUALEDITORSHELL` [neutral, internal]: `env`
- **removed** `COPILOT_ENABLE_BUILTIN_GITHUB_MCP` [breaking, observed]: `env`
- **removed** `COPILOT_LARGE_OUTPUT_THRESHOLD_BYTES` [neutral, internal]: `env`
- **added** `COPILOT_LOG_LEVEL` [neutral, internal]: `env`
- **added** `COPILOT_MODEL_FAMILY` [additive, observed]: `env`
- **changed-shape** `COPILOT_SUBCONSCIOUS` [additive, observed]: @sources +['native'] -[]
- **added** `COPILOT_TEST_FOOTER_MODE_READ_FAILURE_FILE` [additive, observed]: `env`
- **removed** `GITHUB_TELEMETRY_EVENT` [breaking, observed]: `env`

## helpTopics (4)
- **changed-shape** `config` [neutral, stable]: @contentHash: `a1eb0f2d19…` -> `96e719c62c…`
- **changed-shape** `environment` [neutral, stable]: @contentHash: `45f77c16d2…` -> `2514b9ddda…`
- **changed-shape** `sandbox` [neutral, stable]: @contentHash: `8ba4a4e274…` -> `7b3e8095ab…`
- **changed-shape** `timeline` [neutral, stable]: @contentHash: `b6da42ac56…` -> `08bd8cbfe7…`

## nativeToolSchemas (18)
- **added** `Blocks` [neutral, internal] (limit, pattern)
- **changed-shape** `Finding files` [neutral, internal]: @descHash: `de88547ff…` -> `72889d68e…`; @mentions: `['content', 'count', 'files_with_matches', 'output_mode']…` -> `None…`
- **added** `GitHub Code Search #2` [neutral, internal] (limit, query)
- **added** `Invoking canvas action` [neutral, internal] (actionName, input, instanceId)
- **added** `Invoking canvas action #2` [neutral, internal] (actionName, input, instanceId)
- **added** `Searching files` [neutral, internal] (-A, -B, -C, -i, -n, glob, head_limit, multiline, output_mode, paths, pattern, type)
- **added** `Versionfewer elements in array` [neutral, internal] (paths, pattern)
- **changed-shape** `params(-A,-B,-C,-i,-n,glob,head_limit,multiline,output_mode,paths,pattern,type)` [neutral, internal]: @descHash: `8b1785e1db…` -> `ac84b0c675…`; @mentions: `None…` -> `['edit']…`
- **added** `params(-A,-B,-C,-i,-n,glob,head_limit,multiline,output_mode,paths,pattern,type) #2` [neutral, internal] (-A, -B, -C, -i, -n, glob, head_limit, multiline, output_mode, paths, pattern, type)
- **removed** `params(actionName,input,instanceId)` [neutral, internal]
- **added** `params(canvasId,extensionId) #3` [neutral, internal] (canvasId, extensionId)
- **added** `params(canvasId,extensionId) #4` [neutral, internal] (canvasId, extensionId)
- **added** `params(canvasId,extensionId,input,instanceId) #3` [neutral, internal] (canvasId, extensionId, input, instanceId)
- **added** `params(limit,query) #2` [neutral, internal] (limit, query)
- **added** `params(max_length,raw,start_index,url)` [neutral, internal] (max_length, raw, start_index, url)
- **changed-shape** `params(message,requestedSchema)` [neutral, internal]: @descHash: `15947cfa89…` -> `e8f761b5b2…`; @mentions: `['edit']…` -> `None…`
- **changed-shape** `params(name)` [neutral, internal]: @descHash: `07518fcc49…` -> `63e213c363…`; @mentions: `None…` -> `['run_program']…`
- **added** `params(server,skill,uri) #2` [neutral, internal] (server, skill, uri)

## package (3)
- **changed-shape** `buildMetadata` [neutral, stable]: @value: `{'gitCommit': '8d28cbed…` -> `{'gitCommit': '24482e5a…`
- **changed-shape** `optionalDependencies` [neutral, stable]: @value: `{'@github/copilot-darwin-arm64': '1.0.117', '@github/copilot-darwin-x64': '1.0.117', '@github/copilot-linux-arm64': '1.0.117', '@github/copilot-linux-x64': '1.0…` -> `{'@github/copilot-darwin-arm64': '1.0.118', '@github/copilot-darwin-x64': '1.0.118', '@github/copilot-linux-arm64': '1.0.118', '@github/copilot-linux-x64': '1.0.118', '@github/copilot-linuxmusl-arm64'…`
- **changed-shape** `version` [neutral, stable]: @value: `1.0.117…` -> `1.0.118…`

## rpcMethods (28)
- **added** `agents.loadFilePrompt` [neutral, internal] (AgentsLoadFilePromptRequest: path)
- **added** `host.callbacks.registerApplication` [neutral, internal] (HostApplicationCallbacksRegisterRequest: )
- **added** `host.configureSessionDefaults` [neutral, internal] (RuntimeHostConfiguration: additionalMcpServers, additionalPlugins, allowAllMcpServerInstructions, applicationTelemetry, builtinPlugins, builtinSkillsDirectory, bundledExtensionSdkPath, claimSessionOnResume, configDirectory, connectorFlagEnvironment, connectorsHostConfigPreference, connectorsHostOverride, contextManagementToolsConfigPreference, contextManagementToolsSubagentsConfigPreference, eventsLogDirectory, eventsLogIncludesSubagents, expAudience, experimentalFeatureFlags, extensionSdkPath, featureFlagConfiguration, featureFlags, integrationId, managedMcpExpOverride, managedMcpHostOverride, mcpAppsRequestEnabled, modelFamily, nonExperimentalFeatureFlags, persistUnnamedSessions, rejectResumeOfSessionInUse, requireManagedSettings, sessionCapabilities, sessionLifecycleMode, workingDirectory)
- **added** `host.configureTelemetry` [neutral, internal] (HostTelemetryConfiguration: )
- **added** `host.prepareMcpGithubAuth` [neutral, internal] (HostPrepareMcpGithubAuthRequest: )
- **added** `host.releaseSessionRetention` [neutral, internal] (HostReleaseSessionRetentionRequest: )
- **added** `host.retainSession` [neutral, internal] (HostRetainSessionRequest: )
- **added** `host.setForegroundSession` [neutral, internal] (HostSetForegroundSessionRequest: )
- **changed-shape** `host.transports.start` [additive, experimental]: +bootstrap
- **added** `runtimeHost.extensionHostStateChanged` [neutral, internal] (HostRetainSessionRequest: )
- **added** `runtimeHost.mcpOauthAuthorizationUrl` [neutral, internal] (HostMcpOauthAuthorizationUrlRequest: )
- **added** `runtimeHost.mcpOauthFlowStatus` [neutral, internal] (HostMcpOauthFlowStatusRequest: )
- **added** `runtimeHost.mcpOauthStoreRead` [neutral, internal] (HostMcpOauthStoreRequest: )
- **added** `runtimeHost.mcpOauthStoreWrite` [neutral, internal] (HostMcpOauthStoreRequest: )
- **added** `runtimeHost.memorySnapshot` [neutral, internal] (HostMemorySnapshotRequest: )
- **added** `runtimeHost.prepareShutdown` [neutral, internal] (HostEmptyResult: )
- **added** `runtimeHost.sessionCleanup` [neutral, internal] (HostSessionCleanupRequest: )
- **added** `runtimeHost.sessionClosed` [neutral, internal] (HostSessionClosedRequest: )
- **added** `session.agent.fetchRemotePrompt` [neutral, internal] (agentName, repoName, repoOwner, sessionId)
- **added** `session.eventLog.resolveBinaryReferences` [neutral, internal] (data, eventType, sessionId)
- **added** `session.extensions.configure` [neutral, internal] (blockedEnv, disabledIds, disabledIdsFromSettings, exposeManagementTools, homeDirectory, includeSources, initialStartupToken, launchProcesses, managementToolsEnabled, projectRoot, retainProcessesIfUnchanged, sdkPath, sessionId, sessionStatePath, settingsPath, workingDirectory)
- **added** `session.extensions.getHostState` [neutral, internal] (sessionId)
- **added** `session.extensions.setManagementTools` [neutral, internal] (enabled, sessionId)
- **added** `session.extensions.shutdown` [neutral, internal] (sessionId)
- **added** `session.gitHubAuth.resolveCurrentState` [neutral, internal] (sessionId, timeoutMs)
- **added** `session.model.resolveDefault` [neutral, internal] (attachId, autoAvailable, cliModel, gptDefaultEnabled, isStaff, models, sessionId, settingsContext)
- **added** `session.remote.getFrontendUrl` [additive, experimental] ()
- **changed-shape** `user.settings.diagnoseProblems` [neutral, internal]: +allowHttpAuthHooks; +allowLocalhostHooks

## schemaEnums (2)
- **changed-shape** `api/GitHubSecretGistUseCase` [neutral, internal]: @values +['"debug"'] -[]
- **added** `api/HostSessionCleanupRenderingFailureKind` [neutral, internal]

## schemaTypes (59)
- **added** `api/AgentFetchRemotePromptRequest` [additive, experimental] (agentName, repoName, repoOwner)
- **added** `api/AgentFetchRemotePromptResult` [additive, experimental] (prompt)
- **added** `api/AgentsLoadFilePromptRequest` [additive, stable] (path)
- **added** `api/AgentsLoadFilePromptResult` [additive, stable] (prompt)
- **added** `api/EventLogResolveBinaryReferencesRequest` [additive, experimental] (data, eventType)
- **added** `api/EventLogResolveBinaryReferencesResult` [additive, experimental] (data)
- **changed-shape** `api/ExtensionSources` [additive, experimental]: +session
- **added** `api/ExtensionsConfigureRequest` [neutral, internal] (blockedEnv, disabledIds, disabledIdsFromSettings, exposeManagementTools, homeDirectory, includeSources, initialStartupToken, launchProcesses, managementToolsEnabled, projectRoot, retainProcessesIfUnchanged, sdkPath, sessionStatePath, settingsPath, workingDirectory)
- **added** `api/ExtensionsHostState` [neutral, internal] (configDir, initialStartupPending, userOptedOut)
- **added** `api/ExtensionsSetManagementToolsRequest` [neutral, internal] (enabled)
- **changed-shape** `api/GlobalStateLoadResult` [neutral, internal]: +feedbackNudgeLastShownAt
- **added** `api/HostApplicationCallbacksRegisterRequest` [neutral, internal] (cliDocumentationHelp, extensionHostStateChanged, mcpOauth, memorySnapshots, sessionDisposal, shutdown)
- **added** `api/HostJsonRpcBootstrapOptions` [neutral, internal] (managedSession, newSessionId, providerContextId, remote, remoteExport, remoteSessions, resume, syncSession)
- **added** `api/HostManagedSessionOptions` [neutral, internal] (agent, allowAll, allowAllPaths, allowAllTools, allowAllUrls, copilotHome, homeDirectory, limits, model, name, startedAt, version, workingDirectory)
- **added** `api/HostMcpOauthAuthorizationUrlRequest` [neutral, internal] (authorizationUrl, flowId, sessionId)
- **added** `api/HostMcpOauthFlowStatusRequest` [neutral, internal] (flowId, message, payloadJson, sessionId, status)
- **added** `api/HostMcpOauthStoreRequest` [neutral, internal] (args, method, sessionId, storeId)
- **added** `api/HostMcpOauthStoreResult` [neutral, internal] (error, ok, value)
- **added** `api/HostMemorySnapshotRequest` [neutral, internal] (captureFullMemory)
- **added** `api/HostMemorySnapshotResult` [neutral, internal] (snapshot)
- **added** `api/HostPrepareMcpGithubAuthRequest` [neutral, internal] (additionalConfigJson, specifications)
- **added** `api/HostPrepareMcpGithubAuthResult` [neutral, internal] (additionalConfigJson)
- **added** `api/HostReleaseSessionRetentionRequest` [neutral, internal] (retentionId, sessionId)
- **added** `api/HostReleaseSessionRetentionResult` [neutral, internal] (released)
- **added** `api/HostRetainSessionRequest` [neutral, internal] (sessionId)
- **added** `api/HostRetainSessionResult` [neutral, internal] (retentionId)
- **added** `api/HostSessionCleanupError` [neutral, internal]
- **added** `api/HostSessionCleanupFailure` [neutral, internal] (failure, generation, nativeSessionId, registrationToken)
- **added** `api/HostSessionCleanupRenderingFailure` [neutral, internal] (cause, kind, message, status)
- **added** `api/HostSessionCleanupRequest` [neutral, internal] (detachSessionEndHooks, sessionId)
- **added** `api/HostSessionCleanupResult` [neutral, internal] (facadeShutdownFailure)
- **added** `api/HostSessionClosedRequest` [neutral, internal] (sessionId)
- **added** `api/HostSetForegroundSessionRequest` [neutral, internal] (sessionId)
- **added** `api/HostTelemetryConfiguration` [neutral, internal] (hostConfigJson, options)
- **added** `api/HostTelemetryOptions` [neutral, internal] (clientType, configStaff, hasCustomProvider, serverMode, streamerMode)
- **changed-shape** `api/HostTransportStartRequest` [additive, experimental]: +bootstrap
- **added** `api/ModelDefaultResolutionBilling` [additive, stable] (multiplier)
- **added** `api/ModelDefaultResolutionCatalogEntry` [additive, stable] (billing, custom_model, id, issues, modelProviderId, model_picker_enabled, name, policy, preview)
- **added** `api/ModelDefaultResolutionCustomModel` [additive, stable] ()
- **added** `api/ModelDefaultResolutionIssue` [additive, stable] (code, message)
- **added** `api/ModelDefaultResolutionPolicy` [additive, stable] (state)
- **added** `api/ModelResolveDefaultRequest` [additive, experimental] (attachId, autoAvailable, cliModel, gptDefaultEnabled, isStaff, models, settingsContext)
- **added** `api/ModelResolveDefaultResult` [additive, stable] (modelId, providerId, reasoningEffort, source, warning)
- **added** `api/RemoteGetFrontendUrlRequest` [additive, experimental] (attachId)
- **added** `api/RemoteGetFrontendUrlResult` [additive, experimental] (frontendUrl)
- **changed-shape** `api/RuntimeHostConfiguration` [additive, experimental]: +applicationTelemetry; +bundledExtensionSdkPath; +extensionSdkPath; +featureFlagConfiguration
- **added** `api/SessionAuthState` [additive, stable] (authInfo, selectionId)
- **added** `api/SessionAuthStateRequest` [additive, experimental] (timeoutMs)
- **added** `api/SessionAuthStateResult` [additive, stable]
- **changed-shape** `api/SessionOpenHookOptions` [additive, stable]: +enableHostHooks
- **changed-shape** `api/SessionUpdateHookOptions` [additive, stable]: +enableHostHooks
- **changed-shape** `api/UserSettingsProblemsRequest` [additive, stable]: +allowHttpAuthHooks; +allowLocalhostHooks
- **added** `events/FeedbackNudgeData` [additive, experimental] (abortCount, failedTaskCount, frustratedMessageCount, modelSwitchCount)
- **added** `events/FeedbackNudgeEvent` [additive, experimental] (agentId, checkpoint, data, ephemeral, id, occurredAt, parentId, timestamp, type)
- **changed-shape** `events/PromptCacheBreakData` [additive, stable]: +excessTokens; +rewriteChangedFields; +rewriteExplainsShortfall; +rewriteIndexExact; +rewriteIndexLowerBound; +rewriteIsInsertion; +rewritePartKinds; +rewritePreviousPartKinds; +rewriteRole; +rewriteTokenOffset
- **added** `events/ResponsesTextFormat` [additive, stable] (format, initialFormat)
- **changed-shape** `events/SessionEvent` [neutral, stable]: @alias: `…edEvent | ExternalToolRequestedEvent | F…` -> `…edEvent | ExternalToolRequestedEvent | FeedbackNudgeEvent | F…`
- **changed-shape** `events/SystemNotificationData` [additive, stable]: +responsesTextFormat
- **changed-shape** `events/UserMessageData` [additive, stable]: +responsesTextFormat

## sdkExports (10)
- **changed-shape** `CopilotClient` [neutral, stable]: +onExtensionHostStateChanged; +setExtensionHostStateNotificationsEnabled; @shapeHash: `23f7580382a5…` -> `53f364fb2642…`
- **changed-shape** `ExtensionSources` [neutral, stable]: @shapeHash: `a33acd07ad08…` -> `145259b80c41…`
- **added** `FeedbackNudgeData` [additive, stable]
- **added** `FeedbackNudgeEvent` [additive, stable]
- **added** `RemoteGetFrontendUrlRequest` [additive, stable]
- **added** `RemoteGetFrontendUrlResult` [additive, stable]
- **added** `ResponsesTextFormat` [additive, stable]
- **changed-shape** `SessionHookOptions` [neutral, stable]: +enableHostHooks; @shapeHash: `5788106d77c6…` -> `d03605923070…`
- **changed-shape** `SystemNotificationData` [neutral, stable]: @shapeHash: `0f4bbe2b490a…` -> `23cd77ea52fd…`
- **changed-shape** `UserMessageData` [neutral, stable]: @shapeHash: `c56ab049eff6…` -> `d3d82e0007ab…`

## sessionEvents (4)
- **changed-shape** `prompt_cache_break` [neutral, internal]: +excessTokens; +rewriteChangedFields; +rewriteExplainsShortfall; +rewriteIndexExact; +rewriteIndexLowerBound; +rewriteIsInsertion; +rewritePartKinds; +rewritePreviousPartKinds; +rewriteRole; +rewriteTokenOffset
- **added** `session.feedback_nudge` [additive, experimental] (FeedbackNudgeEvent: abortCount, failedTaskCount, frustratedMessageCount, modelSwitchCount)
- **changed-shape** `system.notification` [additive, stable]: +responsesTextFormat
- **changed-shape** `user.message` [additive, stable]: +responsesTextFormat

