# OpenCode Model Dashboard

A live dashboard of the models available in this OpenCode workspace, with each
model's token capacity (context window and maximum output).

## Running

The server is started and syncs from OpenCode every **2 minutes** (120 seconds):

```sh
./serve.sh start     # start in background
./serve.sh status    # PID + health check
./serve.sh restart   # restart
./serve.sh stop      # stop
```

Open **http://192.168.0.8:8765/** from another device on the same Wi-Fi/LAN,
or **http://127.0.0.1:8765/** on this machine. The server binds to all interfaces
(`0.0.0.0:8765`) but is not exposed to the internet: there is no router port-forward
or tunnel, and the machine is behind NAT. The page polls `/api/models` every
2 minutes; the server returns `304 Not Modified` when the model data is unchanged,
so the table is only rebuilt when something actually changed. Filters and sorting
stay intact across refreshes.

If the machine's IP changes (DHCP), the current address is printed in
`/tmp/opencode/dashboard.log` on every start; `hostname -I` also shows it.

Logs: `/tmp/opencode/dashboard.log` · PID: `/tmp/opencode/dashboard.pid`

Manual one-shot refresh (also works without the server):

```sh
./refresh.sh
```

That calls `opencode api get /api/model`, saves the raw response to
`models.raw.json`, and regenerates `dashboard.html` with fresh data embedded.
`dashboard.html` still works standalone via `file://` (with cached data and no
live polling).

The server writes `snapshot.json` only when the model data changes (the volatile
`generated` timestamp alone does not count), and caches the `opencode --version`
result for an hour, so an idle 2-minute sync does no file writes or extra
subprocess calls.

## Screenshots

Live dashboard captures (desktop and narrow/mobile viewport):

![Dashboard desktop](docs/dashboard-desktop.png)

![Dashboard mobile](docs/dashboard-mobile.png)

## GitHub authentication (device code)

Recommended instead of pasting a PAT into chat: install the `gh` CLI locally and
use GitHub's device-code flow, then let `gh` act as Git's credential helper.

```sh
gh auth login --web --hostname github.com --git-protocol https --scopes repo
# visit https://github.com/login/device and enter the one-time code
gh auth setup-git
gh auth status
git push -u origin main
```

The token is stored by `gh` (system credential store, or `~/.config/gh/hosts.yml`),
not in this repository's `.git/config`.

## PDF guide

`opencode-raspberry-pi-guide.pdf` is a 7-page A4 guide covering Raspberry Pi
installation, connecting providers, choosing models, everyday commands, the live
model/token table, and the dashboard. The editable source is
`opencode-raspberry-pi-guide.html`. Regenerate both from the latest snapshot:

```sh
python3 make_pdf.py
```

## Endpoints

- `/` — dashboard HTML with embedded snapshot
- `/api/models` — normalized snapshot JSON; supports `If-None-Match` / `ETag`
  and answers `304` when nothing changed
- `/health` — `{ok, generated, models, etag}`

## What the numbers mean

- **Context tokens** — `limit.context`: total tokens that fit in one request
  (system prompt, conversation history, and new input combined).
- **Max output tokens** — `limit.output`: largest reply the model can generate.
- **Cost / 1M tokens** — USD per million input/output tokens, as reported by OpenCode.
- These are per-request capacity limits, not remaining billing quota.
  `/api/experimental/usage/limits` returned `null` because this workspace is not
  signed in to an OpenCode Console workspace.

The bar column uses a logarithmic scale so 512-token and 1M-token models are
both visible; hover it for the exact number.
