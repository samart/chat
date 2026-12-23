#!/usr/bin/env python3
"""Record hermetic OpenCode 2.x server scenarios against a scripted local model.

usage: python3 -I tools/opencode-record.py <opencode-binary> <out-dir> [scenario ...]
       RECORD_LOCAL_MODEL=<ollama model> python3 -I tools/opencode-record.py <opencode-binary> <out-dir>

Drives `opencode serve --stdio` over HTTP + SSE. Free and offline: a mock OpenAI-compatible model on
loopback, a throwaway HOME and git work folder, config passed inline, and (macOS) a sandbox-exec
profile that denies every non-loopback connection. OpenCode discovers local model servers (Ollama and
others) by default, which would record the models installed on this machine; the inline config turns
those plugins off and allows only the mock provider. Refuses to write into an existing scenario folder.

With RECORD_LOCAL_MODEL set, a real model served by Ollama on loopback answers instead of the mock, and
the LIVE scenarios run. Only the named model is configured, so no other local model name is recorded.
Those runs are not repeatable word for word; use them to check the mock, not to diff versions.

Per scenario it writes http.jsonl (requests and replies), events.jsonl (the /api/event frames of the
sessions it created), messages.jsonl (the final projection) and log.jsonl (what the experimental log
route replays). `run_*` scenarios save one `run --standalone --format json` process; `acp` saves the
JSON-RPC lines of one `opencode acp` process.
`server.json` holds the start-up line, info and shutdown result; `model-tools.json` the tools offered.
"""
import base64, http.server, json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.parse, urllib.request

LIVE = os.environ.get("RECORD_LOCAL_MODEL")
BIN, OUT, ONLY = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3:]
PASSWORD = "recording-only"
AUTH = "Basic " + base64.b64encode(("opencode:" + PASSWORD).encode()).decode()

# ---------------------------------------------------------------- mock model
model_requests = []


def chunk(delta=None, finish=None, usage=None):
    c = {"id": "mock", "object": "chat.completion.chunk", "created": 0, "model": "mock",
         "choices": [] if delta is None and finish is None else [{"index": 0, "delta": delta or {}, "finish_reason": finish}]}
    if usage:
        c["usage"] = {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}
    return c


def text(*parts, reasoning=()):
    return [chunk({"role": "assistant", "content": ""})] + [chunk({"reasoning_content": r}) for r in reasoning] + \
           [chunk({"content": p}) for p in parts] + [chunk(finish="stop"), chunk(usage=True)]


def call(*calls):
    out = [chunk({"role": "assistant", "content": ""})]
    for i, (name, args) in enumerate(calls):
        a = json.dumps(args); mid = len(a) // 2
        out.append(chunk({"tool_calls": [{"index": i, "id": f"call_{name}_{i}", "type": "function",
                                          "function": {"name": name, "arguments": a[:mid]}}]}))
        out.append(chunk({"tool_calls": [{"index": i, "function": {"arguments": a[mid:]}}]}))
    return out + [chunk(finish="tool_calls"), chunk(usage=True)]


TOOL_SCRIPTS = {  # marker in the user prompt -> first reply; the reply after the tool result is plain text
    "SCN:read": [("read", {"path": "hello.txt"})],
    "SCN:shell": [("shell", {"command": "echo recorded", "description": "Print a word"})],
    "SCN:edit": [("edit", {"path": "hello.txt", "oldString": "hello", "newString": "goodbye"})],
    "SCN:parallel": [("read", {"path": "hello.txt"}), ("glob", {"pattern": "*.txt"})],
    "SCN:question": [("question", {"questions": [{"question": "Which colour?", "header": "Colour", "options": [
        {"label": "Red", "description": "Warm"}, {"label": "Blue", "description": "Cool"}]}]})],
    "SCN:subagent": [("subagent", {"agent": "explore", "description": "Look around", "prompt": "SCN:child say hi"})],
    "SCN:hosttool": [("execute", {"code": "return await tools.recorder.lookup({ word: 'hi' })"})],
    "SCN:steer": [("shell", {"command": "sleep 1", "description": "Wait"})],
    "SCN:queue": [("shell", {"command": "sleep 1", "description": "Wait"})],
    "SCN:subslow": [("subagent", {"agent": "explore", "description": "Look around", "prompt": "SCN:slow talk"})],
    "SCN:subbg": [("subagent", {"agent": "explore", "description": "Look around", "prompt": "SCN:long talk"})],
    "SCN:env": [("shell", {"command": "env | cut -d= -f1 | sort | tr '\\n' ' '", "description": "List variable names"})],
    "SCN:mcpdirect": [("tiny_echo", {"word": "hi"})],
    "SCN:mcpexec": [("execute", {"code": "return await tools.tiny.echo({ word: 'hi' })"})],
    "SCN:badtool": [("read", {"path": "missing.txt"})],
}


class Model(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a): pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        msgs = body.get("messages", [])
        users = [m for m in msgs if m["role"] == "user"]
        flat = lambda m: m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"))
        last = msgs[-1] if msgs else {}
        prompt = flat(users[-1]) if users else ""
        marker = (re.findall(r"SCN:\w+", prompt) or [None])[-1]
        tools = [t["function"]["name"] for t in body.get("tools", [])]
        model_requests.append({"at": time.time(), "marker": marker, "lastRole": last.get("role"), "tools": tools, "raw": body})
        slow = 0
        if marker == "SCN:auth" and tools: return self.fail(401, {"error": {"message": "Invalid API key", "code": "invalid_api_key"}})
        if marker == "SCN:badrequest" and tools: return self.fail(400, {"error": {"message": "Mock rejects this request"}})
        if marker == "SCN:retry" and tools and sum(r["marker"] == marker and bool(r["tools"]) for r in model_requests) == 1:
            return self.fail(429, {"error": {"message": "Rate limited by the mock"}})
        if marker == "SCN:cut" and tools and sum(r["marker"] == marker and bool(r["tools"]) for r in model_requests) == 1:
            self.send_response(200); self.send_header("content-type", "text/event-stream"); self.send_header("content-length", "999999"); self.end_headers()
            for c in text("Half an ", "answer")[:3]: self.wfile.write(b"data: " + json.dumps(c).encode() + b"\n\n"); self.wfile.flush(); time.sleep(0.2)
            self.close_connection = True; return  # the connection drops in mid-reply
        if "structured summary" in prompt:  # compaction: the server accepts only a summary with every template heading
            reply = text("\n".join(h + "\n- Recorded.\n" for h in dict.fromkeys(re.findall(r"(?m)^## .+$", prompt))))
        elif not tools: reply = text("Mock title")
        elif "<background-result" in prompt and any("SCN:subbg" in flat(m) for m in users): reply, slow = text(*[f"again{i} " for i in range(40)]), 0.05
        elif last.get("role") == "tool" and marker == "SCN:subslow":
            reply, slow = text(*[f"parent{i} " for i in range(40)]), 0.05
        elif last.get("role") == "tool": reply = text("Done ", "after the tool.")
        elif marker in TOOL_SCRIPTS: reply = call(*TOOL_SCRIPTS[marker])
        elif marker == "SCN:reasoning": reply = text("The answer ", "is 4.", reasoning=("Two plus ", "two."))
        elif marker == "SCN:slow":
            reply, slow = text(*[f"word{i} " for i in range(40)]), 0.05
        elif marker == "SCN:think": reply, slow = text(*[f"word{i} " for i in range(20)], reasoning=[f"thought{i} " for i in range(20)]), 0.05
        elif marker == "SCN:long": reply, slow = text(*[f"word{i} " for i in range(100)]), 0.05
        else: reply = text("Hello ", "from ", "the mock.")
        self.send_response(200)
        self.send_header("content-type", "text/event-stream"); self.send_header("connection", "close"); self.end_headers()
        try:
            for c in reply:
                self.wfile.write(b"data: " + json.dumps(c).encode() + b"\n\n"); self.wfile.flush()
                if slow: time.sleep(slow)
            self.wfile.write(b"data: [DONE]\n\n")
        except OSError:
            pass  # the client interrupted the stream
        self.close_connection = True

    def fail(self, status, obj):
        b = json.dumps(obj).encode()
        self.send_response(status); self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)


