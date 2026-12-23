# GitHub Copilot CLI: versions, packaging and surface tracking

How `@github/copilot` is versioned and shipped, how this repo extracts its surface statically, and what changed from 1.0.116 to 1.0.117.

All evidence comes from npm metadata (`npm view`, `npm pack`) and from static reads of the packages under `reference/copilot-<ver>/`, which is gitignored. The `copilot` binary was never run.

## 1. Versions and channels

| Claim | Evidence |
| --- | --- |
| The CLI ships on npm as `@github/copilot`, with eight platform packages: `@github/copilot-{linux,linuxmusl}-{x64,arm64}`, `-darwin-{x64,arm64}` and `-win32-{x64,arm64}`. | `optionalDependencies` in `reference/copilot-1.0.117/loader/package/package.json`; `package` section of `verification/manifests/copilot-1.0.117.json` |
| `@github/copilot` itself contains only `npm-loader.js`. The loader resolves `@github/copilot-<platform>-<arch>` (`linuxmusl` first on non-glibc Linux), spawns that package's binary with the user's arguments and forwards signals. | `loader/package/npm-loader.js` |
| On 2026-11-30 the dist-tags were `latest` = 1.0.117, `prerelease` = 1.0.118-2 and `unstable` = 1.0.114-unstable.r45286541461.g05667ac. The darwin-arm64 package also has a `canary` tag (1.0.84). | `npm view @github/copilot dist-tags`; `npm view @github/copilot-darwin-arm64 dist-tags` |
| Versions follow three patterns: stable `1.0.N`, prerelease `1.0.N-k` (k counts from 0), and unstable `1.0.N[-k].unstable.r<run id>.g<sha>` or `1.0.N-unstable.r<run>.g<sha>`. On 2026-11-30 npm listed 1,008 versions: 215 stable, 769 prerelease and 24 unstable. | `npm view @github/copilot versions --json` |
| Cadence: 12 stable releases in the 31 days before 2026-11-30 (1.0.106 to 1.0.117), usually with 1 to 8 prereleases before each one. For example, 1.0.117-0 to 1.0.117-5 were published between 2026-11-25 and 2026-11-27, and 1.0.117 followed on 2026-11-27. | `npm view @github/copilot time --json` |
| "Previous stable" means the newest version without a `-` suffix. For 1.0.117 that is 1.0.116, published 2026-11-25. | same |
| `package.json` carries `buildMetadata.gitCommit`: 1.0.116 is `775f64c5`, 1.0.117 is `8d28cbed`. | manifests, `source.gitCommit` |

### The changelog shipped in the app (`changelog.json`)

- **Structure.** One JSON object: `$schema` (`./changelog-schema.json`, which is not shipped), `unpublished: []`, then one key per version, newest first. Each version maps to a list of `{type, description, related_pull_requests[], related_issues[]?}`.
  - Types across the file: `fixed` 6,328, `improved` 1,439, `added` 988, `removed` 66, `new` 18.
- **Size and coverage.** The file has 508 version keys (187 stable, 321 prerelease) and goes back to 0.0.328. 36 keys are empty lists.
- **Stable entries roll up their prereleases.** The `1.0.117` list repeats every bullet from 1.0.117-0 to 1.0.117-4 and adds one of its own (the `extraCaCertificates` bullet). The `1.0.116` list likewise repeats 1.0.116-0 to 1.0.116-5.
  - To describe a stable-to-stable step, read the new stable key alone. `tools/extract-copilot-changelog.py` records `firstIn` for each bullet.
- **A shipped file can lack later prerelease keys.** The 1.0.116 package's `changelog.json` has no `1.0.116-5` key, although its five bullets are inside its `1.0.116` list. The 1.0.117 file has the key.
- **Pull-request links** point to `github/copilot-agent-runtime`, which is private. Issue links point to the public `github/copilot-cli`.

## 2. What is inside a platform package

The platform package holds one file of interest: `package/copilot`, a Node single-executable application (SEA) of about 214 MB for darwin-arm64.

- **Where the payload sits.** On macOS it is in Mach-O segment `NODE_SEA`, section `__NODE_SEA_BLOB`. On Linux, postject stores it as an ELF note named `NODE_SEA_BLOB`.
  - In 1.0.117 the blob is at file offset 93,356,032 and is 117,570,754 bytes long.
