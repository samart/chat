"""Hermetic, model-free ACP check: `copilot --acp`, send only `initialize`, then close stdin."""
import json, os, subprocess, sys, time, select
binpath, scratch, out = sys.argv[1], sys.argv[2], sys.argv[3]
env = {'HOME': os.path.join(scratch, 'home'), 'PATH': '/usr/bin:/bin', 'TERM': 'dumb',
       'COPILOT_OFFLINE': 'true', 'COPILOT_PROVIDER_BASE_URL': 'http://127.0.0.1:9/v1',
       'COPILOT_MODEL': 'offline-placeholder-model', 'COPILOT_DISABLE_KEYTAR': '1', 'COPILOT_AUTO_UPDATE': 'false'}
args = [binpath, '--acp', '--no-auto-update']
p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.path.join(scratch, 'cwd'), env=env)
t0 = time.time(); log = []
req = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': 1, 'clientCapabilities': {'fs': {'readTextFile': False, 'writeTextFile': False}, 'terminal': False}, 'clientInfo': {'name': 'protocol-probe', 'version': '0'}}}
line = json.dumps(req) + '\n'
log.append({'t': 0.0, 'dir': 'client->cli', 'raw': line})
p.stdin.write(line.encode()); p.stdin.flush()
buf = b''; end = time.time() + 15
while time.time() < end:
    r, _, _ = select.select([p.stdout], [], [], 0.2)
    if r:
        ch = os.read(p.stdout.fileno(), 65536)
        if not ch: break
        buf += ch
        if b'\n' in buf and b'"id":1' in buf: break
    if p.poll() is not None: break
for l in buf.split(b'\n'):
    if l.strip(): log.append({'t': round(time.time()-t0, 3), 'dir': 'cli->client', 'raw': l.decode('utf-8', 'replace')})
p.stdin.close()
try: rc = p.wait(timeout=10)
except subprocess.TimeoutExpired: p.kill(); rc = 'killed'
err = p.stderr.read().decode('utf-8', 'replace')[-2000:]
with open(out, 'w') as f:
    f.write(json.dumps({'meta': {'argv': ['<copilot-1.0.117-binary>'] + args[1:], 'env_keys': sorted(env), 'exit': rc, 'stderr_tail': err}}) + '\n')
    for e in log: f.write(json.dumps(e) + '\n')
print(open(out).read()[:4000])
