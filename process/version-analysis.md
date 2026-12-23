# Version analysis process

This is the process an agent team follows to analyze a new version of a tracked product and publish a **differential spec**: a document listing everything that changed from the previously tracked version, with evidence, and what a host program must do about it.

It covers three products:

| Product | Surfaces analyzed | Versions |
| --- | --- | --- |
| **Claude Code** | CLI binary, Agent SDK (TypeScript), official VS Code extension | CLI `2.1.N`, SDK `0.3.N`, extension `2.1.N` |
| **GitHub Copilot CLI** | CLI (loader, SEA binary, embedded app), SDK (`@microsoft/copilot-sdk`) | CLI `1.0.N`, SDK `2.0.M` |
| **OpenCode** | Source at the release tag, CLI binary, HTTP API and event stream | One version for all packages, `2.6.N` |

How this document relates to the others:

- **This document** defines the phases, the agent roles, the gates, the evidence rules and the templates. It is the authority on *what must be true* before a result is published.
- **The `analyze-cli-versions` skill** (`.claude/skills/analyze-cli-versions/SKILL.md`) holds the exact commands. Sections are cited below as "skill §N".
- **`process/version-analysis.html`** is a visual guide to this document. When the process changes, update both.
- **`CLAUDE.md`** holds the repo rules (public repo, no personal data, no binaries) and the current baselines.
- **`verification/triage.md`**, **`static.md`** and **`runtime.md`** hold the design of the triage rules and the pipelines.

## 1. Principles

These rules apply in every phase. Each one exists because skipping it produced a wrong result at least once.

1. **Evidence or it didn't happen.** Every claim in a published document is backed by a diff entry, a recording, a help page, or a quoted literal in a named file. Claims are tagged **Verified** (the literal or recording exists) or **Inferred** (assembled from structure or naming). Inferred claims say so in the text.
2. **"No change" is a claim too.** A report that a surface did not change needs the same evidence as a report that it did. Confirm it with a second, independent signal. Example: the first Copilot manifest diff reported no help-text changes; a direct `diff -r` of the saved help pages showed five changed topics and a new setting.
3. **Compare like with like.** Diff only scenarios, sections and files that exist on both sides. Older run folders have fewer scenarios; stale shape files produce false "new" items.
4. **Deterministic or discarded.** Run every extractor twice and require byte-identical output. Two runtime runs of the same version must diff empty. If not, fix the noise before diffing versions.
5. **Hermetic, free, offline where possible.** Binaries under test run with an empty environment, a throwaway `HOME`, no credentials and auto-update off. No prompt reaches a hosted model unless the user explicitly asks for paid scenarios. A model served on this machine is free and may be used when the user agrees; name only that model in the recording.
6. **Diff against what was last tracked,** not N−1. Version numbers are skipped.
7. **Counts come from data.** Every number in a document is recomputed from the diff or manifest files at write time, not copied from an agent's summary.
8. **The lead verifies; agents don't self-certify.** The lead re-checks key claims from every agent report against the source material before using them (section 6).
9. **Downloaded material is untrusted.** Verify integrity first. Read it with `python3 -I`. Keep scripts outside the folders being read. Never execute extracted code.
10. **Nothing personal, nothing proprietary, in git.** Scrub recordings; run the identity check on every staged file; `reference/` stays local.
11. **Commit and push only when the user asks.**

## 2. Inputs and outputs

**Inputs:** the product, one or more new versions (numbers or npm tags), and optionally the version to compare against. Defaults are in section 4.

**Outputs for each version step `OLD → NEW`:**

