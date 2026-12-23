# claude-cli-go

A Go client for the `claude` CLI's stream-json protocol, written to behave on the wire like Anthropic's TypeScript Agent SDK. Anthropic publishes the Agent SDK for TypeScript and Python only; this package is the equivalent layer for a Go host.

- **Targets:** Claude Code CLI **2.1.353** (Agent SDK 0.3.353), the default, and **2.1.311** (Agent SDK 0.3.311). See [Choosing the CLI version](#choosing-the-cli-version).
- **Status:** starter package. The protocol client is complete and tested against both real binaries. The gRPC server that sits on top of it is specified in [../proto/claudechat/v1/chat.proto](../proto/claudechat/v1/chat.proto) and not implemented yet.
- **Module path:** `example.com/claudecli` is a placeholder. Change it in `go.mod` and the imports before publishing.

## Packages

| Package | What it is |
| --- | --- |
| `claude` | The client: spawns the CLI, speaks NDJSON, runs the control channel, answers approvals, hooks and in-process MCP requests. Hand-written. |
| `wire` | Every message, control request and option type from the SDK's `sdk.d.ts`, as Go structs that round-trip JSON without loss. Generated; see [../research/parity/typesgen/](../research/parity/typesgen/). |
| `cmd/chatdemo` | A small terminal chat showing the whole loop. |

## Using it

```go
q, err := claude.Start(ctx, claude.Options{
    PathToClaudeCodeExecutable: "/path/to/claude",      // required: no binary is bundled
    Cwd:                        workspace,
    Resume:                     sessionID,              // "" for a new chat
    IncludePartialMessages:     true,                   // stream_event token deltas
    EnableFileCheckpointing:    true,                   // needed for RewindFiles
    SettingSources:             []string{"user", "project", "local"},
    SystemPrompt:               claude.PresetSystemPrompt(""), // Claude Code's own prompt
    InitializeTimeout:          60 * time.Second,
    CanUseTool: func(ctx context.Context, req claude.PermissionRequest) (*claude.PermissionResult, error) {
        // Forward to the UI and wait. ctx is cancelled if the CLI withdraws the request.
        return claude.Allow(req.Input), nil
    },
})
defer q.Close()

init, _ := q.Initialized(ctx)          // commands, models, account, capabilities (JSON)
q.SendText("Fix the failing test")

for m := range q.Messages() {          // system, stream_event, assistant, user, result, …
    v, err := m.Decode()               // typed value from package wire; m.Raw is always complete
    _ = v; _ = err
}
if err := q.Err(); err != nil { /* *ProcessError, *ErrorResultError, … */ }
```

### Choosing the CLI version

A `Profile` holds what differs on the wire between CLI versions. Two are built in, and one host can run sessions with both at once.

```go
claude.Options{}                                   // CLI 2.1.353
claude.Options{Profile: claude.Profile2_1_311()}   // CLI 2.1.311

p, err := claude.ProfileFor("2.1.332")             // or the output of `claude --version`
claude.Options{Profile: p}
```

- **The profile must fit the binary.** The client does not check the binary's version. With a CLI older than 2.1.326, the default profile fails at startup when `McpServers` is set, with an error that says so.
- **`ProfileFor` picks the newest profile that is not newer than the CLI.** So 2.1.312 to 2.1.352 use the 2.1.311 profile.
- **MCP servers travel differently.** The 2.1.353 profile sends them over stdin, so their `env` and `headers` stay off the command line, where other users of the machine can read them. `Send` and most control requests then wait for the CLI's answer. Set `McpServersDelivery: claude.DeliverArgv` for the old way.
- **A profile is plain data.** To support another version, copy a built-in one and change its fields.

[PARITY.md](PARITY.md#profiles) lists every difference.

During a session: `q.Interrupt`, `q.SetPermissionMode`, `q.SetModel`, `q.McpServerStatus`, `q.RewindFiles`, `q.StopTask`, `q.GetTaskOutput`, `q.GetContextUsage`, and `q.Request(ctx, subtype, fields…)` for anything else. Control requests have no built-in timeout, as in the SDK: pass a context with a deadline.

Rules a host must follow:

1. **Check `is_error` on `result`, not `subtype`.** API failures arrive as `subtype: "success"` with `is_error: true`. From CLI 2.1.337 a finished reply can have it too, when an action was refused because auto mode could not check it: `m.UncheckedDenials()` lists those actions, and `ErrorResultError.UncheckedDenials` has them after the process exits. Show the reply and name the refused actions.
2. **Never drop a frame you do not recognise.** `Message.Raw` is the CLI's exact bytes; forward it.
3. **`SystemPrompt: nil` means an empty system prompt**, exactly as in the SDK. Use `PresetSystemPrompt` to get Claude Code's behaviour.
4. **Accept approvals at any time.** From CLI 2.1.353 at the latest, `CanUseTool` can be called after the turn has ended (`req.NonBlocking`). Keep stdin open for it: after `EndInput`, or with `Prompt`, stdin closes when the run ends and a late request can't be answered. Show a request with `req.AutoModeUnchecked` to a person and don't offer "always allow".
5. **Read typed input in one place.** If the chat and the approval prompt both read it, an answer can be sent as a chat message. `cmd/chatdemo` shows one way.

## Tests

```sh
go test ./...                    # unit, fake-CLI, and replay of the recorded 2.1.311 and 2.1.353 transcripts
go test -race ./...
```

The replay test feeds every recording under `../verification/runs/v2.1.311/mock/` and `v2.1.353/mock/` through the client, with the matching profile, and checks that each frame is delivered once, in order and byte-identical, and that every CLI request gets its reply.

Three tests drive a **real binary** against the local fake Messages API. They contact nothing outside this machine, use a throwaway config directory, and pick the profile from the binary's version:

```sh
(cd ../verification && node mock-api.mjs --port 8791 --log /tmp/mock.ndjson) &
CLAUDE_INTEGRATION_BIN=$PWD/../reference/cli-bins/2.1.353/x/package/claude \
CLAUDE_INTEGRATION_MOCK_URL=http://127.0.0.1:8791 \
  go test ./claude -run TestIntegration -v
```

## Where to read next

- [PARITY.md](PARITY.md): what matches the SDK, what deliberately differs, and what is not implemented.
- [../research/parity/transport-0.3.311.md](../research/parity/transport-0.3.311.md): the 64-item checklist of SDK 0.3.311 behaviour this client follows.
- [../research/parity/transport-0.3.353.md](../research/parity/transport-0.3.353.md): what SDK 0.3.353 changed.
- [../research/parity/api-surface.md](../research/parity/api-surface.md): every `Query` method, option, message and control type.
- [../spec/](../spec/): the product spec (2.1.353), its [2.1.311 edition](../spec/history/claude-chat-plugin-spec-2.1.311.md), and the version differentials.
