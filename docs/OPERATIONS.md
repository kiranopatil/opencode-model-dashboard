# Operations

How to install, run, and troubleshoot the dashboard on a real machine.

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.8+ | Only the standard library is used |
| `opencode` CLI | Must be on `PATH`; the dashboard shells out to it |
| OpenCode service | Must be running and authenticated for live data |
| Port 8765 | Free by default; the server probes 8765–8784 |

Check the CLI before starting the dashboard:

```sh
opencode --version
opencode api get /api/model | head
```

If either fails, fix OpenCode first — the dashboard can still render from cached
`models.raw.json`, but usage and model status will be stale.

## Install

```sh
git clone https://github.com/kiranopatil/opencode-model-dashboard.git
cd opencode-model-dashboard
python3 -m py_compile build.py serve.py run.py make_pdf.py   # sanity
./refresh.sh                                                 # build once
```

There is no package to install and nothing to add to `PATH`.

### AlmaLinux / RHEL / Fedora

The OpenCode installer needs `curl` and `tar`. Install them, run the installer
**as your normal user** (not with `sudo`), then reload your shell:

Install the download tools:

```sh
sudo dnf install -y curl tar
```

Install OpenCode (one command):

```sh
curl -fsSL https://opencode.ai/v2/install | bash
```

Reload the shell so the new binary is on `PATH`:

```sh
exec $SHELL
```

Verify:

```sh
opencode --version
opencode api get /api/model | head -c 200
```

Run each block separately. Do not paste the install command and
`opencode --version` together — `bashopencode` is not a command. A stray
backslash or space also produces `URL rejected`. These are shell typos, not
installer failures.

If the dashboard was started before OpenCode was installed, restart it in a shell
that can now find `opencode`:

```sh
cd ~/opencode-model-dashboard
./serve.sh restart
./serve.sh status
```

To reach it from another machine on the LAN, open the port:

```sh
sudo firewall-cmd --add-port=8765/tcp --permanent
sudo firewall-cmd --reload
```

## Run

### Background (normal use)

```sh
./serve.sh start
./serve.sh status
```

Expected output:

```
Started (pid 12345)
Dashboard: http://127.0.0.1:8765/
Log: /tmp/opencode-dashboard/dashboard.log

Running (pid 12345)
{"ok": true, "generated": "...", "models": 20, ...}
```

Windows:

```bat
serve.bat start
serve.bat status
```

### Foreground (debugging)

```sh
python3 run.py serve
```

`Ctrl+C` stops it. Logs go to the terminal instead of the log file.

### Demo mode (no OpenCode)

```sh
python3 run.py demo
```

Serves the checked-in `demo/snapshot.json` on **http://127.0.0.1:8766/** and
skips the sync loop. It never calls the `opencode` CLI and never writes a PID,
log, or snapshot file. `Ctrl+C` stops it. On Windows use `py run.py demo`.

### Skins

Choose a skin from the **skin** menu in the top bar. The pick is stored in the
browser's `localStorage` and survives reloads. Add `?skin=<name>` to any dashboard
URL (for example `http://127.0.0.1:8765/?skin=daylight`) to apply a skin without
changing the saved preference; picking from the menu persists it again.

Valid names: `cockpit`, `aurora`, `ember`, `forest`, `orchid`, `daylight`.
Skins are client-side only — they do not touch the server, snapshot data, or
`dashboard.html`.

### Layouts

The **layout** menu changes the cluster independently of the skin. Valid names:
`cockpit` (dials), `meters`, `rings`, `terminal`, `compact`. The choice is stored
in `localStorage`; use `?layout=<name>` to try one without saving it. Combine both
parameters for a shareable view, for example
`http://127.0.0.1:8765/?skin=aurora&layout=rings`. Query parameters win over saved
preferences, which win over the defaults.

### Stop / restart

```sh
./serve.sh stop
./serve.sh restart
```

On Windows use `serve.bat stop` / `serve.bat restart`. Stopping is safe at any
time; the next start rebuilds from live data.

## PDF guide (optional)

The dashboard does not need a browser on the host, but regenerating the PDF guide
does. Install Chrome, Chromium, or Microsoft Edge, then:

```sh
make guide          # Linux / macOS / Debian
guide.bat           # Windows
python3 make_pdf.py # direct
```

