#!/usr/bin/env python3
"""Compare a `claude` binary that no longer embeds its JavaScript (2.1.339+) with an older one that does.

usage: python3 -I tools/extract-bundle-pool.py <old-binary> <old-bin-manifest.json> <new-binary> [--names FILE ...] [--help-page FILE] [--version V] -o OUT.json

From 2.1.339 the binaries (macOS, Linux and Windows) are compiled ahead of time and hold one packed string pool: every string is there, but
without separators, so tools/extract-bundle.py finds no flags or commands. This tool works by presence instead:

  gone       names from the old manifest that occur nowhere in the new binary
  prefixOnly names that occur only as the start of a longer lower-case or upper-case run (may be gone)
  new        names in the new pool that occur nowhere in the old binary. The end of a name is a guess, because the
             next string follows directly; `exact` is true when a --names file (readable text such as the VS Code
             extension bundle, sdk.d.ts or a help page) contains the same name with a proper end.
  commands   slash commands whose description is missing from the new pool (renamed, reworded or removed)

OUT.json is a manifest in the same format as extract-bundle.py writes (source.kind "string-pool"), so diff-manifest.py
and the next version step can use it: the old manifest, minus what is gone, plus the new exact names. The detail is in
its `pool` section. Descriptions can't be compared this way; compare the saved help pages for those.

Nothing is executed. Presence says that a string exists, not that a feature is enabled.
"""
import argparse, json, re

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("old"); ap.add_argument("manifest"); ap.add_argument("new"); ap.add_argument("--names", nargs="*", default=[]); ap.add_argument("--help-page"); ap.add_argument("--version"); ap.add_argument("-o", required=True)
a = ap.parse_args()
old, new = open(a.old, "rb").read(), open(a.new, "rb").read()
man = json.load(open(a.manifest)); texts = [open(p, "rb").read() for p in a.names]
ENV = rb"(?:CLAUDE_CODE|ANTHROPIC|CLAUDE_AGENT_SDK)_[A-Z0-9_]{2,60}"
FLAG = rb"--[a-z][a-z0-9]*(?:-[a-z0-9]+)*"


def index(rx, data): return {m.group(0) for m in re.finditer(rx, data)}


def presence(names, follow):
    """Split names into present, prefix-only and gone, by what follows each occurrence in the new binary."""
    gone, prefix = [], []
    for n in sorted(names):
        b = n.encode(); i = new.find(b)
        if i < 0: gone.append(n); continue
        while i >= 0 and re.match(follow, new[i + len(b):i + len(b) + 1]): i = new.find(b, i + 1)
        if i < 0: prefix.append(n)
    return {"checked": len(names), "gone": gone, "prefixOnly": prefix}


def runs(chars, data): return b"\n".join({m.group(0) for m in re.finditer(rb"[" + chars + rb"]{3,}", data)})  # small enough to search thousands of names in


def added(rx, end, chars):
    exact = set().union(*[{m.group(0) for m in re.finditer(rx + end, t)} for t in texts]) if texts else set()
    oldset, out = index(rx, old), {}
    newruns, oldruns = runs(chars, new), runs(chars, old)
    for n in exact:  # a readable name decides by itself, whatever is glued to it in the pool
        if newruns.find(n) >= 0 and oldruns.find(n) < 0: out[n.decode()] = {"exact": True}
    for c in index(rx, new):
        known = [x for x in exact if c.startswith(x)]; best = max(known, key=len) if known else None
        n = best or c
        if n in out or n in oldset or oldruns.find(n) >= 0: continue
        if best is None:  # an old name with the next string glued on is not new
            k = max((x for x in oldset if c.startswith(x)), key=len, default=b"")
            if len(k) > 14 or (len(k) > 6 and rx is FLAG and not c[len(k):].startswith(b"-")): continue
        out[n.decode()] = {"exact": best is not None}
    return dict(sorted(out.items()))


flags = {**man["cliFlags"], **man["cliHiddenFlags"]}
cmds = {}
for m in re.finditer(rb'\{type:"(?:local|local-jsx|prompt)",name:"([\w:-]+)"', old):
    seg = old[m.end():m.end() + 800]; e = seg.find(b'{type:"'); seg = seg[:e if e > 0 else 500]
    d = re.search(rb'(?:description:|get description\(\)\{return)"((?:[^"\\]|\\.){12,300})"', seg)
    if d and b"\\" not in d.group(1): cmds.setdefault("/" + m.group(1).decode(), d.group(1))
env = presence(man["binaryStrings"]["envVars"], rb"[A-Z0-9_]"); env["prefixOnly"] = len(env["prefixOnly"])  # neighbours are upper-case too: no signal
sub = man["observedWire"]["subtypeLiterals"]
SUB = rb'subtype(?::|===?|!==?)"([a-z][a-z0-9_]*)"'
newsub = sorted({m.group(1).decode() for t in texts for m in re.finditer(SUB, t)} - set(sub))
res = {"newHasSource": new.count(b"// @bun @bytecode") > 100,
       "flags": {**presence(flags, rb"[a-z0-9-]"), "new": added(FLAG, rb"(?![a-z0-9-])", rb"a-z0-9-")},
       "envVars": {**env, "new": added(ENV, rb"(?![A-Z0-9_])", rb"A-Z0-9_")},
       "subtypes": {**presence(sub, rb"[a-z0-9_]"), "new": {n: {"exact": True} for n in newsub if new.find(n.encode()) >= 0 and old.find(n.encode()) < 0}},
       "commands": {"checked": len(cmds), "descriptionMissing": {n: d.decode() for n, d in sorted(cmds.items()) if new.find(d) < 0}}}
page = open(a.help_page).read() if a.help_page else ""
out = json.loads(json.dumps(man)); out["source"] = {"kind": "string-pool", "label": man["source"]["label"], "file": a.new, "version": a.version, "bytes": len(new)}
for n in res["flags"]["gone"]: out["cliFlags"].pop(n, None); out["cliHiddenFlags"].pop(n, None)
for n, v in res["flags"]["new"].items():
    if v["exact"]: out["cliFlags" if re.search(re.escape(n) + r"(?![\w-])", page) else "cliHiddenFlags"][n] = {"optional": True, "type": "unknown", "descHash": "string-pool"}
for n in res["commands"]["descriptionMissing"]: out["slashCommands"][n]["descHash"] = "missing"
exact = lambda k: [n for n, v in res[k]["new"].items() if v["exact"]]
out["binaryStrings"]["envVars"] = sorted(set(man["binaryStrings"]["envVars"]) - set(env["gone"]) | set(exact("envVars")))
out["observedWire"]["subtypeLiterals"] = sorted(set(sub) - set(res["subtypes"]["gone"]) | set(exact("subtypes")))
out["pool"] = res
json.dump(out, open(a.o, "w"), indent=2, sort_keys=True, ensure_ascii=False)
for k in ("flags", "envVars", "subtypes"):
    r = res[k]; print(k, "checked", r["checked"], "gone", len(r["gone"]), "new", len(r["new"]), "exact", len(exact(k)))
print("commands checked", len(cmds), "description missing", len(res["commands"]["descriptionMissing"]))
