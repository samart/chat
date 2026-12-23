#!/usr/bin/env python3
"""Write the OpenCode wire reference for driver authors from the OpenAPI document the binary serves.

usage: python3 -I tools/opencode-reference.py <openapi.json> --version 2.6.3 [--model-tools FILE] -o spec/opencode-api-reference.md
       python3 -I tools/opencode-reference.py --fetch <opencode-binary> <openapi.json>

--fetch starts the binary's private server in a throwaway HOME, saves GET /openapi.json and stops it. It needs
neither the OpenCode source nor a network. The second form writes the reference: every operation a chat driver
needs with its inputs, outputs and errors, every public event, the configuration keys, and the types they use,
in a compact notation. The remaining operations are listed by name only.

Generated names that differ only in a suffix (`X`, `X_1`, `XEncoded`) are merged when their shapes are equal.
"""
import argparse, base64, json, os, re, shutil, subprocess, tempfile, textwrap, urllib.request

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("paths", nargs="+"); ap.add_argument("--fetch", action="store_true"); ap.add_argument("--version")
ap.add_argument("--model-tools"); ap.add_argument("-o", "--out")
a = ap.parse_args()

if a.fetch:
    binary, out = os.path.abspath(a.paths[0]), os.path.abspath(a.paths[1])
    root = os.path.realpath(tempfile.mkdtemp(prefix="opencode-ref-"))
    env = {"HOME": root, "PATH": "/usr/bin:/bin", "OPENCODE_PASSWORD": "x", "OPENCODE_DB": ":memory:", "OPENCODE_DISABLE_MODELS_FETCH": "1",
           "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_PROJECT_CONFIG": "1"}
    p = subprocess.Popen([binary, "serve", "--stdio", "--port", "0"], cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    try:
        url = json.loads(p.stdout.readline())["url"]
        r = urllib.request.Request(url + "/openapi.json", headers={"Authorization": "Basic " + base64.b64encode(b"opencode:x").decode()})
        with urllib.request.urlopen(r, timeout=20) as f: doc = json.load(f)
        with open(out, "w") as f: json.dump(doc, f, indent=1)
        print(out, len(doc["paths"]), "paths")
    finally:
        p.stdin.close(); p.wait(15); shutil.rmtree(root, ignore_errors=True)
    raise SystemExit

doc = json.load(open(a.paths[0])); schemas = doc["components"]["schemas"]
FLOAT = {"NaN", "Infinity", "-Infinity"}


# ---------------------------------------------------------------- merge generated name variants
def base(n): return re.sub(r"(_\d+|_[0-9a-f]{12})$", "", n).removesuffix("Encoded").rstrip(".")


def shape(s, seen=()):
    """The schema with every reference replaced by its base name, for comparing variants."""
    if isinstance(s, dict):
        if "$ref" in s: return {"$ref": base(s["$ref"].split("/")[-1])}
        if set(s.get("enum", ())) == FLOAT: return {"enum": "float"}
        return {k: shape(v) for k, v in s.items() if k != "description"}
    return [shape(x) for x in s] if isinstance(s, list) else s


groups = {}
for n in sorted(schemas): groups.setdefault(base(n), []).append(n)
name = {}
for b, ns in groups.items():
    first = json.dumps(shape(schemas[ns[0]]), sort_keys=True)
    for n in ns: name[n] = b if json.dumps(shape(schemas[n]), sort_keys=True) == first else n
defs = {}
for n in sorted(schemas): defs.setdefault(name[n], schemas[n])


# ---------------------------------------------------------------- compact notation
used = []


def note(s, comment="  // "):
    """The API's own description of a field, on one line."""
    d = s.get("description") or next((x["description"] for x in s.get("allOf", []) if isinstance(x, dict) and "description" in x), "")
    return comment + " ".join(d.split()) if d else ""


def show(s, top=False):
    if s is True or s == {} or s is None: return "any"
    if "$ref" in s:
        n = name[s["$ref"].split("/")[-1]]
        if n not in used: used.append(n)
        return n
    if "enum" in s: return " | ".join(json.dumps(x) for x in s["enum"])
    if "const" in s: return json.dumps(s["const"])
    for k in ("anyOf", "oneOf"):
        if k in s:
            parts = [show(x) for x in s[k] if set(x.get("enum", ())) != FLOAT]
            return (" |\n  " if top and len(parts) > 2 else " | ").join(dict.fromkeys(parts))
    t = s.get("type")
    if t is None and "allOf" in s: return " & ".join(dict.fromkeys(x for x in map(show, s["allOf"]) if x != "any")) or "any"
    if t == "array":
        i = show(s.get("items", {})); return f"({i})[]" if " | " in i else i + "[]"
    if t == "object":
        props, need = s.get("properties"), set(s.get("required", []))
        if not props:
            v = s.get("additionalProperties"); return "object" if v in (None, False, True) else "{[key]: " + show(v) + "}"
        fields = [k + ("" if k in need else "?") + ": " + show(v) for k, v in props.items()]
        one = "{" + ", ".join(fields) + "}"
        notes = [note(v) if isinstance(v, dict) and v.get("type") != "object" or isinstance(v, dict) and "description" in v else "" for v in props.values()]
        return one if not top or len(one) < 100 and not any(notes) else "{\n" + "".join(f"  {f},{n}\n" for f, n in zip(fields, notes)) + "}"
    if t == "string" and s.get("pattern") and top: return f"string  // {s['pattern']}"
    return t if isinstance(t, str) else " | ".join(t) if t else "any"


def content(c): return show(next(iter(c.values())).get("schema", {})) if c else None


def operation(method, path, op):
    lines = [f"{method} {path}"] + textwrap.wrap(op.get("description", ""), 150, initial_indent="  # ", subsequent_indent="  # ")
    for where in ("query", "header"):
        ps = [p for p in op.get("parameters", []) if p["in"] == where]
        for p in ps:
            if p["name"] == "location": t = "location[directory]?: AbsolutePath"
            elif p["name"] == "types" and path == "/api/event": t = "types?: event name, repeatable"
            else: t = p["name"] + ("" if p.get("required") else "?") + ": " + show(p.get("schema", {}))
            lines.append(f"  {where:<7}{t}" + ("" if p["name"] == "location" else note(p) or note(p.get("schema", {}))))
    body = content(op.get("requestBody", {}).get("content"))
    if body:
        full = show(next(iter(op["requestBody"]["content"].values()))["schema"], top=True)
        lines.append("  body   " + (full.replace("\n", "\n         ") if "  // " in full else body))
    errors = []
    for code, r in sorted(op.get("responses", {}).items()):
        t = content(r.get("content"))
        if code.startswith("2"): lines.append(f"  {code}    " + ("event stream of V2Event" if "event-stream" in json.dumps(r) else t or "(no body)"))
        elif code not in ("400", "401"): errors.append(f"{code} {t}")
    if errors: lines.append("  errors " + "; ".join(errors))
    return "\n".join(lines)


OPS = [  # heading, operationId prefixes; "=" means exactly this id
    ("Server and events", ["=server.info", "=event.subscribe", "=location.get", "=location.reload"]),
    ("Sessions", ["=session.list", "=session.create", "=session.get", "=session.update", "=session.remove", "=session.active", "=session.fork",
                  "=session.move", "=session.view", "=session.environment"]),
    ("Prompting and stopping", ["=session.prompt", "=session.command", "=experimental.session.skill", "=session.synthetic", "=session.shell", "=session.interrupt",
                                "=session.background", "=session.inbox.list", "=session.inbox.update", "=session.inbox.cancel", "=experimental.session.wait",
                                "=session.generate"]),
    ("Agent and model of a session", ["=session.switchAgent", "=session.switchModel"]),
    ("History, context, undo", ["=session.message.list", "=session.message.get", "=session.context", "=experimental.session.contextUsage", "=session.compact",
                                "=session.diff", "=session.revert.stage", "=session.revert.clear", "=session.revert.commit", "=experimental.session.log"]),
    ("Permissions", ["=session.permission.list", "=session.permission.get", "=session.permission.reply", "=permission."]),
    ("Forms", ["=session.form.list", "=session.form.get", "=session.form.reply", "=session.form.cancel", "=form.list"]),
    ("What a folder offers", ["agent.", "model.", "provider.", "command.", "skill.", "=config.get", "=mcp.list", "=mcp.resource.catalog", "plugin.list"]),
    ("Sign-in", ["credential.", "integration."]),
    ("Files, version control, shell", ["fs.", "=vcs.get", "=vcs.status", "=vcs.diff", "shell."]),
    ("Background jobs and host tools (experimental)", ["experimental.job.", "experimental.mcp.client"]),
]
every = {op["operationId"]: (m.upper(), p, op) for p, ms in doc["paths"].items() for m, op in ms.items() if isinstance(op, dict) and "operationId" in op}
taken, L = set(), []


def pick(pre):
    if pre == "=permission.": return [i for i in every if i.startswith("permission.")]
    return [pre[1:]] if pre[0] == "=" else [i for i in every if i.startswith(pre)]


def block(rows): return ["```text", *rows, "```", ""]


L += [f"# OpenCode {a.version}: API reference for driver authors", "",
      "Exact shapes for everything [the OpenCode specification](opencode-spec.md) uses. Read that first: it explains when to call what.", "",
      f"Generated by [opencode-reference.py](../tools/opencode-reference.py) from the OpenAPI document that the {a.version} binary serves at `GET /openapi.json`. "
      "Don't edit by hand. To get the same document yourself, start the server as in section 2.1 of the specification and fetch `/openapi.json` with the password.", "",
      "## 1. Notation", "",
      "- `name?` may be left out. `| null` may also be sent as null.",
      "- `{[key]: T}` is a map. `T[]` is a list. `object` and `any` are unchecked JSON.",
      "- `number` may also arrive as the string `\"NaN\"`, `\"Infinity\"` or `\"-Infinity\"` in a few fields. Accept that when decoding.",
      "- Lines starting with `#` are the API's own descriptions.",
      "- A comment after a type is the pattern its value must match.",
      "- Every `/api` operation can also return `400 InvalidRequestError` and `401 UnauthorizedError`; they are not repeated below.",
      "- `location[directory]` is a query parameter. URL-encode the brackets (`location%5Bdirectory%5D`). It says which folder the call is about; without it the server uses its own working directory.",
      "- Paths under `/api/experimental` may change in any release.", "",
      "## 2. Operations", ""]
for i, (title, pres) in enumerate(OPS, 1):
    ids = [x for pre in pres for x in pick(pre)]
    missing = [x for x in ids if x not in every]
    if missing: raise SystemExit(f"not in this version: {missing}")
    taken |= set(ids); L += [f"### 2.{i} {title}", ""]
    L += block(["\n\n".join(operation(*every[x]) for x in ids)])

# ---------------------------------------------------------------- events
union = next(s for n, s in sorted(schemas.items()) if base(n) == "V2Event" and ("anyOf" in s or "oneOf" in s))
EVENTS = [("Turn", r"session\.(execution|step|text|reasoning|tool|retry)\."), ("Inbox", r"session\.inbox\."), ("Permissions and forms", r"(permission|form)\."),
          ("Session record", r"session\."), ("Folder contents changed", r"(agent|model|provider|command|skill|config|plugin|integration|reference|websearch|mcp|credential|models-dev|filesystem|vcs|project|worktree|location)[.-]"),
          ("Shell and jobs", r"(shell|experimental\.job)\."), ("Other", r"")]
rows = {t: [] for t, _ in EVENTS}; count = 0
for item in union.get("anyOf") or union["oneOf"]:
    s = schemas[item["$ref"].split("/")[-1]] if "$ref" in item else item
    p = s.get("properties", {}); t = (p.get("type", {}).get("enum") or ["rpc.*"])[0]; count += 1
    d = show(p.get("data", {}))
    rows[next(g for g, rx in EVENTS if re.match(rx, t))].append(f"{t}{'' if 'durable' in p else '  (live)'}\n  {'no data' if d in ('any', 'object') and t != 'rpc.*' else d}")
L += ["## 3. Events", "",
      f"All {count} public event types. Each arrives as `data: <json>` in this envelope:", ""]
L += block(["{id: string, type: string, data: <below>, created?: number, location?: {directory: AbsolutePath}, metadata?: object,",
            " durable?: {aggregateID: string, seq: integer, version: integer}}"])
L += ["Events marked *(live)* have no `durable` field and are not stored. \"No data\" means the event only says that something changed: read it again over HTTP.", ""]
for i, (t, _) in enumerate(EVENTS, 1): L += [f"### 3.{i} {t}", ""] + block(rows[t])

# ---------------------------------------------------------------- configuration
L += ["## 4. Configuration", "", "The shape of `OPENCODE_CONFIG_CONTENT` and of `opencode.json`. Unknown and invalid keys are logged and ignored.", ""]
L += block([f"Config = {show(defs['Config.Info'], True)}"]); used = [n for n in used if n != "Config.Info"]

# ---------------------------------------------------------------- tools
if a.model_tools:
    L += ["## 5. Built-in tool inputs", "", "What arrives in `session.tool.called` as `input`, for the tools offered to a non-GPT model by default. GPT-5 and later get `patch {patchText: string}` instead of `edit` and `write`.", ""]
    tools = json.load(open(a.model_tools)); L += block([f"{n}  {show(t['parameters'])}" for n, t in sorted(tools.items())])

# ---------------------------------------------------------------- types, errors
done, out = set(), {}
queue = [n for n in used]
while queue:
    n = queue.pop(0)
    if n in done: continue
    done.add(n); before = len(used); out[n] = show(defs[n], True); queue += [x for x in used[before:]] + [x for x in used if x not in done and x not in queue]
errs = {n: v for n, v in out.items() if "_tag:" in v}
L += ["## 6. Types", ""] + block([f"{n} = {out[n]}" for n in sorted(out) if n not in errs])
L += ["## 7. Errors", "", "`_tag` names the error. Match on it, not on `message`.", ""] + block([f"{n} = {re.sub(chr(10) + ' +', ' ', errs[n]).replace(chr(10), ' ')}" for n in sorted(errs)])
rest = sorted((p, m, op.get("summary", "")) for i, (m, p, op) in every.items() if i not in taken)
L += ["## 8. Other operations", "", f"The {len(rest)} operations a chat driver does not need. Their shapes are in `/openapi.json`.", ""]
L += block([f"{m:<7}{p}{'  — ' + s if s else ''}" for p, m, s in rest])
text = "\n".join(L).rstrip() + "\n"
open(a.out, "w").write(text)
print(a.out, len(text.splitlines()), "lines,", len(taken), "operations in full,", len(rest), "listed,", count, "events,", len(out), "types")
