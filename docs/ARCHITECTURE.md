# Architecture

The dashboard is deliberately small: a data builder, an HTTP server, a process
manager, and one HTML template. There is no database, no JavaScript framework, and
no third-party Python package.

## Data flow

```
┌──────────────────────────┐
│ opencode api get /api/model   │  model catalog
│ opencode api get /api/session │  local sessions + token counters
└─────────────┬────────────┘
              │ subprocess
              ▼
        ┌───────────┐
        │ build.py  │  fetch → cache raw → aggregate → normalize → render
        └─────┬─────┘
              │
    ┌─────────┴──────────┐
    ▼                    ▼
snapshot.json      dashboard.html
(normalized)       (template + embedded JSON)
    │                    │
    └─────────┬──────────┘
              ▼
        ┌───────────┐        GET /            ┌──────────┐
        │ serve.py  │ ◄──────────────────────► │ browser  │
        │  :8765    │        GET /api/models   │ (polls   │
        └───────────┘        GET /health       │  5 min)  │
              ▲                                └──────────┘
              │
        ┌───────────┐
        │  run.py   │  start/stop/restart/status/refresh
        └───────────┘
```

## Components

| File | Responsibility |
|---|---|
| `build.py` | Runs the OpenCode CLI, caches raw responses, aggregates per-model usage, normalizes the snapshot, renders the template. |
| `serve.py` | Background HTTP server, 300-second sync thread, ETag/`304`, snapshot writes. |
| `run.py` | Cross-platform process manager (detached start, stop, status, refresh, foreground serve). |
| `template.html` | All layout, CSS, and client JS; contains the `__DATA__` placeholder. |
| `serve.sh` / `refresh.sh` | Unix wrappers around `run.py`. |
| `serve.bat` / `refresh.bat` | Windows wrappers (`python` or `py`). |
| `make_pdf.py` | Generates the Raspberry Pi PDF guide from the snapshot. |
| `scripts/check.py` | Standard-library sanity checks for CI and `make check`. |
| `tests/` | Unit tests for normalization, usage totals, signatures, and job ranking. |
| `demo/snapshot.json` | Checked-in sample snapshot for `run.py demo` (no OpenCode needed). |

## Build pipeline (`build.py`)

1. `fetch_models()` runs `opencode api get /api/model`, writes `models.raw.json`,
   and falls back to that cache if the CLI fails.
2. `fetch_sessions()` runs `opencode api get /api/session` and writes
   `sessions.raw.json` (gitignored; contains local session metadata).
3. `usage_totals()` groups sessions by `provider/model` and sums input, output,
   reasoning, cache read/write, cost, and session count. It also tracks the latest
   `time.updated`.
4. `normalize()` builds one record per currently offered model, attaches its usage,
   then appends "retired" records for usage keys no longer in the catalog. It also
   computes:
   - `availableTokens` — sum of context windows of available models
   - `sessionCount` — number of local sessions
   - `usedModels` — models with non-zero usage
   - `usage` — global totals
   - `syncSeconds` — `300`
5. `render_html()` embeds the snapshot JSON into `template.html`, escaping `</`
   and `<!--` so the payload cannot break out of the `<script>` tag.
6. `content_signature()` hashes the snapshot **excluding** the volatile
   `generated` timestamp. This is what drives snapshot writes and ETags.

`build.py` is also usable standalone; `dashboard.html` remains viewable via
`file://` with cached data (no live polling).

## Server (`serve.py`)

- `load_or_refresh()` performs one refresh at startup. If that fails, it serves the
  last `snapshot.json` instead of crashing.
- `refresh()` rebuilds the snapshot and HTML, computes a signature/ETag, writes
  `snapshot.json` only when the signature changed, and atomically swaps the served
  state under a lock.
- A daemon thread repeats the refresh every `--interval` seconds (default `300`).
- `ThreadingHTTPServer` binds `0.0.0.0:8765`. If the port is taken, it tries the
  next 19 ports.
