---
name: analyze-cli-versions
description: Analyze one or more Claude Code CLI, GitHub Copilot CLI or OpenCode versions against the tracked baseline. Fetches and verifies the CLI binary, Agent SDK and VS Code extension; builds surface manifests; diffs them; cross-checks changelogs; records the free mock-API scenarios and probe; scrubs the recordings; triages every change; and writes the adoption report, stable differential and doc updates. Use when asked to compare, analyze, track or catalog a new `claude`, `copilot` or `opencode` CLI version, or to diff two versions' command, argument or protocol surface.
argument-hint: "<new-version>... [--against <old-version>]"
---

# Analyze CLI versions (Claude Code; Copilot CLI in section 10; OpenCode in section 11)

Arguments:

- **New versions:** one or more CLI versions, such as `2.1.332`, or the npm tags `stable` and `latest`.
- **Base:** optional, given as `--against <old>`. By default, compare each new version with:
  - the baseline in `CLAUDE.md`;
  - the newest version already in `verification/manifests/`.

**Follow `process/version-analysis.md`.** It defines the phases, the agent team, the gates each phase must pass, the evidence rules and the differential spec template. This skill holds the commands for each phase.

Do every step for each new version. Work from the repo root. Put intermediate files in the session scratchpad and keep downloads under `reference/`, which is gitignored.

Below, `N` stands for the patch number of the version being added (`2.1.N`, SDK `0.3.N`), and `O` for the version it is compared with.

## 0. Resolve versions

```sh
npm view @anthropic-ai/claude-code dist-tags
npm view @anthropic-ai/claude-agent-sdk dist-tags
npm view @anthropic-ai/claude-agent-sdk@0.3.N claudeCodeVersion dist.tarball dist.integrity
```

- Resolve tags to numbers.
- Confirm that `claudeCodeVersion` is `2.1.N`.
- Record which version npm currently tags `stable`, with today's date.
- Stop if `verification/runs/v2.1.N/` already exists. Never record into an existing folder.

## 1. Fetch and verify the reference material

The host platform is `darwin-arm64` here. Use the matching platform package elsewhere.

```sh
R=reference
mkdir -p $R/sdk-pkgs/v0.3.N $R/cli-bins/2.1.N/x $R/vsix-2.1.N/x
(cd $R/sdk-pkgs && npm pack @anthropic-ai/claude-agent-sdk@0.3.N --json)
(cd $R/cli-bins/2.1.N && npm pack @anthropic-ai/claude-agent-sdk-darwin-arm64@0.3.N --json)
tar -xzf $R/sdk-pkgs/anthropic-ai-claude-agent-sdk-0.3.N.tgz -C $R/sdk-pkgs/v0.3.N
tar -xzf $R/cli-bins/2.1.N/anthropic-ai-claude-agent-sdk-darwin-arm64-0.3.N.tgz -C $R/cli-bins/2.1.N/x
```

Verify all of the following, and record the results for the report:

- Each tarball's `integrity` from `npm pack --json` equals `npm view … dist.integrity`.
- The SHA-256 of `$R/cli-bins/2.1.N/x/package/claude` equals `platforms["darwin-arm64"].checksum` in `$R/sdk-pkgs/v0.3.N/package/manifest.json`.

Then fetch the VS Code extension. The marketplace serves the download gzip-wrapped:

```sh
curl -sSL --fail -o $R/vsix-2.1.N/c.vsix.gz \
  'https://marketplace.visualstudio.com/_apis/public/gallery/publishers/anthropic/vsextensions/claude-code/2.1.N/vspackage?targetPlatform=darwin-arm64'
gunzip $R/vsix-2.1.N/c.vsix.gz && unzip -q $R/vsix-2.1.N/c.vsix -d $R/vsix-2.1.N/x
```

- Check that `extension/package.json` reports version `2.1.N`.
- Check that `extension/resources/native-binary/claude` has the same SHA-256 as the npm binary.
- If no extension was published for this version, say so in the report and skip the extension diffs.
- `reference/vsix-*/` is already gitignored.

## 2. Surface manifests

