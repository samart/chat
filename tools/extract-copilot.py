#!/usr/bin/env python3
"""Build a protocol-surface manifest for one GitHub Copilot CLI version (`@github/copilot`).

Usage:
  python3 -I extract-copilot.py <app-dir> [--label L] [--sea-blob sea-blob.json]
                                [--sdk <sdk-package-dir>]... [--help-dir <dir>] > copilot-<ver>.json

<app-dir> is the `package/` folder unpacked from the SEA blob by extract-copilot-sea.py
(cli-main.js, schemas/, copilot-sdk/, definitions/, builtin-skills/, plugins/, prebuilds/...).
Everything is read statically; nothing from the package is executed. Output is deterministic
(sorted keys, no paths outside the package, no timestamps).

Each section is a map of key -> entry. Every entry carries `hash` (sha256 of its normalized
content, 12 hex digits) and, where it has members, `fields: {name: {optional, type}}`.
diff-manifest.py diffs any section whose entries carry `hash`. Per-entry `stability` (omitted when stable) is one of
stable | experimental | observed | internal.

Sections
  cliFlags        long options. The argument parser is native (Rust/clap in cli-native.node), so
                  flags come from: clap rodata (value-name + long pairs), argv scans in cli-main.js,
                  and `--flag` mentions in the built-in help topics. A multi-word `--flag` string in
                  cli-native.node whose snake_case clap id is also present counts as "clap" too
                  (clap's string dedup can drop the VALUE_NAME/long pair). `sources` says which.
                  Authoritative only with --help-dir (see helpFlags).
  subcommands     `copilot <cmd>`: help-topic mentions, JS dispatcher hooks (runXCommand), and
                  command.name literals in cli-main.js.
  slashCommands   documented list (help facts COMMANDS_HELP) merged with the command objects in
                  cli-main.js (aliases, help text hash, object keys).
  envVars         COPILOT_* / GH_* / GITHUB_* : documented (`copilot help environment`) and literal
                  occurrences in the JS bundles and native modules.
  configKeys      settings documented in `copilot help config`. Complete only with --help-dir: the
                  config topic is rendered at run time, so the embedded copy can lag behind.
  helpTopics      `copilot help <topic>` index (name, summary, content hash). A text change is a
                  neutral change. With --help-dir, the saved topic-<name>.txt pages are used.
  rpcMethods      JSON-RPC methods from schemas/api.schema.json (fields = params, plus result type).
  sessionEvents   session event types from schemas/session-events.schema.json (fields = data).
  schemaTypes     every object definition in the four schemas (api/, events/, extension/, lifecycle/).
  schemaEnums     every enum / const-union definition in the four schemas.
  builtinTools    tool names from SDK BuiltInTools, agent definitions, the UI label table in
                  cli-main.js and "use the `x` tool" references in runtime.node prompts.
  nativeToolSchemas  tool input schemas compiled into runtime.node (the Rust agent runtime), keyed
                  by their display title ("Viewing file"); fields = parameters.
  builtinAgents   definitions/*.agent.yaml and definitions/sidekick/*.yaml.
  builtinSkills   builtin-skills/*/SKILL.md.
  plugins         bundled plugins/*.
  sdkExports      public exports of the bundled copilot-sdk/ (entry points "." and "./extension").
  package         package.json facts (version, build commit, platform packages, dependencies).
  nodeRuntime     SEA flags and Node execArgv (only with --sea-blob).
  helpFlags / helpSubcommands   parsed from saved `--help` texts (only with --help-dir).
"""
import glob
import hashlib
import json
import mmap
import os
import re
import sys


# ---------------------------------------------------------------- helpers
def H(obj, n=12):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:n]


def DH(text):
    return hashlib.sha256((text or "").encode()).hexdigest()[:10]


def entry(d, exclude=()):
    # None values are dropped; "stable" is the section default, so it is left implicit
    d = {k: v for k, v in d.items() if v is not None and not (k == "stability" and v == "stable")}
    d["hash"] = H({k: v for k, v in d.items() if k not in exclude})
    return d


def read(path, mode="r"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf8"})) as f:
        return f.read()


def mm(path):
    f = open(path, "rb")
    return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)


def arg(name, default=None, multi=False):
    vals = [sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == name]
    return vals if multi else (vals[-1] if vals else default)


# ---------------------------------------------------------------- JSON schema
def jtype(s, depth=0):
    if not isinstance(s, dict):
        return "any"
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if "const" in s:
        return json.dumps(s["const"])
    if "enum" in s:
        return " | ".join(sorted(json.dumps(v) for v in s["enum"]))
    for k in ("anyOf", "oneOf"):
        if k in s:
            return " | ".join(sorted({jtype(x, depth) for x in s[k]}))
    if "allOf" in s:
        return " & ".join(jtype(x, depth) for x in s["allOf"])
    t = s.get("type")
    if isinstance(t, list):
        return " | ".join(sorted(jtype({**s, "type": x}, depth) for x in t))
    if t == "array":
        it = s.get("items")
        return f"{jtype(it, depth)}[]" if isinstance(it, dict) else "array"
    if t == "object" or "properties" in s:
        props = s.get("properties") or {}
        req = set(s.get("required") or [])
        if props and depth < 1:
            return "{ " + "; ".join(f"{k}{'' if k in req else '?'}: {jtype(v, depth + 1)}" for k, v in sorted(props.items())) + " }"
        if props:  # nested anonymous object: name its shape by hash so changes still show
            return f"object#{H(s, 8)}"
        ap = s.get("additionalProperties")
        if isinstance(ap, dict) and not props:
            return f"Record<string, {jtype(ap, depth + 1)}>"
        return "object"
    if t:
        return t
    return "any"


def fields_of(s):
    props = (s or {}).get("properties") or {}
    req = set((s or {}).get("required") or [])
    return {k: {"optional": k not in req, "type": jtype(v, 1)} for k, v in sorted(props.items())}


def stab(s):
    if (s or {}).get("visibility") == "internal":
        return "internal"
    if (s or {}).get("stability") == "experimental":
        return "experimental"
    return "stable"


def resolve(s, defs):
    for _ in range(5):
        if isinstance(s, dict) and "$ref" in s and len(s) <= 2:  # $ref (+ description)
            s = defs.get(s["$ref"].rsplit("/", 1)[-1], s)
        else:
            break
    return s