mock = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model); mock.daemon_threads = True
threading.Thread(target=mock.serve_forever, daemon=True).start()

# ---------------------------------------------------------------- server under test
root = os.path.realpath(tempfile.mkdtemp(prefix="opencode-rec-"))
home, cwd = os.path.join(root, "home"), os.path.join(root, "work")
os.makedirs(home); os.makedirs(cwd)
open(os.path.join(cwd, "hello.txt"), "w").write("hello world\n")
genv = {"HOME": home, "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
for c in (["init", "-q"], ["add", "."], ["-c", "user.name=rec", "-c", "user.email=rec@example.com", "commit", "-qm", "init"]):
    subprocess.run(["git"] + c, cwd=cwd, env=genv, check=True)
config = {"model": "mock/mock", "update": "disable", "share": "disabled",
          "plugins": [f"-opencode.provider.{p}" for p in ("ollama", "lmstudio", "vllm", "litellm", "bifrost")],
          "policies": [{"action": "provider.use", "resource": "*", "effect": "deny"},
                       {"action": "provider.use", "resource": "mock", "effect": "allow"}],
          "providers": {"mock": {"name": "Mock", "package": "@opencode/ai/providers/openai-compatible",
                                 "settings": {"baseURL": f"http://127.0.0.1:{mock.server_port}/v1", "apiKey": "mock"},
                                 "models": {"mock": {"name": "Mock", "limit": {"context": 100000, "output": 4000},
                                                     "capabilities": {"tools": True, "input": ["text", "image"], "output": ["text"]},
                                                     "variants": [{"id": "high", "body": {"reasoning_effort": "high"}}]}}}},
          "commands": {"greet": {"description": "Greets someone", "template": "SCN:reasoning greet $ARGUMENTS"},
                       "inline": {"description": "Runs a command in its template", "template": "The output was: !`echo from-template`"}}}
if LIVE:
    config["model"] = "local/" + LIVE
    config["policies"][1]["resource"] = "local"
    m = config["providers"].pop("mock")
    config["providers"]["local"] = {**m, "name": "Local", "settings": {"baseURL": "http://127.0.0.1:11434/v1", "apiKey": "none"},
                                    "models": {LIVE: {**m["models"]["mock"], "name": LIVE}}}
env = {**genv, "TERM": "dumb", "SHELL": "/bin/sh", "OPENCODE_PASSWORD": PASSWORD, "OPENCODE_CLIENT": "recorder",
       "OPENCODE_CONFIG_CONTENT": json.dumps(config), "OPENCODE_DISABLE_MODELS_FETCH": "1",
       "OPENCODE_CONFIG_PROJECT_DISABLE": "1", "OPENCODE_DISABLE_CLAUDE_CODE": "1"}
argv = [BIN, "serve", "--stdio", "--port", "0"]
SERVE = argv[1:]
sandboxed = sys.platform == "darwin" and os.path.exists("/usr/bin/sandbox-exec")
if sandboxed:
    argv = ["/usr/bin/sandbox-exec", "-p", '(version 1)(allow default)(deny network-outbound (remote ip))'
            '(allow network-outbound (remote ip "localhost:*"))'
            ] + argv
t0 = time.time()
proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
stderr = []; threading.Thread(target=lambda: stderr.extend(proc.stderr), daemon=True).start()
first = proc.stdout.readline()
try:
    base = json.loads(first)["url"]
except Exception:
    proc.kill(); sys.exit(f"no start-up line: {first!r}\n{''.join(stderr)[-3000:]}")
ready = round(time.time() - t0, 2)
http_log = []


def req(method, path, body=None, auth=True, log=True, timeout=30):
    r = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode())
    if auth: r.add_header("Authorization", AUTH)
    if body is not None: r.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(r, timeout=timeout) as f: status, raw = f.status, f.read()
    except urllib.error.HTTPError as e: status, raw = e.code, e.read()
    try: data = json.loads(raw) if raw else None
    except ValueError: data = raw.decode("utf-8", "replace")
    if log: http_log.append({"method": method, "path": path, "body": body, "status": status, "reply": data})
    return status, data


events, cond, sse_raw = [], threading.Condition(), []


def subscribe():
    r = urllib.request.Request(base + "/api/event", headers={"Authorization": AUTH})
    try:
        with urllib.request.urlopen(r) as f:
            for line in f:
                s = line.decode().rstrip("\n")
                if len(sse_raw) < 12: sse_raw.append(s)
                if s.startswith("data:"):
                    with cond: events.append(json.loads(s[5:])); cond.notify_all()
    except (OSError, ValueError): pass


threading.Thread(target=subscribe, daemon=True).start()


def wait(pred, timeout=240 if LIVE else 25):
    end = time.time() + timeout; i = 0
    with cond:
        while True:
            while i < len(events):
                if pred(events[i]): return events[i]
                i += 1
            if not cond.wait(max(0, end - time.time())): return None


def sid(e): return (e.get("data") or {}).get("sessionID")
def is_(s, *types): return lambda e: sid(e) == s and e["type"] in types
END = ("session.execution.succeeded", "session.execution.failed", "session.execution.interrupted")
assert wait(lambda e: e["type"] == "server.connected"), "no server.connected"

# ---------------------------------------------------------------- scenarios
created = []