- **Blob layout** (little-endian):
  1. `u32` magic `0x0143da20`.
  2. `u32` flags. Here `0x19` means `disableExperimentalSEAWarning | includeAssets | includeExecArgv`.
  3. One exec-argv-extension byte (value 2).
  4. Length-prefixed strings (`u64` length): the code path `sea-loader.js`, then the main script (131,985 bytes).
  5. `u64` asset count (1), then the asset name `copilot.tgz` and its bytes (117 MB).
  6. `u64` exec-argv count, then the strings.

  With these flags there is no code cache and no snapshot. Parsing ends exactly at the blob end (`trailingBytes: 0`).
- **Node options baked into the binary:** `--no-warnings --report-on-fatalerror --max-semi-space-size=4 --heap-growing-percent=15 --expose-gc --no-concurrent-recompilation --no-concurrent-sparkplug`. These are the same in 1.0.116 and 1.0.117.
- **`sea-loader.js` unpacks `copilot.tgz`** into the package cache: `pkg/` under `COPILOT_PKG_CACHE_HOME`, `COPILOT_CACHE_HOME`, the OS cache dir (`~/Library/Caches/copilot` on macOS) or `COPILOT_HOME`.
  - It then runs `index.js` from that directory.
  - It prefers a newer cached version under `pkg/universal/<ver>` or `pkg/<platform>/<ver>`; this is how auto-update applies.
  - `COPILOT_CLI_DIST_DIR` overrides the directory.
  - **Consequence:** a binary reporting one version can execute a newer cached JS package. The version you track is the package, not the binary file.
- **What `copilot.tgz` contains** (`package/`, 227 regular files):
  - `index.js`, `app.js`, `cli-main.js` (8.2 MB, the TUI and command layer);
  - `schemas/`: `api.schema.json`, `session-events.schema.json`, `extension-manifest.schema.json`, `lifecycle-diagnostics.schema.json`;
  - `copilot-sdk/`: the bundled SDK, whose `.d.ts` files are identical to `@microsoft/copilot-sdk` 2.0.4 except `cliVersion.d.ts`. `@github/copilot-sdk` 1.0.34 is older and differs in 15 files. Evidence: `source.sdkPackages` in the 1.0.117 manifest;
  - `definitions/*.agent.yaml` and `definitions/sidekick/*.yaml`;
  - `builtin-skills/`, with an identical copy in `builtin/`;
  - `plugins/` (`autoimprove`, `browser-use`, `computer-use`);
  - `changelog.json`, tree-sitter WASM files and `queries/`;
  - `prebuilds/<platform>/`, which holds the native code.
- **The native code does most of the work:**
  - `cli-native.node` (23 MB) is Rust. It holds argument parsing (clap), command dispatch and the `copilot help <topic>` texts.
  - `runtime.node` (149 MB) is the Rust agent runtime: tools and their JSON schemas, agents, skills, MCP and the sandbox.
  - `cli-main.js` calls both through `N.cli*` bindings. For example, `N.cliParseHost` parses argv and `N.cliDispatchCommand` runs subcommands.

## 3. Running the extraction

All commands run from the repo root. Python always runs with `-I`.

```sh
V=1.0.117 R=reference/copilot-$V
mkdir -p $R/loader $R/bin
(cd $R && npm pack @github/copilot@$V --json > pack-loader.json && npm pack @github/copilot-darwin-arm64@$V --json > pack-bin.json)
npm view @github/copilot@$V dist.integrity; npm view @github/copilot-darwin-arm64@$V dist.integrity   # must equal "integrity" in pack-*.json
tar -xzf $R/github-copilot-$V.tgz -C $R/loader
tar -xzf $R/github-copilot-darwin-arm64-$V.tgz -C $R/bin
python3 -I tools/extract-copilot-sea.py $R/bin/package/copilot $R          # sea-loader.js, copilot.tgz, sea-blob.json, app/package/
tools/collect-copilot-help.sh $R/bin/package/copilot <scratch>/help-$V   # --help/--version/help <topic> only; hermetic
python3 -I tools/extract-copilot.py $R/app/package --sea-blob $R/sea-blob.json \
    [--sdk <sdk-package-dir>]... --help-dir <scratch>/help-$V > verification/manifests/copilot-$V.json
cd verification
python3 -I ../tools/diff-manifest.py manifests/copilot-<old>.json manifests/copilot-$V.json        > diff-copilot-<old>-$V.md
python3 -I ../tools/diff-manifest.py manifests/copilot-<old>.json manifests/copilot-$V.json --json > diff-copilot-<old>-$V.json
python3 -I ../tools/extract-copilot-changelog.py ../reference/copilot-$V/app/package/changelog.json <old> $V \
    --diff diff-copilot-<old>-$V.json > changelog-copilot-<old>-$V.json
```

