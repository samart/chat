# CLAUDE.md

## Mission

This is a **public** repository that tracks the surface area of coding-agent CLIs between chosen versions: mainly the Claude Code CLI (`claude`), and also the GitHub Copilot CLI (`copilot`) and OpenCode (`opencode`). For Claude Code, the surface area means:

- the command line: flags, arguments, subcommands, slash commands;
- the stream-json protocol;
- the control protocol;
- settings and environment variables;
- the matching Agent SDK (TypeScript) types;
- what the official VS Code extension uses.

For each tracked version, the repo keeps:

- a manifest of every surface;
- diffs against earlier versions;
- recorded, deterministic runs;
- a triaged adoption report saying what a program built on the CLI must change.

Stable-to-stable comparisons get their own differential document.

For the Copilot CLI (`spec/copilot-cli-spec.md`, `research/copilot/`), the surface is its subcommands and flags, the JSON-RPC protocol and session events (`schemas/*.json` in the package), the built-in tools, agents and skills, and the terminal UI. Its manifests, diffs and changelog cross-checks sit beside Claude's in `verification/` (`copilot-<ver>.json`, `diff-copilot-*`, `changelog-copilot-*`).

For OpenCode (`spec/opencode-spec.md`, `research/opencode/`), the surface is its HTTP API and event stream, `run --format json`, ACP, the command line, configuration and environment, and the built-in tools. It is open source, so manifests come from the tagged source, and the recordings cover full chat turns. The aim is a chat-wrapper driver: the spec, `spec/opencode-api-reference.md` (generated, never edited by hand) and `spec/opencode-driver-example/` must be enough to build one from the binary alone, without the source or a network.

Everything else here is built from that analysis and kept in step with it:

- the spec (`spec/claude-chat-plugin-spec.md`);
- the design overview (`design/claude-chat-design.html`);
- the Go protocol client (`claude-cli-go/`);
- the gRPC contract (`proto/`).

## Versions

