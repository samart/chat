# Coding-agent CLIs: surface analysis and version tracking

This is a public repository of specification analysis, plus the test and verification code behind it, for two coding-agent CLIs: the [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI (`claude`) and, since 2026-11-30, the [GitHub Copilot CLI](https://github.com/github/copilot-cli) (`copilot`). For Claude Code, it records how chosen versions behave when driven by another program:

- the command line: flags, arguments, subcommands and `--help` output;
- the stream-json protocol on stdin and stdout: message types, fields and the order they arrive in;
- the control protocol: requests in each direction and their payloads;
- settings, environment variables and the matching Agent SDK (TypeScript) types.

The aim is to **track what changes between specific versions**. Each tracked version gets a manifest of its surface, a diff against earlier versions and a set of recorded runs. Each difference is then sorted by whether a program built on the CLI needs to act on it.

For the Copilot CLI it records the same kinds of surface: commands and flags, the JSON-RPC protocol and session events, built-in tools and agents, and the terminal UI. See [spec/copilot-cli-spec.md](spec/copilot-cli-spec.md).

This is independent analysis. It is not affiliated with or endorsed by Anthropic or GitHub, and it describes observed behaviour, not a supported interface. Neither vendor's binaries, SDK packages or extensions are redistributed here (see [Reference material](#reference-material)).

## Versions tracked

### Claude Code

| CLI | Agent SDK | Role | Status |
| --- | --- | --- | --- |
| 2.1.278 | 0.3.278 | Early snapshot | Manifests and diffs only |
| 2.1.311 | 0.3.311 | Stable release; **baseline** for the spec and design | Recorded and verified |
| 2.1.325 | 0.3.325 | Intermediate release, compared with the baseline | Ready to adopt |
| 2.1.326 | 0.3.326 | Stable release (npm `stable` tag on 2026-11-25), compared with 2.1.311 and 2.1.325 | Ready to adopt (one SDK setting to pin; see the spec) |

**Stable-to-stable differential:** [spec/stable-2.1.311-to-2.1.326.md](spec/stable-2.1.311-to-2.1.326.md) lists everything that changed between the two stable releases 2.1.311 and 2.1.326, and what a host needs to do about it.

### GitHub Copilot CLI

| CLI | SDK | Role | Status |
| --- | --- | --- | --- |
| 1.0.116 | — | Previous `latest` release | Manifest and help pages |
| 1.0.117 | `@microsoft/copilot-sdk` 2.0.4 (protocol 4) | npm `latest` on 2026-11-30; **baseline** for [spec/copilot-cli-spec.md](spec/copilot-cli-spec.md) | Manifest, help pages, live handshake; [diff from 1.0.116](verification/diff-copilot-1.0.116-1.0.117.md) |

"Ready" means every recorded scenario still passes and every difference is additive, or comes with a documented workaround. The decisions and their evidence are in the adoption reports in the spec's [CLI change verification](spec/claude-chat-plugin-spec.md#cli-change-verification) section.

## What's here

| What | Where |
| --- | --- |
| GitHub Copilot CLI 1.0.117: command line, JSON-RPC protocol and session events, agent runtime, terminal UI, comparison with Claude Code, version tracking | [spec/copilot-cli-spec.md](spec/copilot-cli-spec.md), evidence in [research/copilot/](research/copilot/) |
| What changed between stable releases 2.1.311 and 2.1.326 | [spec/stable-2.1.311-to-2.1.326.md](spec/stable-2.1.311-to-2.1.326.md) |
| Specification: CLI process, wire and control protocols, permissions, sessions, agent map, verification rules, adoption reports per version | [spec/claude-chat-plugin-spec.md](spec/claude-chat-plugin-spec.md) |
| Design overview (HTML): architecture, flows, working indicator and thinking, feature map, drift between versions | [design/claude-chat-design.html](design/claude-chat-design.html) |
| Surface diffs between versions (SDK types, binary strings, extension, settings schema) | [verification/diff-*.md](verification/) with matching `.json` |
| Surface manifests per version | [verification/manifests/](verification/manifests/) |
| Changelog cross-checks per version range | [verification/changelog-*.json](verification/) |
| What the 2.1.311 binary emits, scenario by scenario | [verification/scenarios-2.1.311.md](verification/scenarios-2.1.311.md) |
| Recorded runs per version | [verification/runs/](verification/runs/) |
| Claude Desktop 7.37095.0: windows, layout, the page–app bridge, how it runs the CLI, local integrations | [spec/claude-desktop-spec.md](spec/claude-desktop-spec.md), evidence in [research/desktop/](research/desktop/) |
| How the official VS Code extension drives the CLI | [research/extension-2.1.311.md](research/extension-2.1.311.md) |
| How the TypeScript SDK drives the CLI (checklists, full API surface) | [research/parity/](research/parity/) |
| Spinner, working indicator and thinking blocks | [research/ui/](research/ui/) |
| Go protocol client built from the spec, with replay tests against the recordings | [claude-cli-go/](claude-cli-go/) |
| gRPC contract for a chat host built on the client | [proto/claudechat/v1/chat.proto](proto/claudechat/v1/chat.proto) |

## How a version is compared

1. **Static.** Extractors in [tools/](tools/) build a manifest of each surface: SDK type declarations, strings and flags from the CLI binary, `--help` output, the settings schema, extension contributions and changelog entries. Then `diff-manifest.py` compares two manifests.
2. **Runtime.** [verification/compare.sh](verification/compare.sh) runs a fixed set of scenarios against the binary under test, plus a zero-cost control probe. The scenarios are text, tools, approvals, edits, thinking, MCP, interrupts, resume, API errors and more. A local fake of the Anthropic Messages API ([mock-api.mjs](verification/mock-api.mjs)) makes the runs deterministic and free. [shape.mjs](verification/shape.mjs) reduces each recording to message shapes and sequences, then diffs them against the baseline.
3. **Triage.** Each difference is classed as B (breaking), R (requires a change), A (additive, worth adopting), I (ignorable) or U (unknown, needs a look). The rules are in [verification/triage.md](verification/triage.md), and the result is the version's adoption report in the spec.

The pipeline design is in [verification/static.md](verification/static.md) and [verification/runtime.md](verification/runtime.md).

The repeatable process for analyzing a new version of either CLI is in [process/version-analysis.md](process/version-analysis.md), with a visual guide in [process/version-analysis.html](process/version-analysis.html): phases, agent roles, the gate each phase must pass, evidence rules and the template for the differential spec each version step produces.

With Claude Code, the [`analyze-cli-versions`](.claude/skills/analyze-cli-versions/SKILL.md) skill runs the whole analysis for one or more versions. It fetches and verifies the packages, builds the manifests and diffs, records and scrubs the runs, triages the changes, and writes the adoption report. [CLAUDE.md](CLAUDE.md) holds the repo's mission, naming conventions and rules.

## Running the checks

Compare a new CLI version against the baseline:

```sh
cd verification
node mock-api.mjs --port 8787 --log runs/mock.ndjson &
./compare.sh <new-version> <path-to-new-binary>          # writes runs/v<new-version>/
node shape.mjs diff runs/v2.1.311/mock/shapes.json runs/v<new-version>/mock/shapes.json
python3 -I ../tools/diff-manifest.py manifests/sdk-0.3.311.json manifests/sdk-<new>.json
```

Every run is hermetic. Each run gets a throwaway `CLAUDE_CONFIG_DIR` and a dummy API key pointed at the local mock, and inherited `CLAUDE*` / `ANTHROPIC*` variables are removed. Nothing touches `~/.claude` and nothing calls the real API. `compare.sh` never re-runs into an existing `runs/` folder, and `run-scenario.mjs` refuses to overwrite a recording without `--force`.

Go client tests: unit tests, a fake CLI, and a replay of every 2.1.311 recording.

```sh
cd claude-cli-go && go test -race ./...
```

Go client against a real binary and the local fake API:

```sh
(cd verification && node mock-api.mjs --port 8791 --log /tmp/mock.ndjson) &
cd claude-cli-go
CLAUDE_INTEGRATION_BIN=../reference/cli-bins/2.1.311/x/package/claude \
CLAUDE_INTEGRATION_MOCK_URL=http://127.0.0.1:8791 go test ./claude -run TestIntegration -v
```

## Layout

```
spec/                     specification and diagrams (each .svg is the source for its .png)
design/                   HTML design overview
research/                 how the extension and the SDK drive the CLI; spinner and thinking notes
  parity/typesgen/        generator for claude-cli-go/wire/types.go
verification/             change-verification pipeline, manifests, diffs and recordings
  manifests/              one surface manifest per component and version
  diff-*.md / .json       surface diffs between versions
  changelog-*.json        changelog entries cross-checked against the diffs
  runs/v<version>/        recorded scenario runs and probe output (scrubbed of local paths)
  scenario-docgen/        generator for scenarios-2.1.311.md
process/                  version-analysis.md: the process agents follow for each new version
tools/                    manifest extractors (SDK types, binary strings, --help, settings schema, changelog);
                          extract-copilot*.py and collect-copilot-help.sh for the Copilot CLI;
                          scrub-run.py removes local identity from recordings before commit
.claude/skills/           analyze-cli-versions: the end-to-end analysis as a Claude Code skill
claude-cli-go/            Go protocol client (example.com/claudecli): client, wire types, demo
proto/claudechat/v1/      gRPC contract (reviewed by hand, not yet compiled)
reference/changelogs/     CLI and SDK changelog snapshots
```

## Reference material

The analysis reads the vendors' published packages, which are not committed and are re-downloadable. Put them under `reference/` (gitignored):

```
reference/
  cli-bins/<version>/     Claude Code CLI binaries from npm (checked against npm integrity and SHA-256 in the manifests)
  sdk-pkgs/v<version>/    @anthropic-ai/claude-agent-sdk packages, unpacked
  vsix-<version>/         the official Claude Code VS Code extension, unpacked
  desktop-<version>/      the Claude Desktop app bundle, unpacked
  copilot-<version>/      @github/copilot loader and platform package, the app unpacked from its SEA binary
                          (tools/extract-copilot-sea.py), and the Copilot SDK packages
```

## Open questions

- Whether driving a user's Claude subscription from a third-party product is within Anthropic's usage terms. This is not settled; confirm it before shipping anything built on this.
- `chat.proto` has not been compiled yet; run `buf lint` / `protoc` before generating code.
- The Go client sends `CLAUDE_CODE_ENTRYPOINT=sdk-go` and `CLAUDE_AGENT_SDK_VERSION=0.3.311`. Both are settings; see `claude-cli-go/PARITY.md`.