- `reference/copilot-*/` is gitignored: `git check-ignore -v` reports `.gitignore:24:reference/copilot-*/`.
- **`extract-copilot-sea.py`**
  - Parses Mach-O (thin or universal) and ELF headers itself, so no `otool` or `readelf` is needed and it runs on any OS. It does not support Windows PE.
  - Writes only inside the output directory.
  - Unpacks the tarball with Python's `data` filter, after rejecting links, absolute paths and `..` members.
  - Executes nothing.
  - Re-extracting 1.0.117 gives byte-identical `sea-loader.js`, `copilot.tgz` and `app/package/`.
- **`extract-copilot.py`**
  - Deterministic: two runs produce byte-identical output.
  - Output is about 2 MB per version. Small leaf objects are written on one line, so a field change shows as a one-line git diff.
  - `--sdk` only records, in `source.sdkPackages`, whether an npm SDK's `.d.ts` files match the bundled `copilot-sdk/`. The `sdkExports` section always comes from the bundled SDK, so manifests stay comparable across versions.
- **`diff-manifest.py`** diffs every section whose entries carry `hash`, generically.
  - Added, removed and changed entries are reported with field operations, plus `@attr` changes for other attributes.
  - Per-entry `stability` is honoured; `internal` entries are always reported as `neutral`.
  - The pre-existing Claude diffs (`sdk-311-326`, `bin-311-326`, `settings-311-326`, `sdk-325-326`, `ext-325-326`) are byte-identical before and after this change.

### Which manifest section comes from which file

| Section | Source in `app/package/` | How | Stability tag |
| --- | --- | --- | --- |
| `rpcMethods` (1,004 in 1.0.117) | `schemas/api.schema.json`: every node with `rpcMethod` under `server`, `session`, `clientSession`, `clientGlobal` | params become `fields` (one `$ref` resolved), plus the `result` type and `group` | from the schema: `visibility: internal` gives `internal`, `stability: experimental` gives `experimental`, otherwise stable |
| `sessionEvents` (185) | `schemas/session-events.schema.json`: the `SessionEvent.anyOf` members | key is the `type` const; `fields` are the `data` properties | same rule |
| `schemaTypes` (2,951) and `schemaEnums` (569) | every definition in the four schemas, prefixed `api/`, `events/`, `extension/` and `lifecycle/` | object properties become `fields`; nested anonymous objects become `object#<hash>`; enums and const-unions become `values` | same rule |
| `helpTopics` (23), `configKeys` (172 with `--help-dir`; 50 from the embedded copy), documented `envVars`, documented `slashCommands` | saved `help <topic>` pages when `--help-dir` is given; otherwise `prebuilds/*/cli-native.node`: the JSON array of `{name, summary, content}` help topics, and the facts object with `COMMANDS_HELP` | parsed with `raw_decode` from the binary; `` `key`: `` lines in the `config` and `environment` topics | stable |
| `cliFlags` (129) | `cli-native.node` clap rodata (`VALUE_NAME` followed by a kebab `long` and help), `cli-main.js` argv scans (`==="--x"`), `--x` in help topics | `sources` lists the evidence. Heuristic: capture `--help` output and pass `--help-dir` for the authoritative `helpFlags` / `helpSubcommands` | stable if a help topic mentions the flag, else observed |
| `subcommands` (17) | help-topic `copilot <cmd>` mentions; `run<X>Command` hooks and `command.name==="x"` in `cli-main.js` | heuristic, as above | observed |
| `slashCommands` (91) | `COMMANDS_HELP` (documented, with group) merged with `cli-main.js` command objects (`{name:VAR, aliases, help, …}`, resolved through the `VAR="/name"` constant block) | `objectKeys` and `helpHash` come from the bundle | stable if documented |
| `envVars` (218) | documented (help topics), JS bundles, `cli-native.node` and `runtime.node` | `COPILOT_*`, `GH_*`, `GITHUB_*`. A new name found only in native code must be cleanly delimited, because rodata strings are not NUL-separated | stable, observed (JS) or internal (native only) |
| `builtinTools` (36) | `copilot-sdk/index.js` `BuiltInTools.Isolated`; agent definitions' `tools`; the UI label map in `cli-main.js`; "use the `x` tool" in `runtime.node` prompts | names only | observed |
| `nativeToolSchemas` (63) | `runtime.node`: embedded `{"type":"object","properties":…}` tool input schemas | keyed by the display title before the schema ("Viewing file", "Run program"); untitled ones by `params(<names>)`. Wire names are not stored beside the schemas | internal |
| `builtinAgents` (16) | `definitions/*.agent.yaml`, `definitions/sidekick/*.yaml` | name, model list, tools, `promptParts`, prompt hash | observed |
| `builtinSkills` (4), `plugins` (3) | `builtin-skills/*/SKILL.md`; `plugins/*` (`plugin.json` or `.plugin/plugin.json`, `.mcp.json`, `hooks/hooks.json`, skills, extensions) | frontmatter and manifest facts | observed |
| `sdkExports` (1,322) | `copilot-sdk/index.d.ts` (`.`) and `extension.d.ts` (`./extension`) | re-exports resolved to their declarations; members become `fields` except for `generated/*.d.ts`, which mirror the schemas and get `shapeHash` only | stable |
| `package`, `nodeRuntime` | `package.json`; `sea-blob.json` from the SEA tool | values | stable / internal |

