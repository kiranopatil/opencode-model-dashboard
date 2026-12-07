#!/usr/bin/env python3
"""Build a self-contained HTML dashboard of OpenCode models and their token limits.

Data comes from the running OpenCode service: `opencode api get /api/model`.
Run `python3 build.py` (or `./refresh.sh`) to regenerate dashboard.html.
"""

import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "models.raw.json"
OUT = HERE / "dashboard.html"


def fetch_models():
    try:
        result = subprocess.run(
            ["opencode", "api", "get", "/api/model"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        data = json.loads(result.stdout)
        RAW.write_text(json.dumps(data, indent=2) + "\n")
        return data
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print(f"Could not fetch live data ({exc}); using {RAW.name}", file=sys.stderr)
        if not RAW.exists():
            raise
        return json.loads(RAW.read_text())


_version_cache = {"value": None, "at": 0.0}


def version(max_age=3600):
    """Return the OpenCode version, cached for an hour to avoid a subprocess per sync."""
    now = time.monotonic()
    cached = _version_cache["value"]
    if cached is not None and now - _version_cache["at"] < max_age:
        return cached
    try:
        value = subprocess.run(
            ["opencode", "--version"], capture_output=True, text=True, check=True, timeout=15
        ).stdout.strip()
    except subprocess.SubprocessError:
        value = cached or "unknown"
    _version_cache.update(value=value, at=now)
    return value


def normalize(payload):
    models = []
    for m in payload.get("data", []):
        limit = m.get("limit") or {}
        cost = (m.get("cost") or [{}])[0]
        caps = m.get("capabilities") or {}
        models.append(
            {
                "id": f"{m.get('providerID')}/{m.get('modelID')}",
                "provider": m.get("providerID", "unknown"),
                "name": m.get("name") or m.get("modelID"),
                "context": limit.get("context") or 0,
                "output": limit.get("output") or 0,
                "status": m.get("status", "active"),
                "enabled": bool(m.get("enabled", True)),
                "type": m.get("type", "chat"),
                "input": caps.get("input", []),
                "outputTypes": caps.get("output", []),
                "tools": bool(caps.get("tools", False)),
                "reasoning": bool(caps.get("reasoning", False)),
                "variants": [v.get("id") for v in (m.get("variants") or [])],
                "costIn": cost.get("input", 0) or 0,
                "costOut": cost.get("output", 0) or 0,
                "cacheRead": (cost.get("cache") or {}).get("read", 0) or 0,
                "released": (m.get("time") or {}).get("released", 0) or 0,
            }
        )
    models.sort(key=lambda x: (-x["context"], x["id"]))
    return {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "version": version(),
        "directory": payload.get("location", {}).get("directory", ""),
        "models": models,
    }


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OpenCode Model Dashboard</title>
<style>
  :root{
    --bg:#0b0e14; --panel:#121722; --panel2:#171d2b; --line:#263044;
    --text:#e8edf7; --muted:#8b98b0; --accent:#7c8cff; --accent2:#38d9c4;
    --warn:#f5b942; --pink:#e879b9; --radius:14px;
  }
  *{box-sizing:border-box}
  body{margin:0;background:radial-gradient(900px 500px at 10% -10%,#1b2440 0%,transparent 60%),var(--bg);color:var(--text);
       font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;padding:28px 24px 60px}
  .wrap{max-width:1220px;margin:0 auto}
  header{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-end;justify-content:space-between;margin-bottom:24px}
  h1{margin:0;font-size:28px;letter-spacing:-.6px}
  h1 span{background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
  .sub{color:var(--muted);margin-top:5px;font-size:13px}
  .meta{text-align:right;color:var(--muted);font-size:12px}
  .meta code{color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:2px 6px}
  .sync{display:inline-block;margin-top:6px;font-size:11px;color:var(--muted)}
  .sync.ok{color:var(--accent2)}
  .sync.bad{color:var(--warn)}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:18px}
  .card{background:linear-gradient(160deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:var(--radius);padding:16px}
  .card .k{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.08em}
  .card .v{font-size:26px;font-weight:650;margin-top:6px;letter-spacing:-.5px;font-variant-numeric:tabular-nums}
  .card .d{color:var(--muted);font-size:11px;margin-top:2px}
  .note{background:rgba(124,140,255,.08);border:1px solid rgba(124,140,255,.3);border-radius:12px;padding:11px 14px;color:#c6cee4;font-size:12px;margin-bottom:20px}
  .note b{color:var(--accent2)}
  .toolbar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:16px}
  input,select{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:9px 12px;font:inherit;outline:none}
  input:focus,select:focus{border-color:var(--accent)}
  input[type=search]{min-width:260px;flex:1;max-width:380px}
  .chips{display:flex;gap:6px;flex-wrap:wrap}
  .chip{background:var(--panel);border:1px solid var(--line);color:var(--muted);border-radius:999px;padding:7px 13px;cursor:pointer;font-size:12px}
  .chip.on{background:rgba(124,140,255,.16);border-color:var(--accent);color:#dfe3ff}
  .count{margin-left:auto;color:var(--muted);font-size:12px}
  .panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);overflow:hidden}
  table{width:100%;border-collapse:collapse}
  th{text-align:left;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.07em;padding:12px 14px;border-bottom:1px solid var(--line);white-space:nowrap;background:rgba(255,255,255,.015)}
  td{padding:12px 14px;border-bottom:1px solid rgba(38,48,68,.6);vertical-align:middle}
  tr:last-child td{border-bottom:none}
  tbody tr:hover{background:rgba(124,140,255,.05)}
  .name{font-weight:600;font-size:13px}
  .id{font:11px ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted);display:flex;align-items:center;gap:6px;margin-top:3px}
  .copy{border:none;background:none;color:var(--muted);cursor:pointer;padding:0 3px;font-size:11px}
  .copy:hover{color:var(--accent2)}
  .badge{display:inline-block;font-size:10px;padding:3px 8px;border-radius:999px;border:1px solid var(--line);color:var(--muted);white-space:nowrap}
  .badge.provider-OpenCode{color:var(--accent);border-color:rgba(124,140,255,.45);background:rgba(124,140,255,.1)}
  .badge.provider-Groq{color:#f5a1a1;border-color:rgba(245,161,161,.35);background:rgba(245,161,161,.08)}
  .badge.active{color:var(--accent2);border-color:rgba(56,217,196,.35);background:rgba(56,217,196,.08)}
  .badge.beta{color:var(--warn);border-color:rgba(245,185,66,.35);background:rgba(245,185,66,.08)}
  .num{font-variant-numeric:tabular-nums;white-space:nowrap}
  .num .compact{color:var(--muted);font-size:11px;margin-left:5px}
  .bar{height:7px;border-radius:99px;background:#20283a;overflow:hidden;min-width:110px}
  .bar > i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,var(--accent),var(--accent2))}
  .caps{color:var(--muted);font-size:11px;white-space:nowrap}
  .caps span{color:#b9c4d9}
  .empty{padding:40px;text-align:center;color:var(--muted)}
  footer{color:var(--muted);font-size:11px;margin-top:16px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
  @media(max-width:820px){th:nth-child(5),td:nth-child(5),th:nth-child(7),td:nth-child(7){display:none}body{padding:18px 12px}h1{font-size:23px}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1><span>OpenCode</span> Model Dashboard</h1>
      <div class="sub">Models available in this workspace and the tokens each can use per request</div>
    </div>
    <div class="meta">OpenCode <code id="version"></code><br>Generated <code id="generated"></code><br>Workspace <code id="directory"></code><br><span class="sync" id="syncState">● File mode</span></div>
  </header>

  <div class="cards" id="cards"></div>
  <div class="note">💡 <b>Token availability</b> = per-request limits reported by OpenCode: <b>context</b> is the total prompt + history window, <b>max output</b> is the largest reply it can generate. These are capacity limits, not remaining billing quota. <code>/api/experimental/usage/limits</code> returned no data (not signed in to an OpenCode Console workspace).</div>

  <div class="toolbar">
    <input id="search" type="search" placeholder="Search models, IDs, providers…" autocomplete="off">
    <div class="chips" id="providers"></div>
    <select id="sort">
      <option value="context-desc">Sort: context window (largest)</option>
      <option value="context-asc">Sort: context window (smallest)</option>
      <option value="output-desc">Sort: max output (largest)</option>
      <option value="name-asc">Sort: name (A–Z)</option>
      <option value="provider">Sort: provider</option>
      <option value="cost">Sort: cheapest input first</option>
    </select>
    <div class="count" id="count"></div>
  </div>

  <div class="panel">
    <table>
      <thead><tr>
        <th>Model</th><th>Provider</th><th>Context tokens</th><th>Max output tokens</th>
        <th>Context window</th><th>Status</th><th>Cost / 1M tokens</th><th>Capabilities</th>
      </tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>
  <footer><span>Source: <code>opencode api get /api/model</code> · live sync every 2 minutes via <code>./serve.sh</code></span><span id="footerCount"></span></footer>
</div>

<script id="data" type="application/json">__DATA__</script>
<script>
let data = JSON.parse(document.getElementById('data').textContent);
let models = data.models;
const SYNC_MS = 120000; // 2 minutes
const numFmt = new Intl.NumberFormat('en-US');
const fmt = n => numFmt.format(n);
const compact = n => n >= 1e6 ? (n/1e6).toFixed(n % 1e6 === 0 ? 0 : 2) + 'M'
                    : n >= 1e3 ? Math.round(n/1e3) + 'K' : String(n);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function median(a){ const s=[...a].sort((x,y)=>x-y), m=s.length>>1; return s.length%2?s[m]:Math.round((s[m-1]+s[m])/2); }
let maxCtx = 1, minCtx = 1, logSpan = 1;
function recalcScale(){
  let max = 0, min = Infinity;
  for (const m of models){
    if (m.context > max) max = m.context;
    if (m.context > 0 && m.context < min) min = m.context;
  }
  maxCtx = max || 1;
  minCtx = min === Infinity ? 1 : min;
  logSpan = Math.log10(maxCtx) - Math.log10(minCtx) || 1;
}
const barWidth = n => n ? Math.max(5, 5 + 95 * (Math.log10(n) - Math.log10(minCtx)) / logSpan) : 0;

// Precompute the lowercase haystack once per model instead of on every keystroke.
function prepare(list){
  for (const m of list){
    m.searchText = [m.name, m.id, m.provider, m.status, ...m.input].join(' ').toLowerCase();
  }
}

function stamp(){
  document.getElementById('version').textContent = data.version;
  document.getElementById('generated').textContent = data.generated.replace('T',' ').replace('+00:00',' UTC');
  document.getElementById('directory').textContent = data.directory || 'default';
}

let activeProvider = 'all';
const chips = document.getElementById('providers');
let providerKey = '';
function buildChips(){
  const providers = [...new Set(models.map(m => m.provider))];
  if (!providers.includes(activeProvider)) activeProvider = 'all';
  const key = activeProvider + '|' + providers.join('|');
  if (key === providerKey) return providers.length;
  providerKey = key;
  chips.innerHTML = '';
  ['all', ...providers].forEach(p => {
    const b = document.createElement('button');
    b.className = 'chip' + (p === activeProvider ? ' on' : '');
    b.textContent = p === 'all' ? 'All providers' : p;
    b.onclick = () => { activeProvider = p; [...chips.children].forEach(c => c.classList.toggle('on', c === b)); render(); };
    chips.appendChild(b);
  });
  return providers.length;
}
let cardsKey = '';
function buildCards(providerCount){
  const freeCount = models.filter(m => m.costIn === 0 && m.costOut === 0).length;
  const totalCtx = models.reduce((s,m) => s + m.context, 0);
  const medCtx = median(models.map(m=>m.context));
  const key = [models.length, providerCount, maxCtx, freeCount, totalCtx, medCtx].join('|');
  if (key === cardsKey) return;
  cardsKey = key;
  document.getElementById('cards').innerHTML = [
    ['Models available', fmt(models.length), `${providerCount} providers · ${models.filter(m=>m.enabled).length} enabled`],
    ['Largest context window', fmt(maxCtx), 'tokens in a single request'],
    ['Free models', fmt(freeCount), 'no input or output charge'],
    ['Combined context', compact(totalCtx), 'sum of all model windows'],
    ['Median context', fmt(medCtx), 'tokens'],
  ].map(([k,v,d]) => `<div class="card"><div class="k">${esc(k)}</div><div class="v">${esc(v)}</div><div class="d">${esc(d)}</div></div>`).join('');
}

const searchEl = document.getElementById('search'), sortEl = document.getElementById('sort');
let searchTimer;
searchEl.oninput = () => { clearTimeout(searchTimer); searchTimer = setTimeout(render, 150); };
sortEl.onchange = render;

const tbody = document.getElementById('rows');
tbody.addEventListener('click', async e => {
  const b = e.target.closest('.copy');
  if (!b) return;
  try { await navigator.clipboard.writeText(b.dataset.id); b.textContent='✓'; setTimeout(()=>b.textContent='⧉',1000); }
  catch(err){ b.textContent='⚠'; }
});

function render(){
  const q = searchEl.value.trim().toLowerCase();
  const sort = sortEl.value;
  let list = models.filter(m =>
    (activeProvider === 'all' || m.provider === activeProvider) &&
    (!q || (m.searchText || '').includes(q))
  );
  const cmp = {
    'context-desc': (a,b) => b.context - a.context,
    'context-asc': (a,b) => a.context - b.context,
    'output-desc': (a,b) => b.output - a.output,
    'name-asc': (a,b) => a.name.localeCompare(b.name),
    'provider': (a,b) => a.provider.localeCompare(b.provider) || b.context - a.context,
    'cost': (a,b) => a.costIn - b.costIn || b.context - a.context,
  }[sort];
  list.sort(cmp);
  document.getElementById('count').textContent = `${list.length} of ${models.length} models`;
  document.getElementById('footerCount').textContent = `${list.length} shown`;
  if (!list.length){ tbody.innerHTML = '<tr><td colspan="8" class="empty">No models match this filter.</td></tr>'; return; }
  tbody.innerHTML = list.map(m => {
    const cost = (m.costIn === 0 && m.costOut === 0) ? 'Free' : `$${m.costIn} in / $${m.costOut} out`;
    const caps = [m.tools ? 'tools' : '', m.reasoning ? 'reasoning' : '', ...m.input].filter(Boolean);
    return `<tr>
      <td><div class="name">${esc(m.name)}</div><div class="id">${esc(m.id)} <button class="copy" title="Copy model ID" data-id="${esc(m.id)}">⧉</button></div></td>
      <td><span class="badge provider-${esc(m.provider)}">${esc(m.provider)}</span></td>
      <td class="num">${fmt(m.context)} <span class="compact">${compact(m.context)}</span></td>
      <td class="num">${fmt(m.output)} <span class="compact">${compact(m.output)}</span></td>
      <td><div class="bar" title="${fmt(m.context)} tokens (log scale)"><i style="width:${barWidth(m.context).toFixed(1)}%"></i></div></td>
      <td><span class="badge ${esc(m.status)}">${esc(m.status)}</span>${m.enabled ? '' : ' <span class="badge">off</span>'}</td>
      <td class="num" style="font-size:12px">${esc(cost)}</td>
      <td class="caps">${caps.length ? `<span>${esc(caps.join(' · '))}</span>` : '—'}${m.variants.length ? ` <span class="badge">${m.variants.length} variants</span>` : ''}</td>
    </tr>`;
  }).join('');
}

let etag = null;
let lastSig = modelSignature(data);
function modelSignature(d){
  return d.version + '|' + d.directory + '|' + d.models.map(m =>
    [m.id, m.context, m.output, m.status, m.enabled ? 1 : 0, m.costIn, m.costOut,
     m.tools ? 1 : 0, m.reasoning ? 1 : 0, m.input.join('+')].join(':')
  ).join(',');
}
function markSynced(state){
  state.textContent = '● Live · synced ' + new Date().toLocaleTimeString();
  state.className = 'sync ok';
}

async function sync(){
  const state = document.getElementById('syncState');
  try{
    const res = await fetch('/api/models', {
      cache:'no-store',
      headers: etag ? {'If-None-Match': etag} : {},
    });
    if (res.status === 304){ markSynced(state); return; }
    if(!res.ok) throw new Error('HTTP ' + res.status);
    etag = res.headers.get('ETag') || etag;
    const fresh = await res.json();
    if(!Array.isArray(fresh.models)) throw new Error('bad payload');
    const sig = modelSignature(fresh);
    if (sig === lastSig){ data.generated = fresh.generated; stamp(); markSynced(state); return; }
    lastSig = sig;
    data = fresh;
    models = fresh.models;
    prepare(models);
    recalcScale(); stamp(); buildCards(buildChips()); render();
    markSynced(state);
  }catch(e){
    state.textContent = '● Offline · showing cached data';
    state.className = 'sync bad';
  }
}

prepare(models);
recalcScale();
stamp();
buildCards(buildChips());
render();
if(/^https?:$/.test(location.protocol)){
  sync();
  setInterval(sync, SYNC_MS);
}
</script>
</body>
</html>
"""


def content_signature(info):
    """Hash of the payload that ignores the volatile `generated` timestamp."""
    core = {k: v for k, v in info.items() if k != "generated"}
    payload = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def render_html(info):
    safe_json = (
        json.dumps(info, separators=(",", ":"), ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
    )
    return HTML.replace("__DATA__", safe_json)


def main():
    payload = fetch_models()
    info = normalize(payload)
    OUT.write_text(render_html(info))
    print(f"Wrote {OUT} with {len(info['models'])} models from {info['version']}")


if __name__ == "__main__":
    main()