def schema_sections(app):
    sd = os.path.join(app, "schemas")
    api = json.loads(read(os.path.join(sd, "api.schema.json")))
    ev = json.loads(read(os.path.join(sd, "session-events.schema.json")))
    defs = api.get("definitions", {})

    rpc = {}

    def walk(node, group):
        if not isinstance(node, dict):
            return
        if "rpcMethod" in node:
            p = resolve(node.get("params") or {}, defs)
            r = node.get("result")
            rpc[node["rpcMethod"]] = entry({
                "group": group,
                "typeName": (node.get("params") or {}).get("$ref", "").rsplit("/", 1)[-1] or None,
                "fields": fields_of(p),
                "result": jtype(r) if r else "void",
                "stability": stab(node),
                "descHash": DH(node.get("description")),
            }, exclude=("descHash",))
            return
        for k, v in node.items():
            walk(v, group)

    for group in ("server", "session", "clientSession", "clientGlobal"):
        walk(api.get(group), group)

    edefs = ev.get("definitions", {})
    events = {}
    for ref in (edefs.get("SessionEvent") or {}).get("anyOf", []):
        name = ref.get("$ref", "").rsplit("/", 1)[-1]
        d = edefs.get(name) or {}
        props = d.get("properties") or {}
        etype = (props.get("type") or {}).get("const")
        if not etype:
            continue
        data = resolve(props.get("data") or {}, edefs)
        envelope = {k: jtype(v) for k, v in sorted(props.items()) if k not in ("data", "type")}
        events[etype] = entry({
            "typeName": name,
            "dataType": (props.get("data") or {}).get("$ref", "").rsplit("/", 1)[-1] or None,
            "fields": fields_of(data),
            "envelope": H(envelope),
            "ephemeral": jtype(props["ephemeral"]) if "ephemeral" in props else None,
            "stability": stab(d) if stab(d) != "stable" else stab(data),
            "descHash": DH(ref.get("description")),
        }, exclude=("descHash",))

    types, enums = {}, {}
    sources = [("api", api), ("events", ev)]
    for extra, tag in (("extension-manifest.schema.json", "extension"), ("lifecycle-diagnostics.schema.json", "lifecycle")):
        p = os.path.join(sd, extra)
        if os.path.exists(p):
            sources.append((tag, json.loads(read(p))))
    for tag, doc in sources:
        for name, d in sorted((doc.get("definitions") or {}).items()):
            key = f"{tag}/{name}"
            vals = None
            if isinstance(d.get("enum"), list):
                vals = d["enum"]
            elif isinstance(d.get("anyOf") or d.get("oneOf"), list):
                alts = d.get("anyOf") or d.get("oneOf")
                if alts and all(isinstance(a, dict) and "const" in a for a in alts):
                    vals = [a["const"] for a in alts]
            if vals is not None:
                enums[key] = entry({"values": sorted(json.dumps(v) for v in vals), "stability": stab(d)})
            elif d.get("type") == "object" or "properties" in d:
                types[key] = entry({"fields": fields_of(d), "additional": jtype(d["additionalProperties"]) if isinstance(d.get("additionalProperties"), dict) else d.get("additionalProperties"),
                                    "stability": stab(d)})
            else:
                types[key] = entry({"alias": jtype(d), "stability": stab(d)})
    return rpc, events, types, enums


# ---------------------------------------------------------------- native help facts
def native_files(app):
    return sorted(glob.glob(os.path.join(app, "prebuilds", "*", "cli-native.node"))), \
        sorted(glob.glob(os.path.join(app, "prebuilds", "*", "runtime.node")))


def help_facts(native):
    """The CLI's help topics and placeholder facts are JSON embedded in cli-native.node."""
    dec = json.JSONDecoder()
    topics, facts = [], {}
    for m in re.finditer(rb'\[\s*\{\s*"name":\s*"[a-z][a-z0-9-]*",\s*"summary":', native):
        try:
            arr, _ = dec.raw_decode(native[m.start(): m.start() + 4_000_000].decode("utf8", "replace"))
        except ValueError:
            continue
        if isinstance(arr, list) and all(isinstance(a, dict) and {"name", "summary", "content"} <= set(a) for a in arr):
            topics = arr
            break
    for m in re.finditer(rb'\{\s*"[A-Z][A-Z0-9_]*":\s*"', native):
        try:
            obj, _ = dec.raw_decode(native[m.start(): m.start() + 400_000].decode("utf8", "replace"))
        except ValueError:
            continue
        if isinstance(obj, dict) and "COMMANDS_HELP" in obj:
            facts = obj
            break
    return topics, facts


def documented_items(content):
    """Lines like:  `key`: description (continuation lines indented further)."""
    out = {}
    cur = None
    for line in content.splitlines():
        m = re.match(r"^ {0,2}`([^`]+)`[^:]*:\s*(.*)$", line)  # the last entry of a page can be unindented
        if m:
            cur = m.group(1)
            out[cur] = [m.group(2)]
        elif cur and line.startswith("    "):
            out[cur].append(line.strip())
        elif line.strip() == "" and cur:
            out[cur].append("")
        else:
            cur = None
    return {k: " ".join(x for x in v if x).strip() for k, v in out.items()}


def documented_slash(commands_help):
    out, group = {}, None
    for line in commands_help.splitlines():
        g = re.match(r"^  (\S.*):\s*$", line)
        if g:
            group = g.group(1)
            continue
        m = re.match(r"^    (/[\w:.-]+(?:,\s*/[\w:.-]+)*)\s+(.*)$", line)
        if m:
            names = [x.strip() for x in m.group(1).split(",")]
            out[names[0]] = {"group": group, "aliases": sorted(names[1:]), "desc": m.group(2).strip()}
    return out


# ---------------------------------------------------------------- JS scanning
def js_object_end(s, i, limit=40000):
    """Index just past the object literal starting at s[i] == '{' (strings/templates skipped)."""
    depth, j, end = 0, i, min(len(s), i + limit)
    while j < end:
        c = s[j]
        if c in "\"'":
            j += 1
            while j < end and s[j] != c:
                j += 2 if s[j] == "\\" else 1
        elif c == "`":
            j += 1
            while j < end and s[j] != "`":
                j += 2 if s[j] == "\\" else 1
        elif c in "{[(":
            depth += 1
        elif c in "}])":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return end


