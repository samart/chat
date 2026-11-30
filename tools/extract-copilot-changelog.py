#!/usr/bin/env python3
"""Slice the Copilot CLI's own changelog.json to the versions in (old, new] and cross-check a diff.

Usage: python3 -I extract-copilot-changelog.py <app-dir>/changelog.json OLD NEW [--diff diff.json]

changelog.json (shipped inside the app, schema "./changelog-schema.json") is an object:
  "unpublished": [...]                      entries not yet in a release
  "<version>":   [{type, description, related_pull_requests?, related_issues?}, ...]
Keys run newest first and include prereleases (1.0.117-0 ... 1.0.117-4). A stable entry repeats
every prerelease entry since the previous stable, so the stable key alone describes the step;
`firstIn` records which prerelease each bullet first appeared in.

Output mirrors extract-changelog.py: {range, releases: [{version, bullets: [{verb, protocol,
idents, text, ...}]}], counts, crossCheck: {explained, silent}}.
"""
import json
import re
import sys

path, old, new = sys.argv[1], sys.argv[2], sys.argv[3]
log = json.load(open(path, encoding="utf8"))


def vkey(v):
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:-(\d+))?", v)
    base = tuple(int(x) for x in m.group(1, 2, 3))
    # 1.0.117-3 < 1.0.117 ; non-numeric prereleases (unstable builds) sort first
    return base + ((int(m.group(4)),) if m.group(4) else (float("inf"),))


PROTOCOL_HINTS = re.compile(r"`[^`]+`|\bSDK\b|\bRPC\b|JSON-RPC|--[a-z][\w-]+|\bsetting|\bhook|\bACP\b|\bMCP\b|"
                            r"\bevent\b|\bschema\b|environment variable|\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b|/[a-z][\w-]+", re.I)
versions = [k for k in log if re.match(r"^\d+\.\d+\.\d+", k)]
in_range = sorted((v for v in versions if vkey(old) < vkey(v) <= vkey(new)), key=vkey)
stables = [v for v in in_range if "-" not in v]


def bullet(e, first=None):
    t = e["description"]
    return {"verb": e.get("type", ""), "protocol": bool(PROTOCOL_HINTS.search(t)),
            "idents": sorted(set(re.findall(r"`([^`]+)`", t)) | set(re.findall(r"(?<![\w-])(--[a-z][\w-]+)", t))),
            "text": t, **({"firstIn": first} if first else {}),
            "pullRequests": len(e.get("related_pull_requests") or []), "issues": e.get("related_issues") or []}


releases = []
for s in stables:
    pres = [v for v in in_range if v.startswith(s + "-")]
    first = {}
    for p in pres:
        for e in log.get(p) or []:
            first.setdefault(e["description"], p)
    releases.append({"version": s, "prereleases": pres, "bullets": [bullet(e, first.get(e["description"])) for e in log.get(s) or []]})
# prereleases of a later, not yet stable version (or ones folded into an earlier stable)
orphans = [v for v in in_range if "-" in v and v.split("-")[0] not in stables]
for p in orphans:
    releases.append({"version": p, "prereleases": [], "bullets": [bullet(e) for e in log.get(p) or []]})

all_b = [b for r in releases for b in r["bullets"]]
types = {}
for b in all_b:
    types[b["verb"]] = types.get(b["verb"], 0) + 1
out = {"range": [old, new], "source": {"file": "changelog.json", "versionKeys": len(versions),
                                       "prereleaseKeys": sum("-" in v for v in versions),
                                       "unpublished": len(log.get("unpublished") or [])},
       "releases": releases,
       "counts": {"releases": len(releases), "bullets": len(all_b), "protocolBullets": sum(b["protocol"] for b in all_b),
                  "uniqueBullets": len({b["text"] for b in all_b}), "byType": dict(sorted(types.items()))}}

if "--diff" in sys.argv:
    changes = json.load(open(sys.argv[sys.argv.index("--diff") + 1]))
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    words = lambda s: re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s).lower()
    corpus = " ".join(b["text"] for b in all_b)
    ncorpus, wcorpus = norm(corpus), " " + re.sub(r"[^a-z0-9]+", " ", corpus.lower()) + " "
    expl, silent = [], []
    for c in changes:
        key = c["key"]
        cands = [key, key.split("/")[-1], key.split(".")[-1], key.split(":")[-1]]
        d = c.get("detail")
        if isinstance(d, list):
            cands += [x["field"].lstrip("@") for x in d if isinstance(x, dict) and not x["field"].startswith("@")]
        if isinstance(d, dict) and "added" in d:
            cands += [str(x) for x in d["added"] + d["removed"]]
        hit = next((x for x in cands if len(norm(x)) >= 8 and (norm(x) in ncorpus or
                    (" " in words(x).strip() and " " + words(x).strip() + " " in wcorpus))), None)
        label = f'{c["section"]}:{key} {c["change"]}'
        (expl if hit else silent).append(label + (f" ~ {hit}" if hit else ""))
    out["crossCheck"] = {"explained": expl, "silent": silent}

print(json.dumps(out, indent=2, ensure_ascii=False))