- Endpoints: `/`, `/api/models`, `/health` (see [API.md](API.md)).

### Demo mode

`serve.py --demo` loads `demo/snapshot.json`, renders it with the same template,
and skips both the OpenCode fetch and the background sync loop. `run.py demo`
starts that mode in the foreground on port 8766. Demo mode is read-only: it does
not write a PID file, a log file, or `snapshot.json`.

### Concurrency

There is one writer (the sync thread or startup) and many readers (request
handlers). The served state is replaced under a `threading.Lock`; readers copy the
reference inside the lock, so they never observe a half-updated snapshot.

### Caching

- **Server → browser**: `/api/models` returns an `ETag` derived from the content
  signature. The page sends `If-None-Match`; unchanged data returns `304`.
- **Client rendering**: the browser computes its own signature over the payload and
  skips a full re-render when only the timestamp changed. Search text, provider
  filter, and sort order survive refreshes.
- **Version lookup**: `opencode --version` is cached for an hour to avoid a
  subprocess on every sync.

## Usage aggregation semantics

Each OpenCode session record carries cumulative counters for the model it used:

- `tokens.input`, `tokens.output`, `tokens.reasoning`
- `tokens.cache.read`, `tokens.cache.write`
- `cost`

The dashboard sums these across sessions per model. `total` is
`input + output + reasoning`; cached reads are shown separately because they are
cheap and would dominate a naive total. This is **lifetime local usage**, not a
provider-side quota. Capacity (`limit.context`, `limit.output`) is per request.

Sessions whose model is no longer offered still contribute usage: they appear as
`status: "unavailable"`, `available: false`, greyed out in the table.

## Client (`template.html`)

- Parses the embedded snapshot from `<script id="data">`.
- Builds three SVG gauges (`gauge()`), the odometer tiles, job cards, the side
  panels, provider chips, and the model table.
- Job ranking is heuristic and deterministic; see
  [CUSTOMIZATION.md](CUSTOMIZATION.md#job-recommendations).
- On `http(s)`, polls `/api/models` every 5 minutes and updates in place; on
  `file://`, it stays static.
- Six skins are CSS token blocks keyed off `<html data-skin>`; the top-bar picker
  persists to `localStorage`, and `?skin=<name>` deep-links a look. Switching
  repaints the SVG gauges and gradients in place with no server round-trip.
- Five gauge layouts are keyed off `<html data-layout>` (`cockpit`, `meters`,
  `rings`, `terminal`, `compact`) and selected independently of the skin. The
  same persistence and deep-link pattern applies with `?layout=<name>`.
- No external fonts, scripts, CDNs, or analytics.

## Process manager (`run.py`)

- Runtime directory: `<temp>/opencode-dashboard/` with `dashboard.pid` and
  `dashboard.log`.
- **POSIX start**: `Popen(..., start_new_session=True)` detaches the server.
- **Windows start**: `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP`, with the log
  handle inherited.
- **Stop**: `SIGTERM` on POSIX; `taskkill /PID <pid> /T /F` on Windows.
- **Status**: checks process liveness, then probes `/health` across the port range.
- **Refresh**: invokes `build.py` once.

## Failure handling

| Failure | Behavior |
|---|---|
| OpenCode CLI missing/failing | Falls back to `models.raw.json`; sessions fall back to empty/cached |
| Malformed JSON | Logged; last known snapshot is used |
| Port busy | Tries the next 19 ports |
| Data unchanged | No snapshot write; `304` to the browser |
| Server killed | `run.py status` reports not running; start recreates it |

## Design decisions

- **Standard library only** — zero install friction and a tiny supply-chain surface.
- **Generated static page** — the dashboard still works without the server, and
  hosting is trivial.
- **ETag + content signature** — avoids disk writes and full re-renders on idle
  syncs.
- **Template as the single UI source** — styling and copy changes do not touch
  Python.
- **Aggregate-only serving** — prompt/session content never leaves the machine.