```sh
R=reference M=verification/manifests
node tools/extract-sdk.mjs $R/sdk-pkgs/v0.3.N/package > $M/sdk-0.3.N.json
python3 -I tools/extract-bundle.py $R/sdk-pkgs/v0.3.N/package/sdk.mjs sdkmjs --version 0.3.N > $M/sdkmjs-0.3.N.json
python3 -I tools/extract-bundle.py $R/cli-bins/2.1.N/x/package/claude bin-darwin --version 2.1.N > $M/bin-darwin-2.1.N.json
python3 -I tools/extract-bundle.py $R/vsix-2.1.N/x/extension/extension.js vsix-ext --version 2.1.N > $M/ext-2.1.N.json
python3 -I tools/extract-settings-schema.py $R/vsix-2.1.N/x/extension/claude-code-settings.schema.json 2.1.N > $M/settings-schema-2.1.N.json
```

- **From 2.1.339 the binary has no readable JavaScript**, and the `bin-darwin` line above yields no flags or commands. Save the help pages first, then build that manifest by presence. The old side needs its binary and its manifest:

  ```sh
  tools/collect-claude-help.sh $R/cli-bins/2.1.N/x/package/claude verification/runs/v2.1.N/help
  python3 -I tools/extract-bundle-pool.py $R/cli-bins/2.1.O/x/package/claude $M/bin-darwin-2.1.O.json $R/cli-bins/2.1.N/x/package/claude \
    --names $R/vsix-2.1.N/x/extension/{extension.js,webview/index.js} $R/sdk-pkgs/v0.3.N/package/{sdk.mjs,sdk.d.ts} \
            verification/runs/v2.1.N/help/*.txt reference/changelogs/CHANGELOG.md \
    --help-page verification/runs/v2.1.N/help/claude.txt --version 2.1.N -o $M/bin-darwin-2.1.N.json
  ```

  Refresh the changelogs (step 4) before this. It takes about a minute.
- Save the old version's help pages too if they are missing, and compare the two folders with `diff -r`.
- If a manifest for the old side is missing (for example `sdkmjs-0.3.O`), build it the same way from its reference folder.
- Check that every file parses as JSON.

## 3. Diffs

Name each output after the last three digits of each version, as in `diff-sdk-311-326`. For each kind:

| Kind | Old manifest | New manifest |
| --- | --- | --- |
| `sdk` | `sdk-0.3.O` | `sdk-0.3.N` |
| `sdkmjs` | `sdkmjs-0.3.O` | `sdkmjs-0.3.N` |
| `bin` | `bin-darwin-2.1.O` | `bin-darwin-2.1.N` |
| `ext` | `ext-2.1.O` | `ext-2.1.N` |
| `settings` | `settings-schema-2.1.O` | `settings-schema-2.1.N` |

Run, from `verification/`:

```sh
python3 -I ../tools/diff-manifest.py manifests/<old>.json manifests/<new>.json        > diff-<kind>-O-N.md
python3 -I ../tools/diff-manifest.py manifests/<old>.json manifests/<new>.json --json > diff-<kind>-O-N.json
```

The bundle manifests don't capture the extension's behaviour. For that, read both `extension.js` files directly and compare:

- the `query()` options object (search for `enableFileCheckpointing:!0`);
- spawn flags and environment;
- `request({subtype:"…"})` and `subtype==="…"` literals in both `extension.js` and `webview/index.js`;
- `package.json` settings, commands and keybindings.

## 4. Changelogs

```sh
curl -sSL -o reference/changelogs/CHANGELOG.md https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md
curl -sSL -o reference/changelogs/SDK-CHANGELOG.md https://raw.githubusercontent.com/anthropics/claude-agent-sdk-typescript/main/CHANGELOG.md
cd verification
python3 -I ../tools/extract-changelog.py ../reference/changelogs/CHANGELOG.md 2.1.O 2.1.N --diff diff-bin-O-N.json > changelog-cli-O-N.json
python3 -I ../tools/extract-changelog.py ../reference/changelogs/SDK-CHANGELOG.md 0.3.O 0.3.N --diff diff-sdk-O-N.json > changelog-sdk-O-N.json
```

From `crossCheck`, note which surface changes the changelogs explain and which are silent. The silent ones go in the report.

## 5. Runtime recordings

These are free and deterministic. Use a port nobody else is using.