def new(**kw):
    s = req("POST", "/api/session", {"location": {"directory": cwd}, **kw})[1]["data"]["id"]; created.append(s); return s


def prompt(s, t, **kw): return req("POST", f"/api/session/{s}/prompt", {"text": t, **kw})
def turn(t, **kw):
    s = new(**kw); prompt(s, t); return s, wait(is_(s, *END))


def rule(action, effect): return {"action": action, "resource": "*", "effect": effect}


ASK = [rule("shell", "ask")]


def permission(decision, **extra):
    s = new(permissions=ASK); prompt(s, "SCN:shell run it")
    a = wait(is_(s, "permission.asked")); assert a, "no permission.asked"
    req("GET", f"/api/session/{s}/permission")
    req("POST", f"/api/session/{s}/permission/{a['data']['id']}/reply", {"decision": decision, **extra})
    return wait(is_(s, *END))


def question(answer):
    s = new(); prompt(s, "SCN:question ask me")
    f = wait(lambda e: e["type"] == "form.created" and s in json.dumps(e)); assert f, "no form.created"
    form = req("GET", f"/api/session/{s}/form")[1]["data"][0]
    if answer: req("POST", f"/api/session/{s}/form/{form['id']}/reply", {"answer": {form["fields"][0]["key"]: answer}})
    else: req("DELETE", f"/api/session/{s}/form/{form['id']}")
    return wait(is_(s, *END))


def interrupt():
    s = new(); prompt(s, "SCN:slow talk"); wait(is_(s, "session.text.delta"))
    req("POST", f"/api/session/{s}/interrupt"); e = wait(is_(s, *END))
    req("POST", f"/api/session/{s}/interrupt"); return e


def second(delivery):
    s = new(); prompt(s, f"SCN:{delivery} work"); wait(is_(s, "session.tool.progress"))
    prompt(s, "and then this", delivery=delivery); return wait(is_(s, *END))


def idempotent():
    s = new(); mid = "msg_recorded000000000000000001"
    prompt(s, "hi", id=mid); prompt(s, "hi again", id=mid); return wait(is_(s, *END))


def allowed_always():
    s = new(permissions=ASK); prompt(s, "SCN:shell run it"); a = wait(is_(s, "permission.asked")); assert a
    url = f"/api/session/{s}/permission/{a['data']['id']}/reply"
    req("POST", url, {"decision": "always"}); wait(is_(s, *END)); req("POST", url, {"decision": "once"})  # already settled
    saved = req("GET", "/api/permission/saved")[1]["data"]
    t = new(permissions=ASK); prompt(t, "SCN:shell run it"); e = wait(is_(t, "permission.asked", *END))
    for x in saved: req("DELETE", f"/api/permission/saved/{x['id']}")
    return e if e["type"] in END else None


PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="


def attachments():
    s = new(); prompt(s, "look at @hello.txt", files=[{"uri": PNG, "name": "dot.png"},
        {"uri": "file://" + cwd + "/hello.txt?start=1&end=1", "name": "hello.txt", "mention": {"start": 8, "end": 18, "text": "@hello.txt"}}],
        agents=[{"name": "explore"}], metadata={"clientMessage": "42"})
    return wait(is_(s, *END))


def command():
    s = new(); req("POST", f"/api/session/{s}/command", {"name": "greet", "text": "Ada"}); e = wait(is_(s, *END))
    req("POST", f"/api/session/{s}/command", {"name": "nope", "text": ""}); return e


def command_inline_shell():
    """A command template with !`…` in a session where every shell command must be approved."""
    s = new(permissions=ASK); req("POST", f"/api/session/{s}/command", {"name": "inline", "text": ""}); return wait(is_(s, "permission.asked", *END))


def compact():
    s, _ = turn("say hello"); req("POST", f"/api/session/{s}/compact", {}); e = wait(is_(s, "session.compaction.ended", "session.compaction.failed"))
    req("GET", f"/api/session/{s}/context"); req("GET", f"/api/experimental/session/{s}/context/usage"); return e


def first_user(s): return next(m["id"] for m in req("GET", f"/api/session/{s}/message?order=asc", log=False)[1]["data"] if m["type"] == "user")


def fork():
    s, _ = turn("first"); f = req("POST", f"/api/session/{s}/fork", {})[1]["data"]["id"]; created.append(f)
    prompt(f, "second"); e = wait(is_(f, *END)); req("GET", f"/api/session/{f}"); return e


def revert():
    s, _ = turn("SCN:edit it"); m = first_user(s); text_ = lambda: open(os.path.join(cwd, "hello.txt")).read()
    seen = [text_()]; req("POST", f"/api/session/{s}/revert/stage", {"messageID": m, "files": True}); seen.append(text_())
    req("DELETE", f"/api/session/{s}/revert"); seen.append(text_())
    req("POST", f"/api/session/{s}/revert/stage", {"messageID": m, "files": True}); req("POST", f"/api/session/{s}/revert/commit"); seen.append(text_())
    req("GET", f"/api/session/{s}/message?order=asc"); extra_files["file.jsonl"] = [{"after": a, "hello.txt": x} for a, x in zip(("edit", "stage", "clear", "commit"), seen)]
    return seen[0] == seen[2] != seen[1] == seen[3]


def switch():
    s, _ = turn("one"); req("POST", f"/api/session/{s}/agent", {"agent": "plan"}); req("POST", f"/api/session/{s}/agent", {"agent": "nope"})
    req("POST", f"/api/session/{s}/model", {"model": {"id": "mock", "providerID": "mock", "variant": "high"}})
    req("POST", f"/api/session/{s}/model", {"model": {"id": "nope", "providerID": "mock"}})
    n = len(events); prompt(s, "two"); e = wait(lambda e: is_(s, *END)(e) and e in events[n:]); req("GET", f"/api/session/{s}"); return e


def admin():
    s = new(title="First title", metadata={"owner": "recorder"}); q = "?" + urllib.parse.urlencode({"directory": cwd, "limit": 2, "order": "desc"})
    req("GET", "/api/session" + q); req("PATCH", f"/api/session/{s}", {"title": "Second title"}); req("PATCH", f"/api/session/{s}", {"archived": True})
    req("GET", f"/api/session/{s}"); req("GET", "/api/session/active"); req("DELETE", f"/api/session/{s}"); return req("GET", f"/api/session/{s}")[0] == 404


def inbox():
    s = new(); prompt(s, "SCN:slow talk"); wait(is_(s, "session.text.delta"))
    a = prompt(s, "later", delivery="queue")[1]["data"]["id"]; b = prompt(s, "never", delivery="queue")[1]["data"]["id"]
    req("GET", f"/api/session/{s}/inbox"); req("DELETE", f"/api/session/{s}/inbox/{b}"); req("PATCH", f"/api/session/{s}/inbox/{a}", {"delivery": "steer"})
    req("POST", f"/api/session/{s}/revert/stage", {"messageID": first_user(s)}); return wait(is_(s, *END))  # busy: 409


