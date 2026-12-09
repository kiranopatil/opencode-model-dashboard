#!/usr/bin/env python3
"""Generate a PDF guide: OpenCode on Raspberry Pi + available models + how to use.

Reads the live snapshot (snapshot.json / models.raw.json), writes an HTML source
file, then prints it to PDF with headless Chromium.
"""

import html
import json
import math
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML_OUT = HERE / "opencode-raspberry-pi-guide.html"
PDF_OUT = HERE / "opencode-raspberry-pi-guide.pdf"
ENCODING = "utf-8"


def opencode_argv(*args):
    """Return an argv for the OpenCode CLI that also works for Windows shims."""
    exe = shutil.which("opencode") or "opencode"
    if os.name == "nt" and exe.lower().endswith((".cmd", ".bat")):
        return [os.environ.get("COMSPEC", "cmd.exe"), "/c", exe, *args]
    return [exe, *args]


def find_browser():
    """Locate Chromium, Chrome, or Edge on Linux, macOS, or Windows."""
    override = os.environ.get("CHROME_PATH") or os.environ.get("BROWSER_PATH")
    if override and Path(override).exists():
        return override

    for name in (
        "chromium",
        "chromium-browser",
        "google-chrome",
        "google-chrome-stable",
        "chrome",
        "msedge",
        "microsoft-edge",
    ):
        found = shutil.which(name)
        if found:
            return found

    if os.name == "nt":
        roots = (
            os.environ.get("PROGRAMFILES"),
            os.environ.get("PROGRAMFILES(X86)"),
            os.environ.get("LOCALAPPDATA"),
        )
        relatives = (
            r"Google\Chrome\Application\chrome.exe",
            r"Microsoft\Edge\Application\msedge.exe",
            r"Chromium\Application\chrome.exe",
        )
        for root in roots:
            if not root:
                continue
            for relative in relatives:
                candidate = Path(root) / relative
                if candidate.exists():
                    return str(candidate)

    for bundle in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ):
        if Path(bundle).exists():
            return bundle
    return None


def load_data():
    """Return (models, source, snapshot) from snapshot.json or models.raw.json."""
    for name in ("snapshot.json", "models.raw.json"):
        path = HERE / name
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if "models" in data:
                return data["models"], name, data
            # raw /api/model payload
            out = []
            for m in data.get("data", []):
                lim = m.get("limit") or {}
                cost = (m.get("cost") or [{}])[0]
                modalities = m.get("modalities") or {}
                out.append({
                    "id": f"{m.get('providerID')}/{m.get('modelID')}",
                    "provider": m.get("providerID", "?"),
                    "name": m.get("name") or m.get("modelID"),
                    "context": lim.get("context") or 0,
                    "output": lim.get("output") or 0,
                    "status": m.get("status", "active"),
                    "available": True,
                    "input": modalities.get("input") or ["text"],
                    "tools": bool(m.get("toolCall")),
                    "reasoning": bool(m.get("reasoning")),
                    "released": m.get("release_date") or 0,
                    "costIn": cost.get("input", 0) or 0,
                    "costOut": cost.get("output", 0) or 0,
                    "usage": {},
                })
            return out, name, {}
    raise SystemExit("No snapshot.json or models.raw.json found; run refresh.sh first")


def compact(n):
    if n >= 1_000_000:
        v = n / 1_000_000
        return f"{v:.0f}M" if v == int(v) else f"{v:.1f}M"
    if n >= 1000:
        return f"{n // 1000}K"
    return str(n)