```sh
cd verification
node mock-api.mjs --port 8793 --log <scratchpad>/mock-N.ndjson > <scratchpad>/mock-N.out 2>&1 &
MOCK=http://127.0.0.1:8793 ./compare.sh 2.1.N "$PWD/../reference/cli-bins/2.1.N/x/package/claude"
pkill -f 'mock-api.mjs --port 8793'
rm -rf ../probe-cwd
```

`compare.sh` prints `<scenario> exit <code>` for each scenario. Any non-zero exit is a finding: investigate it before triage.

Next, diff like for like. Older run folders may have fewer scenarios, so build shapes from only the scenarios both versions have, in the scratchpad:

```sh
S=<scratchpad>/rt; mkdir -p $S
# For each version, list runs/v<ver>/mock/<scenario>/transcript.ndjson for the common scenarios, then:
node shape.mjs infer $S/shapes-O.json <old transcripts...>
node shape.mjs infer $S/shapes-N.json <new transcripts...>
node shape.mjs diff  $S/shapes-O.json $S/shapes-N.json
# Sequences: node shape.mjs seq <transcript> for each scenario on both sides, then diff the files.
node shape.mjs catdiff runs/v2.1.O/hermetic.catalog.json runs/v2.1.N/hermetic.catalog.json
```

- Classify sequence differences as protocol changes or timing: reply order, collapsed deltas, races.
- Two runs of the same version should diff empty. If they don't, the normalizer is leaking noise.

## 6. Scrub the recordings

```sh
python3 -I tools/scrub-run.py verification/runs/v2.1.N
python3 -I tools/scrub-run.py --check verification/runs/v2.1.N   # must report 0 hits
```

- The scrubber works out the login name, home path and git email from the machine it runs on.
- Set `SCRUB_EXTRA=name1,name2` for any other names that must not appear, such as other projects.
- Never write those values into a file in this repo.
- Check that the recordings still parse as JSON afterwards.

## 7. Triage

- Classify every diff entry and runtime finding as B, R, A, I or U, following `verification/triage.md`.
- Judge each one against what the spec consumes: the messages it renders, the fields it reads, the control requests it sends or answers, and the flags it passes.
- Move an item up to A when the official extension started using it.
- Treat changelog lines with no matching surface change as U candidates.

Verdict:

- **Ready:** there are no B or U items, or each has a documented workaround.
- **Blocked:** anything else.

## 8. Write it up

1. **Adoption report.** Add a `### Adoption report: 2.1.O → 2.1.N` to the spec's "CLI change verification" section, after the last report. Follow the existing reports:
   - the verdict line;
   - the verification evidence (hashes, scenario count, date);
   - a table with columns Class / Item / Evidence / Plugin action;
   - the changelog cross-check.
2. **Spec body.** Where an item changes a rule the spec states, edit that part and tag it with the version (for example "2.1.N+"). Update the "Release gating" line.
3. **Design.** In section 16 (`id="drift"`), add a bullet list for the step and update the "tested and Ready" line. If a new feature needs UI, add a feature-map row.
4. **Differential spec.** Write `spec/differentials/claude-2.1.O-to-2.1.N.md` from the template in `process/version-analysis.md` §8, and link it from `README.md`. If the new version is an npm stable release, also write one from the previous stable. `spec/stable-2.1.311-to-2.1.326.md` is the model.
5. **README.** Update the "Versions tracked" table.
6. **CLAUDE.md.** Update the tracked versions, or the baseline if the user moved it.

Moving the baseline is more than a version number. First freeze the current spec and design in `spec/history/` and `design/history/` (`<name>-<old baseline>`, with a banner, their diagrams and fixed links). Then re-check every fact stated about "the reference" against the new extension and SDK, and write the evidence to `research/extension-2.1.N.md`. Keep version tags as "since" markers, and leave old adoption reports as written.

## 9. Validate before handing back

- Every new or changed `.json` parses.
- The design HTML is well-formed, and its section numbers, table of contents and cross-references agree.
- Every relative link in changed Markdown resolves.
- `python3 -I tools/scrub-run.py --check` passes on every new or changed file.
- `git status` shows nothing under `reference/` except `reference/changelogs/`, no binaries, and no files over 3 MB (Copilot manifests are about 2.1 MB).

Then report to the user:

- the verdict;
- the B and R items, with the action each needs;
- the top A items;
- anything left as U;
- what npm tags `stable` and `latest` today.