| Output | Claude Code | Copilot CLI |
| --- | --- | --- |
| Reference material (local only) | `reference/cli-bins/`, `sdk-pkgs/`, `vsix-<ver>/` | `reference/copilot-<ver>/` |
| Manifests | `verification/manifests/{sdk,sdkmjs,bin-darwin,ext,settings-schema}-<ver>.json` | `verification/manifests/copilot-<ver>.json` |
| Diffs | `verification/diff-{sdk,sdkmjs,bin,ext,settings}-O-N.{md,json}` | `verification/diff-copilot-<old>-<new>.{md,json}` |
| Changelog cross-check | `verification/changelog-{cli,sdk}-O-N.json` | `verification/changelog-copilot-<old>-<new>.json` |
| Recordings | `verification/runs/v2.1.N/` (38 scenarios + probe + `help/`) | `verification/runs/copilot-<ver>/handshake/` |
| Research notes (when a surface needs fresh study) | `research/…` | `research/copilot/…` |
| **Differential spec** | `spec/differentials/claude-2.1.O-to-2.1.N.md` | `spec/differentials/copilot-1.0.O-to-1.0.N.md` |
| Standing docs updated | spec (adoption report, tagged rules, release gating), design section 16, README, CLAUDE.md | `spec/copilot-cli-spec.md` §7 and any changed section, `research/copilot/versioning.md` §4, README, CLAUDE.md |

The differential spec is the main deliverable. The one written before this process existed, `spec/stable-2.1.311-to-2.1.326.md`, stays where it is and is the model for the format.

**OpenCode** follows the same layout:

- Reference material: `reference/opencode-<ver>/`.
- Manifest: `verification/manifests/opencode-<ver>.json`; diffs: `verification/diff-opencode-<old>-<new>.{md,json}`.
- Recordings: `verification/runs/opencode-<ver>/{help,server}/` (67 scenarios), and optionally `live/` (7 scenarios with a real model served locally; not for diffing).
- Research notes: `research/opencode/`.
- Differential spec: `spec/differentials/opencode-<old>-to-<new>.md`.
- Standing docs: `spec/opencode-spec.md`, `spec/opencode-api-reference.md` (generated by `tools/opencode-reference.py`), `spec/opencode-driver-example/`, README, CLAUDE.md.

**The first version of a product has nothing to diff against.** Skip phase 3 and the changelog cross-check, and write a product spec instead of a differential. Every other phase and gate still applies.

## 3. The team

One **lead** owns the run. The lead does the sequential phases itself and fans out the analysis in phase 5.

| Role | Does | Phase |
| --- | --- | --- |
| Lead | Resolve, fetch, verify, extract, diff, record; brief the analysts; verify their reports; triage; write; validate | all |
| Surface analysts (parallel) | One per surface. Read the diff for that surface and the source material, explain each change, tag evidence | 5 |
| Reviewer (independent) | Gets the draft differential spec and the evidence files, not the lead's reasoning. Tries to falsify it | 6 |

**Analyst assignments.** Use one agent per row. Merge rows for a small step (fewer than about 30 diff entries in total); never split one row across agents.

| Product | Analyst | Reads | Answers |
| --- | --- | --- | --- |
| Claude | SDK | `diff-sdk`, `diff-sdkmjs`, both `sdk.d.ts` / `sdk-tools.d.ts` / `sdk.mjs` | New, changed and removed messages, control requests, options, `Query` methods, tool types, exports; SDK behaviour changes in `sdk.mjs` |
| Claude | CLI binary | `diff-bin`, `diff-settings`, both `--help` texts, binary strings | Flags, hidden flags, slash commands, environment variables, wire literals, settings |
| Claude | VS Code extension | `diff-ext`, both `extension.js`, `webview/index.js`, `package.json` | The `query()` options, spawn flags and environment, control subtypes sent and handled, dialog kinds, settings, commands, keybindings |
| Claude | Runtime | `runs/vO`, `runs/vN`, shape and sequence diffs, catalog diff | Shape changes per message, sequence changes classed as protocol or timing, failing scenarios |
| Claude | Changelog | both changelogs, `changelog-*.json` | Which changes are explained, which are silent, which changelog lines have no matching surface change |
| Copilot | Command line | saved help pages for both versions (`diff -r`), `helpFlags`, `helpSubcommands`, `helpTopics`, `configKeys`, `envVars` sections | Flags, subcommands, settings, environment, every help-text change in plain words |
| Copilot | Protocol and SDK | `rpcMethods`, `sessionEvents`, `schemaTypes`, `schemaEnums`, `sdkExports` sections; both `api.schema.json` and `session-events.schema.json`; the SDK `.d.ts` | Methods and events added, removed, changed; breaking changes and who they affect; protocol version; which SDK pairs with the CLI |
| Copilot | Runtime | `builtinTools`, `nativeToolSchemas`, `builtinAgents`, `builtinSkills`, `plugins`, `slashCommands` sections; `definitions/`, `plugins/`, `runtime.node` strings | Tools, agents, skills, plugins, hooks, MCP behaviour |
| Copilot | Changelog | `changelog.json`, `changelog-copilot-*.json` | As for Claude |
| OpenCode | Transport | `httpOperations`, `packages/server`, `packages/client`, `packages/cli` service code | Launch, auth, streaming, service lifecycle, ACP |
| OpenCode | Sessions | `events`, `schemaTypes`, `packages/core/src/session*`, recordings | Turn lifecycle, events, permissions, forms, errors, recovery |
| OpenCode | Command line | help pages, `helpFlags`, `configKeys`, `envVars` | Commands, `run` output, configuration, environment |
| OpenCode | Runtime | `modelTools`, tool, agent, skill and plugin source, the TUI | What a host must render or provide |

