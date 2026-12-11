# OpenCode Model Dashboard

[![CI: make check](https://img.shields.io/badge/CI-make%20check-brightgreen)](docs/CI.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Local-first](https://img.shields.io/badge/local--first-no%20cloud-2ea44f)](#security)

A local-first cockpit for every AI model your machine can use through OpenCode:
token capacity, real token usage, live gauges, and auto-ranked
**"best model for the job"** recommendations.

> The CI badge tracks the local `make check` suite. A ready-to-use GitHub Actions
> workflow is in [`docs/ci.yml`](docs/ci.yml).

![Animated dashboard demo: gauges, job cards, and a filtered model table](docs/dashboard-demo-v2.gif)

<details>
<summary>Full-size screenshot</summary>

![Dashboard cockpit: speedometer gauges, job recommendations, and the model table](docs/dashboard-cockpit.png)

</details>

<details>
<summary>Mobile view</summary>

![Dashboard cockpit on a phone](docs/dashboard-cockpit-mobile.png)

</details>

---

## Highlights

- **Speedometer-style cockpit** — token burn in the center dial, models online and
  prompt-cache hit rate on the sides, plus an odometer strip.
- **Real usage, not guesses** — tokens are aggregated from every local OpenCode
  session (input + output + reasoning, with cached reads tracked separately).
- **Best model for the job** — ten job categories ranked from actual capabilities,
  context window, cost, status, and model family. Click any card to filter the table.
- **Retired models stay visible** — models used earlier but no longer offered are
  greyed out so their historical usage remains accounted for.
- **Live and cheap** — syncs every 5 minutes, returns `304 Not Modified` when nothing
  changed, and uses no database or frontend framework.
- **Preview without OpenCode** — `python3 run.py demo` serves a checked-in sample
  snapshot, so the UI can be explored before the CLI is installed.
- **Six built-in skins** — Cockpit, Aurora, Ember, Forest, Orchid, and a light
  Daylight theme, switchable from the top bar and remembered per browser.
- **Five gauge layouts** — analog dials, linear meters, progress rings, a terminal
  readout, and compact stat cards, switchable independently of the skin.
- **Runs anywhere** — Linux, Debian/Ubuntu, macOS, and Windows. Python 3.8+ standard
  library only; the page is plain HTML/CSS/JS.

---

## Quick start

Requirements on the host:

- Python 3.8+ (`python3`, or `python`/`py` on Windows)
- the `opencode` CLI on `PATH`
- OpenCode's local service running

No `pip install` is required.

### Preview without OpenCode

The repo ships a sample snapshot, so you can see the cockpit before installing
anything:

```sh
python3 run.py demo
```

Open **http://127.0.0.1:8766/**. Demo mode serves `demo/snapshot.json` only: it
never calls the OpenCode CLI and never writes to the repository. Press `Ctrl+C` to
stop. On Windows use `py run.py demo`.

Install and verify OpenCode first, then start the live dashboard:

```sh
curl -fsSL https://opencode.ai/v2/install | bash
```

Then reload your shell so the new binary is on `PATH`:

```sh
exec $SHELL
```

Verify:

```sh
opencode --version
```

If you install or upgrade OpenCode while the dashboard is already running,
restart it so the server picks up the new CLI on `PATH`:

```sh
./serve.sh restart
```

### Linux / macOS / Debian

```sh
./serve.sh start     # start in background
./serve.sh status    # PID + health check
./serve.sh restart
./serve.sh stop
./refresh.sh         # one-shot rebuild, no server needed
```

`serve.sh` is a thin wrapper around `run.py`; `python3 run.py start` works too.

### Windows (cmd / PowerShell)

```bat
serve.bat start
serve.bat status
serve.bat restart
serve.bat stop
refresh.bat
```

Or directly: `py run.py start`, `py run.py status`, `py run.py stop`.

The manager detaches the server, so it keeps running after the terminal closes.
Windows may show a firewall prompt the first time it binds to port 8765; allow it
for **private/LAN** networks only.

### Open it

- On the host: **http://127.0.0.1:8765/**
- On another device: `http://<host-lan-ip>:8765/`
  (`hostname -I` on Linux, `ipconfig` on Windows)

The server binds `0.0.0.0:8765` for LAN convenience. It has **no authentication**;
see [Security](#security) and [docs/OPERATIONS.md](docs/OPERATIONS.md) before
exposing it beyond a trusted network.

---

## Skins

Pick a look from the **skin** menu in the top bar. The choice is stored in
`localStorage`, so it survives reloads and server restarts; every page load also
accepts a `?skin=` deep link:

```text
http://127.0.0.1:8765/?skin=aurora
http://127.0.0.1:8765/?skin=daylight
```

| Skin | Feel |
|---|---|
| `cockpit` | Deep navy with amber and cyan gauges (default) |
| `aurora` | Indigo night with cyan and violet |
| `ember` | Warm charcoal with ember orange |
| `forest` | Dark green with mint gauges |
| `orchid` | Plum with pink and lilac |
| `daylight` | Light, high-contrast paper theme |

![The six dashboard skins: cockpit, aurora, ember, forest, orchid, daylight](docs/dashboard-skins.png)

Skins only remap CSS tokens, so all six ship in the same self-contained HTML file
and switching never touches the data or the server. See
[docs/CUSTOMIZATION.md](docs/CUSTOMIZATION.md#skins) to add your own.

---

## Layouts

The **layout** menu changes how the live cluster is drawn, without touching the
skin. Layout and skin are independent: any layout works with any palette.

| Layout | Cluster |
|---|---|
| `cockpit` | Analog speedometer dials (default) |
| `meters` | Horizontal bar meters with value and scale |
| `rings` | Circular progress rings |
| `terminal` | Monospace status readout with block bars |
| `compact` | Dense stat cards for small screens |

Both choices are stored per browser and can be deep-linked together:

```text
http://127.0.0.1:8765/?layout=meters
http://127.0.0.1:8765/?skin=daylight&layout=compact
```

![Five gauge layouts: dials, meters, rings, terminal, compact](docs/dashboard-layouts.png)

Layouts reuse the same `buildCluster()` data, so the numbers, scale, and colours
stay consistent. See [docs/CUSTOMIZATION.md](docs/CUSTOMIZATION.md#layouts) to add
another one.

---

## What you get

### Cockpit gauges

| Dial | Meaning |
|---|---|
| Center — **Token burn** | Lifetime input + output + reasoning tokens, on a rounded scale |
| Left — **Models online** | Available models / total known models |
| Right — **Prompt cache** | Cache-read tokens as a share of cache reads + fresh input |
| Odometer | Available capacity, sessions, used models, free models, providers |

### Best model for the job

| Job | Primary signals |
|---|---|
| Coding & agents | tools, context, output, code-oriented families |
| Long documents | context window, output |
| Deep reasoning | context, output, reasoning-oriented families, parameter size |
| Vision & screenshots | image input, vision-tuned families |
| PDF extraction | PDF input, context |
| Video & audio | video/audio input, context |
| Fast free chat | zero cost, "flash"/"lightning" families, active status |
| Tool calling | tool support, context, output |
| Safety guardrails | prompt-guard / safety-tuned models |
| Arabic & multilingual | ALLaM/Qwen/GPT-OSS families |

Each card shows the top pick, a few fit tags, and the next two runners-up. The
ranking is heuristic, deterministic, and recalculated from the live model catalog —
see [docs/CUSTOMIZATION.md](docs/CUSTOMIZATION.md) to tune it.

### Model table

Per model: provider, context window, max output, lifetime token usage, sessions,
cached reads, cost, status, and capability tags. Search, provider chips, and seven
sort modes are available. Model IDs copy to the clipboard with one click.

### Sidebar

- **Usage leaders** — top six models by tokens consumed
- **Token mix** — input / output / reasoning split
- **Provider footprint** — available models per provider (donut)

---

## How it works

```
opencode api get /api/model ─┐
                             ├─► build.py ──► dashboard.html (embedded JSON)
opencode api get /api/session┘        │
                                      ▼
                              serve.py (:8765) ──► browser (polls /api/models)
                                      │
                                      ├─ snapshot.json   (written only on change)
                                      └─ ETag / 304 when unchanged
```

- `build.py` fetches the model catalog and sessions, aggregates usage per model, and
  renders `template.html` with the data embedded.
- `serve.py` refreshes in a background thread every 300 seconds and serves the
  latest HTML/JSON. `run.py` manages the process cross-platform.
- The browser polls every 5 minutes and updates in place; cache, filters, and sort
  stay intact.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
API reference: [docs/API.md](docs/API.md).

---

## Endpoints

| Path | Returns |
|---|---|
| `/` | Dashboard HTML with the latest embedded snapshot |
| `/api/models` | Normalized snapshot JSON; supports `If-None-Match`/`ETag` and returns `304` when unchanged |
| `/health` | `{ok, generated, models, availableTokens, usage, etag}` |

```sh
curl -s http://127.0.0.1:8765/health | python3 -m json.tool
curl -s http://127.0.0.1:8765/api/models | python3 -m json.tool
```

---

## Understanding the numbers

- **Context tokens** — `limit.context`: total prompt + history + new input that fits
  in one request.
- **Max output tokens** — `limit.output`: largest reply the model can generate.
- **Cost / 1M tokens** — USD per million input/output tokens, as reported by OpenCode.
- **Token usage** — input + output + reasoning consumed by all sessions that used the
  model. Cached reads and session counts are shown underneath.
- **Available token capacity** — sum of context windows across available models.

These are **per-request capacity limits, not a billing balance**. The OpenCode quota
endpoint (`/api/experimental/usage/limits`) returns `null` for workspaces that are not
signed in to an OpenCode Console workspace, so usage is measured from local sessions.

---

## Configuration

```sh
python3 run.py start --port 9000 --interval 600
python3 run.py start --host 127.0.0.1     # local-only, no LAN exposure
```

- **Server refresh interval** — `--interval` seconds (default `300`).
- **Page poll interval** — `SYNC_MS` in `template.html` (default `300000` ms); rebuild
  after changing it.
- **Theme / layout / copy** — edit `template.html`, then `./refresh.sh`.
- **Job recommendations** — edit the `JOBS` array in `template.html`.
- **Port fallback** — if 8765 is busy, the server tries the next 19 ports; `status`
  probes the same range.

More: [docs/CUSTOMIZATION.md](docs/CUSTOMIZATION.md) ·
[docs/OPERATIONS.md](docs/OPERATIONS.md).

---

## Platform support

| Platform | Status | Launcher |
|---|---|---|
| Debian / Ubuntu / Linux | Supported | `./serve.sh` |
| macOS | Supported | `./serve.sh` |
| Windows (cmd/PowerShell) | Supported | `serve.bat` or `py run.py` |
| WSL | Supported as Linux | `./serve.sh` |
| Browser client | Any modern browser | open the host URL |
| PDF guide (optional) | Needs Chrome/Chromium/Edge | `make guide` or `guide.bat` |

Python is used only on the host; no GPU or model weights are required by the
dashboard. It reads whatever models OpenCode exposes. The optional PDF guide
generator needs a Chromium-based browser to print the HTML; the dashboard itself
does not.

---

## Security

- The dashboard has **no authentication or TLS**. Bind to `127.0.0.1` with
  `--host 127.0.0.1` if you do not need LAN access.
- The page exposes model metadata and **aggregate token usage**, not prompts or
  session content.
- `sessions.raw.json` holds local session IDs/titles and is **gitignored**; never
  commit it.
- No API keys or provider secrets are stored in the repository or served by the app.

Please report vulnerabilities privately — see [SECURITY.md](SECURITY.md).

---

## Project layout

```
.
├── build.py                 # fetch + normalize + render
├── serve.py                 # HTTP server, sync loop, ETag
├── run.py                   # cross-platform process manager
├── template.html            # dashboard source (CSS/HTML/JS)
├── dashboard.html           # generated, self-contained page
├── serve.sh / refresh.sh    # Unix wrappers
├── serve.bat / refresh.bat  # Windows wrappers
├── guide.bat                # Windows PDF guide wrapper
├── Makefile                 # make start|stop|status|refresh|demo|test|guide|check
├── models.raw.json          # last model catalog
├── sessions.raw.json        # last sessions (gitignored)
├── snapshot.json            # normalized snapshot (changed only on data change)
├── demo/snapshot.json       # checked-in sample data for demo mode
├── make_pdf.py              # PDF guide generator
├── docs/                    # architecture, API, operations, customization, CI
├── scripts/check.py         # local + CI sanity checks
├── tests/                   # unit tests for normalization and job scoring
├── CONTRIBUTING.md
├── SECURITY.md
├── CHANGELOG.md
├── LICENSE
├── .gitattributes
├── .editorconfig
└── .gitignore
```

---

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — components, data flow, caching
- [API reference](docs/API.md) — endpoints and snapshot schema
- [Operations](docs/OPERATIONS.md) — install, services, ports, troubleshooting
- [Customization](docs/CUSTOMIZATION.md) — theme, sync, job scoring
- [CI](docs/CI.md) — GitHub Actions workflow and local checks
- [Contributing](CONTRIBUTING.md) — dev workflow and checks
- [Security](SECURITY.md) — exposure and reporting
- [Changelog](CHANGELOG.md)

---

## Development

```sh
make test       # unit tests: normalization, totals, job ranking
make check      # tests + byte-compile + repository sanity checks
make refresh    # rebuild dashboard.html
make start      # run the server
make demo       # preview sample data without OpenCode
```

No third-party Python packages and no JavaScript build step. Edit `template.html`,
not `dashboard.html` (the latter is generated). The job ranking is mirrored in
`make_pdf.py` for the guide; `tests/test_jobs.py` keeps the categories in sync.
See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## PDF guide

`opencode-raspberry-pi-guide.pdf` is a 9-page field guide covering Raspberry Pi
installation, providers, model selection, daily commands, the cockpit dashboard,
the best-model-for-the-job picks, per-model token usage, and links to the
dashboard docs. The editable source is `opencode-raspberry-pi-guide.html`;
regenerate with:

```sh
make guide          # Linux / macOS / Debian
guide.bat           # Windows
python3 make_pdf.py # direct, any platform
```

PDF generation needs Chrome, Chromium, or Microsoft Edge installed. If the
browser is not on `PATH`, set `CHROME_PATH` to its executable (for example
`CHROME_PATH=/usr/bin/chromium` or the Windows `chrome.exe` path).

---

## License

[MIT](LICENSE) © 2026 kiranopatil
