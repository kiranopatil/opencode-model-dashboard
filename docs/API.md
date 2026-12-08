# API Reference

Base URL: `http://127.0.0.1:8765/` (or the host's LAN address).

There is **no authentication**. See [SECURITY.md](../SECURITY.md) before exposing
the server beyond a trusted network.

## `GET /`

Returns the dashboard HTML with the latest snapshot embedded. This is the same
content as `dashboard.html`, served live.

- `Content-Type: text/html; charset=utf-8`
- `Cache-Control: no-store`

## `GET /api/models`

Returns the normalized snapshot as JSON.

- `Content-Type: application/json; charset=utf-8`
- `ETag: "<16 hex chars>"`
- `Cache-Control: no-store`

Supports conditional requests:

```sh
curl -s -H 'If-None-Match: "00eb98c6a8ce4119"' \
  http://127.0.0.1:8765/api/models
# HTTP/1.1 304 Not Modified when nothing changed
```

The ETag is derived from a hash of the snapshot excluding the volatile
`generated` timestamp.

### Snapshot schema

```json
{
  "generated": "2026-12-08T06:54:28+00:00",
  "version": "opencode v2.4.2",
  "directory": "/home/admin",
  "models": [
    {
      "id": "opencode/deepseek-v4.1-flash-free",
      "provider": "opencode",
      "name": "DeepSeek V4.1 Flash Free",
      "context": 200000,
      "output": 32000,
      "status": "active",
      "enabled": true,
      "available": true,
      "type": "chat",
      "input": ["text", "image"],
      "outputTypes": ["text"],
      "tools": true,
      "reasoning": false,
      "variants": ["none", "high"],
      "costIn": 0,
      "costOut": 0,
      "cacheRead": 0,
      "released": 1794787200000,
      "usage": {
        "input": 3377191,
        "output": 596138,
        "reasoning": 602495,
        "cacheRead": 122491392,
        "cacheWrite": 0,
        "cost": 0.0,
        "sessions": 7,
        "lastUsed": 1796710810552,
        "total": 4575824
      }
    }
  ],
  "usage": {
    "input": 3377191,
    "output": 596138,
    "reasoning": 602495,
    "cacheRead": 122491392,
    "cacheWrite": 0,
    "cost": 0.013443,
    "sessions": 26,
    "lastUsed": 1796712521029,
    "total": 4739409
  },
  "availableTokens": 11353024,
  "sessionCount": 26,
  "usedModels": 4,
  "syncSeconds": 300
}
```

### Field notes

| Field | Meaning |
|---|---|
| `context` | `limit.context`: total tokens that fit in one request |
| `output` | `limit.output`: maximum generated reply |
| `status` | OpenCode status (`active`, `beta`, `unavailable`) |
| `available` | `false` for models used earlier but no longer offered |
| `input` | Accepted input modalities (`text`, `image`, `pdf`, `audio`, `video`) |
| `tools` / `reasoning` | Capability flags from OpenCode |
| `costIn` / `costOut` | USD per 1M input/output tokens |
| `usage.total` | `input + output + reasoning` for that model |
| `usage.cacheRead` | Cached prompt tokens read (tracked separately) |
| `usage.sessions` | Sessions that used the model |
| `usage.lastUsed` | Last update time in Unix milliseconds |
| `usage.cost` | Sum of session cost as reported by OpenCode |
| `availableTokens` | Sum of context windows across available models |
| `syncSeconds` | Server refresh interval |

## `GET /health`

Small liveness/status payload:

```json
{
  "ok": true,
  "generated": "2026-12-08T06:54:28+00:00",
  "models": 20,
  "availableTokens": 11353024,
  "usage": { "input": 3377191, "output": 596138, "reasoning": 602495,
             "cacheRead": 122491392, "cacheWrite": 0, "cost": 0.013443,
             "sessions": 26, "lastUsed": 1796712521029, "total": 4739409 },
  "etag": "\"dac1341cad45a94a\""
}
```

## Status codes

| Code | Meaning |
|---|---|
| `200` | Success |
| `304` | Conditional request: snapshot unchanged |
| `404` | Unknown path |

## Examples

```sh
# Health
curl -s http://127.0.0.1:8765/health | python3 -m json.tool

# Model count and available capacity
curl -s http://127.0.0.1:8765/api/models \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d['models']), d['availableTokens'])"

# Top usage leaders
curl -s http://127.0.0.1:8765/api/models | python3 - <<'PY'
import json, sys
d = json.load(sys.stdin)
for m in sorted(d['models'], key=lambda m: -m['usage']['total'])[:5]:
    print(m['name'], m['usage']['total'])
PY
```

## Notes

- Values are **per-request capacity** plus **local lifetime usage**, not a billing
  quota. The provider quota endpoint may return `null` for workspaces not signed in
  to an OpenCode Console workspace.
- `sessions.raw.json` (raw CLI output) and prompt/session content are **never**
  served.
- The JSON shape is stable within a major version; additive fields may appear.