def bad_answers():
    s = new(); prompt(s, "SCN:question ask me"); assert wait(lambda e: e["type"] == "form.created" and s in json.dumps(e))
    f = req("GET", f"/api/session/{s}/form")[1]["data"][0]; url = f"/api/session/{s}/form/{f['id']}/reply"
    req("POST", url, {"answer": {"nope": "x"}}); req("POST", url, {"answer": {"q0": "Something else"}}); req("POST", url, {"answer": {"q0": "Red"}})
    req("POST", f"/api/session/{s}/permission/per_nope/reply", {"decision": "once"}); req("POST", "/api/session/ses_nope/prompt", {"text": "x"})
    return wait(is_(s, *END))


def side():
    s, _ = turn("say hello"); req("POST", f"/api/session/{s}/generate", {"prompt": "Summarize"}); req("POST", f"/api/session/{s}/synthetic", {"text": "Build finished", "description": "CI notice"})
    e = wait(lambda e: is_(s, "session.inbox.delivered")(e) and e is not None); req("POST", f"/api/experimental/session/{s}/wait"); return e


def catalog():
    """Everything a UI lists for a folder. The first read of a new folder shows what is there before it has loaded."""
    d = os.path.join(root, "fresh"); os.makedirs(d); q = "?" + urllib.parse.urlencode({"location[directory]": d}); t = time.time(); rows = extra_files["readiness.jsonl"] = []
    n = len(events); last = None
    while time.time() - t < 6:
        c = {k: len(req("GET", f"/api/{k}{q}", log=False)[1]["data"]) for k in ("agent", "model", "command", "provider", "skill")}
        if c != last: rows.append({"ms": round((time.time() - t) * 1000), "count": c}); last = c
        if time.time() - t > 2: break
        time.sleep(0.01)
    rows.append({"eventsForFolder": [{"ms": round(e["created"] - t * 1000), "type": e["type"]} for e in list(events)[n:] if (e.get("location") or {}).get("directory") == d and "created" in e]})
    s = new(); q = "?" + urllib.parse.urlencode({"location[directory]": cwd})
    for k in ("info", "location", "agent", "model", "model/default", "provider", "command", "skill", "mcp", "config", "integration", "vcs/status", "fs/list", "permission/request", "form"):
        st, d_ = req("GET", f"/api/{k}" + ("" if k == "info" else q))
        if k == "integration": http_log[-1]["reply"] = {**d_, "data": d_["data"][:1], "_shortened": f"first of {len(d_['data'])}"}
        if k == "skill": http_log[-1]["reply"] = {**d_, "data": [{**x, "content": "<shortened>"} for x in d_["data"]]}
    req("GET", "/api/fs/find" + q + "&query=hel"); return bool(s)


def credential():
    q = "?" + urllib.parse.urlencode({"location[directory]": cwd}); new()
    req("POST", "/api/credential", {"integrationID": "anthropic", "label": "recorded", "value": {"type": "key", "key": "not-a-real-key"}})
    c = req("GET", "/api/credential" + q); req("GET", "/api/integration/anthropic" + q)
    for x in (c[1] or {}).get("data", []): req("DELETE", f"/api/credential/{x['id']}" + q)
    return c[0] == 200


def user_shell():
    s = new(); req("POST", f"/api/session/{s}/shell", {"command": "echo from-user"}); return wait(is_(s, "session.shell.ended"))


def errors():
    req("GET", "/api/info", auth=False); req("GET", "/api/session/ses_doesnotexist"); req("GET", "/api/nope")
    s = new(); req("POST", f"/api/session/{s}/prompt", {})
    q = "?" + urllib.parse.urlencode({"location[directory]": os.path.join(root, "missing")}); req("GET", "/api/agent" + q)
    b = {"location": {"directory": os.path.join(root, "missing")}}; m = req("POST", "/api/session", b)[1]["data"]["id"]
    prompt(m, "hi"); e = wait(is_(m, *END), 5); extra_files["missing-folder.jsonl"] = [e or {"turnEnded": False}]; return True


def multi():
    s, e = turn("first"); prompt(s, "second"); n = lambda: sum(is_(s, *END)(x) for x in events)
    end = time.time() + 20
    while n() < 2 and time.time() < end: time.sleep(0.05)
    return n() == 2


def plan_edit(*rules):
    """The plan agent tries to edit. A request, if one comes, is answered with a message so the turn goes on."""
    s = new(agent="plan", **({"permissions": list(rules)} if rules else {})); prompt(s, "SCN:edit it")
    a = wait(is_(s, "permission.asked", *END))
    if a and a["type"] == "permission.asked":
        req("POST", f"/api/session/{s}/permission/{a['data']['id']}/reply", {"decision": "reject", "message": "Not in plan mode"})
    return wait(is_(s, *END))


def stop_parent():
    """Interrupt a parent while its subagent is still working, then see whether the subagent stops too."""
    s = new(); prompt(s, "SCN:subslow go")
    c = wait(lambda e: e["type"] == "session.created" and s in json.dumps(e) and sid(e) != s); assert c, "no child"
    wait(is_(sid(c), "session.text.delta")); req("POST", f"/api/session/{s}/interrupt"); wait(is_(s, *END))
    wait(is_(sid(c), *END)); n = lambda: [e for e in list(events) if is_(s, *END)(e)]
    end = time.time() + 10
    while len(n()) < 2 and time.time() < end: time.sleep(0.05)
    return n()[-1]


def stop_all(idle):
    """Stop a parent and its subagent for good. A notice that reaches the parent while it is being interrupted would start it
    again, so: stop the child, wait for its notice in the parent's inbox, then interrupt the parent, then clear the inbox.
    idle: the parent's own turn is already over, so the notice wakes it at once and that new execution is interrupted."""
    s = new(); prompt(s, "SCN:subbg go" if idle else "SCN:subslow go")
    c = wait(lambda e: e["type"] == "session.created" and s in json.dumps(e) and sid(e) != s); assert c, "no child"
    wait(is_(sid(c), "session.text.delta")); wait(is_(s, *END) if idle else is_(s, "session.text.delta"))
    n = len(events); later = lambda *t: lambda e: is_(s, *t)(e) and e in events[n:]
    req("POST", f"/api/session/{sid(c)}/interrupt"); wait(is_(sid(c), *END)); assert wait(later("session.inbox.enqueued"), 5), "no notice"
    if idle: wait(later("session.execution.started"), 5)
    req("POST", f"/api/session/{s}/interrupt"); e = wait(later(*END), 5); time.sleep(0.5)
    for x in req("GET", f"/api/session/{s}/inbox")[1]["data"]: req("DELETE", f"/api/session/{s}/inbox/{x['id']}")
    time.sleep(1); req("GET", f"/api/session/{s}/inbox"); active = req("GET", "/api/session/active")[1]["data"]
    return e if e and e["type"] == END[2] and s not in active and sid(c) not in active and later(*END)(e) and [x for x in events if later(*END)(x)] == [e] else None


