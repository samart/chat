# Coding-agent CLIs: surface analysis and version tracking

This is a public repository of specification analysis, plus the test and verification code behind it, for three coding-agent CLIs:

- the [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI (`claude`), with its Agent SDK and official VS Code extension;
- the [GitHub Copilot CLI](https://github.com/github/copilot-cli) (`copilot`), with its SDK;
- [OpenCode](https://github.com/anomalyco/opencode) (`opencode`), which is open source, with its HTTP API.

It records how chosen versions behave when another program drives them: the command line (flags, subcommands, `--help` output), the wire protocol (Claude's stream-json and control protocol; Copilot's JSON-RPC methods and session events; OpenCode's HTTP operations and event stream), settings, environment variables, SDK types, built-in tools and agents, and what the official clients use.

The aim is to **track what changes between versions**. Each tracked version gets a manifest of its surface, diffs against earlier versions and recorded runs. Each difference is then classified by whether a program built on the CLI must act on it, and each version step gets a **differential spec**.

This is independent analysis. It is not affiliated with or endorsed by Anthropic, GitHub or the OpenCode project, and it describes observed behaviour, not a supported interface. No vendor's binaries, SDK packages or extensions are redistributed here (see [Reference material](#reference-material)).

## Versions tracked

Checked against npm on 2026-12-22. "Ready" is the verdict of the step that reached that version.

### Claude Code

| CLI | Released | Agent SDK | npm tag (2026-12-22) | Role | Status |
| --- | --- | --- | --- | --- | --- |
| 2.1.278 | 2026-09-19 | 0.3.278 | — | Early snapshot | Manifests and diffs only |
| 2.1.311 | 2026-10-26 | 0.3.311 | — | Stable release; the baseline until 2026-12-22 ([spec](spec/history/claude-chat-plugin-spec-2.1.311.md) and [design](design/history/claude-chat-design-2.1.311.html) of that time are kept); still supported by the Go client | Recorded and verified |
| 2.1.325 | 2026-11-13 | 0.3.325 | — | Intermediate release | Ready (adoption report in the spec) |
| 2.1.326 | 2026-11-16 | 0.3.326 | — | Stable release | Ready, one SDK setting to pin ([2.1.311 → 2.1.326](spec/stable-2.1.311-to-2.1.326.md)) |
| 2.1.331 | 2026-11-23 | 0.3.331 | — | Starting point of the 2.1.353 step | Recorded and verified |
| 2.1.332 | 2026-11-24 | 0.3.332 | — | Stable release | Ready ([2.1.326 → 2.1.332](spec/differentials/claude-2.1.326-to-2.1.332.md)) |
| 2.1.353 | 2026-12-18 | 0.3.353 | — | Newest analyzed; **baseline** for the spec, the design and the Go client | Ready, with required host changes ([2.1.331 → 2.1.353](spec/differentials/claude-2.1.331-to-2.1.353.md)) |
| 2.1.352 | 2026-12-17 | 0.3.352 | `stable` | — | Not analyzed yet |
| 2.1.356 | 2026-12-22 | 0.3.356 | `latest`, `next` | — | Not analyzed yet |

### GitHub Copilot CLI

| CLI | Released | SDK (protocol) | npm tag (2026-12-23) | Role | Status |
| --- | --- | --- | --- | --- | --- |
| 1.0.109 | 2026-11-10 | `@github/copilot-sdk` 1.0.31 (3) | — | Earlier stable release | Manifest, help pages, handshake |
| 1.0.116 | 2026-11-25 | `@microsoft/copilot-sdk` 2.0.3 (4) | — | Intermediate | Manifest, help pages |
| 1.0.117 | 2026-11-27 | `@microsoft/copilot-sdk` 2.0.4 (4) | — | First studied in depth | Manifest, help pages, handshake |
| 1.0.118 | 2026-12-01 | `@microsoft/copilot-sdk` 2.0.5 (4) | — | Analyzed step | Ready ([1.0.109 → 1.0.118](spec/differentials/copilot-1.0.109-to-1.0.118.md)) |
| 1.0.127 | 2026-12-15 | `@microsoft/copilot-sdk` 2.0.14 (4) | — | **Baseline** for [spec/copilot-cli-spec.md](spec/copilot-cli-spec.md) | Ready ([1.0.109 → 1.0.127](spec/differentials/copilot-1.0.109-to-1.0.127.md)) |
| 1.0.129 | 2026-12-18 | `@microsoft/copilot-sdk` 2.0.16 | `latest` | — | Not analyzed on its own; its changes are inside the 1.0.130-6 step |
| 1.0.130-6 | 2026-12-23 | `@microsoft/copilot-sdk` 2.0.17-preview.6 (4) | `prerelease` | Newest analyzed; a prerelease, so 1.0.130 may differ | Ready, with two things to check ([1.0.127 → 1.0.130-6](spec/differentials/copilot-1.0.127-to-1.0.130-6.md)) |

### OpenCode

| CLI | Released | API client | npm tag (2026-12-22) | Role | Status |
| --- | --- | --- | --- | --- | --- |
| 2.6.3 | 2026-12-17 | `@opencode/client` 2.6.3 | — | **Baseline** for [spec/opencode-spec.md](spec/opencode-spec.md) | Manifest, help pages, 67 recorded scenarios, 7 more with a real local model. First version tracked, so no differential yet |
| 2.6.7 | 2026-12-22 | `@opencode/client` 2.6.7 | `latest` | — | Not analyzed yet |

"Ready" means nothing a host consumes broke without a documented workaround. The grounds are in each differential spec and, for Claude Code, in the adoption reports in the spec's [CLI change verification](spec/claude-chat-plugin-spec.md#cli-change-verification) section.

## Differential specs

One document per version step: what changed, the evidence, and what a host must do.

| Step | Verdict | Document |
| --- | --- | --- |
| Copilot CLI 1.0.127 → 1.0.130-6 (prerelease) | Ready, with two things to check (a malformed `settings.json` stops the CLI; MCP tool names in `permissionRequest` hooks) | [spec/differentials/copilot-1.0.127-to-1.0.130-6.md](spec/differentials/copilot-1.0.127-to-1.0.130-6.md) |
| Copilot CLI 1.0.109 → 1.0.127 | Ready, with three required changes (protocol-4 SDK; grouped `session.create`; accounts API rewritten again in 1.0.127) | [spec/differentials/copilot-1.0.109-to-1.0.127.md](spec/differentials/copilot-1.0.109-to-1.0.127.md) |
| Copilot CLI 1.0.109 → 1.0.118 | Ready, with two required changes (protocol 3 → 4 with the new SDK; regrouped `session.create`) | [spec/differentials/copilot-1.0.109-to-1.0.118.md](spec/differentials/copilot-1.0.109-to-1.0.118.md) |
| Claude Code 2.1.331 → 2.1.353 | Ready, with required host changes (more permission requests, unchecked-action errors, resume across accounts, smaller auto-compact window) | [spec/differentials/claude-2.1.331-to-2.1.353.md](spec/differentials/claude-2.1.331-to-2.1.353.md) |
| Claude Code 2.1.326 → 2.1.332 (stable to stable) | Ready; echo SDK MCP ids as received, mark mid-turn text synthetic | [spec/differentials/claude-2.1.326-to-2.1.332.md](spec/differentials/claude-2.1.326-to-2.1.332.md) |
| Claude Code 2.1.311 → 2.1.326 (stable to stable) | Ready, one SDK setting to pin | [spec/stable-2.1.311-to-2.1.326.md](spec/stable-2.1.311-to-2.1.326.md) |

New differential specs go in [spec/differentials/](spec/differentials/).

## What's here

| What | Where |
| --- | --- |
| Claude Code specification (2.1.353): CLI process, wire and control protocols, permissions, sessions, agent map, verification rules, adoption reports per version | [spec/claude-chat-plugin-spec.md](spec/claude-chat-plugin-spec.md) |
| Claude Code design overview (2.1.353, HTML): architecture, flows, working indicator and thinking, feature map, drift between versions | [design/claude-chat-design.html](design/claude-chat-design.html) |
| GitHub Copilot CLI specification (1.0.127): packaging, command line, JSON-RPC protocol and session events, agent runtime, terminal UI, comparison with Claude Code | [spec/copilot-cli-spec.md](spec/copilot-cli-spec.md), evidence in [research/copilot/](research/copilot/) |
| OpenCode specification (2.6.3): how to drive it as a chat backend, HTTP and event-stream protocol, permissions, subagents, command line, and a three-way driver comparison | [spec/opencode-spec.md](spec/opencode-spec.md), evidence in [research/opencode/](research/opencode/) |
| OpenCode API reference (2.6.3): exact shapes of the requests, replies, events, errors and configuration, generated from the binary | [spec/opencode-api-reference.md](spec/opencode-api-reference.md) |
| A small working OpenCode driver in Go, standard library only | [spec/opencode-driver-example/](spec/opencode-driver-example/) |
| Claude Desktop 7.37095.0: windows, layout, the page–app bridge, how it runs the CLI, local integrations | [spec/claude-desktop-spec.md](spec/claude-desktop-spec.md), evidence in [research/desktop/](research/desktop/) |
| The version-analysis process (and a visual guide) | [process/version-analysis.md](process/version-analysis.md), [process/version-analysis.html](process/version-analysis.html) |
| Surface manifests per version | [verification/manifests/](verification/manifests/) |
| Surface diffs between versions | [verification/diff-*.md](verification/) with matching `.json` |
| Changelog cross-checks per version range | [verification/changelog-*.json](verification/) |
| Recorded runs: Claude scenarios and probe; Copilot help pages and handshakes; OpenCode help pages and scenarios | [verification/runs/](verification/runs/) |
| What the Claude Code 2.1.311 binary emits, scenario by scenario | [verification/scenarios-2.1.311.md](verification/scenarios-2.1.311.md) |
| How the official VS Code extension drives the CLI | [research/extension-2.1.353.md](research/extension-2.1.353.md), [research/extension-2.1.311.md](research/extension-2.1.311.md) |
| How the TypeScript Agent SDK drives the CLI | [research/parity/](research/parity/) |
| Spinner, working indicator and thinking blocks | [research/ui/](research/ui/) |
| Go protocol client for Claude Code, with replay tests against the recordings | [claude-cli-go/](claude-cli-go/) |
| gRPC contract for a chat host built on the client | [proto/claudechat/v1/chat.proto](proto/claudechat/v1/chat.proto) |

## How a version is analyzed

The process is in [process/version-analysis.md](process/version-analysis.md), with a [visual guide](process/version-analysis.html). In short:

1. **Acquire and verify.** Download the packages with `npm pack` and check every tarball against npm's integrity hash.
2. **Extract and diff.** Extractors in [tools/](tools/) reduce each surface to a hashed JSON manifest; `diff-manifest.py` compares two manifests. Every result is confirmed by a second, raw diff of the same source (help pages, schema name lists).
3. **Run safely.** Claude Code: a fixed set of scenarios against a local fake of the Messages API, plus a control-only probe. Copilot: an offline JSON-RPC and ACP handshake. OpenCode: full chat scenarios against a local mock model, and a few against a real model served locally. Recordings are scrubbed of local identity.
4. **Analyze in parallel.** One analyst agent per surface explains every change; the lead re-checks their key claims, and an independent reviewer tries to disprove the draft.
5. **Triage and write.** Each change is classed B (breaking), R (requires a change), A (adoption), I (ignorable) or U (unclassified), and the step gets a differential spec.

With Claude Code, the [`analyze-cli-versions`](.claude/skills/analyze-cli-versions/SKILL.md) skill holds the commands for every phase, for all three products. [CLAUDE.md](CLAUDE.md) holds the repo's mission, naming conventions and rules.

## Running the checks

**Claude Code:** compare a new CLI version against the baseline.

```sh
cd verification
node mock-api.mjs --port 8787 --log runs/mock.ndjson &
./compare.sh <new-version> <path-to-new-binary>          # writes runs/v<new-version>/
node shape.mjs diff runs/v2.1.353/mock/shapes.json runs/v<new-version>/mock/shapes.json
python3 -I ../tools/diff-manifest.py manifests/sdk-0.3.353.json manifests/sdk-<new>.json
```

Every run is hermetic: a throwaway `CLAUDE_CONFIG_DIR`, a dummy API key pointed at the local mock, and inherited `CLAUDE*` / `ANTHROPIC*` variables removed. Nothing touches `~/.claude` and nothing calls the real API. `compare.sh` never re-runs into an existing `runs/` folder.

**Copilot CLI:** build a manifest for version `V` and diff it.

```sh
R=reference/copilot-$V
python3 -I tools/extract-copilot-sea.py $R/bin/package/copilot $R           # unpack the app from the binary
tools/collect-copilot-help.sh $R/bin/package/copilot verification/runs/copilot-$V/help
python3 -I tools/extract-copilot.py $R/app/package --sea-blob $R/sea-blob.json \
  --help-dir verification/runs/copilot-$V/help > verification/manifests/copilot-$V.json
python3 -I tools/diff-manifest.py verification/manifests/copilot-<old>.json verification/manifests/copilot-$V.json
```

The help collector and the handshake scripts run the binary only offline, with an empty environment, a throwaway `HOME` and auto-update off.

**OpenCode:** record the scenarios for version `V`, then build its manifest from the source at the matching tag.

```sh
R=reference/opencode-$V; O=verification/runs/opencode-$V
tools/collect-opencode-help.sh $PWD/$R/bin/app/opencode $O/help
python3 -I tools/opencode-record.py $PWD/$R/bin/app/opencode $O/server      # all 67 scenarios; refuses to overwrite
python3 -I tools/extract-opencode.py $R/src --version $V --help-dir $O/help \
  --model-tools $O/server/model-tools.json -o verification/manifests/opencode-$V.json
python3 -I tools/opencode-reference.py --fetch $PWD/$R/bin/app/opencode $R/openapi.json   # the binary serves its own API description
python3 -I tools/opencode-reference.py $R/openapi.json --version $V \
  --model-tools $O/server/model-tools.json -o spec/opencode-api-reference.md
```

The recorder uses a scripted local model and a throwaway home folder, and blocks every non-loopback connection with the macOS sandbox. To repeat a few scenarios with a real model served by Ollama, set `RECORD_LOCAL_MODEL=<model>` and write to `$O/live`, then run `tools/scrub-run.py` on it: a real model may print file owners or paths.

**Go client tests:** unit tests, a fake CLI (also for the demo), and a replay of every 2.1.311 and 2.1.353 recording.

```sh
cd claude-cli-go && go test -race ./...
```

## Layout

```
spec/                     specifications and diagrams (each .svg is the source for its .png)
  differentials/          one differential spec per version step
  history/                the Claude Code spec as it was at an earlier baseline (frozen)
  opencode-driver-example/ a minimal OpenCode driver in Go
design/                   HTML design overview (Claude Code); history/ holds earlier baselines (frozen)
process/                  version-analysis.md (the process) and version-analysis.html (visual guide)
research/                 evidence notes: extension, SDK parity, UI, claude-code/, desktop/, copilot/, opencode/
verification/             change-verification pipeline, manifests, diffs and recordings
  manifests/              one surface manifest per component and version
  diff-*.md / .json       surface diffs between versions
  changelog-*.json        changelog entries cross-checked against the diffs
  runs/v<version>/        Claude Code scenario runs, probe output and, from the 2.1.353 step, help pages (scrubbed)
  runs/copilot-<version>/ Copilot help pages and offline handshakes
  runs/opencode-<version>/ OpenCode help pages and recorded chat scenarios
tools/                    extractors, diff, API reference generator, help collector, handshake and recording scripts, scrub-run.py
.claude/skills/           analyze-cli-versions: the commands for each phase
claude-cli-go/            Go protocol client (example.com/claudecli): client, wire types, demo
proto/claudechat/v1/      gRPC contract (reviewed by hand, not yet compiled)
reference/changelogs/     Claude Code CLI and SDK changelog snapshots
```

## Reference material

The analysis reads the vendors' published packages, which are not committed and can be downloaded again. Put them under `reference/` (gitignored):

```
reference/
  cli-bins/<version>/     Claude Code CLI binaries from npm (checked against npm integrity and SHA-256 in the manifests)
  sdk-pkgs/v<version>/    @anthropic-ai/claude-agent-sdk packages, unpacked
  vsix-<version>/         the official Claude Code VS Code extension, unpacked
  desktop-<version>/      the Claude Desktop app bundle, unpacked
  copilot-<version>/      @github/copilot loader and platform package, the app unpacked from its
                          single-executable binary, and the paired Copilot SDK package
  opencode-<version>/     OpenCode source at the release tag, the release binary, and the npm packages
```

## Open questions

- Whether driving a user's Claude subscription from a third-party product is within Anthropic's usage terms. This is not settled; confirm it before shipping anything built on this.
- Copilot: no model turn has been recorded yet, so its event order comes from schemas and SDK code. A local OpenAI-compatible mock (`COPILOT_PROVIDER_BASE_URL`) looks like a free way to record one.
- OpenCode: recorded with a mock model and one local model, on macOS arm64. Hosted providers are unrecorded.
- `chat.proto` was designed for Claude Code. [Section 10 of the OpenCode spec](spec/opencode-spec.md#10-building-the-third-driver) lists what a multi-harness version would need.
- `chat.proto` has not been compiled yet; run `buf lint` / `protoc` before generating code.
- The Go client sends `CLAUDE_CODE_ENTRYPOINT=sdk-go` and `CLAUDE_AGENT_SDK_VERSION=0.3.353` (`0.3.311` with the 2.1.311 profile). Both are settings; see `claude-cli-go/PARITY.md`.