### Known limits

- **CLI flags and subcommands are inferred.** clap keeps no flag table in data, and its string de-duplication can drop a `VALUE_NAME`/`long` pair between builds.
  - Example: `--no-color` lost its pair in 1.0.117. The extractor recovers it from a `--no-color` string plus its snake_case clap id, so it is not reported as removed.
  - The authoritative list comes from saved help pages, passed with `--help-dir`. `tools/collect-copilot-help.sh` saves all 76 pages: top-level and per-command `--help`, nested subcommands, and the 23 `help <topic>` pages. Each run is hermetic: empty environment, throwaway `HOME`, auto-update off, offline, 20 s limit. Its 1.0.117 output is byte-identical to an independent manual capture.
  - Always pass `--help-dir`. Some topics, `config` among them, are rendered at run time from the settings catalog, so the copy embedded in `cli-native.node` can lag. In 1.0.117 the embedded `config` topic is unchanged, but the real page lists a new setting.
- **`nativeToolSchemas` keys are best effort.** One schema (grep's) moved from the title "Searching files" in 1.0.116 to a `params(...)` key in 1.0.117 because the text around it changed.
- **A few native-only env tokens are concatenation artifacts.** `COPILOT_EDITORVISUALEDITOR` is one. They are tagged `internal` and never count as breaking.

## 4. 1.0.116 → 1.0.117: headline differences

Evidence:

- `verification/diff-copilot-1.0.116-1.0.117.{md,json}`: 270 changes, of which 170 additive, 83 neutral and 17 breaking. Both manifests were built with `--help-dir`.
- `verification/changelog-copilot-1.0.116-1.0.117.json`: 9 changes explained by the changelog, 261 silent.

### Command line and TUI

- **CLI flags and subcommands:** none added or removed. `--disable-mcp-server` has a new description: it matches by name, case-insensitively, with exact matches taking precedence.
- **New setting:** `sandbox.userPolicy.network.extraCaCertificates`, which takes PEM CA files that sandboxed traffic through the local proxy should trust. The description of the `env` setting changed too.
- **Help topics with new text:**
  - `extensions`: extensions now need launch approval, and with `-p` they start only if already approved.
  - `permissions`: session approvals, including URL approvals, now survive a resume.
  - `sandbox`: the repository settings files are read-only in the sandbox, including `.github/copilot/settings*.json` and `.claude/settings*.json`, and so is `.git/worktrees`.
  - `input`: scrolling up pauses auto-scroll, with a "Jump to latest" chip to resume.
  - `config`: the new setting above.
- **Built-in agents, skills and plugins:** no changes.
- **Node `execArgv`:** no changes.
- **Slash commands:** only `/mcp` changed; its command object gained a `details` key.

### RPC methods

`api.schema.json` went from 969 to 1,004 methods: 36 added, 1 removed and 9 changed.

- **Additions include:**
  - `sessions.findByName`;
  - `session.model.getSelectionPolicy`;
  - `session.skills.getDefinitions` and `session.skills.getDiagnostics`;
  - `skills.load`, `skills.invalidate` and `skills.getCacheGeneration`;
  - `plugins.scanDirectories` and `mcp.discoverPluginServers`;
  - `host.transports.start`, `host.transports.stop` and `host.transports.wait`, plus `host.callbacks.register`;
  - `runtimeHost.agentRegistrySpawn` and its siblings;
  - `sessionHandoff.confirm` and `sessionHandoff.progress`;
  - `agents.validateSpawnAgentName` and `agents.validateSpawnCwd`;
  - `permissions.folderTrust.addTrusted`;
  - `account.logoutCurrent`.
- **The accounts API was reworked** (breaking, but `experimental`):
  - `session.accounts.login.list` and the `AuthLoginIdentity*` types are removed;
  - `selectionId` is replaced by `accountId` in `session.accounts.logout` and `switchActive`, and in `Account` and `AuthLoginAccount`;
  - `AccountsGetActiveResult` loses `authSelectionId`.

### Tool-turn budget

- `maxToolTurns` was added to:
  - `session.send`, `sendMessages` and `sendAndWait`;
  - `SessionOpenExecutionOptions`;
  - the `session.start` and `session.resume` event data;
  - the SDK's `MessageOptions`, `SessionExecutionOptions` and `CustomAgentConfig`.
- `assistant.turn_start` gained `toolTurnBudget`, and the SDK exports a new `ToolTurnBudget` type.
- The changelog does not mention any of this.

### Permission kind `extension-launch`

- A new permission kind `extension-launch` was added to every permission request and approval union: `PermissionRequestExtensionLaunch`, `PermissionPromptRequestExtensionLaunch`, `UserToolSessionApprovalExtensionLaunch`, and the location and session approvals.
- The `extension-permission-access` variants became `visibility: internal` and dropped out of the SDK exports (3 SDK removals).
- This matches the changelog bullet "Starting in autopilot now asks before launching each extension". The automatic cross-check misses the link because the wording differs.

### Tool definitions and SDK exports

- **Explicit tool exposure** (explained by "Add explicit tool exposure so custom agents can opt in to tools"):
  - `ProtocolExternalToolDefinition` and the SDK `Tool` gained `exposure` and `onlyOverridesBuiltInTool`;
  - there is a new enum `ProtocolExternalToolExposure`, exported as `ToolExposure`.
- **Sandbox CA certificates:** `SandboxConfigUserPolicyNetwork` gained `extraCaCertificates`, which is explained by the `sandbox.userPolicy.network.extraCaCertificates` bullet.
- **Other SDK surface** (59 exports added, 6 removed):
  - `CopilotClientOptions` gained `sessionHandoff` and `resolveSessionFsProvider`;
  - `ClientGitHubOptions` gained `clientId` and `clientSecret`;
  - `SessionOptionsBase` gained `sessionLifecycleMode`;
  - MCP server config types (`McpServerConfig*`) and skill and plugin types are newly exported.

### Session events and changelog cross-check

- **Session events:** still 185 types. Three gained fields: `assistant.turn_start` (+`toolTurnBudget`), and `session.start` and `session.resume` (+`maxToolTurns`).
- **Changelog for the step** (the `1.0.117` stable key): 43 bullets (2 added, 39 fixed, 2 improved). They first appeared in 1.0.117-0 to 1.0.117-4, apart from the `extraCaCertificates` bullet, which appears only in the stable list.
  - The automatic cross-check explains 5 surface changes (tool `exposure`, `extraCaCertificates`).
  - The other 257 are silent. Most are `experimental` or `internal` RPC and schema additions, which the user-facing changelog does not cover.

## 4b. 1.0.109 → 1.0.118

Run on 2026-12-09 with the process in `process/version-analysis.md`. The differential spec is [spec/differentials/copilot-1.0.109-to-1.0.118.md](../../spec/differentials/copilot-1.0.109-to-1.0.118.md); the analyst reports are `analysis-1.0.109-1.0.118-*.md` in this folder.

- **Diff:** 2,244 changes (1,197 additive, 960 neutral, 87 labelled breaking).
- **SDK pairing:** 1.0.109 pairs with `@github/copilot-sdk` 1.0.31 (protocol 3); 1.0.118 with `@microsoft/copilot-sdk` 2.0.5 (protocol 4). `@microsoft/copilot-sdk` 2.0.N pairs with CLI 1.0.(113+N).
- **Extractor fixes made during the run:** 1.0.118 embeds its help topics differently and carries duplicate tool schemas, so flags, subcommands and topic summaries now come from the saved help pages, identical schemas are kept once, and an unindented last entry in a help page is read. All Copilot manifests were rebuilt; the 1.0.116 → 1.0.117 diff still has 270 entries.
- **Help pages and handshakes are kept in the repo:** `verification/runs/copilot-<ver>/help/` (all four versions) and `…/handshake/` (1.0.109, 1.0.117, 1.0.118). The handshake scripts are now `tools/copilot-handshake.py` and `tools/copilot-acp-init.py`.

## 4c. 1.0.109 → 1.0.127

Run on 2026-12-16. The differential spec is [spec/differentials/copilot-1.0.109-to-1.0.127.md](../../spec/differentials/copilot-1.0.109-to-1.0.127.md); the 1.0.118 → 1.0.127 analyst reports are `analysis-1.0.118-1.0.127-*.md` in this folder.

- **Diffs:** 1.0.109 → 1.0.127 has 2,950 entries; 1.0.118 → 1.0.127 has 960.
- **Extractor limits found:**
  - the slash-command catalogue moved from `cli-main.js` into `cli-native.node`, so all slash-command entries are artifacts;
  - the JS subcommand heuristic is noise;
  - `schemas/runtime-contracts.schema.json` is new and not read;
  - RPC params written as `anyOf` are not expanded.
- **SDK pairing:** `@microsoft/copilot-sdk` 2.0.14 pairs with 1.0.127.

## 4d. 1.0.127 → 1.0.130-6 (prerelease)

Run on 2026-12-23, at the user's request; prereleases are otherwise skipped. The differential spec is [spec/differentials/copilot-1.0.127-to-1.0.130-6.md](../../spec/differentials/copilot-1.0.127-to-1.0.130-6.md); the analyst reports are `analysis-1.0.127-1.0.130-6-*.md` in this folder.

- **Diff:** 579 entries (189 additive, 341 neutral, 49 labelled breaking).
- **SDK pairing:** preview SDKs follow the CLI's prerelease number. 2.0.17-preview.6 declares `copilotCliVersion` 1.0.130-6.
- **Tools:** the extractor, diff and changelog scripts accept a `-K` version unchanged. The changelog script counts each prerelease of an unreleased version as its own release.
- **Extractor limits found:**
  - `anyOf` params again: `session.prAuto.stop` shows a false "`sessionId` removed", and the lost `selectionId` on `account.getQuota` doesn't show as a field;
  - 213 of the 240 changed `sdkExports` are cosmetic, because the SDK's type files now share base interfaces;
  - changes that reach a method or event only through a `$ref` are not listed (61 methods, 7 events);
  - the Node version and new files such as `myna/` are not in the manifest.
- **New recording:** `verification/runs/copilot-1.0.130-6/malformed-settings/` repeats the offline handshakes with a broken `settings.json`, on both versions.
- **When 1.0.130 is released,** diff it against 1.0.127 too. This prerelease does not replace the last plain release as the comparison point.

## 5. Files

| File | Notes |
| --- | --- |
| `tools/extract-copilot-sea.py` | SEA blob to `sea-loader.js`, `copilot.tgz`, `sea-blob.json` and `app/package/` |
| `tools/extract-copilot.py` | app dir to manifest |
| `tools/extract-copilot-changelog.py` | `changelog.json` slice and cross-check, mirroring `tools/extract-changelog.py` |
| `tools/diff-manifest.py` | now also diffs hashed sections generically |
| `verification/manifests/copilot-1.0.116.json`, `copilot-1.0.117.json` | 1.0.117 was built with `--sdk` for both npm SDKs |
| `verification/diff-copilot-1.0.116-1.0.117.{md,json}` | |
| `verification/changelog-copilot-1.0.116-1.0.117.json` | |