def top_keys(obj):
    keys, depth, j = [], 0, 0
    while j < len(obj):
        c = obj[j]
        if c in "\"'`":
            q = c
            j += 1
            while j < len(obj) and obj[j] != q:
                j += 2 if obj[j] == "\\" else 1
        elif c in "{[(":
            depth += 1
            if depth == 1:
                m = re.match(r"\s*([A-Za-z_$][\w$]*)\s*:", obj[j + 1:])
                if m:
                    keys.append(m.group(1))
        elif c in "}])":
            depth -= 1
        elif c == "," and depth == 1:
            m = re.match(r"\s*([A-Za-z_$][\w$]*)\s*:", obj[j + 1:])
            if m:
                keys.append(m.group(1))
        j += 1
    return keys


def js_string_after(obj, key):
    m = re.search(r"(?<![\w$])" + key + r':(?:"((?:[^"\\]|\\.)*)"|`((?:[^`\\]|\\.)*)`)', obj)
    return (m.group(1) or m.group(2)) if m else None


def js_slash_commands(js):
    # The command-name constants are declared together: a="/add-dir",b="/agent",...
    names = {}
    for run in re.finditer(r'(?:[\w$]+="/[a-z][\w:-]*",){8,}[\w$]+="/[a-z][\w:-]*"', js):
        for v, n in re.findall(r'([\w$]+)="(/[a-z][\w:-]*)"', run.group(0)):
            names.setdefault(v, n)
    out = {}
    for var, name in names.items():
        objs = []
        for m in re.finditer(r"\{name:" + re.escape(var) + r"[,}]", js):
            if re.match(r"[\w$]", js[m.start() - 1:m.start()] or " "):
                continue
            objs.append(js[m.start(): js_object_end(js, m.start())])
        cmd = {"constant": True}
        objs = [o for o in objs if "help:" in o or "execute:" in o]
        if objs:
            o = max(objs, key=len)
            al = re.search(r"aliases:\[([^\]]*)\]", o)
            cmd.update({
                "aliases": sorted(re.findall(r'"(/[^"]+)"', al.group(1))) if al else [],
                "helpHash": DH(js_string_after(o, "help")),
                "keys": sorted(set(top_keys(o))),
            })
        out[name] = cmd
    # literal names: {name:"/x",...}
    for m in re.finditer(r'\{name:"(/[a-z][\w:-]*)"', js):
        o = js[m.start(): js_object_end(js, m.start())]
        if "help:" in o and m.group(1) not in out:
            al = re.search(r"aliases:\[([^\]]*)\]", o)
            out[m.group(1)] = {"constant": False, "aliases": sorted(re.findall(r'"(/[^"]+)"', al.group(1))) if al else [],
                               "helpHash": DH(js_string_after(o, "help")), "keys": sorted(set(top_keys(o)))}
    return out


# ---------------------------------------------------------------- CLI flags / subcommands
NODE_FLAGS = re.compile(r"^(no-)?(warnings|maglev|sparkplug|concurrent-[a-z-]+|expose-gc|heap-[a-z-]+|max-[a-z]+-space-size|"
                        r"report-on-fatalerror|experimental-[a-z-]+|inspect(-brk)?|enable-source-maps|stack-size|"
                        r"title|require|import|loader|conditions|input-type)$")


def clap_flags(native):
    """clap derive lays out each argument's strings back to back: VALUE_NAME, long, [custom value
    name], help.  Accept a long only when it is exactly VALUE_NAME in kebab case and what follows
    looks like clap data (a help sentence or the next VALUE_NAME), not a camelCase identifier."""
    out = {}
    for m in re.finditer(rb"([A-Z][A-Z0-9_]{1,80})([a-z][a-z0-9]*(?:-[a-z0-9]+)*)([a-z0-9=|<>.,_-]*)(?=[A-Z(`'\"]|\n)", native):
        upper, low = m.group(1).decode(), (m.group(2) + m.group(3)).decode()
        nxt = native[m.end(): m.end() + 24]
        if not re.match(rb"[A-Z][a-z]+[ ,.:(']|[A-Z][a-z]*\b|[A-Z][A-Z0-9_]+[a-z]|[(`'\"\n]", nxt) or re.match(rb"[A-Z][a-z]+[A-Z]", nxt):
            continue
        for i in range(len(upper)):
            if i and upper[i - 1] != "_" and not upper[i - 1].isupper():
                continue
            cand = upper[i:].lower().replace("_", "-")
            if len(cand) >= 2 and low.startswith(cand) and ("-" in cand or len(cand) <= 15):
                rest = low[len(cand):]
                if rest.startswith("-") or (rest and not re.match(r"^[a-z0-9=|<>.,_-]+$", rest)):
                    continue
                out.setdefault(cand, rest or None)
                break
    return out


def js_argv_flags(js):
    pats = [r'===\s*"--([a-z][a-z0-9-]*)"', r'startsWith\("--([a-z][a-z0-9-]*)=', r'includes\("--([a-z][a-z0-9-]*)"\)']
    return {f for p in pats for f in re.findall(p, js) if not NODE_FLAGS.match(f)}


FOREIGN = re.compile(r"\b(git|gh|reset|rebase|merge|checkout|pull|push|commit|clone|npm|npx|pnpm|yarn|docker|ssh|curl|wget|pip|brew|rg|grep|kill|tar|bash|pwsh|node|code|cargo|az|dotnet)\b[^\n`]*$")


def mentioned_flags(text):
    """`--flag` mentions, skipping ones that belong to another command on the same line (git reset --hard)."""
    out = set()
    for m in re.finditer(r"(?<![\w-])--([a-z][a-z0-9]*(?:-[a-z0-9]+)*)", text):
        line = text[text.rfind("\n", 0, m.start()) + 1: m.start()]
        if not FOREIGN.search(line[-60:]):
            out.add(m.group(1))
    return out


