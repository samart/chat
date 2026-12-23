#!/usr/bin/env python3
"""Build the surface manifest of an OpenCode 2.x release from its tagged source.

usage: python3 -I tools/extract-opencode.py <source-root> --version V [--help-dir DIR] [--model-tools FILE] -o OUT.json

  <source-root>   checkout of github.com/anomalyco/opencode at tag vV (read as text, never executed)
  --help-dir      pages saved by collect-opencode-help.sh (flags and subcommands)
  --model-tools   model-tools.json saved by opencode-record.py (tools offered to the model)

Every entry carries a `hash`, so tools/diff-manifest.py compares it generically. Output is deterministic.
"""
import argparse, hashlib, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("--version", required=True); ap.add_argument("--help-dir")
ap.add_argument("--model-tools"); ap.add_argument("-o", required=True)
a = ap.parse_args()
api = json.load(open(f"{a.src}/packages/protocol/openapi.json"))
S = api["components"]["schemas"]


def h(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
def entry(d, desc=None):
    if desc: d["descHash"] = h(desc)[:10]
    d["hash"] = h(d); return d


def ty(s):
    if not s: return "any"
    if "$ref" in s: return s["$ref"].rsplit("/", 1)[-1]
    if "enum" in s: return "|".join(json.dumps(v) for v in s["enum"])
    for k in ("anyOf", "oneOf"):
        if k in s: return "|".join(ty(x) for x in s[k])
    if "allOf" in s: return "&".join(ty(x) for x in s["allOf"])
    t = s.get("type", "any")
    if t == "array": return ty(s.get("items")) + "[]"
    if t == "object" and s.get("properties"):
        r = s.get("required", [])
        return "{" + ",".join(f"{k}{'' if k in r else '?'}:{ty(v)}" for k, v in sorted(s["properties"].items())) + "}"
    if t == "object" and isinstance(s.get("additionalProperties"), dict): return f"record<{ty(s['additionalProperties'])}>"
    return t if isinstance(t, str) else "|".join(t)


def deref(s): return deref(S[s["$ref"].rsplit("/", 1)[-1]]) if s and "$ref" in s else (s or {})
def fields(s):
    s = deref(s); r = s.get("required", [])
    return {k: {"type": ty(v), "optional": k not in r} for k, v in sorted(s.get("properties", {}).items())}


ops = {}
for path, methods in api["paths"].items():
    for m, o in methods.items():
        if m not in ("get", "post", "put", "patch", "delete"): continue
        f = {f"{p['in']}:{p['name']}": {"type": ty(p.get("schema")), "optional": not p.get("required", False)} for p in o.get("parameters", [])}
        body = o.get("requestBody", {}).get("content", {})
        for ct, c in body.items():
            bf = fields(c.get("schema"))
            f.update({f"body:{k}": v for k, v in bf.items()} or {"body": {"type": ty(c.get("schema")), "optional": not o["requestBody"].get("required", False)}})
        res = {}
        for code, r in o["responses"].items():
            c = r.get("content", {}); res[code] = {ct: ty(x.get("schema")) for ct, x in c.items()} if c else "empty"
        oid = o["operationId"]
        assert oid not in ops, oid
        ops[oid] = entry({"method": m.upper(), "path": path, "group": (o.get("tags") or ["?"])[0], "fields": f, "responses": res,
                          "stability": "experimental" if "experimental" in oid or "/experimental/" in path else "stable"}, o.get("description"))

events = {}
for ref in S["V2Event"]["anyOf"]:
    s = deref(ref); p = s["properties"]; t = p["type"]["enum"][0] if "enum" in p["type"] else "rpc.*"  # plugin events: ^rpc\.
    assert t not in events, t
    events[t] = entry({"durable": "durable" in p, "version": ty(deref(p["durable"])["properties"]["version"]) if "durable" in p else "",
                       "fields": fields(p.get("data")), "stability": "experimental" if t.startswith("experimental.") else "stable"}, s.get("description"))

types, enums = {}, {}
for n, s in S.items():
    if n in events or n in ("V2Event",): continue
    if "enum" in s: enums[n] = entry({"values": sorted(map(json.dumps, s["enum"]))})
    elif s.get("properties"): types[n] = entry({"fields": fields(s), "additional": s.get("additionalProperties", True) is not False}, s.get("description"))
    else: types[n] = entry({"fields": {}, "type": ty(s)}, s.get("description"))

# Environment names read or documented in shipped source (tests excluded); the packages that name each one.
env = {}
for pkg in sorted(os.listdir(f"{a.src}/packages")):
    base = f"{a.src}/packages/{pkg}/src"
    if pkg in ("desktop", "ui") or not os.path.isdir(base): continue
    for d, dirs, fs in os.walk(base):
        dirs.sort()
        for f in sorted(fs):
            if not re.search(r"\.(ts|tsx|rs|js|mjs)$", f) or re.search(r"\.test\.|\.spec\.", f): continue
            for m in re.findall(r"\bOPENCODE_[A-Z][A-Z0-9_]*[A-Z0-9]\b", open(f"{d}/{f}", encoding="utf-8", errors="replace").read()):
                env.setdefault(m, set()).add(pkg)
env = {k: entry({"packages": sorted(v), "optional": True, "stability": "observed"}) for k, v in sorted(env.items())}

cfg_src = open(f"{a.src}/packages/schema/src/config.ts").read()
body = re.search(r'Schema\.Class<Info>\("Config\.Info"\)\(\{(.*?)\n\}\) \{\}', cfg_src, re.S).group(1)
cfg = {}
for m in re.finditer(r"^  (\$?\w+): (.*?)(?=^  \$?\w+: |\Z)", body, re.S | re.M):
    desc = re.search(r'description:\s*(".*?"|`.*?`)', m.group(2), re.S)
    cfg[m.group(1)] = entry({"type": re.sub(r"\s+", " ", re.split(r"\.annotate|\.pipe\(optional", m.group(2))[0]).strip(), "optional": True}, desc and desc.group(1))

flags, subs = {}, {}
if a.help_dir:
    for fn in sorted(os.listdir(a.help_dir)):
        if fn == "version.txt": continue
        page = open(f"{a.help_dir}/{fn}").read()
        cmd = " ".join(re.search(r"USAGE\n  opencode ?(.*)", page).group(1).split("[")[0].split("<")[0].split())
        for sec, dst in (("FLAGS", flags), ("GLOBAL FLAGS", flags), ("SUBCOMMANDS", subs)):
            if sec == "GLOBAL FLAGS" and fn != "help.txt": continue
            m = re.search(rf"^{sec}\n(.*?)(?:\n\n|\Z)", page, re.S | re.M)
            for line in (m.group(1).split("\n") if m else []):
                left, _, desc = line.strip().partition("    ") if "    " in line.strip() else (line.strip(), "", "")
                if not left: continue
                name = left.split()[0].rstrip(",")
                dst[(cmd + " " + name).strip()] = entry({"usage": left, "optional": True}, desc.strip())

tools = {}
if a.model_tools:
    for n, t in json.load(open(a.model_tools)).items():
        tools[n] = entry({"fields": fields(t["parameters"]), "stability": "observed"}, t.get("description"))

man = {"manifestVersion": 1, "product": "opencode", "version": a.version, "source": {"version": a.version, "tag": "v" + a.version, "openapiHash": h(api)},
       "httpOperations": ops, "events": events, "schemaTypes": types, "schemaEnums": enums, "helpFlags": flags, "helpSubcommands": subs,
       "configKeys": cfg, "envVars": env, "modelTools": tools}
man["counts"] = {k: len(v) for k, v in man.items() if isinstance(v, dict) and k != "source"}
json.dump(man, open(a.o, "w"), indent=1, sort_keys=True, ensure_ascii=False); open(a.o, "a").write("\n")
print(json.dumps(man["counts"]), "| durable events", sum(e["durable"] for e in events.values()),
      "| experimental ops", sum(o["stability"] == "experimental" for o in ops.values()))