**The analyst brief.** Every brief contains, in this order:

1. The goal and the version step.
2. What to read first: `CLAUDE.md`, this document's sections 1 and 7, and the standing spec section for that surface.
3. The exact material: paths to the diff files, manifests and reference folders. Never ask an agent to re-download.
4. The scope: the questions from the table above, and what is out of scope (other analysts' rows).
5. The rules: read-only under the repo and `reference/`; no user data (`~/.claude`, `~/.copilot`, `~/.config/opencode`, `~/.local/share/opencode`, app data); binaries only as allowed in section 5 phase 4; scripts in a named scratchpad folder; `/usr/bin/grep`, `python3 -I`.
6. The output: the report in the evidence format (section 7), with a 5-line summary at the top and a "Not determined" section at the end, returned **as the agent's final message**. Subagents can't write report files (the harness refuses), so the lead saves each report under `research/` and runs the identity check on it.
7. The final message: key findings and open questions, nothing else.

If an agent is interrupted, resume it from its scratchpad notes; don't restart it.

## 4. Scope rules

- **Which version to compare against.**
  - Always the newest version already in `verification/manifests/` for that product.
  - Claude also compares against the baseline in `CLAUDE.md` when the new version is an npm `stable` release.
- **Several new versions at once.** Process them oldest first, each against the one before it. Write one differential spec per step.
- **Stable releases (Claude).** Record what npm tags `stable`, `latest` and `next` on the day. When the new version is tagged `stable`, also write a stable-to-stable differential from the previous stable.
- **Channels (Copilot).** Track plain `1.0.N` versions (npm `latest`). Prereleases (`1.0.N-M`) and `unstable` builds are analyzed only on request.
- **Channels (OpenCode).** Track plain releases (npm `latest`). `beta` and `dev` builds are analyzed only on request.
- **Missing artifacts.** If one surface has no release for this version (for example no VS Code extension), say so in the differential spec and skip that surface. Don't substitute a neighbouring version silently.

## 5. Phases and gates

A phase is finished only when its gate holds. Record the gate results; they go in the differential spec's "How this was measured" table.

### Phase 0: Resolve

- Resolve tags to version numbers. Record the dist-tags and the date.
- Claude: confirm `claudeCodeVersion` in the SDK's `package.json` equals the CLI version.
- Copilot: find the SDK that pairs with the CLI (`copilotCliVersion` in `@microsoft/copilot-sdk`).
- OpenCode: resolve the git tag to a commit, and confirm the npm packages exist at the same version.
- Commands: skill §0 (Claude), §10.1 (Copilot), §11.1 (OpenCode).

**Gate 0:** the version numbers are fixed, and no recording folder for the new version exists yet.

### Phase 1: Acquire and verify

- Download with `npm pack` into `reference/` (and the VS Code extension from the marketplace for Claude).
- Commands: skill §1 (Claude), §10.2 (Copilot), §11.2 (OpenCode).

**Gate 1 (all must hold; record each hash):**

| Check | Claude | Copilot |
| --- | --- | --- |
| Tarball integrity equals `npm view … dist.integrity` | SDK and binary packages | loader, platform package, SDK |
| Binary matches the vendor's own checksum | SHA-256 equals `manifest.json` `platforms[…].checksum` | not published; record the SHA-256 |
| Bundled copies agree | the extension's `native-binary/claude` equals the npm binary | the SDK bundled in the app equals the npm SDK, apart from its version constant |
| Declared versions agree | extension `package.json`, SDK `claudeCodeVersion` | `--version` output, `package.json`, SDK `copilotCliVersion` |
| Nothing tracked by git | `git check-ignore` on each new `reference/` folder | same |

For OpenCode: the release zip matches `SHA256SUMS`, each npm tarball matches `dist.integrity`, the npm and GitHub binaries are identical, `--version` agrees with the tag, and `reference/opencode-<ver>/` is ignored by git.

A failed integrity check stops the run. Report it to the user; don't analyze the material.

### Phase 2: Extract manifests

- Commands: skill §2 (Claude), §10.3–10.4 (Copilot), §11.3–11.4 (OpenCode, where the recordings come before the manifest because it reads the recorded tool list).
- Claude: save every help page of both versions with `tools/collect-claude-help.sh` and compare them with `diff -r`. From 2.1.339 this is the main evidence for the command line.
- Copilot: always collect the help pages first and pass `--help-dir`. The `config` topic is rendered at run time, so the copy embedded in the binary can miss settings.
- If a manifest for the old side is missing or was built by an older extractor, rebuild **both** sides with the current tools.

**Gate 2:**

- every manifest parses as JSON;
- each extractor run twice gives byte-identical output;
- section counts are plausible against the previous version (a section that drops to zero or doubles is an extractor fault until proven otherwise);
- if an extractor was changed during this run, at least two existing diffs regenerate byte-identical.

### Phase 3: Diff

- Commands: skill §3–4 (Claude), §10.5 (Copilot), §11.5 (OpenCode).
- Also diff the raw human-readable sources directly, as the independent signal for principle 2:
  - both `--help` outputs and, for Copilot, every saved help page (`diff -r`);
  - Claude: the extension's `package.json` contributions;
  - Copilot: the two schema files' method and event name lists.
- Build the changelog cross-check.

**Gate 3:**

- every manifest-diff section with zero changes is confirmed by the raw diff of the same source, or the disagreement is explained;
- every change the raw diff shows appears in the manifest diff, or is listed as a known extractor gap in the differential spec;
- impact counts (additive, neutral, breaking) are computed from the `.json` diff.

### Phase 4: Runtime

**Claude.** Record the full mock-API suite and the control-only probe, then scrub. Commands: skill §5–6.

**Copilot.** Record the offline handshake (`connect`, `ping`, `status.get`, `session.list`, `runtime.shutdown`) and the ACP `initialize`, then scrub. Commands: skill §10.6. No model turn is recorded yet; see section 10.

**OpenCode.** Record all scenarios twice with `tools/opencode-record.py`: over HTTP, with `run --format json`, over ACP, with a client-hosted tool, and with extra servers (a shared database, provider sign-in). Optionally repeat a few with a real local model (`RECORD_LOCAL_MODEL`), then scrub: a real model can print file owners and paths. Commands: skill §11.3.

Allowed ways to run a binary under test:

| Run | Conditions |
| --- | --- |
| Help and version text | `env -i`, throwaway `HOME`, stdin from `/dev/null`, 20 s limit |
| Claude scenarios and probe | `compare.sh` only: throwaway config directory, dummy API key, local mock; `probe.mjs` always with `--bin` and `--hermetic` |
| Copilot handshake | `env -i`, throwaway `HOME`, `COPILOT_OFFLINE=true`, `COPILOT_DISABLE_KEYTAR=1`, `--no-auto-update`, `--no-auto-login`; only the five methods above |
| OpenCode scenarios | `tools/opencode-record.py` only: empty environment, throwaway `HOME`, scripted model or one named local model, provider policy allowing only that model, sandbox blocking non-loopback network |
| Anything else | Not without the user's explicit request |

**Gate 4:**

- Claude: every scenario exits 0, or each failure is investigated and explained; shapes are diffed over the scenarios both versions have; sequence differences are each classed as protocol or timing; the catalog diff is reviewed.
- Copilot: the handshake reports the expected version and protocol number and exits 0.
- OpenCode: every scenario passes in both runs, and event sequences match apart from the number of text deltas.
- `scrub-run.py --check` reports 0 hits on the new run folder, and the recordings still parse.

### Phase 5: Analyze (fan out)

- Spawn the analysts from section 3 in parallel, each with a full brief.
- While they run, the lead reads the diffs itself and drafts the "What to do" list, so that its view is not only the agents' view.
- Pass findings between agents when one affects another's scope. Example: the Copilot runtime analyst found that tools live in `runtime.node`, which changed what the manifest extractor had to read.

**Gate 5:** every analyst report exists, has a summary, tags each claim Verified or Inferred, and ends with "Not determined".

### Phase 6: Verify the findings

**Lead spot-check.** For each analyst report:

1. Pick the claims the differential spec will lean on: every breaking item, every "must do" item, every "no change" statement, and at least five others.
2. Re-find each quoted literal in the cited file (`/usr/bin/grep -F` or a `python3 -I` search), or re-run the cited diff.
3. Recompute every count.
4. A claim that fails is corrected in the report and traced: fix the extractor or the brief if the fault was systematic, and rerun the affected phase.

**Independent review.** After the differential spec is drafted (phase 8), give a fresh agent the draft and the evidence paths only. Its task: pick the 10 claims most likely to be wrong, try to disprove each from the evidence, and list anything in the diffs that the draft omits. Each finding is fixed or answered in the draft.

**Gate 6:** all spot-checked claims hold or are corrected; the reviewer's findings are resolved; no number in the draft differs from the data.

### Phase 7: Triage

Classify every change, following `verification/triage.md`:

| Class | Meaning | Gate effect |
| --- | --- | --- |
| **B** Breaking | Something a host consumes was removed or changed shape, or a host now must send something new | Blocks adoption until a workaround is documented |
| **R** Requires a change | New output a host shows badly or mishandles without a change | Listed with the change needed |
| **A** Adoption | New capability worth using | Ranked |
| **I** Ignorable | Internal, or irrelevant to hosts | Collapsed |
| **U** Unclassified | Can't be judged from the evidence | Blocks until a person decides |

Stability of each item: **Stable** (public types, schema or `--help`), **Observed** (only the official extension or SDK code uses it), **Internal** (only in the binary, or marked internal by the vendor).

Product-specific rules:

- **Claude.** Judge against what the spec consumes. An item the official extension started using moves up to A. A changelog line with no matching surface change is a U candidate.
- **Copilot.** Every RPC method is marked `experimental`, so the diff tool's "breaking" label alone does not make an item B. An item is B only if a host following `spec/copilot-cli-spec.md` would call or read it. Items the schema marks `internal` are I.

**Verdict:** **Ready** when there are no B or U items, or each has a documented workaround. Otherwise **Blocked**, with the blockers named.

**Gate 7:** every diff entry and runtime finding has a class; the verdict follows from the classes.

### Phase 8: Write

1. **The differential spec** (section 8 template). Written for people who build on the product, not for the team: it must stand alone.
2. **Standing documents**, so they describe the new version too:
   - Claude:
     - the spec: an adoption report for the step; edits where a stated rule changed, tagged "2.1.N+"; the release-gating line;
     - the design: the drift section (section 16) and any new feature-map row;
     - `README.md` and `CLAUDE.md`.
   - Copilot:
     - `spec/copilot-cli-spec.md`: section 7 and any section whose facts changed (counts, flags, methods);
     - `research/copilot/versioning.md` §4;
     - `README.md` and `CLAUDE.md`.
   - OpenCode: `spec/opencode-spec.md` (any changed fact, and section 10 if the driver mapping moves), the regenerated `spec/opencode-api-reference.md`, `spec/opencode-driver-example/` (build it and run one turn), `README.md` and `CLAUDE.md`.
3. **Research notes**, only when a surface needed study beyond the diff. Update the existing note; don't fork a copy per version.

Then run the independent review (phase 6).

**Gate 8:** the differential spec has every section of the template (a section with nothing to report says so); every item cites evidence; the standing docs name the new version.

### Phase 9: Validate

- Every new or changed `.json` parses.
- Every relative link in changed Markdown resolves.
- The design HTML is well-formed; its section numbers, table of contents and cross-references agree.
- `python3 -I tools/scrub-run.py --check` reports 0 hits on every new or changed file.
- `git status` shows nothing under `reference/` except `reference/changelogs/`, no binaries, no file over 3 MB, no stray folders (`out/`, `probe-cwd/`, `__pycache__/`).
- The versions tables in `README.md` and `CLAUDE.md` name the new version.

**Gate 9:** all of the above pass.

### Phase 10: Report

Tell the user, leading with the verdict:

- the verdict and the one or two things that need action;
- B and R items with the action for each;
- the top A items;
- anything left U or not determined;
- what the vendor tags stable and latest today;
- what was not done (skipped surfaces, checks that could not run).

Then ask whether to commit and push. Don't commit unasked.

## 6. When something goes wrong

| Situation | Do |
| --- | --- |
| Integrity mismatch | Stop. Report the two hashes. Don't analyze |
| Extractor output is not deterministic | Fix the extractor; rerun phase 2 for both sides |
| Manifest diff and raw diff disagree | The raw diff wins. Fix the extractor or record the gap; rebuild both manifests |
| A scenario fails on the new version only | It is a finding. Reproduce it once, read the transcript, classify it (usually B or R) |
| A scenario fails on both versions | The harness is at fault. Fix it and re-record the new version only; never re-record into an existing folder |
| An agent's claim fails the spot-check | Correct it, and check that agent's other claims of the same kind |
| The binary ran outside the allowed conditions | Delete what it wrote, check `git status`, tell the user what ran |
| The vendor changed the package layout | Stop phase 2. Study the new layout as a research task, update the extractor and this document, then resume |

## 7. Evidence format

Use this in research notes, analyst reports and the differential spec.

- **Files** are cited relative to the repo, or relative to a named reference folder stated once at the top of the document.
- **Literals** are quoted exactly, short enough to search for: `` `"--auth-token-env"` ``. Minified identifiers are never evidence on their own.
- **Diff entries** are cited by file and key: `diff-sdk-311-326.md`, `controlRequests › initialize`.
- **Recordings** are cited by run folder and scenario: `runs/v2.1.326/mock/subagent_stop_bg`.
- **Help text** is cited by page: `copilot help permissions`.
- **Tags:** Verified or Inferred on every claim in notes and reports. In the differential spec, state "observed" or "internal" for anything outside the public surface, and mark inferred statements in the sentence.
- **Dates:** state the date checked, and the date of any dist-tag reading.

## 8. Differential spec template

Path: `spec/differentials/<product>-<old>-to-<new>.md`. Keep the section order. A section with nothing to report says "No changes" and names the evidence that shows it.

```markdown
# <Product> <old> → <new>: what changed

<Two or three sentences: what the document lists, which surfaces, the two
versions with their SDK and extension versions, what the vendor tags
stable/latest on <date>, and the releases in between.>

**Verdict: <Ready | Blocked>.** <One sentence of grounds.>

<The items that need attention, as a short numbered list.>

This is independent analysis of observed behaviour, not a vendor document.
Items marked *internal* or *observed* are outside the public surface and can
change without notice.

## How this was measured

| Signal | <old> → <new> |
| --- | --- |
| <one row per signal: counts of changes, and the gate results:
   integrity hashes matched, scenarios passed, handshake result> |

## What to do

| Priority | Change | Action |
| --- | --- | --- |
| Must / Should / May | <change, with its class and stability> | <action> |

## <One section per surface, in this order>

Claude Code:  Command line · stream-json output · Control protocol ·
              Agent SDK · Settings · Official VS Code extension
Copilot CLI:  Command line · Settings and environment · Help text ·
              JSON-RPC methods · Session events · SDK ·
              Tools, agents, skills and plugins
OpenCode:     Command line · Configuration and environment · HTTP operations ·
              Events · run and ACP output · Tools, agents, skills and plugins

<In each: Added / Removed / Changed, each item with its evidence. Description-
only changes are counted and summarised, not listed one by one.>

## Runtime behaviour

<Shape changes, sequence changes classed as protocol or timing, failures.>

## Ignorable for most hosts

## Changelog coverage

<How many changes the changelog explains; the notable silent ones; changelog
lines with no matching surface change.>

## Not determined

## Evidence

<Links to every diff, manifest, recording, changelog cross-check and note used.>
```

## 9. Definition of done

A version step is done when all of these are true:

- [ ] Gates 0–9 hold and their results are in the differential spec.
- [ ] The differential spec exists at the path in section 8 and is linked from `README.md`.
- [ ] Every B and U item has an owner decision or a documented workaround.
- [ ] The standing spec for the product describes the new version.
- [ ] Manifests, diffs, changelog cross-checks and scrubbed recordings are in `verification/`.
- [ ] The independent review's findings are resolved.
- [ ] The user has the phase 10 report.

## 10. Known gaps in the process

These are limits of the current tooling. State them in a differential spec when they affect its conclusions.

- **Copilot has no recorded model turn.** Its event order comes from schemas and SDK code. Pointing `COPILOT_PROVIDER_BASE_URL` at a local OpenAI-compatible mock should allow free recordings; that harness does not exist yet.
- **Copilot flags come from help pages and heuristics** over native code. Hidden flags are found by string search in `cli-native.node` and can be missed.
- **Copilot tool schemas** in `runtime.node` are keyed by display title, so a reworded title shows as a removal plus an addition.
- **Claude shape diff:** `verification/shape.mjs diff` did not compare value types until 2026-12-09 (it read a field the shape files don't carry). It does now, treating integer and number as one type; a like-for-like re-run found no type change that earlier reports had missed.
- **Copilot 1.0.127 moved the slash-command catalogue into `cli-native.node`**, so `slashCommands` entries are artifacts until the extractor reads the native catalogue; the JS subcommand heuristic is noise; `schemas/runtime-contracts.schema.json` (new in 1.0.127) and `anyOf` RPC params are not read. Check these surfaces against the help pages and schemas by hand.
- **Copilot manifest depth:** RPC methods are compared by top-level parameters and events by top-level `data` fields, so nested changes (about 30 or more methods in 1.0.109 → 1.0.118) appear only in a direct schema comparison. Undocumented environment names in native code are found only when cleanly delimited, so some show as "removed" while still present. Managed-policy keys and feature-flag names are not captured. Analysts must check these by hand.
- **Claude paid scenarios** (real API) are off by default, so server-side message types the mock cannot produce are not covered.
- **Claude binaries from 2.1.339 on hold no readable JavaScript**, only one run-together string pool. `tools/extract-bundle-pool.py` tells which names are present or gone, not how they are used. New names count as confirmed only when readable text (SDK, extension, help pages, changelog) also has them. Use the help pages and recordings as the second signal.
- **OpenCode runs use a mock model and one local model.** Hosted-provider behaviour is unseen, so provider-specific events and errors are not covered.
- **OpenCode environment names** come from a pattern search over the source, so a name built at run time is missed.
- **One platform.** All three products are analyzed on macOS arm64 only.
- **The VS Code extension's behaviour** is read by hand from minified code; the manifest captures only its literals.

When a gap is closed, update this section, the skill and the extractor together.