Commit and push only when the user asks.

## 10. GitHub Copilot CLI

Use this section instead of steps 0–8 when the versions are Copilot CLI versions (`1.0.N`, or `copilot latest` / `copilot prerelease`). The current baseline is in `CLAUDE.md`. Compare with the newest `verification/manifests/copilot-*.json`.

1. **Resolve.** Run `npm view @github/copilot dist-tags`. For the SDK that pairs with a version, check `npm view @microsoft/copilot-sdk version copilotCliVersion`. A prerelease `1.0.N-K` pairs with an SDK preview, `2.0.(N-113)-preview.K`; the commands below work with it unchanged. Compare the next plain release with the last plain one, not only with a prerelease.
2. **Fetch and verify.**

   ```sh
   V=1.0.N R=reference/copilot-$V; mkdir -p $R/loader $R/bin
   (cd $R && npm pack @github/copilot@$V --json > pack-loader.json && npm pack @github/copilot-darwin-arm64@$V --json > pack-bin.json)
   npm view @github/copilot@$V dist.integrity; npm view @github/copilot-darwin-arm64@$V dist.integrity   # must match pack-*.json
   tar -xzf $R/github-copilot-$V.tgz -C $R/loader; tar -xzf $R/github-copilot-darwin-arm64-$V.tgz -C $R/bin
   python3 -I tools/extract-copilot-sea.py $R/bin/package/copilot $R
   ```

   Also `npm pack` the matching `@microsoft/copilot-sdk` into `$R/sdk-microsoft_copilot-sdk_<ver>/` and unpack it.
3. **Help pages.** Run `tools/collect-copilot-help.sh $R/bin/package/copilot verification/runs/copilot-$V/help`. Keep the pages in the repo: they are the second signal for gate 3 and the input to `--help-dir`, and scratchpad copies can be cleared mid-run. It is hermetic and runs only help, version and topic commands. Never run the binary any other way without `env -i`, a throwaway `HOME`, `COPILOT_OFFLINE=true` and `--no-auto-update`.
4. **Manifest.**

   ```sh
   python3 -I tools/extract-copilot.py $R/app/package --sea-blob $R/sea-blob.json \
     --sdk $R/sdk-microsoft_copilot-sdk_<ver>/package --help-dir verification/runs/copilot-$V/help > verification/manifests/copilot-$V.json
   ```

   Always pass `--help-dir`. The `config` topic is rendered at run time, so the embedded copy can miss settings. Run the extractor twice and confirm the output is byte-identical.
5. **Diff and changelog.** From `verification/`:

   ```sh
   python3 -I ../tools/diff-manifest.py manifests/copilot-<old>.json manifests/copilot-$V.json [--json] > diff-copilot-<old>-$V.{md,json}
   python3 -I ../tools/extract-copilot-changelog.py ../reference/copilot-$V/app/package/changelog.json <old> $V --diff diff-copilot-<old>-$V.json > changelog-copilot-<old>-$V.json
   ```

   Also diff the saved help pages directly (`diff -r`): text changes there are the clearest user-facing changes.
6. **Handshake.** Run `python3 -I tools/copilot-handshake.py <abs path to binary> <scratch dir with home/ and cwd/> verification/runs/copilot-$V/handshake/transcript.jsonl` and `tools/copilot-acp-init.py` the same way (`acp-initialize.jsonl`): offline, no login, only `connect`, `ping`, `status.get`, `session.list` and `runtime.shutdown`. Save the result to `verification/runs/copilot-$V/handshake/`, then scrub it (step 6 above).
7. **Triage and write up.** Classify the changes as above:
   - every RPC method is `experimental`, so a removed or renamed method is B only if a host would call it;
   - `internal` items are I.

   Then write `spec/differentials/copilot-1.0.<old>-to-1.0.N.md` from the template in `process/version-analysis.md` §8, and update:
   - section 7 of `spec/copilot-cli-spec.md` with the new version's headline;
   - `research/copilot/versioning.md` §4;
   - the Copilot table in `README.md`;
   - the Copilot line in `CLAUDE.md` if the baseline moves.
8. **Validate** as in step 9.

## 11. OpenCode