def subcommand_evidence(js, topics):
    ev = {}
    text = "\n".join(t["content"] for t in topics)
    for m in re.finditer(r"(?:`|\$ )copilot ([a-z][a-z-]+)", text):
        ev.setdefault(m.group(1), set()).add("helpTopics")
    for m in re.finditer(r"\brun([A-Z][A-Za-z]*?)Command:", js):
        words = re.findall(r"[A-Z][a-z]*", m.group(1))
        name = " ".join(w.lower() for w in words)
        if name != "root":
            ev.setdefault(name, set()).add("jsDispatch")
    for m in re.finditer(r'command\.name[!=]==\s*"([a-z][a-z -]*)"', js):
        ev.setdefault(m.group(1), set()).add("jsLiteral")
    for m in re.finditer(r'command\.name\.split\(" "\)\[0\][!=]==\s*"([a-z][a-z-]*)"', js):
        ev.setdefault(m.group(1), set()).add("jsLiteral")
    return ev


def parse_help_dir(d):
    """Saved `copilot [cmd...] --help` outputs (*.txt). The command path is read from the Usage line."""
    flags, subs = {}, {}
    for p in sorted(glob.glob(os.path.join(d, "*.txt"))):
        text = read(p)
        um = re.search(r"^Usage:\s*copilot((?:\s+[a-z][\w-]*)*)", text, re.M)
        path = um.group(1).split() if um else []
        prefix = " ".join(path)
        section, cur = None, None
        for line in text.splitlines():
            if re.match(r"^[A-Z][\w ]*:\s*$", line):
                section, cur = line.strip()[:-1].lower(), None
                continue
            om = re.match(r"^\s{1,8}(?:(-[A-Za-z0-9]),\s+)?(--[a-z][\w-]*)(?:[ =]((?:<[^>]+>|\[[^\]]+\])(?:\.\.\.)?))?(?:\s{2,}(.*))?$", line)
            if om and "command" not in (section or ""):
                key = (prefix + " " if prefix else "") + om.group(2)
                cur = flags[key] = {"optional": True, "type": om.group(3) or "boolean", "short": om.group(1), "desc": [om.group(4) or ""]}
                continue
            cm = re.match(r"^\s{1,8}([a-z][\w-]*)(?:,\s*[a-z][\w-]*)*(?:\s+\[[^\]]+\]|\s+<[^>]+>)*\s{2,}(.*)$", line)
            if cm and section and "command" in section:
                key = " ".join(path + [cm.group(1)])
                cur = subs[key] = {"optional": True, "type": "command", "desc": [cm.group(2)]}
                continue
            if cur is not None and re.match(r"^\s{10,}\S", line):
                cur["desc"].append(line.strip())
            elif line.strip() == "":
                cur = None
    fin = lambda d: {k: entry({**{x: y for x, y in v.items() if x != "desc"}, "descHash": DH(" ".join(v["desc"]).strip()), "stability": "stable"})
                     for k, v in sorted(d.items())}
    return fin(flags), fin(subs)


# ---------------------------------------------------------------- YAML-ish definitions
def mini_yaml(text):
    """Top-level keys of the simple YAML used by agent definitions: scalars, flow/block lists,
    block scalars (| >) and nested maps (kept as raw text)."""
    out, lines, i = {}, text.splitlines(), 0
    while i < len(lines):
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*?)\s*$", lines[i])
        i += 1
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        block = []
        while i < len(lines) and (lines[i].startswith((" ", "\t")) or lines[i].strip() == ""):
            block.append(lines[i])
            i += 1
        while block and block[-1].strip() == "":
            block.pop()
        if val in ("|", ">", "|-", ">-", "|+", ">+"):
            body = "\n".join(b[2:] if b.startswith("  ") else b.strip() for b in block)
            out[key] = body if val.startswith("|") else re.sub(r"\s*\n\s*", " ", body).strip()
        elif val.startswith("["):
            out[key] = [x.strip().strip("'\"") for x in val.strip("[]").split(",") if x.strip()]
        elif val:
            out[key] = val.strip("'\"")
        else:
            items = [b.strip()[2:].strip().strip("'\"") for b in block if b.strip().startswith("- ") and not b.startswith("    ")]
            real = [b for b in block if b.strip() and not b.strip().startswith("#")]
            if items and all(b.strip().startswith("- ") for b in real):
                out[key] = items
            else:
                sub = {}
                for b in real:
                    sm = re.match(r"^  ([A-Za-z_][\w-]*):\s*(.*)$", b)
                    if sm:
                        sub[sm.group(1)] = sm.group(2).strip("'\"")
                out[key] = {"_raw": DH("\n".join(real)), **sub}
    return out


def agents_section(app):
    out = {}
    base = os.path.join(app, "definitions")
    files = sorted(glob.glob(os.path.join(base, "*.agent.yaml"))) + sorted(glob.glob(os.path.join(base, "sidekick", "*.yaml")))
    for p in files:
        y = mini_yaml(read(p))
        kind = "sidekick" if os.sep + "sidekick" + os.sep in p else "agent"
        name = y.get("name") or os.path.basename(p).split(".")[0]
        model = y.get("model")
        out[f"{kind}:{name}"] = entry({
            "file": os.path.relpath(p, app).replace(os.sep, "/"),
            "displayName": y.get("displayName"),
            "descHash": DH(y.get("description") if isinstance(y.get("description"), str) else json.dumps(y.get("description"))),
            "model": model if isinstance(model, list) else ([model] if model else None),
            "reasoningEffort": y.get("reasoningEffort"),
            "tools": sorted(y["tools"]) if isinstance(y.get("tools"), list) else y.get("tools"),
            "promptParts": {k: v for k, v in y["promptParts"].items() if k != "_raw"} if isinstance(y.get("promptParts"), dict) else y.get("promptParts"),
            "promptHash": DH(y.get("prompt") if isinstance(y.get("prompt"), str) else ""),
            "keys": sorted(y),
            "stability": "observed",
        })
    return out


def frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return {}
    return {k: v for k, v in mini_yaml(m.group(1)).items()}


