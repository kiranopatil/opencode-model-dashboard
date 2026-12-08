# Security Policy

## Supported versions

The `main` branch is the supported version. Fixes are applied there.

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Use GitHub's private vulnerability reporting:

1. Open the repository on GitHub.
2. Go to **Security → Advisories → Report a vulnerability**.
3. Include reproduction steps, the affected endpoint or file, and the impact.

Expect an acknowledgement within a few days. Please allow time for a fix before
public disclosure.

## Exposure model

This is a **local/LAN dashboard**, not an internet service.

- It binds to `0.0.0.0:8765` by default so other devices on the same network can
  view it.
- There is **no authentication, no authorization, and no TLS**.
- Anyone who can reach the port can read the dashboard and the `/api/models` and
  `/health` JSON.

### Hardening checklist

- Use `--host 127.0.0.1` if LAN access is not needed:
  `python3 run.py start --host 127.0.0.1`
- Never port-forward the dashboard or expose it through a tunnel without putting an
  authenticating reverse proxy in front of it.
- Restrict the port with the host firewall to trusted subnets.
- On Windows, allow the firewall prompt only for **private** networks.
- Treat the machine and the OpenCode service as the trust boundary.

## Data handling

Served data:

- Model catalog metadata (IDs, names, limits, cost, capabilities).
- Aggregate token usage per model and per session count.
- **No prompt text, message content, or file contents are served.**

On disk:

- `sessions.raw.json` contains local session IDs, titles, timestamps, model IDs, and
  token counters. It is **gitignored** and should never be committed.
- `models.raw.json` and `snapshot.json` are generated artifacts and are tracked for
  convenience. Review them before publishing a fork; they can reveal local paths
  (for example the workspace directory) and which models you use.
- Runtime PID and log files live under the OS temp directory
  (`opencode-dashboard/`), not in the repository.

## Secrets

The dashboard does not read, store, or serve provider API keys. It shells out to the
local `opencode` CLI, which owns its own credentials. Do not add secrets to
`template.html`, `build.py`, or any tracked JSON file.

## Dependencies

There are no third-party Python packages. The app uses the Python standard library
and the browser's built-in HTML/CSS/JS. Keeping it dependency-free keeps the attack
surface small.
