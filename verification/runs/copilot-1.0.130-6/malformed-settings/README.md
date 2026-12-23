# Malformed `settings.json`, offline

The same offline runs as `../handshake/`, with this user settings file in the throwaway home (`.copilot/settings.json`):

```
{ "model": "x", broken
```

| File | Version | Mode | Result |
| --- | --- | --- | --- |
| `headless-1.0.127.jsonl` | 1.0.127 | `--headless --stdio` | Normal handshake, exit 0, nothing on stderr |
| `headless-1.0.130-6.jsonl` | 1.0.130-6 | `--headless --stdio` | No reply; error on stderr; exit 1 |
| `headless-not-object-1.0.130-6.jsonl` | 1.0.130-6 | `--headless --stdio`, with `[]` as the settings file | No reply; "Settings must be a JSON object"; exit 1 |
| `acp-1.0.127.jsonl` | 1.0.127 | `--acp` | Normal `initialize` reply, exit 0 |
| `acp-1.0.130-6.jsonl` | 1.0.130-6 | `--acp` | No reply; error on stderr; exit 1 |

Recorded with `tools/copilot-handshake.py` and `tools/copilot-acp-init.py`. The first line of each file holds the exit code and stderr. `<scratch>` stands for the temporary folder. No login, prompt or model call.