def skills_section(app):
    out = {}
    for p in sorted(glob.glob(os.path.join(app, "builtin-skills", "*", "SKILL.md"))):
        d = os.path.dirname(p)
        text = read(p)
        fm = frontmatter(text)
        files = sorted(os.path.relpath(f, d).replace(os.sep, "/") for f in glob.glob(os.path.join(d, "**", "*"), recursive=True) if os.path.isfile(f))
        out[fm.get("name") or os.path.basename(d)] = entry({
            "dir": os.path.basename(d),
            "descHash": DH(fm.get("description") if isinstance(fm.get("description"), str) else ""),
            "frontmatter": {k: v for k, v in sorted(fm.items()) if k not in ("description", "name")},
            "files": files,
            "contentHash": H([hashlib.sha256(read(os.path.join(d, f), "rb")).hexdigest() for f in files]),
            "stability": "observed",
        })
    return out


def native_tool_schemas(blob):
    """Tool input schemas compiled into runtime.node. Each is laid out as
    <title, e.g. "Viewing file"><JSON schema><description>; the tool's wire name is not stored next
    to it, so entries are keyed by the title, or by their parameter list when untitled."""
    dec, out, covered, sigs = json.JSONDecoder(), {}, -1, {}
    for m in re.finditer(rb'\{"(?:type|properties|description|required|additionalProperties)":', blob):
        if m.start() < covered:
            continue  # nested inside a schema already taken
        try:
            text = blob[m.start(): m.start() + 200_000].decode("utf8", "replace")
            o, end = dec.raw_decode(text)
        except ValueError:
            continue
        if not (isinstance(o, dict) and o.get("type") == "object" and isinstance(o.get("properties"), dict)):
            continue
        n = len(text[:end].encode("utf8"))
        covered = m.start() + n
        pre = blob[max(0, m.start() - 120): m.start()].decode("utf8", "replace")
        post = blob[covered: covered + 400].decode("utf8", "replace")
        if pre.rstrip().endswith((",", ":", "[")):
            continue  # a sub-schema inside a oneOf/anyOf we could not decode as a whole
        # A title ("Viewing file") is glued to the end of the previous string; take the text after
        # the last lowercase/punctuation -> Capital boundary. Untitled schemas (the description sits
        # before them) are keyed by their parameter list instead.
        segs = re.split(r"(?<=[a-z0-9.!?`)\]}\"\n])(?=[A-Z])", pre)
        tail = segs[-1].strip()
        if len(segs) > 2 and re.fullmatch(r"[A-Z][a-z]{1,3}", segs[-2]):  # "Git"+"Hub Code Search"
            tail = segs[-2] + tail
        title = tail if re.fullmatch(r"[A-Z][A-Za-z0-9/'-]*(?: [A-Za-z0-9/'-]+){0,5}", tail) and len(tail) <= 48 \
            and not re.search(r"\b(failed|error|invalid|expected)\b", tail) else None  # log messages are not titles
        desc = re.split(r"(?<=[.!?])\s|\n", post, maxsplit=1)[0][:200]
        key = title or "params(" + ",".join(sorted(o["properties"])) + ")"
        # runtime.node can hold several identical copies of one schema (1.0.118 does); keep one
        sig = H({"fields": fields_of(o), "desc": DH(desc)})
        if any(seen == sig for kk, seen in sigs.items() if kk == key or kk.startswith(key + " #")):
            continue
        k, i = key, 2
        while k in out:
            k, i = f"{key} #{i}", i + 1
        sigs[k] = sig
        names = sorted(set(re.findall(r"(?:`|\*\*)([a-z][a-z0-9_]{2,40})(?:`|\*\*)", post[:300])))
        out[k] = entry({"fields": fields_of(o), "descHash": DH(desc), "mentions": names or None,
                        "stability": "internal"}, exclude=("descHash",))
    return out


def plugins_section(app):
    out = {}
    for d in sorted(glob.glob(os.path.join(app, "plugins", "*"))):
        if not os.path.isdir(d):
            continue
        man = {}
        for cand in ("plugin.json", ".plugin/plugin.json", ".claude-plugin/plugin.json", ".github/plugin/plugin.json"):
            p = os.path.join(d, cand)
            if os.path.exists(p):
                man, mpath = json.loads(read(p)), cand
                break
        else:
            mpath = None
        mcp = []
        for cand in (".mcp.json", "mcp.json"):
            p = os.path.join(d, cand)
            if os.path.exists(p):
                j = json.loads(read(p))
                mcp += sorted((j.get("mcpServers") or j.get("servers") or {}).keys())
        hooks = []
        hp = os.path.join(d, "hooks", "hooks.json")
        if os.path.exists(hp):
            hj = json.loads(read(hp))
            hooks = sorted((hj.get("hooks") or hj).keys()) if isinstance(hj, dict) else []
        skills = sorted(os.path.basename(os.path.dirname(s)) for s in glob.glob(os.path.join(d, "skills", "*", "SKILL.md")))
        exts = sorted({os.path.basename(os.path.dirname(s)) for s in glob.glob(os.path.join(d, "extensions", "*", "extension.*"))})
        rt = os.path.join(d, ".release-target")
        nfiles = sum(len(fs) for _, _, fs in os.walk(d))
        out[man.get("name") or os.path.basename(d)] = entry({
            "dir": os.path.basename(d),
            "manifest": mpath,
            "version": man.get("version"),
            "descHash": DH(man.get("description")),
            "manifestKeys": sorted(man),
            "mcpServers": mcp,
            "hookEvents": hooks,
            "skills": skills,
            "extensions": exts,
            "releaseTarget": read(rt).strip() if os.path.exists(rt) else None,
            "fileCount": nfiles,
            "stability": "observed",
        }, exclude=("fileCount",))
    return out


# ---------------------------------------------------------------- SDK .d.ts
DECL = re.compile(r"^export\s+(?:declare\s+)?(?:abstract\s+)?(interface|type|class|function|const|let|enum|namespace)\s+([A-Za-z_$][\w$]*)", re.M)


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", t)


def statement_end(t, i):
    depth, j = 0, i
    while j < len(t):
        c = t[j]
        if c in "\"'`":
            q = c
            j += 1
            while j < len(t) and t[j] != q:
                j += 2 if t[j] == "\\" else 1
        elif c in "{([<":
            depth += 1 if c != "<" or re.match(r"[\w$\s]", t[j - 1]) else 0
        elif c in "})]>":
            if c != ">" or t[j - 1] != "=":
                depth = max(0, depth - 1)
            if depth == 0 and c == "}" and re.match(r"\s*\n(?:export|declare|import|\Z)", t[j + 1:j + 40] + "\n"):
                return j + 1
        elif c == ";" and depth == 0:
            return j + 1
        j += 1
    return len(t)


