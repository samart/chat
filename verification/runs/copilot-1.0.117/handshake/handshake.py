"""Hermetic, model-free JSON-RPC handshake against `copilot --headless --stdio`.
Sends only connect/ping/status.get/session.list/an unknown method/runtime.shutdown."""
import json, os, subprocess, sys, threading, time
binpath, scratch, out = sys.argv[1], sys.argv[2], sys.argv[3]
home = os.path.join(scratch, 'home'); cwd = os.path.join(scratch, 'cwd')
env = {'HOME': home, 'PATH': '/usr/bin:/bin', 'TERM': 'dumb',
       'COPILOT_OFFLINE': 'true', 'COPILOT_PROVIDER_BASE_URL': 'http://127.0.0.1:9/v1',
       'COPILOT_DISABLE_KEYTAR': '1', 'COPILOT_MODEL': 'offline-placeholder-model', 'COPILOT_AUTO_UPDATE': 'false'}
args = [binpath, '--headless', '--no-auto-update', '--stdio', '--no-auto-login']
p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env)
log = []; t0 = time.time()
raw_out = bytearray(); lock = threading.Lock(); msgs = []
def reader():
    buf = b''
    while True:
        ch = p.stdout.read1(65536) if hasattr(p.stdout, 'read1') else p.stdout.read(1)
        if not ch: break
        with lock: raw_out.extend(ch)
        buf += ch
        while True:
            h = buf.find(b'\r\n\r\n')
            if h < 0: break
            headers = buf[:h].decode('ascii', 'replace')
            ln = None
            for line in headers.split('\r\n'):
                if line.lower().startswith('content-length:'): ln = int(line.split(':', 1)[1])
            if ln is None or len(buf) < h + 4 + ln: break
            body = buf[h+4:h+4+ln]; buf = buf[h+4+ln:]
            try: m = json.loads(body)
            except Exception: m = {'_unparsed': body.decode('utf-8', 'replace')}
            with lock:
                msgs.append(m); log.append({'t': round(time.time()-t0, 3), 'dir': 'cli->client', 'headers': headers, 'msg': m})
errbuf = bytearray()
def ereader():
    for ch in iter(lambda: p.stderr.read(4096), b''): errbuf.extend(ch)
threading.Thread(target=reader, daemon=True).start(); threading.Thread(target=ereader, daemon=True).start()
def send(obj):
    body = json.dumps(obj).encode()
    frame = b'Content-Length: %d\r\n\r\n' % len(body) + body
    log.append({'t': round(time.time()-t0, 3), 'dir': 'client->cli', 'headers': 'Content-Length: %d' % len(body), 'msg': obj})
    try:
        p.stdin.write(frame); p.stdin.flush()
    except BrokenPipeError:
        log.append({'note': 'broken pipe sending %s' % obj.get('method')}); return False
    return True
def wait_id(i, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        with lock:
            for m in msgs:
                if m.get('id') == i and ('result' in m or 'error' in m): return m
        if p.poll() is not None: return None
        time.sleep(0.05)
    return None
reqs = [('connect', {'supportedTaskKinds': ['agent', 'client', 'shell']}),
        ('ping', {'message': 'handshake-check'}),
        ('status.get', {}),
        ('session.list', {}),
        ('no.such.method', {}),
        ('runtime.shutdown', {})]
for i, (m, prm) in enumerate(reqs, 1):
    if not send({'jsonrpc': '2.0', 'id': i, 'method': m, 'params': prm}): break
    r = wait_id(i)
    if r is None: log.append({'t': round(time.time()-t0, 3), 'note': 'no response to %s within timeout' % m})
try: p.stdin.close()
except Exception: pass
try: rc = p.wait(timeout=10)
except subprocess.TimeoutExpired:
    p.kill(); rc = 'killed'
time.sleep(0.2)
meta = {'argv': ['<copilot-1.0.117-binary>'] + args[1:], 'env_keys': sorted(env), 'exit': rc,
        'stderr_tail': errbuf.decode('utf-8', 'replace')[-3000:],
        'stdout_nonframed_prefix': bytes(raw_out[:200]).decode('utf-8', 'replace')}
with open(out, 'w') as f:
    f.write(json.dumps({'meta': meta}) + '\n')
    for e in log: f.write(json.dumps(e) + '\n')
print(json.dumps(meta, indent=1)[:3000]); print(len(log), 'entries')