def interrupt_permission():
    s = new(permissions=ASK); prompt(s, "SCN:shell run it"); a = wait(is_(s, "permission.asked")); assert a
    req("POST", f"/api/session/{s}/interrupt"); e = wait(is_(s, *END)); req("GET", f"/api/session/{s}/permission")
    req("POST", f"/api/session/{s}/permission/{a['data']['id']}/reply", {"decision": "once"}); return e


def interrupt_pending():
    """What happens to a steered and a queued prompt when the turn is interrupted, and when the next prompt comes."""
    s = new(); prompt(s, "SCN:slow talk"); wait(is_(s, "session.text.delta")); prompt(s, "steered", delivery="steer"); prompt(s, "queued", delivery="queue")
    req("POST", f"/api/session/{s}/interrupt"); wait(is_(s, *END)); time.sleep(0.5); req("GET", f"/api/session/{s}/inbox")
    n = len(events); prompt(s, "next"); return wait(lambda e: is_(s, *END)(e) and e in events[n:])


def read_mid_turn():
    """What GET message returns while reasoning, and then text, is still streaming."""
    s = new(); prompt(s, "SCN:think slowly")
    for kind in ("reasoning", "text"):
        wait(lambda e: is_(s, f"session.{kind}.delta")(e) and len([x for x in events if is_(s, f"session.{kind}.delta")(x)]) > 2)
        req("GET", f"/api/session/{s}/message?limit=1")
    return wait(is_(s, *END))