`make_pdf.py` looks for `chromium`, `chromium-browser`, `google-chrome`, `chrome`,
`msedge`, and the standard Windows/macOS install paths. If yours is elsewhere:

```sh
CHROME_PATH=/path/to/chrome python3 make_pdf.py
```

On Windows (cmd):

```bat
set CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe
guide.bat
```

The HTML source is written even when no browser is found; only the PDF step is
skipped, with an explanatory error.

## Where files live

| File | Location | Purpose |
|---|---|---|
| PID | `<temp>/opencode-dashboard/dashboard.pid` | Process manager state |
| Log | `<temp>/opencode-dashboard/dashboard.log` | Startup, sync, and request logs |
| Snapshot | `./snapshot.json` | Normalized data, rewritten only on change |
| Page | `./dashboard.html` | Generated standalone page |
| Raw catalog | `./models.raw.json` | Last `/api/model` response |
| Raw sessions | `./sessions.raw.json` | Last `/api/session` response (gitignored) |
| Demo snapshot | `./demo/snapshot.json` | Checked-in sample data for `run.py demo` |

`<temp>` is `/tmp` on Linux/macOS and `%TEMP%` on Windows.

## Access from another device

1. Find the host IP:
   - Linux: `hostname -I`
   - Windows: `ipconfig` (IPv4 address)
2. Open `http://<ip>:8765/` on the other device.
3. If it does not load, check the host firewall:
   - Linux (ufw): `sudo ufw allow from 192.168.0.0/16 to any port 8765`
   - Windows: allow Python/port 8765 on **private** networks only.

The dashboard is HTTP-only and unauthenticated. Do not port-forward it or expose
it through a tunnel without an authenticating reverse proxy.

## Sync behavior

- The server refreshes every **300 seconds** (`--interval`).
- The page polls `/api/models` every **5 minutes** (`SYNC_MS`).
- Unchanged data returns `304 Not Modified`; `snapshot.json` is not rewritten.
- The `opencode --version` lookup is cached for one hour.
- `./refresh.sh` does a single rebuild without the server.

To change the cadence:

```sh
python3 run.py start --interval 600     # server every 10 minutes
```

and edit `SYNC_MS` in `template.html` (milliseconds), then `./refresh.sh`.

## Ports

The server binds `0.0.0.0:8765`. If the port is busy it tries 8766, 8767, … up to
8784, and logs the port it chose. `run.py status` probes the same range, so it
still finds the server.

To force a port:

```sh
python3 run.py start --port 9000
```

For local-only access:

```sh
python3 run.py start --host 127.0.0.1
```

## Troubleshooting

### `Not running` after start

```sh
cat /tmp/opencode-dashboard/dashboard.log
```

Common causes: Python not found, `serve.py` syntax error, or the port range is
blocked. The log states the actual bind address.

### Dashboard loads but shows stale/empty models

```sh
opencode api get /api/model | head -c 200
opencode api get /api/session | head -c 200
```

If the CLI fails, the page falls back to `models.raw.json`. Restart after fixing
OpenCode:

```sh
./serve.sh restart
```

### `Could not fetch live data` in the log

The CLI exited non-zero or returned invalid JSON. Check `opencode --version` and
whether the OpenCode service is running. The dashboard keeps serving the last
snapshot rather than crashing.

### Port already in use

Either stop the other process or pass `--port`:

```sh
ss -ltnp | grep 8765        # Linux
netstat -ano | findstr 8765 # Windows
python3 run.py start --port 9000
```

### Usage does not change

Usage is read from local OpenCode session records. It only moves when sessions
consume tokens. Cached prompt reads are reported separately and can dominate raw
numbers; they are excluded from `usage.total`.

### Windows: firewall prompt every start

Allow the Python interpreter (or port 8765) for private networks in Windows
Defender Firewall. The process path changes if you upgrade Python, so the rule may
need to be recreated.

### High CPU or frequent writes

Unchanged data is not written. If you see churn, check that something is not
constantly creating sessions; the signature is based on model and usage fields,
not the timestamp.

## Uninstall

```sh
./serve.sh stop
rm -rf ~/opencode-model-dashboard
rm -rf /tmp/opencode-dashboard      # POSIX runtime files
```

On Windows remove `%TEMP%\opencode-dashboard` as well. Nothing is installed
outside the project and temp directories.