- **Baseline: CLI 2.1.353 / SDK 0.3.353**, for the spec, the design and the Go client. Until 2026-12-22 it was 2.1.311; those editions are frozen in `spec/history/` and `design/history/` and are never edited.
- In the live spec and design, a tag such as "2.1.325+" means "added after 2.1.311, in that version". The minimum supported CLI is 2.1.326.
- **The Go client** also keeps 2.1.311 as a second version. `claude-cli-go/claude/profile.go` holds everything that differs between them; `claude-cli-go/PARITY.md` has the steps to add or drop a version. `wire/types.go` is generated for both by `research/parity/typesgen/build.sh`; never edit it by hand.
- Tracked: 2.1.278 (manifests only), 2.1.311, 2.1.325, 2.1.326, 2.1.331, 2.1.332, 2.1.353. 2.1.311, 2.1.326 and 2.1.332 are stable releases.
- SDK 0.3.N ships with CLI 2.1.N (`claudeCodeVersion` in the SDK's `package.json`). npm skips numbers, so always diff against what was last tracked, not N−1.
- **From 2.1.339 the CLI binary holds no readable JavaScript.** Build its `bin-darwin` manifest with `tools/extract-bundle-pool.py`; `tools/extract-bundle.py` finds no flags or commands in it.
- When a version is added or the baseline moves, update the "Versions tracked" table in `README.md` and the release-gating line in the spec.
- **Copilot CLI:** baseline 1.0.127 (`@microsoft/copilot-sdk` 2.0.14, protocol 4); also tracked: 1.0.109 (protocol 3), 1.0.116, 1.0.117, 1.0.118, and the prerelease 1.0.130-6 (SDK 2.0.17-preview.6). Compare 1.0.130 with 1.0.127 as well as with the prerelease. `@microsoft/copilot-sdk` 2.0.N pairs with CLI 1.0.(113+N), and 2.0.N-preview.K with 1.0.(113+N)-K; `@github/copilot-sdk` pairs with 1.0.112 and earlier. Versions are `1.0.N`; channels are the npm tags `latest`, `prerelease` and `unstable`. Its RPC methods are all `experimental`, so breaking diffs are expected.
- **OpenCode:** baseline 2.6.3 (tag `v2.6.3` of `github.com/anomalyco/opencode`). npm packages are `@opencode/*`, all on the same version; the old `opencode-ai` and `@opencode-ai/*` are the 1.x line. There is no protocol version, and routes under `/api/experimental` can change in any release.

## Running an analysis

Follow `process/version-analysis.md`: the phases, agent roles, gates, evidence rules and the differential spec template. Use the `analyze-cli-versions` skill (`.claude/skills/analyze-cli-versions/SKILL.md`); section 10 covers the Copilot CLI and section 11 covers OpenCode. It covers fetching and verifying packages, manifests, diffs, changelogs, runtime recordings, scrubbing, triage and the docs to update. The pipeline design is in:

- `verification/static.md`
- `verification/runtime.md`
- `verification/triage.md`

## Where things go

| Output | Path | Naming |
| --- | --- | --- |
| Surface manifests | `verification/manifests/` | `sdk-0.3.N`, `sdkmjs-0.3.N`, `bin-darwin-2.1.N`, `ext-2.1.N`, `settings-schema-2.1.N` (`.json`) |
| Surface diffs | `verification/` | `diff-{sdk,sdkmjs,bin,ext,settings}-<old>-<new>.{md,json}`, using the last three digits (`311-326`) |
| Changelog cross-checks | `verification/` | `changelog-{cli,sdk}-<old>-<new>.json` |
| Recordings | `verification/runs/v2.1.N/` | Written by `compare.sh`; never re-run into an existing folder |
| Adoption reports | spec › "CLI change verification" | `### Adoption report: 2.1.A → 2.1.B` |
| Differential spec, one per version step | `spec/differentials/<product>-<old>-to-<new>.md` (`claude-2.1.A-to-2.1.B`, `copilot-1.0.A-to-1.0.B`, `opencode-A-to-B`) | Template in `process/version-analysis.md` §8. `spec/stable-2.1.311-to-2.1.326.md` predates the folder and is the model |
| Superseded editions of the spec and design | `spec/history/`, `design/history/` | `<name>-<baseline>`; made when the baseline moves, with the diagrams they show, then left alone |
| Drift summary | design, section 16 (`id="drift"`) | One bullet list per version step |
| Copilot manifests, diffs, changelogs | `verification/manifests/`, `verification/` | `copilot-1.0.N.json`; `diff-copilot-<old>-<new>.{md,json}` and `changelog-copilot-<old>-<new>.json` with full versions (`1.0.116-1.0.117`) |
| Copilot recordings | `verification/runs/copilot-1.0.N/` | `help/` (saved help pages, the input to `--help-dir`) and `handshake/` |
| OpenCode manifests, diffs | `verification/manifests/`, `verification/` | `opencode-<ver>.json`; `diff-opencode-<old>-<new>.{md,json}` with full versions |
| OpenCode recordings | `verification/runs/opencode-<ver>/` | `help/`, `server/<scenario>/` and `live/<scenario>/` (written by `tools/opencode-record.py`, which refuses to overwrite). `live/` uses a real local model (`RECORD_LOCAL_MODEL`), so never diff it between versions |
| OpenCode API reference | `spec/opencode-api-reference.md` | Written by `tools/opencode-reference.py` from the binary's own `/openapi.json`; covers the baseline version only |
| Research notes | `research/` (`research/claude-code/` per-step analyst reports, `research/desktop/`, `research/copilot/`, `research/opencode/`) | Claim by claim, each with evidence |

Triage classes: B (breaking), R (renders badly or needs a change), A (adoption), I (ignorable), U (unclassified, needs a person). Stability tags are Stable (public `.d.ts`, schema or `--help`), Observed (only the official extension or SDK code uses it) and Internal (only in the binary).

## Rules for a public repo

- **No personal data.** Never commit an email address, a login name, a home path or the names of other local projects.
  - Before staging, run `python3 -I tools/scrub-run.py verification/runs/v<new>`.
  - Then run `python3 -I tools/scrub-run.py --check <every staged file>`.
  - Both work out what to remove from the current machine; never hard-code personal values in any file.
- **No third-party binaries or packages.**
  - `reference/` is gitignored apart from `reference/changelogs/`.
  - It holds CLI binaries, SDK packages and VSIX downloads; never commit them.
  - Diagram PNGs are the only binaries committed; each `.svg` beside its PNG is the source.
- `verification/runs/**/{config,cwd,home}/` and `latest` symlinks are gitignored; keep it that way.
- Runs are free and hermetic: a local fake Messages API (`verification/mock-api.mjs`), a throwaway config directory and no inherited `CLAUDE*` / `ANTHROPIC*` variables. Paid scenarios (`--allow-spend`) only when the user asks.
- Commit and push only when asked. Don't push `backup/*` branches or `refs/original`.

## Writing the docs

- Spec and design describe observed behaviour, with the version each item appeared in ("2.1.325+").
- Every claim cites its evidence (a diff file, a recording, a bundle).
- Unverified items are marked as such.
- The design HTML must stay well-formed: section numbers, the table of contents and cross-references ("section 16") have to agree after any renumbering.

## Shell notes

- `grep` may be ugrep on this machine; use `/usr/bin/grep` (in ugrep, `-Z` means fuzzy, not null-separated).
- In zsh, never name a variable `path` (it is tied to `PATH`), and `$VAR` holding a command with arguments is not word-split.
- `verification/probe.mjs` has no `--help`. Run without `--bin` and `--hermetic`, it drives the installed `claude` against real config. Always pass both.
- Run Python with `-I` on downloaded material, and keep scripts outside the folders being read.
- This machine has no `timeout` command; use `perl -e 'alarm 20; exec @ARGV' …` as `tools/collect-copilot-help.sh` does.
- Running the `copilot` binary for anything but help text needs `env -i`, a throwaway `HOME`, `COPILOT_OFFLINE=true` and `--no-auto-update`; otherwise a newer cached version may run, or it may use your login.
- Run the `opencode` binary only through `tools/opencode-record.py`, `tools/collect-opencode-help.sh` and `tools/opencode-reference.py --fetch`. Run directly, many subcommands start or replace the user's background service and read their real sessions. It also probes local model servers such as Ollama, whose model names would end up in a recording.