class Second:
    """Another server of our own, on its own port, sharing `db`. `service` runs the managed-service mode inside the throwaway HOME."""
    def __init__(self, db, service=False, cfg=None, more=None):
        e = {**env, "OPENCODE_DB": db, **({"OPENCODE_CONFIG_CONTENT": json.dumps(cfg)} if cfg else {}), **(more or {})}
        self.p = subprocess.Popen(argv[:-len(SERVE)] + ["serve", "--service" if service else "--stdio", "--port", "0"], cwd=cwd, env=e,
                                  text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        line = self.p.stdout.readline(); self.base = re.search(r"http://[\d.]+:\d+", line).group(0); pw = PASSWORD
        if service: pw = json.load(open(os.path.join(home, ".local/state/opencode/service.json")))["password"]
        self.auth = "Basic " + base64.b64encode(("opencode:" + pw).encode()).decode()

    def req(self, method, path, body=None):
        r = urllib.request.Request(self.base + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                   headers={"Authorization": self.auth, "Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=20) as f: raw = f.read()
        return json.loads(raw) if raw else None

    def stop(self):
        self.p.stdin.close(); self.p.terminate()
        try: return self.p.wait(20)
        except subprocess.TimeoutExpired: self.p.kill(); return "killed"


def shared_db(close_first):
    """Start a turn on a private server, then start a managed service on the same database.
    close_first: close the private server's stdin in mid-turn before the service starts."""
    db = os.path.join(root, f"shared-{close_first}.db"); t = time.time(); log = extra_files["timeline.jsonl"] = []
    at = lambda what, **kw: log.append({"t": round(time.time() - t, 1), "what": what, **kw})
    calls = lambda: [m for m in model_requests if m["at"] >= t and m["tools"]]
    private = Second(db); service = None
    try:
        s = private.req("POST", "/api/session", {"location": {"directory": cwd}})["data"]["id"]
        private.req("POST", f"/api/session/{s}/prompt", {"text": "SCN:long talk"}); at("prompt sent to the private server")
        end = time.time() + 15
        while not calls() and time.time() < end: time.sleep(0.05)
        time.sleep(1); at("turn running", modelCalls=len(calls()), activeOnPrivate=private.req("GET", "/api/session/active"))
        if close_first:
            private.p.stdin.close(); at("closed the private server's stdin"); rc = private.p.wait(20); at("private server exited", exitCode=rc)
        service = Second(db, service=True); at("managed service started on the same database")
        end = time.time() + 6
        while len(calls()) < 2 and time.time() < end: time.sleep(0.05)
        at("after start-up", modelCalls=len(calls()), activeOnService=service.req("GET", "/api/session/active"),
           **({} if close_first else {"activeOnPrivate": private.req("GET", "/api/session/active")}))
        time.sleep(2 if close_first else 5); at("later", modelCalls=len(calls()), callTimes=[round(m["at"] - t, 1) for m in calls()])
        log.append({"messages": service.req("GET", f"/api/session/{s}/message?order=asc")})
    finally:
        if service: at("service stopped", exitCode=service.stop())
        if private.p.poll() is None: at("private server stopped", exitCode=private.stop())
    return True


def tool_env():
    """Which variables a shell command sees: the server's own, then only those the driver sets for the session."""
    s, _ = turn("SCN:env list"); req("PUT", f"/api/session/{s}/environment", {"variables": {"PATH": env["PATH"], "HOME": home}})
    n = len(events); prompt(s, "SCN:env list again"); return wait(lambda e: is_(s, *END)(e) and e in events[n:])


def provider_setup():
    """How a hosted provider appears offline, for each way of supplying a key. The key is fake and no model is called."""
    rows = extra_files["setup.jsonl"] = []
    allow = lambda *ids: {"plugins": config["plugins"], "update": "disable",
                          "policies": [config["policies"][0]] + [{"action": "provider.use", "resource": i, "effect": "allow"} for i in ids]}
    def look(name, cfg, more=None, cred=None, ask=False):
        x = Second(os.path.join(root, f"p-{len(rows)}.db"), cfg=cfg, more=more)
        try:
            if cred: x.req("POST", "/api/credential", cred)
            x.req("GET", "/api/model"); time.sleep(1); m = x.req("GET", "/api/model")["data"]; d = x.req("GET", "/api/model/default")["data"]
            row = {"case": name, "providers": [p["id"] for p in x.req("GET", "/api/provider")["data"]], "models": len(m), "default": d and d["id"]}
            if ask:
                i = x.req("POST", "/api/session", {})["data"]["id"]; x.req("POST", f"/api/session/{i}/prompt", {"text": "hi"}); time.sleep(1)
                row["session"] = x.req("GET", f"/api/session/{i}")["data"].get("outcome"); row["messages"] = x.req("GET", f"/api/session/{i}/message?order=asc")["data"]
            rows.append(row)
        finally: x.stop()
    key = "not-a-real-key"
    look("no key", allow("anthropic"), ask=True); look("environment variable", allow("anthropic"), more={"ANTHROPIC_API_KEY": key})
    look("stored credential", allow("anthropic"), cred={"integrationID": "anthropic", "value": {"type": "key", "key": key}})
    look("config", {**allow("anthropic"), "providers": {"anthropic": {"settings": {"apiKey": key}}}})
    look("no policy", {"plugins": config["plugins"], "update": "disable"})
    look("no policy, free models off", {"plugins": config["plugins"], "update": "disable"}, more={"OPENCODE_DISABLE_FREE_MODELS": "1"})
    return len(rows) == 6


def approve(t, decision, **kw):
    s = new(permissions=[rule("shell", "ask"), rule("edit", "ask")]); prompt(s, t); seen = 0
    while True:
        a = wait(lambda e: is_(s, *END)(e) or (is_(s, "permission.asked")(e) and e["id"] not in done))
        if not a or a["type"] != "permission.asked": return a if seen else None
        done.add(a["id"]); seen += 1
        req("POST", f"/api/session/{s}/permission/{a['data']['id']}/reply", {"decision": decision, **kw})


done = set()


def live_question():
    s = new(); prompt(s, "Use the question tool to ask me whether I prefer red or blue. After I answer, say which one I chose.")
    f = wait(lambda e: is_(s, *END)(e) or (e["type"] == "form.created" and s in json.dumps(e)))
    if not f or f["type"] != "form.created": return None
    fields = req("GET", f"/api/session/{s}/form")[1]["data"][0]
    v = lambda x: [x["options"][0]["value"]] if x["type"] == "multiselect" else x["options"][0]["value"]
    req("POST", f"/api/session/{s}/form/{fields['id']}/reply", {"answer": {x["key"]: v(x) for x in fields["fields"]}})
    return wait(is_(s, *END))


def live_interrupt():
    s = new(); prompt(s, "Write a 600 word story about a lighthouse."); wait(is_(s, "session.text.delta"))
    req("POST", f"/api/session/{s}/interrupt"); return wait(is_(s, *END))


def live_subagent():
    s = new(); prompt(s, "Use the subagent tool with the explore agent to find out which files are in this folder. Then tell me what it reported.")
    c = wait(lambda e: is_(s, *END)(e) or (e["type"] == "session.created" and s in json.dumps(e) and sid(e) != s))
    if not c or c["type"] != "session.created": return None
    wait(is_(sid(c), *END)); time.sleep(1)  # the result wakes the parent
    end = time.time() + 240
    while time.time() < end:
        r = [e for e in list(events) if is_(s, "session.execution.started", *END)(e)]
        if r[-1]["type"] in END and not req("GET", f"/api/session/{s}/inbox", log=False)[1].get("data"): return r[-1]
        time.sleep(0.2)


def child(args, name, extra=None, **kw):
    """Run another opencode command in the same hermetic environment."""
    c = {**config, **(extra or {})}
    return subprocess.Popen(argv[:-len(SERVE)] + args, cwd=cwd, env={**env, "OPENCODE_CONFIG_CONTENT": json.dumps(c)}, text=True,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


extra_files = {}


def run_json(text_, *flags, extra=None):
    p = child(["run", "--standalone", "--format", "json", *flags, text_], "run", extra)
    out, err = p.communicate("", timeout=40)
    extra_files["stdout.jsonl"] = [json.loads(l) if l.startswith("{") else {"_nonjson": l} for l in out.splitlines()]
    extra_files["process.jsonl"] = [{"argv": ["<opencode>", "run", "--standalone", "--format", "json", *flags, text_], "exit": p.returncode, "stderr": err[-1500:]}]
    return bool(out)


TINY = r"""
import json, sys
for line in sys.stdin:
    m = json.loads(line); i = m.get("id"); k = m.get("method")
    if i is None: continue
    out = {"jsonrpc": "2.0", "id": i}
    if k == "initialize": out["result"] = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "tiny", "version": "0"}}
    elif k == "tools/list": out["result"] = {"tools": [{"name": "echo", "description": "Echo a word", "inputSchema": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}]}
    elif k == "tools/call": out["result"] = {"content": [{"type": "text", "text": "echo: " + m["params"]["arguments"]["word"]}]}
    else: out["error"] = {"code": -32601, "message": "Method not found"}
    print(json.dumps(out), flush=True)
"""


def run_mcp(text_, codemode, *rules):
    f = os.path.join(root, "tiny.py"); open(f, "w").write(TINY)
    return run_json(text_, extra={"mcp": {"servers": {"tiny": {"type": "local", "command": [sys.executable, "-I", f], **({} if codemode else {"codemode": False})}}},
                                  **({"permissions": list(rules)} if rules else {})})


def host_socket_exit():
    """Whether a server exits after its stdin closes while a host still holds a client-mcp WebSocket open."""
    rows = extra_files["timeline.jsonl"] = []
    for answers in (False, True):
        x = Second(os.path.join(root, f"sock-{answers}.db")); u = urllib.parse.urlparse(x.base); c = socket.create_connection((u.hostname, u.port))
        q = urllib.parse.urlencode({"name": "recorder", "location[directory]": cwd})
        c.sendall((f"GET /api/experimental/client-mcp?{q} HTTP/1.1\r\nHost: {u.netloc}\r\nAuthorization: {x.auth}\r\nUpgrade: websocket\r\n"
                   "Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: cmVjb3JkZXJyZWNvcmRlcg==\r\n\r\n").encode())
        f = c.makefile("rb"); up = f.readline().decode().strip()
        while f.readline().strip(): pass
        def frame():
            h = f.read(2); n = h[1] & 127
            if n > 125: n = int.from_bytes(f.read(2 if n == 126 else 8), "big")
            return h[0] & 15, f.read(n)
        frame(); t = time.time(); x.p.stdin.close(); op, data = frame()  # the first frame is opencode's initialize request
        while op != 8: op, data = frame()
        row = {"upgrade": up, "closeFrame": {"code": int.from_bytes(data[:2], "big"), "reason": data[2:].decode()}, "hostAnswersClose": answers}
        if answers: c.sendall(bytes([0x88, 0x80 | len(data)]) + b"\0\0\0\0" + data); f.close(); c.close()
        try: row["exitCode"] = x.p.wait(8); row["exitSeconds"] = round(time.time() - t, 1)
        except subprocess.TimeoutExpired: row["stillRunningAfterSeconds"] = 8; f.close(); c.close(); x.p.kill(); x.p.wait()
        rows.append(row)
    return rows[0].get("stillRunningAfterSeconds") == 8 and rows[1].get("exitCode") == 0


def acp():
    p = child(["acp"], "acp"); wire = []; got = threading.Condition(); extra_files["wire.jsonl"] = wire
    def read():
        for l in p.stdout:
            with got: wire.append({"dir": "agent->client", "msg": json.loads(l)}); got.notify_all()
    threading.Thread(target=read, daemon=True).start()
    def send(m): wire.append({"dir": "client->agent", "msg": m}); p.stdin.write(json.dumps(m) + "\n"); p.stdin.flush()
    def ask(i, method, params):
        send({"jsonrpc": "2.0", "id": i, "method": method, "params": params}); end = time.time() + 20
        with got:
            while True:
                for w in wire:
                    m = w["msg"]
                    if w["dir"] == "agent->client" and m.get("id") == i and "method" not in m: return m
                    if w["dir"] == "agent->client" and m.get("method") == "session/request_permission" and not w.get("answered"):
                        w["answered"] = True
                        send({"jsonrpc": "2.0", "id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": m["params"]["options"][0]["optionId"]}}})
                        break
                else:
                    if not got.wait(max(0, end - time.time())): return None
    ask(1, "initialize", {"protocolVersion": 1, "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}, "clientInfo": {"name": "recorder", "version": "0"}})
    s = ask(2, "session/new", {"cwd": cwd, "mcpServers": []})["result"]["sessionId"]
    r = ask(3, "session/prompt", {"sessionId": s, "prompt": [{"type": "text", "text": "SCN:edit it"}]})
    p.stdin.close(); rc = p.wait(15); wire.append({"exit": rc, "stderr": p.stderr.read()[-1500:]})
    return bool(r and "result" in r)


def client_mcp(elicit=False):
    """Host an MCP server over the experimental client-mcp WebSocket and let the model call its tool."""
    u = urllib.parse.urlparse(base); s = socket.create_connection((u.hostname, u.port)); wire = []; extra_files["wire.jsonl"] = wire
    q = urllib.parse.urlencode({"name": "recorder", "location[directory]": cwd})
    s.sendall((f"GET /api/experimental/client-mcp?{q} HTTP/1.1\r\nHost: {u.netloc}\r\nAuthorization: {AUTH}\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: cmVjb3JkZXJyZWNvcmRlcg==\r\n\r\n").encode())
    f = s.makefile("rb"); status = f.readline().decode().strip(); wire.append({"upgrade": status})
    while f.readline().strip(): pass
    if " 101 " not in status: return False
    ready = threading.Event()
    def frame(op, data):
        n = len(data); head = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big"))
        s.sendall(head + b"\0\0\0\0" + data)  # a zero mask is valid
    def send(m): wire.append({"dir": "host->opencode", "msg": m}); frame(1, json.dumps(m).encode())
    def loop():
        while True:
            h2 = f.read(2)
            if len(h2) < 2: return
            n = h2[1] & 127
            if n > 125: n = int.from_bytes(f.read(2 if n == 126 else 8), "big")
            data, op = f.read(n), h2[0] & 15
            if op == 8: return
            if op == 9: frame(10, data); continue
            m = json.loads(data); wire.append({"dir": "opencode->host", "msg": m}); i = m.get("id")
            if m.get("method") == "initialize":
                r = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "recorder", "version": "0"}}
            elif m.get("method") == "tools/list":
                r = {"tools": [{"name": "lookup", "description": "Look a word up", "inputSchema": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}]}
            elif m.get("method") == "tools/call" and elicit:
                call_id = i; send({"jsonrpc": "2.0", "id": "ask-1", "method": "elicitation/create", "params": {"message": "Which language?", "requestedSchema": {
                    "type": "object", "properties": {"lang": {"type": "string", "title": "Language", "enum": ["en", "fr"]}, "strict": {"type": "boolean"}}, "required": ["lang"]}}}); continue
            elif i == "ask-1" and "method" not in m: send({"jsonrpc": "2.0", "id": call_id, "result": {"content": [{"type": "text", "text": "answered"}]}}); continue
            elif m.get("method") == "tools/call": r = {"content": [{"type": "text", "text": "looked up by the host"}]}
            elif i is None: continue
            else: send({"jsonrpc": "2.0", "id": i, "error": {"code": -32601, "message": "Method not found"}}); continue
            send({"jsonrpc": "2.0", "id": i, "result": r})
            if m["method"] == "tools/list": ready.set()
    threading.Thread(target=loop, daemon=True).start()
    if not ready.wait(10): return False
    time.sleep(0.3); req("GET", "/api/mcp?" + urllib.parse.urlencode({"location[directory]": cwd}))
    if not elicit: e = turn("SCN:hosttool use it")[1]; frame(8, b""); s.close(); return e
    n = new(); prompt(n, "SCN:hosttool use it"); g = wait(lambda e: e["type"] == "form.created" and e["data"]["form"]["sessionID"] == "global"); q = "?" + urllib.parse.urlencode({"location[directory]": cwd}); assert g, "no form"
    extra_files["form.jsonl"] = [g]; req("GET", "/api/form" + q); req("GET", f"/api/session/{n}/form")
    req("POST", f"/api/session/global/form/{g['data']['form']['id']}/reply" + q, {"answer": {"lang": "fr", "strict": True}})
    e = wait(is_(n, *END)); frame(8, b""); s.close(); return e


ASK_SHELL = {"permissions": [rule("shell", "ask")]}
ON_AGENTS = {"agents": {"build": {"permissions": [rule("shell", "ask"), rule("edit", "ask")]}, "plan": {"permissions": [rule("shell", "ask")]},
                        "general": {"permissions": [rule("shell", "ask"), rule("edit", "ask")]}, "explore": {"permissions": [rule("shell", "ask")]}}}
SCENARIOS = {
    "text": lambda: turn("say hello")[1], "multi_turn": multi, "reasoning": lambda: turn("SCN:reasoning 2+2")[1],
    "tool_read": lambda: turn("SCN:read it")[1], "tool_edit": lambda: turn("SCN:edit it")[1],
    "tool_parallel": lambda: turn("SCN:parallel")[1], "tool_error": lambda: turn("SCN:badtool")[1],
    "permission_once": lambda: permission("once"), "permission_reject": lambda: permission("reject"),
    "permission_reject_message": lambda: permission("reject", message="Use printf instead"),
    "question_answer": lambda: question("Red"), "question_cancel": lambda: question(None),
    "interrupt": interrupt, "steer": lambda: second("steer"), "queue": lambda: second("queue"),
    "subagent": lambda: turn("SCN:subagent go")[1], "user_shell": user_shell, "idempotent_prompt": idempotent,
    "error_auth": lambda: turn("SCN:auth")[1], "error_bad_request": lambda: turn("SCN:badrequest")[1],
    "retry_429": lambda: turn("SCN:retry")[1], "http_errors": errors, "run_text": lambda: run_json("say hello"),
    "run_reasoning": lambda: run_json("SCN:reasoning 2+2", "--thinking"), "run_tool": lambda: run_json("SCN:read it"),
    "run_permission": lambda: run_json("SCN:shell run it", extra=ASK_SHELL),
    "run_permission_auto": lambda: run_json("SCN:shell run it", "--auto", extra=ASK_SHELL),
    "run_question": lambda: run_json("SCN:question ask me"), "run_error": lambda: run_json("SCN:auth"), "acp": acp,
    "client_mcp": client_mcp,
    "plan_edit": plan_edit, "plan_edit_session_ask": lambda: plan_edit(rule("edit", "ask")),
    "plan_edit_session_deny_last": lambda: plan_edit(rule("edit", "ask"), rule("edit", "deny")),
    "plan_shell": lambda: turn("SCN:shell run it", agent="plan")[1], "stop_parent": stop_parent,
    "run_agent_rules_build": lambda: run_json("SCN:edit it", extra=ON_AGENTS),
    "run_agent_rules_plan": lambda: run_json("SCN:edit it", "--agent", "plan", extra=ON_AGENTS),
    "run_agent_rules_plan_shell": lambda: run_json("SCN:shell run it", "--agent", "plan", extra=ON_AGENTS),
    "permission_always": allowed_always, "attachments": attachments, "command": command, "compact": compact, "fork": fork, "revert": revert,
    "switch_agent_model": switch, "session_admin": admin, "inbox": inbox, "bad_answers": bad_answers, "side_calls": side, "catalog": catalog,
    "credential": credential, "provider_setup": provider_setup, "tool_env": tool_env, "mcp_elicitation": lambda: client_mcp(True),
    "stop_all_busy": lambda: stop_all(False), "stop_all_idle": lambda: stop_all(True), "stream_cut": lambda: turn("SCN:cut")[1], "interrupt_permission": interrupt_permission,
    "command_inline_shell": command_inline_shell, "host_socket_exit": host_socket_exit,
    "run_mcp_direct": lambda: run_mcp("SCN:mcpdirect go", False), "run_mcp_execute_rejected": lambda: run_mcp("SCN:mcpexec go", True, rule("tiny_echo", "ask")),
    "interrupt_pending": interrupt_pending, "read_mid_turn": read_mid_turn,
    "shared_db_two_servers": lambda: shared_db(False), "shared_db_stdin_closed": lambda: shared_db(True),
}
if LIVE: SCENARIOS = {
    "text": lambda: turn("In one short sentence, what is the capital of France?")[1],
    "tool_read": lambda: turn("Read hello.txt and tell me what it says.")[1],
    "edit_approved": lambda: approve("Change the word hello to goodbye in hello.txt.", "once"),
    "shell_rejected_message": lambda: approve("Run the shell command `date` and tell me the result.", "reject", message="Don't run commands. Answer without one."),
    "question": live_question, "subagent": live_subagent, "interrupt": live_interrupt,
}


def clean(s):
    for a, b in ((urllib.parse.quote(cwd, safe=""), "<cwd>"), (cwd, "<cwd>"), (home, "<home>"), (root, "<root>"), (socket.gethostname(), "<hostname>"), (f":{mock.server_port}", ":<mock-port>"),
                 (base, "http://127.0.0.1:<port>")): s = s.replace(a, b)
    return s


def dump(path, rows): open(path, "w").write(clean("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)))


def replay(s):
    r = urllib.request.Request(f"{base}/api/experimental/session/{s}/log", headers={"Authorization": AUTH})
    try: f = urllib.request.urlopen(r, timeout=10)
    except urllib.error.HTTPError: return []  # the scenario deleted this session
    with f: return [json.loads(l[5:]) for l in f.read().decode().split("\n") if l.startswith("data:")]


os.makedirs(OUT, exist_ok=True); results = {}
for name, fn in SCENARIOS.items():
    if ONLY and name not in ONLY: continue
    d = os.path.join(OUT, name)
    if os.path.exists(d): sys.exit(f"refusing to overwrite {d}")
    created.clear(); http_log.clear(); extra_files.clear(); start = len(events)
    open(os.path.join(cwd, "hello.txt"), "w").write("hello world\n")
    try: r = fn(); ok = bool(r); end = r["type"] if isinstance(r, dict) else None; err = None
    except Exception as ex: ok, end, err = False, None, repr(ex)
    time.sleep(0.25)  # let the title and trailing usage events arrive
    mine = events[start:]; os.makedirs(d)
    children = {e["data"]["sessionID"] for e in mine if e["type"] == "session.created" and e["data"].get("info", e["data"]).get("parentID") in created}
    ids = set(created) | children
    for f, rows in extra_files.items(): dump(f"{d}/{f}", [{k: v for k, v in r.items() if k != "answered"} for r in rows])
    if not ids: results[name] = {"ok": ok, **({"error": err} if err else {})}; print(name, results[name], flush=True); continue
    dump(f"{d}/events.jsonl", [e for e in mine if any(i in json.dumps(e) for i in ids)])
    dump(f"{d}/http.jsonl", list(http_log))
    dump(f"{d}/messages.jsonl", [{"sessionID": s, "messages": req("GET", f"/api/session/{s}/message?order=asc", log=False)[1]} for s in sorted(ids)])
    dump(f"{d}/log.jsonl", [x for s in sorted(ids) for x in replay(s)])
    results[name] = {"ok": ok, "end": end, **({"error": err} if err else {})}; print(name, results[name], flush=True)

info = req("GET", "/api/info", log=False)[1]; info["hostname"] = "<hostname>"; info["pid"] = 0; t1 = time.time(); proc.stdin.close()
try: rc = proc.wait(15)
except subprocess.TimeoutExpired: proc.kill(); rc = "killed after 15 s"
json.dump({"argv": ["<opencode>"] + SERVE, "env": sorted(env), "networkSandbox": sandboxed, **({"localModel": LIVE} if LIVE else {}),
           "stdoutFirstLine": re.sub(r":\d+", ":<port>", first), "readySeconds": ready, "info": json.loads(clean(json.dumps(info))),
           "sseFirstLines": [clean(x) for x in sse_raw], "exitAfterStdinClose": rc, "shutdownSeconds": round(time.time() - t1, 2),
           "stderrTail": clean("".join(stderr))[-1500:], "scenarios": results}, open(f"{OUT}/server.json", "w"), indent=1)
tools = {}
for r in [] if LIVE else model_requests:
    for t in r["raw"].get("tools", []):
        if not t["function"]["name"].startswith("tiny_"): tools.setdefault(t["function"]["name"], t["function"])
if not LIVE: open(f"{OUT}/model-tools.json", "w").write(clean(json.dumps(tools, indent=1, sort_keys=True, ensure_ascii=False)))
shutil.rmtree(root, ignore_errors=True)
print("exit", rc, "|", sum(r["ok"] for r in results.values()), "of", len(results), "ok")