def members(body):
    """Depth-1 members of an interface / class / object type: name -> {optional, type}."""
    out, depth, j, start = {}, 0, 0, None
    s = body[body.find("{") + 1: body.rfind("}")] if "{" in body else ""
    parts, cur = [], []
    for c in s:
        if c in "{([<":
            depth += 1
        elif c in "})]>":
            depth = max(0, depth - 1)
        if c in ";\n" and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
    parts.append("".join(cur))
    for p in parts:
        p = " ".join(p.split())
        m = re.match(r"^(?:readonly |static |private |protected |public |abstract |get |set )*([A-Za-z_$][\w$]*|\"[^\"]+\"|'[^']+')(\?)?\s*(\(|:|<)(.*)$", p)
        if not m or m.group(1) in ("constructor",) and m.group(3) != "(":
            continue
        name = m.group(1).strip("\"'")
        typ = (m.group(3) + m.group(4)).lstrip(":").strip() if m.group(3) != ":" else m.group(4).strip()
        out.setdefault(name, {"optional": bool(m.group(2)), "type": typ[:400]})
    return out


class Dts:
    def __init__(self, root):
        self.root, self.cache = root, {}

    def file(self, rel):
        rel = os.path.normpath(rel)
        if rel not in self.cache:
            p = os.path.join(self.root, rel)
            self.cache[rel] = strip_comments(read(p)) if os.path.exists(p) else ""
        return self.cache[rel]

    @staticmethod
    def target(cur, spec):
        spec = re.sub(r"\.(m|c)?js$", "", spec)
        return os.path.normpath(os.path.join(os.path.dirname(cur), spec + ".d.ts"))

    def exports(self, rel, seen=None):
        """name -> (file, typeOnly) for every name exported by rel."""
        seen = seen or set()
        if rel in seen:
            return {}
        seen.add(rel)
        t, out = self.file(rel), {}
        for m in DECL.finditer(t):
            out.setdefault(m.group(2), (rel, m.group(1) in ("interface", "type")))
        for m in re.finditer(r"export\s+(type\s+)?\{([^}]*)\}\s*from\s*[\"']([^\"']+)[\"']", t):
            tgt = self.target(rel, m.group(3))
            for item in m.group(2).split(","):
                item = item.strip()
                if not item:
                    continue
                to = bool(m.group(1)) or item.startswith("type ")
                item = item[5:].strip() if item.startswith("type ") else item
                src, _, alias = item.partition(" as ")
                out.setdefault((alias or src).strip(), (self.locate(tgt, src.strip(), set()), to))
        for m in re.finditer(r"export\s+(type\s+)?\{([^}]*)\}\s*;", t):  # local re-export of imported names
            for item in m.group(2).split(","):
                item = re.sub(r"^type\s+", "", item.strip())
                if item:
                    src, _, alias = item.partition(" as ")
                    out.setdefault((alias or src).strip(), (self.locate(rel, src.strip(), set()), bool(m.group(1))))
        for m in re.finditer(r"export\s+(type\s+)?\*\s+from\s*[\"']([^\"']+)[\"']", t):
            for k, (f, to) in self.exports(self.target(rel, m.group(2)), seen).items():
                out.setdefault(k, (f, to or bool(m.group(1))))
        return out

    def locate(self, rel, name, seen):
        if (rel, name) in seen:
            return rel
        seen.add((rel, name))
        t = self.file(rel)
        if re.search(r"^export\s+(?:declare\s+)?(?:abstract\s+)?(?:interface|type|class|function|const|let|enum|namespace)\s+" + re.escape(name) + r"\b", t, re.M):
            return rel
        for m in re.finditer(r"export\s+(?:type\s+)?\{([^}]*)\}\s*from\s*[\"']([^\"']+)[\"']", t):
            for item in m.group(1).split(","):
                item = re.sub(r"^type\s+", "", item.strip())
                src, _, alias = item.partition(" as ")
                if (alias or src).strip() == name:
                    return self.locate(self.target(rel, m.group(2)), src.strip(), seen)
        for m in re.finditer(r"import\s+(?:type\s+)?\{([^}]*)\}\s*from\s*[\"']([^\"']+)[\"']", t):
            for item in m.group(1).split(","):
                item = re.sub(r"^type\s+", "", item.strip())
                src, _, alias = item.partition(" as ")
                if (alias or src).strip() == name:
                    return self.locate(self.target(rel, m.group(2)), src.strip(), seen)
        for m in re.finditer(r"export\s+(?:type\s+)?\*\s+from\s*[\"']([^\"']+)[\"']", t):
            r = self.locate(self.target(rel, m.group(1)), name, seen)
            if self.decl(r, name):
                return r
        return rel

    def decl(self, rel, name):
        t = self.file(rel)
        texts = []
        for m in re.finditer(r"^export\s+(?:declare\s+)?(?:abstract\s+)?(interface|type|class|function|const|let|enum|namespace)\s+" + re.escape(name) + r"\b", t, re.M):
            texts.append((m.group(1), t[m.start(): statement_end(t, m.end())]))
        return texts


def sdk_section(sdk_root):
    d = Dts(sdk_root)
    out = {}
    for entry_file, label in (("index.d.ts", "."), ("extension.d.ts", "./extension")):
        if not os.path.exists(os.path.join(sdk_root, entry_file)):
            continue
        for name, (f, type_only) in sorted(d.exports(entry_file).items()):
            key = name if label == "." else f"extension:{name}"
            decls = d.decl(f, name)
            kind = decls[0][0] if decls else "unresolved"
            text = " ".join(" ".join(x[1].split()) for x in decls)
            flds = {}
            for k, body in ([] if f.startswith("generated") else decls):  # generated/ mirrors the schemas
                if k in ("interface", "class") or (k == "type" and re.match(r"^export\s+(?:declare\s+)?type\s+[\w$]+(?:<[^=]*>)?\s*=\s*\{", body)):
                    flds.update(members(body))
            out[key] = entry({
                "kind": kind,
                "from": f.replace(os.sep, "/"),
                "typeOnly": type_only or kind in ("interface", "type"),
                "fields": flds if flds else None,
                "shapeHash": H(text),
                "stability": "stable",
            })
    return out


