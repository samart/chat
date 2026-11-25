# Protocol surface diff 0.3.325 -> 0.3.326

## controlRequests (1)
- **changed-shape** `initialize` [additive, stable]: +mcpServers

## controlResponses (1)
- **changed-shape** `SDKControlInitializeResponse` [additive, stable]: +mcp_servers_applied

## tools (1)
- **changed-shape** `ArtifactOutput` [additive, stable]

## options (1)
- **added** `mcpServersDelivery` [additive, stable]: `'argv' | 'initialize'`

## exports (4)
- **changed-shape** `BUILTIN_TOOL_NAMES` [neutral, stable]
- **changed-shape** `Options` [neutral, stable]
- **changed-shape** `SDKControlInitializeResponse` [neutral, stable]
- **changed-shape** `SandboxSettings` [neutral, stable]

## stringEnums (1)
- **changed-shape** `BUILTIN_TOOL_NAMES` [breaking, stable]: +['SetGoal'] -['ProposeGoal']