def e(s):
    return html.escape(str(s), quote=True)


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>OpenCode on Raspberry Pi — Installation, Models &amp; Usage</title>
<style>
@page { size: A4; margin: 15mm 14mm 14mm 14mm; }
* { box-sizing: border-box; }
body { margin:0; font:10.5px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",DejaVu Sans,Arial,sans-serif; color:#1b2333; }
.page { page-break-after: always; min-height: 255mm; }
.page:last-child { page-break-after: auto; }
.kicker { font-size:9px; letter-spacing:.18em; text-transform:uppercase; color:#5b66d6; font-weight:700; }
h1 { font-size:34px; line-height:1.12; margin:10px 0 8px; letter-spacing:-1.1px; color:#121829; }
h2 { font-size:21px; margin:0 0 10px; letter-spacing:-.4px; color:#121829; }
h3 { font-size:12px; margin:18px 0 6px; color:#26304a; }
p { margin:6px 0; }
small, .muted { color:#68738a; }
code, pre { font-family:"DejaVu Sans Mono",ui-monospace,Menlo,Consolas,monospace; }
code { background:#eef1f8; border:1px solid #dde3ef; border-radius:4px; padding:1px 4px; font-size:9.2px; color:#26306a; }
pre { background:#131a2b; color:#e6ebfb; border-radius:8px; padding:10px 13px; font-size:9.3px; line-height:1.55; margin:7px 0 11px; white-space:pre-wrap; }
pre code { background:none; border:none; padding:0; color:inherit; font-size:inherit; }
.cover { background:linear-gradient(140deg,#111933 0%,#24306a 55%,#2f8d92 100%); color:#fff; border-radius:16px; padding:38px 34px; min-height:238mm; }
.cover h1 { color:#fff; font-size:42px; margin-top:22px; }
.cover .sub { font-size:16px; color:#cfd8f7; margin-top:8px; }
.cover .kicker { color:#8fe6da; }
.cover .pill { display:inline-block; border:1px solid rgba(255,255,255,.35); border-radius:999px; padding:5px 12px; margin:18px 6px 0 0; font-size:10px; color:#eaf0ff; }
.cover .foot { margin-top:52px; color:#b8c4e6; font-size:10px; }
.cover .big { margin-top:34px; font-size:13px; color:#dbe4ff; }
.grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.card { background:#f7f9fd; border:1px solid #dfe5f1; border-radius:10px; padding:12px 14px; }
.card h3 { margin:0 0 6px; }
.card ul { margin:5px 0 0; padding-left:16px; }
ul { margin:5px 0; padding-left:17px; }
li { margin:3px 0; }
table { width:100%; border-collapse:collapse; margin:8px 0 12px; font-size:8.9px; }
th { text-align:left; background:#e9edf7; color:#35405d; font-size:8px; text-transform:uppercase; letter-spacing:.06em; padding:6px 7px; border-bottom:1px solid #ccd5e8; }
td { padding:5px 7px; border-bottom:1px solid #e7ebf3; vertical-align:top; }
tr:nth-child(even) td { background:#fafbfe; }
.num { text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap; }
.badge { display:inline-block; background:#e8ebfb; color:#4550a8; border-radius:99px; padding:1px 7px; font-size:8px; }
.badge.free { background:#e2f7f0; color:#17785f; }
.badge.groq { background:#fdeaea; color:#a24343; }
.stats { display:grid; grid-template-columns:repeat(4,1fr); gap:9px; margin:10px 0 14px; }
.stat { background:#f2f5fb; border:1px solid #dfe5f1; border-radius:9px; padding:9px 11px; }
.stat .v { font-size:20px; font-weight:700; color:#2c37a0; font-variant-numeric:tabular-nums; }
.stat .k { font-size:8.5px; color:#68738a; text-transform:uppercase; letter-spacing:.06em; }
.note { border-left:3px solid #5b66d6; background:#f2f4fd; padding:8px 12px; border-radius:0 8px 8px 0; margin:10px 0; }
.warn { border-left-color:#e0a53c; background:#fdf7ea; }
.footer { position:absolute; bottom:2mm; left:14mm; right:14mm; display:flex; justify-content:space-between; color:#9aa4b8; font-size:8px; border-top:1px solid #e6eaf2; padding-top:4px; }
.step { display:inline-block; width:19px; height:19px; line-height:19px; text-align:center; border-radius:50%; background:#5b66d6; color:#fff; font-weight:700; font-size:10px; margin-right:6px; }
</style>
</head>
<body>

<!-- PAGE 1: COVER -->
<section class="page cover">
  <div class="kicker">Field guide · OpenCode v2</div>
  <h1>OpenCode on<br>Raspberry Pi</h1>
  <div class="sub">Installation, models, cockpit dashboard, and job guide</div>
  <div>
    <span class="pill">64-bit Raspberry Pi OS (aarch64)</span>
    <span class="pill">CLI · TUI · Local models</span>
    <span class="pill">Speedometer dashboard</span>
    <span class="pill">Best model for the job</span>
  </div>
  <div class="big">From zero to a working AI coding agent on a Pi — plus the exact models, token limits, live usage, and best-fit model for each kind of work.</div>
  <div class="foot">
    Prepared __DATE__ · OpenCode __VERSION__<br>
    Sources: opencode.ai/docs (V2) and the live OpenCode API on this machine.<br>
    Model list: __SOURCE__ · __TOTAL__ models · __PROVIDERS__ providers.
  </div>
</section>

<!-- PAGE 2: INSTALL -->
<section class="page">
  <div class="kicker">Part 1</div>
  <h2>Install on Raspberry Pi</h2>
  <p class="muted">Official Linux standalone builds are <b>ARM64 (aarch64)</b> and x64, so use <b>64-bit Raspberry Pi OS</b>. Check before you start:</p>
  <pre><code>uname -m          # should print aarch64
cat /etc/os-release | head -3</code></pre>

  <h3><span class="step">1</span>Recommended: install script</h3>
  <p class="muted">Install OpenCode. This is one command, exactly as shown:</p>
  <pre><code>curl -fsSL https://opencode.ai/v2/install | bash</code></pre>
  <p class="muted">Reload your shell so the new binary is on <code>PATH</code>:</p>
  <pre><code>exec $SHELL</code></pre>
  <p class="muted">Verify the install:</p>
  <pre><code>opencode --version</code></pre>
  <div class="note warn">Run each block separately. Do not paste the install command and <code>opencode --version</code> together: the result <code>bashopencode</code> is not a command. A stray backslash or space also causes <code>URL rejected</code>. On AlmaLinux/RHEL/Fedora install <code>curl</code> and <code>tar</code> first (<code>sudo dnf install -y curl tar</code>) and run the installer as your normal user. If the dashboard is already running, restart it after installing OpenCode so the server picks up the new <code>PATH</code>.</div>

  <h3><span class="step">2</span>Other supported methods</h3>
  <table>
    <tr><th>Method</th><th>Command</th><th>Notes</th></tr>
    <tr><td>npm</td><td><code>npm install -g @opencode/cli</code></td><td>Postinstall picks the native ARM64 binary</td></tr>
    <tr><td>pnpm</td><td><code>pnpm add -g --allow-build=@opencode/cli @opencode/cli</code></td><td>Allows the required build script</td></tr>
    <tr><td>Bun</td><td><code>bun install -g --trust @opencode/cli</code></td><td>Allows the required build script</td></tr>
    <tr><td>mise</td><td><code>mise use -g opencode</code></td><td>Requires mise 2026.10.9+ (older installs V1)</td></tr>
    <tr><td>Standalone</td><td><code>opencode-linux-arm64.tar.gz</code> from opencode.ai/docs</td><td>glibc or musl build; no package manager needed</td></tr>
  </table>

  <h3><span class="step">3</span>Keep it current</h3>
  <pre><code>opencode upgrade            # alias: opencode update
opencode uninstall --dry-run  # preview before removing</code></pre>

  <div class="note">OpenCode connects to models over the network. Cloud providers need no local GPU; for local inference you can later connect Ollama, LM Studio, or vLLM running on the Pi.</div>

  <h3>Suggested terminal</h3>
  <p>Ghostty, WezTerm, Alacritty, or Kitty. Truecolor gives the most accurate TUI themes; other terminals use an approximate palette.</p>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>2 / __PAGES__</span></div>
</section>

<!-- PAGE 3: CONNECT + MODELS -->
<section class="page">
  <div class="kicker">Part 2</div>
  <h2>Connect a provider &amp; pick a model</h2>

  <h3><span class="step">1</span>Open the TUI in a project</h3>
  <pre><code>cd ~/my-project
opencode                    # full-screen terminal interface
opencode ~/code/other       # or pass a directory</code></pre>

  <h3><span class="step">2</span>Connect credentials</h3>
  <pre><code>/connect                    # inside the TUI: choose provider + sign in</code></pre>
  <p>OpenCode supports API keys, OAuth, provider auth commands, and environment variables. From the shell:</p>
  <pre><code>opencode auth login
opencode auth login anthropic --method key
opencode auth list</code></pre>
  <p class="muted">Credentials are stored in the server's SQLite database — manage them with <code>/connect</code> or <code>auth</code>, never by editing the database.</p>

  <h3><span class="step">3</span>List and select a model</h3>
  <pre><code>/models                     # pick for the current session
opencode models             # list every available model</code></pre>
  <p>Selectors use <code>provider/model</code> with an optional <code>#variant</code>, e.g. <code>opencode/big-pickle</code> or <code>opencode/seaglass-alpha-free#high</code>.</p>

  <h3><span class="step">4</span>Set a default (optional)</h3>
  <pre><code>~/.config/opencode/opencode.jsonc   # global
./opencode.jsonc or ./.opencode/opencode.jsonc   # project</code></pre>
  <pre><code>{
  "$schema": "https://opencode.ai/config.json",
  "model": "opencode/big-pickle"
}</code></pre>

  <h3>Local models on the Pi</h3>
  <p>OpenCode auto-discovers servers at their defaults — Ollama <code>:11434</code>, LM Studio <code>:1234</code>, vLLM <code>:8000</code>:</p>
  <pre><code>ollama/gemma3:4b
lmstudio/google/gemma-4-26b-a4b
vllm/Qwen/Qwen3-Coder-30B-A3B-Instruct</code></pre>
  <p class="muted">Use small or quantized models for a Raspberry Pi. Cloud models work without local hardware.</p>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>3 / __PAGES__</span></div>
</section>

<!-- PAGE 4: HOW TO USE -->
<section class="page">
  <div class="kicker">Part 3</div>
  <h2>How to use it</h2>

  <div class="grid">
    <div class="card">
      <h3>Interactive</h3>
      <ul>
        <li><code>opencode</code> — full TUI</li>
        <li><code>opencode mini</code> — minimal interface</li>
        <li><code>opencode -c</code> — continue last session</li>
        <li><code>opencode --session ID</code> — continue a session</li>
      </ul>
    </div>
    <div class="card">
      <h3>One-shot / scripts</h3>
      <ul>
        <li><code>opencode run "Explain this repo"</code></li>
        <li><code>opencode run --model ID "…"</code></li>
        <li><code>opencode run --format json "…"</code></li>
        <li><code>opencode run --file path "Review this"</code></li>
      </ul>
    </div>
  </div>

  <h3>Commands worth knowing</h3>
  <table>
    <tr><th>Command</th><th>Use</th></tr>
    <tr><td><code>/models</code></td><td>Switch model in the current session</td></tr>
    <tr><td><code>/connect</code></td><td>Add or switch provider accounts</td></tr>
    <tr><td><code>opencode session list</code></td><td>List sessions; <code>session export ID</code> to save one</td></tr>
    <tr><td><code>opencode stats --models --cost</code></td><td>Usage, token and cost breakdown</td></tr>
    <tr><td><code>opencode mcp add name --url …</code></td><td>Connect an MCP server</td></tr>
    <tr><td><code>opencode plugin add name</code></td><td>Install a plugin</td></tr>
    <tr><td><code>opencode reload</code></td><td>Reload config without restarting</td></tr>
    <tr><td><code>opencode pair</code></td><td>One-time link to the web app</td></tr>
  </table>

  <h3>Background service &amp; API</h3>
  <p>One shared local service owns sessions, config, and tools. All clients connect to it.</p>
  <pre><code>opencode service status
opencode service restart
opencode api get /api/info
opencode --standalone        # private server, no shared service</code></pre>

  <h3>Troubleshooting</h3>
  <pre><code>opencode service status && opencode api get /api/info
~/.local/share/opencode/log/opencode.log
OPENCODE_LOG_LEVEL=DEBUG opencode</code></pre>
  <p class="muted">Config changes apply live — no restart needed. Use <code>/reload</code> to force a full reload.</p>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>4 / __PAGES__</span></div>
</section>

<!-- PAGE 5: MODELS -->
<section class="page">
  <div class="kicker">Part 4</div>
  <h2>Available AI models (this machine)</h2>
  <p class="muted">Live from <code>opencode api get /api/model</code> and <code>/api/session</code>. Token counts are per-request capacity: <b>context</b> = prompt + history window; <b>max output</b> = largest reply. <b>Used</b> is lifetime input + output + reasoning across local sessions.</p>
  <div class="stats">
    <div class="stat"><div class="v">__TOTAL__</div><div class="k">Models</div></div>
    <div class="stat"><div class="v">__PROVIDERS__</div><div class="k">Providers</div></div>
    <div class="stat"><div class="v">__FREE__</div><div class="k">Free models</div></div>
    <div class="stat"><div class="v">__MAXCTX__</div><div class="k">Largest context</div></div>
    <div class="stat"><div class="v">__USEDTOK__</div><div class="k">Tokens used</div></div>
    <div class="stat"><div class="v">__SESSIONS__</div><div class="k">Sessions</div></div>
    <div class="stat"><div class="v">__USEDMODELS__</div><div class="k">Models used</div></div>
    <div class="stat"><div class="v">__CAPACITY__</div><div class="k">Total context</div></div>
  </div>
  <table>
    <tr><th>Model ID</th><th>Provider</th><th class="num">Context</th><th class="num">Max out</th><th class="num">Used</th><th class="num">$/1M in / out</th><th>Status</th></tr>
    __ROWS__
  </table>
  <div class="note warn">Free models are offered for a limited time and some providers may retain or use prompts for improvement — check the Console model page before sending confidential code. Billing quota is not exposed locally: <code>/api/experimental/usage/limits</code> returned no data because no Console workspace is signed in. <b>Used</b> excludes cached prompt reads (__CACHE__ this workspace); those are tracked separately in the dashboard for cost visibility.</div>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>5 / __PAGES__</span></div>
</section>

<!-- PAGE 6: JOB GUIDE -->
<section class="page">
  <div class="kicker">Part 5</div>
  <h2>Best model for the job</h2>
  <p class="muted">Auto-ranked from the live catalog using tool support, context, output limits, input modalities, cost, status, and model family. The dashboard recalculates this on every sync; click a card there to filter the model table to that pick.</p>
  <table>
    <tr><th>Job</th><th>Best pick</th><th>Why it fits</th><th>Runner-up</th></tr>
    __JOBS__
  </table>
  <div class="note">These are heuristics, not benchmark results. For code changes, long PDFs, or image-heavy work, start with the pick and compare the runner-up on a real task. Models marked <b>Free</b> have no input/output charge in this workspace.</div>

  <div class="grid">
    <div class="card">
      <h3>How picks are made</h3>
      <ul>
        <li>Only currently available models are ranked.</li>
        <li>Signals: tool support, context, output, input modalities, cost, status, and model family.</li>
        <li>Ties go to the newest release. Results refresh with every sync.</li>
      </ul>
    </div>
    <div class="card">
      <h3>Tune the ranking</h3>
      <ul>
        <li>In the live dashboard, click a job card to filter the table to that model.</li>
        <li>Edit the <code>JOBS</code> array in <code>template.html</code>, then run <code>./refresh.sh</code>.</li>
        <li>Full notes: <code>docs/CUSTOMIZATION.md</code>.</li>
      </ul>
    </div>
  </div>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>6 / __PAGES__</span></div>
</section>

<!-- PAGE 7: DASHBOARD -->
<section class="page">
  <div class="kicker">Part 6</div>
  <h2>Live model dashboard</h2>
  <p>A self-contained cockpit runs next to this guide. It shows every available model with its context and output limits, lifetime token usage, cost, capabilities, status, and a job-fit ranking.</p>

  <h3>What it shows</h3>
  <ul>
    <li><b>Speedometer gauges</b> — token burn in the center, models online on the left, prompt-cache hit rate on the right.</li>
    <li><b>Odometer strip</b> — total context capacity, sessions, used models, free models, and provider count.</li>
    <li><b>Best model for the job</b> — ten cards covering coding, long documents, reasoning, vision, PDFs, video/audio, fast free chat, tool calling, safety, and Arabic/multilingual work. Click a card to filter the table.</li>
    <li><b>Model table</b> — per-request context/output, lifetime usage, cached reads, cost, status, and capability tags.</li>
    <li><b>Sidebar</b> — usage leaders, token mix (input/output/reasoning), and provider footprint.</li>
  </ul>

  <h3>Open it</h3>
  <pre><code>http://192.168.0.8:8765/     # from another device on the LAN
http://127.0.0.1:8765/       # on this machine</code></pre>
  <p class="muted">Bound to <code>0.0.0.0:8765</code> — LAN only, no internet exposure (machine is behind NAT, no port-forward or tunnel). There is no authentication; use <code>--host 127.0.0.1</code> for local-only access.</p>

  <h3>Sync &amp; caching</h3>
  <ul>
    <li>The server re-queries <code>opencode api get /api/model</code> and <code>/api/session</code> every <b>300 seconds</b>.</li>
    <li>The browser polls <code>/api/models</code> every 5 minutes and updates in place; filters stay intact.</li>
    <li>Unchanged data returns <b>304 Not Modified</b>; <code>snapshot.json</code> is only rewritten when the data changes.</li>
    <li>Raw responses: <code>models.raw.json</code>, <code>sessions.raw.json</code> · snapshot: <code>snapshot.json</code> · page: <code>dashboard.html</code></li>
    <li>Logs and PID live in the OS temp dir under <code>opencode-dashboard/</code>.</li>
  </ul>

  <h3>Manage it</h3>
  <pre><code>cd ~/opencode-model-dashboard
./serve.sh start     # start detached (Linux/macOS/Debian)
./serve.sh status    # PID + health
./serve.sh restart
./serve.sh stop
./refresh.sh         # one-shot data refresh

serve.bat start      # Windows equivalent
refresh.bat</code></pre>
  <p class="muted">Runs on Linux, Debian/Ubuntu, macOS, and Windows with Python 3.8+; no third-party packages. Requires the <code>opencode</code> CLI on <code>PATH</code> and its local service running. Full docs: <b>github.com/kiranopatil/opencode-model-dashboard</b> (<code>docs/ARCHITECTURE.md</code>, <code>docs/API.md</code>, <code>docs/OPERATIONS.md</code>, <code>docs/CUSTOMIZATION.md</code>).</p>

  <h3>Endpoints</h3>
  <table>
    <tr><th>Path</th><th>Returns</th></tr>
    <tr><td><code>/</code></td><td>Dashboard HTML with embedded snapshot</td></tr>
    <tr><td><code>/api/models</code></td><td>Normalized snapshot JSON; supports ETag / 304</td></tr>
    <tr><td><code>/health</code></td><td>ok, generated timestamp, model count, usage, capacity</td></tr>
  </table>
  <div class="note">The table bar uses a logarithmic scale so 512-token and 1M-token models are both visible. Lifetime usage is aggregated from local sessions; cached prompt reads are tracked separately from fresh input.</div>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>7 / __PAGES__</span></div>
</section>

<!-- PAGE 8: DASHBOARD PREVIEW -->
<section class="page">
  <div class="kicker">Part 6 · preview</div>
  <h2>The cockpit at a glance</h2>
  <p class="muted">This is the live page: three speedometer gauges, an odometer strip, and job cards ranked from the current catalog. The table below the cards shows capacity, lifetime usage, cost, status, and capabilities.</p>
  <img src="docs/dashboard-cockpit-hero.png" alt="Dashboard cockpit with speedometer gauges and job cards"
       style="width:100%;border:1px solid #dfe5f1;border-radius:10px;margin:6px 0 4px">
  <p class="muted" style="font-size:8px">Live screenshot from this machine. Colors, values, and picks update every 5 minutes.</p>

  <div class="grid">
    <div class="card">
      <h3>Read the gauges</h3>
      <ul>
        <li><b>Models</b> — available out of all known models.</li>
        <li><b>Token burn</b> — lifetime input + output + reasoning.</li>
        <li><b>Prompt cache</b> — cached reads as a share of cached plus fresh input.</li>
      </ul>
    </div>
    <div class="card">
      <h3>Read the cards</h3>
      <ul>
        <li><b>Best</b> marks the top-ranked model for that job.</li>
        <li>Tags show context, tools, input modalities, and cost.</li>
        <li><b>Next</b> lists the runners-up; click a card to filter the table.</li>
      </ul>
    </div>
  </div>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>8 / __PAGES__</span></div>
</section>

<!-- PAGE 9: QUICK REF -->
<section class="page">
  <div class="kicker">Reference</div>
  <h2>Cheat sheet &amp; links</h2>
  <div class="grid">
    <div class="card">
      <h3>Everyday</h3>
      <pre><code>opencode
opencode run "task"
opencode mini
/models
/connect
opencode models</code></pre>
    </div>
    <div class="card">
      <h3>Maintenance</h3>
      <pre><code>opencode upgrade
opencode service status
opencode reload
opencode stats --cost
./serve.sh restart</code></pre>
    </div>
  </div>

  <h3>Configuration locations</h3>
  <table>
    <tr><th>File</th><th>Purpose</th></tr>
    <tr><td><code>~/.config/opencode/opencode.jsonc</code></td><td>Global config: model, providers, agents, plugins</td></tr>
    <tr><td><code>./opencode.jsonc</code></td><td>Project config (overrides global)</td></tr>
    <tr><td><code>./.opencode/opencode.jsonc</code></td><td>Project config — takes precedence over direct files</td></tr>
    <tr><td><code>~/.config/opencode/cli.json</code></td><td>CLI/TUI settings (terminal only)</td></tr>
  </table>

  <h3>Official documentation</h3>
  <table>
    <tr><th>Topic</th><th>URL</th></tr>
    <tr><td>Intro / install</td><td>https://opencode.ai/docs/</td></tr>
    <tr><td>Models &amp; local servers</td><td>https://opencode.ai/docs/models/</td></tr>
    <tr><td>CLI commands</td><td>https://opencode.ai/docs/cli/commands/</td></tr>
    <tr><td>Providers / auth</td><td>https://opencode.ai/docs/cli/providers/</td></tr>
    <tr><td>Config schema</td><td>https://opencode.ai/config.json</td></tr>
    <tr><td>Troubleshooting</td><td>https://opencode.ai/docs/troubleshooting/</td></tr>
  </table>

  <h3>Dashboard documentation</h3>
  <table>
    <tr><th>Topic</th><th>Where</th></tr>
    <tr><td>Overview &amp; quick start</td><td>github.com/kiranopatil/opencode-model-dashboard</td></tr>
    <tr><td>Architecture &amp; data flow</td><td><code>docs/ARCHITECTURE.md</code></td></tr>
    <tr><td>HTTP API &amp; snapshot schema</td><td><code>docs/API.md</code></td></tr>
    <tr><td>Install, ports, troubleshooting</td><td><code>docs/OPERATIONS.md</code></td></tr>
    <tr><td>Theme, sync, job scoring</td><td><code>docs/CUSTOMIZATION.md</code></td></tr>
    <tr><td>CI and local checks</td><td><code>docs/CI.md</code></td></tr>
  </table>
  <div class="note">Config changes apply live — OpenCode watches the files. No restart is needed after editing them. The dashboard itself is rebuilt with <code>./refresh.sh</code> after editing <code>template.html</code>.</div>
  <div class="footer"><span>OpenCode on Raspberry Pi</span><span>9 / __PAGES__</span></div>
</section>

</body>
</html>
"""


def mid(m):
    return re.sub(r"^[^/]+/", "", str(m["id"]))


def params(m):
    found = re.search(r"(\d+(?:\.\d+)?)b", mid(m), re.I)
    return float(found.group(1)) if found else 0.0


def has_input(m, kind):
    return kind in (m.get("input") or [])


def is_free(m):
    return m["costIn"] == 0 and m["costOut"] == 0


def why_tags(m, note):
    bits = [note]
    if m.get("context"):
        bits.append(f"{compact(m['context'])} context")
    if m.get("tools") and "tool" not in note.lower():
        bits.append("tools")
    mods = [
        x for x in (m.get("input") or [])
        if x != "text" and x.lower() not in note.lower()
    ]
    if mods:
        bits.append("/".join(mods))
    if is_free(m):
        bits.append("free")
    return ", ".join(bits[:4])


# Mirrors the scoring in template.html. Keep the two in sync when tuning picks.
JOB_DEFS = [
    ("Coding &amp; agents", "tools, edits, agents", None,
     lambda m: (32 if m.get("tools") else 0)
     + min(30, math.log10(m["context"] + 1) * 5)
     + min(18, math.log10(m["output"] + 1) * 4)
     + (26 if re.search(r"deepseek|qwen|gpt-oss|coder|code", mid(m), re.I) else 0)
     + min(6, params(m) / 20)
     + (6 if m.get("status") == "active" else 0)
     + (8 if is_free(m) else 0)),
    ("Long documents", "large context", None,
     lambda m: math.log10(m["context"] + 1) * 22
     + math.log10(m["output"] + 1) * 4
     + (4 if has_input(m, "pdf") else 0)
     + (4 if m.get("status") == "active" else 0)),
    ("Deep reasoning", "reasoning family", None,
     lambda m: min(34, math.log10(m["context"] + 1) * 6)
     + min(22, math.log10(m["output"] + 1) * 4)
     + (28 if re.search(r"deepseek|qwen|gpt-oss", mid(m), re.I) else 0)
     + min(8, params(m) / 20)
     + (4 if re.search("deepseek", mid(m), re.I) else 0)
     + (5 if m.get("status") == "active" else 0)),
    ("Vision &amp; screenshots", "image input", lambda m: has_input(m, "image"),
     lambda m: math.log10(m["context"] + 1) * 8
     + math.log10(m["output"] + 1) * 3
     + (30 if re.search(r"vl|vision", mid(m), re.I) else 0)
     + (18 if re.search(r"mimo|qwen", mid(m), re.I) else 0)
     + (12 if re.search(r"deepseek|hy4", mid(m), re.I) else 0)
     + (4 if m.get("status") == "active" else 0)),
    ("PDF extraction", "PDF input", lambda m: has_input(m, "pdf"),
     lambda m: math.log10(m["context"] + 1) * 24
     + math.log10(m["output"] + 1) * 3),
    ("Video &amp; audio", "video/audio input",
     lambda m: has_input(m, "video") or has_input(m, "audio"),
     lambda m: math.log10(m["context"] + 1) * 20
     + math.log10(m["output"] + 1) * 3
     + (4 if m.get("status") == "active" else 0)),
    ("Fast free chat", "low latency, zero cost", is_free,
     lambda m: 20
     + (40 if re.search(r"flash|lightning|hy4", mid(m), re.I) else 0)
     + (8 if m.get("status") == "active" else 0)
     + (4 if m.get("tools") else 0)
     - min(12, math.log10(m["context"] + 1) * 3)),
    ("Tool calling", "tool support", lambda m: m.get("tools"),
     lambda m: 30
     + min(26, math.log10(m["context"] + 1) * 5)
     + min(16, math.log10(m["output"] + 1) * 4)
     + (10 if re.search(r"deepseek|qwen|gpt-oss", mid(m), re.I) else 0)
     + min(6, params(m) / 20)
     + (6 if m.get("status") == "active" else 0)
     + (3 if is_free(m) else 0)),
    ("Safety guardrails", "prompt guard", lambda m: re.search("guard", mid(m), re.I),
     lambda m: 100 - min(40, m["context"] / 50)
     + (2 if "86m" in mid(m).lower() else 0)),
    ("Arabic &amp; multilingual", "Arabic-centric", lambda m: re.search(r"allam|qwen|gpt-oss", mid(m), re.I),
     lambda m: (60 if re.search("allam", mid(m), re.I) else 0)
     + (30 if re.search("qwen", mid(m), re.I) else 0)
     + math.log10(m["context"] + 1) * 4
     + (5 if m.get("status") == "active" else 0)),
]


def job_rows(models):
    out = []
    for title, note, filt, score in JOB_DEFS:
        pool = [m for m in models if not filt or filt(m)]
        if not pool:
            continue
        ranked = sorted(pool, key=lambda m: (-score(m), -(m.get("released") or 0)))
        top = ranked[0]
        runner = ranked[1] if len(ranked) > 1 else None
        out.append(
            "<tr>"
            f"<td><b>{title}</b></td>"
            f"<td><b>{e(top['name'])}</b><br><small>{e(top['id'])}</small></td>"
            f"<td>{e(why_tags(top, note))}</td>"
            f"<td>{e(runner['name']) if runner else '—'}</td>"
            "</tr>"
        )
    return "\n".join(out)


def main():
    all_models, source, snapshot = load_data()
    models = [m for m in all_models if m.get("available", True)]
    total = len(models)
    providers = len({m["provider"] for m in models})
    free = sum(1 for m in models if is_free(m))
    max_ctx = compact(max((m["context"] for m in models), default=0))
    usage = snapshot.get("usage") or {}
    used_total = usage.get("total") or sum(
        (m.get("usage") or {}).get("total", 0) for m in all_models
    )
    sessions = usage.get("sessions") or snapshot.get("sessionCount") or 0
    used_models = snapshot.get("usedModels") or sum(
        1 for m in all_models if (m.get("usage") or {}).get("total", 0)
    )
    capacity = snapshot.get("availableTokens") or sum(m["context"] for m in models)
    cache = usage.get("cacheRead") or 0

    def cost_cell(m):
        if is_free(m):
            return '<span class="badge free">Free</span>'
        return f'${m["costIn"]} / ${m["costOut"]}'

    def used_cell(m):
        u = m.get("usage") or {}
        total_used = u.get("total") or 0
        if not total_used:
            return '<span class="muted">—</span>'
        return f'{compact(total_used)} <small>({u.get("sessions", 0)} sess)</small>'

    rows = "\n".join(
        "<tr>"
        f'<td><code>{e(m["id"])}</code></td>'
        f'<td><span class="badge {e(m["provider"].lower())}">{e(m["provider"])}</span></td>'
        f'<td class="num">{m["context"]:,} <small>({compact(m["context"])})</small></td>'
        f'<td class="num">{m["output"]:,}</td>'
        f'<td class="num">{used_cell(m)}</td>'
        f'<td class="num">{cost_cell(m)}</td>'
        f'<td>{e(m.get("status", "active"))}</td>'
        "</tr>"
        for m in sorted(models, key=lambda x: (x["provider"], -x["context"]))
    )

    version = "v2"
    try:
        raw_version = subprocess.run(
            opencode_argv("--version"),
            capture_output=True,
            text=True,
            encoding=ENCODING,
            check=True,
            timeout=15,
        ).stdout.strip()
        if raw_version.startswith("opencode "):
            raw_version = raw_version[len("opencode "):]
        version = raw_version
    except subprocess.SubprocessError:
        pass

    replacements = {
        "__DATE__": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "__VERSION__": e(version),
        "__SOURCE__": e(source),
        "__TOTAL__": str(total),
        "__PROVIDERS__": str(providers),
        "__FREE__": str(free),
        "__MAXCTX__": e(max_ctx),
        "__USEDTOK__": e(compact(used_total)),
        "__SESSIONS__": f"{sessions:,}",
        "__USEDMODELS__": str(used_models),
        "__CAPACITY__": e(compact(capacity)),
        "__CACHE__": e(compact(cache)),
        "__ROWS__": rows,
        "__JOBS__": job_rows(models),
        "__PAGES__": "9",
    }
    doc = TEMPLATE
    for key, value in replacements.items():
        doc = doc.replace(key, value)
    HTML_OUT.write_text(doc, encoding="utf-8")

    browser = find_browser()
    if not browser:
        raise SystemExit(
            "No Chromium, Chrome, or Edge found; HTML source was written but PDF was not "
            "generated. Install one or set CHROME_PATH to the browser executable."
        )

    subprocess.run(
        [browser, "--headless", "--no-sandbox", "--disable-gpu",
         "--disable-dev-shm-usage", "--no-pdf-header-footer",
         f"--print-to-pdf={PDF_OUT}", HTML_OUT.as_uri()],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=120,
    )
    print(f"Wrote {HTML_OUT} and {PDF_OUT} ({PDF_OUT.stat().st_size:,} bytes, {total} models)")


if __name__ == "__main__":
    main()