def sdk_compare(sdk_pkg, bundled):
    pj = json.loads(read(os.path.join(sdk_pkg, "package.json")))
    dist = os.path.join(sdk_pkg, "dist")
    rel = lambda root: {os.path.relpath(p, root).replace(os.sep, "/"): hashlib.sha256(read(p, "rb")).hexdigest()
                        for p in glob.glob(os.path.join(root, "**", "*.d.ts"), recursive=True)}
    a, b = rel(dist), rel(bundled)
    return {"name": pj.get("name"), "version": pj.get("version"), "dtsFiles": len(a),
            "matchesBundled": a == b,
            "differingFiles": sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}


# ---------------------------------------------------------------- main
def main():
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not sys.argv[i - 1].startswith("--")]
    if not args:
        sys.exit(__doc__)
    app = args[0]
    pkg = json.loads(read(os.path.join(app, "package.json")))
    version = pkg.get("version")
    js = read(os.path.join(app, "cli-main.js"))
    js_all = js + "\n".join(read(os.path.join(app, f)) for f in ("index.js", "app.js", "sea-loader.js", "npm-loader.js", "restart-supervisor.js")
                            if os.path.exists(os.path.join(app, f)))
    cli_native, runtime_native = native_files(app)
    native = mm(cli_native[0]) if cli_native else b""
    topics, facts = help_facts(native) if cli_native else ([], {})
    tmap = {t["name"]: t for t in topics}
    # Saved `copilot help <topic>` pages win over the embedded text: some topics (config) are
    # rendered at run time from the settings catalog, so only the real output is complete.
    if arg("--help-dir"):
        # summaries come from the "Help Topics:" list in the saved top-level --help page
        hp, summ = os.path.join(arg("--help-dir"), "help.txt"), {}
        if os.path.exists(hp):
            block = re.search(r"^Help Topics:\n((?:  \S.*\n?)+)", read(hp), re.M)
            for line in (block.group(1).splitlines() if block else []):
                parts = line.strip().split(None, 1)
                summ[parts[0]] = parts[1].strip() if len(parts) > 1 else ""
        for p in sorted(glob.glob(os.path.join(arg("--help-dir"), "topic-*.txt"))):
            name = os.path.basename(p)[len("topic-"):-len(".txt")]
            tmap[name] = {"name": name, "summary": summ.get(name) or tmap.get(name, {}).get("summary", ""), "content": read(p)}
        # the flag and subcommand heuristics below read the same pages, so they do not depend on
        # how a given build embeds its help topics (1.0.118 changed that)
        topics = sorted(tmap.values(), key=lambda t: t["name"])

    out = {"manifestVersion": 1, "cliVersion": version,
           "source": {"kind": "copilot-app", "label": arg("--label", "copilot"), "version": version,
                      "gitCommit": (pkg.get("buildMetadata") or {}).get("gitCommit"),
                      "files": {f: hashlib.sha256(read(os.path.join(app, f), "rb")).hexdigest()[:16]
                                for f in ("cli-main.js", "changelog.json", "schemas/api.schema.json", "schemas/session-events.schema.json")
                                if os.path.exists(os.path.join(app, f))},
                      "native": [os.path.relpath(p, app).replace(os.sep, "/") for p in cli_native + runtime_native]}}

    # --- CLI flags
    clap = clap_flags(native) if cli_native else {}
    jsf = js_argv_flags(js)
    topic_text = "\n".join(t["content"] for t in topics)
    ment = mentioned_flags(topic_text)
    # every other `--flag` string in cli-native.node (clap dedups strings, so a pair can vanish
    # while the flag stays; this keeps such flags from showing up as removed)
    ntext = mentioned_flags("\n".join(x.decode("utf8", "replace") for x in re.findall(rb"[ -~]{6,}", native))) if cli_native else set()
    flags = {}
    # a multi-word `--flag` in native text whose snake_case clap id is also present is a clap arg
    # whose VALUE_NAME/long pair was string-deduplicated away (e.g. --no-color in 1.0.117)
    clap_ids = {f for f in ntext - set(clap) if "-" in f and re.search(rb"[a-z]" + f.replace("-", "_").encode() + rb"|^" + f.replace("-", "_").encode() + rb"[a-z]", native)} if cli_native else set()
    clap.update({f: None for f in clap_ids})
    for f in sorted(set(clap) | jsf | ment):
        if NODE_FLAGS.match(f):
            continue
        src = sorted(s for s, ok in (("clap", f in clap), ("js", f in jsf), ("helpTopics", f in ment)) if ok)
        flags["--" + f] = entry({"optional": True, "type": f"<{clap[f]}>" if clap.get(f) else "unknown",
                                 "sources": src, "stability": "stable" if "helpTopics" in src else "observed"})
    out["cliFlags"] = flags

    out["subcommands"] = {k: entry({"optional": True, "type": "command", "sources": sorted(v), "stability": "observed"})
                          for k, v in sorted(subcommand_evidence(js, topics).items())}

    # --- slash commands
    doc = documented_slash(facts.get("COMMANDS_HELP", ""))
    jsc = js_slash_commands(js)
    slash = {}
    for name in sorted(set(doc) | set(jsc)):
        d, j = doc.get(name), jsc.get(name, {})
        slash[name] = entry({"optional": True, "type": (d or {}).get("group") or "undocumented",
                             "aliases": sorted(set((d or {}).get("aliases", [])) | set(j.get("aliases", []))),
                             "descHash": DH((d or {}).get("desc")), "helpHash": j.get("helpHash"),
                             "objectKeys": j.get("keys"), "documented": d is not None, "inBundle": bool(j),
                             "stability": "stable" if d else "observed"})
    out["slashCommands"] = slash

    # --- env vars
    env_doc = documented_items(tmap.get("environment", {}).get("content", ""))
    env_doc.update({k: v for k, v in documented_items(tmap.get("providers-env", {}).get("content", "")).items() if k not in env_doc})
    ev_re = re.compile(rb"(?<![A-Za-z0-9_])((?:COPILOT|GH|GITHUB)_[A-Z0-9]+(?:_[A-Z0-9]+)*)(?![A-Za-z0-9_])")
    ev_js = {x.decode() for x in ev_re.findall(js_all.encode())}
    known = set(env_doc) | ev_js
    ev_nat = set()
    tok = re.compile(rb"(?<![A-Za-z0-9_])((?:COPILOT|GH|GITHUB)_[A-Z0-9_]*[A-Z0-9])(?![A-Z0-9_])(.?)", re.S)
    for p in cli_native + runtime_native:
        # Native rodata strings are not NUL-separated, so a name is often glued to the next string.
        # A new name counts only when followed by a non-letter; a known name also when followed by
        # a lowercase letter (the next string starting).
        for name, nxt in set(tok.findall(mm(p))):
            n = name.decode()
            if re.search(r".(COPILOT|GITHUB)_", n):
                continue
            if not nxt.isalpha() or (n in known and nxt.islower()):
                ev_nat.add(n)
    env = {}
    for v in sorted(set(k for k in env_doc if re.match(r"^[A-Z][A-Z0-9_]+$", k)) | ev_js | ev_nat):
        if not re.match(r"^(COPILOT|GH|GITHUB)_", v) and v not in env_doc:
            continue
        src = sorted(s for s, ok in (("documented", v in env_doc), ("js", v in ev_js), ("native", v in ev_nat)) if ok)
        env[v] = entry({"optional": True, "type": "env", "sources": src, "descHash": DH(env_doc.get(v)) if v in env_doc else None,
                        "stability": "stable" if v in env_doc else ("observed" if v in ev_js else "internal")})
    out["envVars"] = env

    cfg = documented_items(tmap.get("config", {}).get("content", ""))
    out["configKeys"] = {k: entry({"optional": True, "type": "setting", "descHash": DH(v), "stability": "stable"}) for k, v in sorted(cfg.items())}
    # The topic text is user-facing documentation, so a text change is a (neutral) surface change,
    # like a Claude flag's descHash.
    out["helpTopics"] = {t["name"]: entry({"summary": t["summary"], "contentHash": DH(t["content"]), "stability": "stable"})
                         for t in sorted(tmap.values(), key=lambda t: t["name"])}

    # --- schemas
    rpc, events, types, enums = schema_sections(app)
    out["rpcMethods"], out["sessionEvents"], out["schemaTypes"], out["schemaEnums"] = rpc, events, types, enums

    # --- built-ins
    agents = agents_section(app)
    tools = {}
    sdk_js = os.path.join(app, "copilot-sdk", "index.js")
    if os.path.exists(sdk_js):
        m = re.search(r"Isolated:\s*\[([^\]]*)\]", read(sdk_js))
        for t in re.findall(r'"([a-z][\w-]*)"', m.group(1) if m else ""):
            tools.setdefault(t, set()).add("sdkIsolated")
    for key, a in agents.items():
        for t in a.get("tools") or []:
            if "/" not in t and t != "*":
                tools.setdefault(t, set()).add("agentDefinitions")
    for m in re.finditer(r"\{((?:[a-z_]+:\"[^\"]*\",){5,}[a-z_]+:\"[^\"]*\")\}", js):
        keys = re.findall(r"([a-z_]+):\"", m.group(1))
        if "bash" in keys and "view" in keys:
            for t in keys:
                tools.setdefault(t, set()).add("uiLabels")
    rt = mm(runtime_native[0]) if runtime_native else b""
    for m in re.finditer(rb"(?i:use|call|using|calling|invoke) (?:the )?(`|\*\*)?([a-z][a-z0-9_]{2,40})(`|\*\*)? tool\b", rt):
        name = m.group(2).decode()
        if (m.group(1) and m.group(3)) or "_" in name:  # delimited or snake_case: a real tool name
            tools.setdefault(name, set()).add("runtimePrompts")
    out["builtinTools"] = {k: entry({"sources": sorted(v), "stability": "observed"}) for k, v in sorted(tools.items())}
    out["nativeToolSchemas"] = native_tool_schemas(rt) if runtime_native else {}
    out["builtinAgents"] = agents
    out["builtinSkills"] = skills_section(app)
    out["plugins"] = plugins_section(app)

    bundled = os.path.join(app, "copilot-sdk")
    out["sdkExports"] = sdk_section(bundled) if os.path.isdir(bundled) else {}
    sdks = arg("--sdk", multi=True)
    if sdks:
        out["source"]["sdkPackages"] = [sdk_compare(p, bundled) for p in sdks]

    out["package"] = {k: entry({"value": pkg[k], "stability": "stable"}) for k in sorted(pkg)
                      if k in ("version", "buildMetadata", "optionalDependencies", "dependencies", "engines", "copilotRuntime", "bin", "type")}

    sea = arg("--sea-blob")
    if sea:
        sb = json.loads(read(sea))
        out["nodeRuntime"] = {
            "execArgv": entry({"values": sb.get("execArgv", []), "stability": "internal"}),
            "seaFlags": entry({"values": sb.get("flagNames", []), "stability": "internal"}),
            "assets": entry({"values": sorted(a["name"] for a in sb.get("assets", [])), "stability": "internal"}),
        }

    hd = arg("--help-dir")
    if hd:
        out["helpFlags"], out["helpSubcommands"] = parse_help_dir(hd)
        out["source"]["helpTexts"] = len(glob.glob(os.path.join(hd, "*.txt")))

    out["counts"] = {k: len(v) for k, v in out.items() if isinstance(v, dict) and k not in ("source", "counts")}
    sys.stdout.write(dumps(out) + "\n")


def dumps(obj, level=0):
    """Indented JSON, but each small leaf object (only scalars / scalar lists) on one line, so a
    field change is a one-line git diff and the file stays compact."""
    one = lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(", ", ": "))
    scalar = lambda v: not isinstance(v, (dict, list)) or (isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v))
    if isinstance(obj, dict) and obj and not (all(scalar(v) for v in obj.values()) and len(one(obj)) <= 160):
        pad = " " * (level + 1)
        return "{\n" + ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {dumps(obj[k], level + 1)}" for k in sorted(obj)) + "\n" + " " * level + "}"
    if isinstance(obj, list) and obj and not scalar(obj):
        pad = " " * (level + 1)
        return "[\n" + ",\n".join(pad + dumps(x, level + 1) for x in obj) + "\n" + " " * level + "]"
    return one(obj)


if __name__ == "__main__":
    main()