Use this section instead of steps 0–8 when the versions are OpenCode versions (`2.6.N`, or `opencode latest`). The baseline is in `CLAUDE.md`. Compare with the newest `verification/manifests/opencode-*.json`. Never run the binary except through the two tools below: run directly, it can start or replace the user's background service.

1. **Resolve.** `npm view @opencode/cli dist-tags`. Use the `@opencode` scope; `opencode-ai` is the old 1.x line. The source is `github.com/anomalyco/opencode`, tag `v<version>`.
2. **Fetch and verify.** `reference/opencode-*/` is gitignored.

   ```sh
   V=2.6.N R=reference/opencode-$V; mkdir -p $R/bin/app $R/npm
   git clone --depth 1 --branch v$V https://github.com/anomalyco/opencode $R/src
   gh release download v$V -R anomalyco/opencode -p opencode-darwin-arm64.zip -p SHA256SUMS -D $R/bin
   (cd $R/bin && shasum -a 256 opencode-darwin-arm64.zip && /usr/bin/grep darwin-arm64.zip SHA256SUMS)   # must match
   unzip -q $R/bin/opencode-darwin-arm64.zip -d $R/bin/app
   (cd $R/npm && for p in cli cli-darwin-arm64 client protocol sdk; do npm pack @opencode/$p@$V --json > $p.json; done)
   npm view @opencode/cli@$V dist.integrity                                                             # and the other four
   ```

   Unpack each tarball into its own folder. The npm darwin-arm64 binary and the GitHub one must have the same SHA-256.
3. **Help pages and recordings.** Both are hermetic and free. The recorder takes absolute paths to the binary.

   ```sh
   O=verification/runs/opencode-$V
   tools/collect-opencode-help.sh $PWD/$R/bin/app/opencode $O/help
   python3 -I tools/opencode-record.py $PWD/$R/bin/app/opencode $O/server
   python3 -I tools/opencode-record.py $PWD/$R/bin/app/opencode <scratchpad>/second     # same results expected
   # optional, with the user's agreement: a real model served by Ollama; scrub the result, never diff it
   RECORD_LOCAL_MODEL=<model> python3 -I tools/opencode-record.py $PWD/$R/bin/app/opencode $O/live
   python3 -I tools/scrub-run.py $O/live
   python3 -I tools/scrub-run.py --check $(find $O -type f)
   ```

   - Every scenario must pass in both runs. All 67 did for 2.6.3. Event sequences may differ only in the number of text deltas.
   - Check that `/api/model` in the recordings lists only `mock/mock`. Anything else means a local model server leaked in.
4. **Manifest.** Build it twice; the files must be identical.

   ```sh
   python3 -I tools/extract-opencode.py $R/src --version $V --help-dir $O/help \
     --model-tools $O/server/model-tools.json -o verification/manifests/opencode-$V.json
   ```
5. **Diff.** Run `diff-manifest.py` on the two manifests into `verification/diff-opencode-<old>-$V.{md,json}`. Confirm with a second signal: `diff -r` of the help pages, and a diff of `packages/protocol/openapi.json` between the two tags.
6. **Analyze, triage and write up.** Use the four OpenCode analyst rows in the process document.
   - Class B only what a driver following `spec/opencode-spec.md` calls or reads.
   - Re-check these each time, because the spec depends on them: the terminal `session.execution.*` events, `persist` in `packages/core/src/bus.ts` (whether the log route replays), the default permission rules, and how the terminal UI replaces a background service of another version.

   Then write `spec/differentials/opencode-<old>-to-$V.md`, and update `spec/opencode-spec.md`, `README.md` and, if the baseline moves, `CLAUDE.md`.

   If the baseline moves, also regenerate the API reference and try the example driver against the new binary, with a throwaway `HOME` and either a mock or the agreed local model:

   ```sh
   python3 -I tools/opencode-reference.py --fetch $PWD/$R/bin/app/opencode $R/openapi.json
   python3 -I tools/opencode-reference.py $R/openapi.json --version $V \
     --model-tools $O/server/model-tools.json -o spec/opencode-api-reference.md
   (cd spec/opencode-driver-example && go vet . && go build -o <scratchpad>/driver .)
   ```

   The spec must stay sufficient without the source. After a large rewrite, test that: give a fresh agent only the spec, the reference and a sandboxed binary, have it build a driver, and fix every gap it reports.
7. **Validate** as in step 9.
