# Customization

Everything visible is in `template.html`. After any edit, rebuild:

```sh
./refresh.sh        # Linux/macOS
refresh.bat         # Windows
```

`dashboard.html` is generated — do not edit it directly.

## Skins

The dashboard ships six skins: `cockpit`, `aurora`, `ember`, `forest`, `orchid`,
and `daylight`. Users pick one from the top bar; the choice is saved in
`localStorage` and can be deep-linked with `?skin=aurora`.

Each skin is a block of CSS custom properties in `template.html`:

```css
html[data-skin="aurora"]{
  --bg:#04060f; --bg-top:#070c1a;
  --amber:#63d8ff; --amber-rgb:99,216,255;
  /* …the rest of the token set… */
}
```

The default (`cockpit`) lives in `:root`. A skin only overrides tokens; component
rules never contain literal accent colours, so a new palette automatically reaches
the gauges, table, job cards, and sidebar. The main roles:

| Token | Role |
|---|---|
| `--amber`, `--amber-rgb` | primary accent (gauges, chips, highlights) |
| `--cyan`, `--cyan-rgb` | secondary accent (capacity bars, models gauge) |
| `--green`, `--red` | healthy / offline |
| `--bg`, `--bg-top`, `--surface`, `--panel` | page and card surfaces |
| `--text`, `--muted`, `--faint` | text hierarchy |
| `--line`, `--track`, `--white-rgb` | borders, rails, subtle overlays |
| `--cluster-*`, `--wash-*`, `--grid`, `--hair` | cockpit glow and texture |
| `--gauge-track`, `--gauge-hub`, `--tick-*`, `--gauge-unit` | SVG gauge chrome |

To add a skin:

1. Copy an existing `html[data-skin="…"]{…}` block and give it a new name.
2. Add a matching `<option>` to the `#skin` select in the top bar.
3. Add the name to `SKINS` in the page script (used for validation and persistence).
4. Run `make test` — `tests/test_skins.py` checks that every skin defines the full
   token set and that component CSS contains no hard-coded accent colours.
5. Rebuild with `./refresh.sh` or `refresh.bat`.

`daylight` also sets `color-scheme: light` so native selects and scrollbars match.

## Layouts

Skins change colour; layouts change how the cluster is drawn. Five layouts ship:
`cockpit` (analog dials, default), `meters`, `rings`, `terminal`, and `compact`.
The picker stores the choice under `opencode-dashboard.layout`, and
`?layout=<name>` deep-links it. Skin and layout combine freely.

`buildCluster()` picks a renderer from `document.documentElement.dataset.layout`:

| Layout | Renderer | Look |
|---|---|---|
| `cockpit` | `gauge(...)` | Circular speedometer dials |
| `meters` | `meterCard()` | Value plus horizontal progress bar |
| `rings` | `ringCard()` | Donut progress ring |
| `compact` | `statCard()` | Large number with a caption |
| `terminal` | `blockBar()` | Monospace status lines with `█░` bars |

The `#gauges` element gets a matching `layout-*` class, which is where each
variant's CSS lives in `template.html`. The terminal layout also hides the
odometer strip with `html[data-layout="terminal"] .odometer{display:none}`.

To add a layout:

1. Add an `<option>` to the `#layout` select in the top bar.
2. Add the name to `LAYOUTS` in the page script (used for validation and
   persistence).
3. Add a renderer helper near `meterCard()` and a branch in `buildCluster()`.
4. Style the variant under `.gauges.layout-<name>` (and any
   `html[data-layout="<name>"]` overrides).
5. Run `make test`; `tests/test_skins.py` checks the picker, persistence, and
   that every renderer is present. Rebuild with `./refresh.sh`.

Layout switching calls `repaint()`, which rebuilds the cluster, sidebar, and job
cards so token-derived colours update on the same frame.

### Gauge scale

The center gauge scales its maximum with `niceMax()` so the needle stays sensible as
usage grows. To pin a fixed scale, replace the `niceMax(...)` call in
`buildCluster()` with a literal number.

## Sync cadence

| Knob | Where | Default |
|---|---|---|
| Server refresh | `--interval` flag / `DEFAULT_INTERVAL` in `run.py` | `300` seconds |
| Browser poll | `SYNC_MS` in `template.html` | `300000` ms |
| Version cache | `build.py` (one hour) | `3600` seconds |

```sh
python3 run.py start --interval 60
```

Changing the server interval does not change the page poll, and vice versa. Rebuild
after editing `SYNC_MS`.

## Copy and layout

- Header text is in the `.topbar` section.
- Panel titles are plain `<h3>` text.
- The table columns are generated in `render()`: adjust the header row and the row
  template together.
- The sidebar cards (`buildSide()`) render usage leaders, token mix, and the provider
  donut.

## Job recommendations

The "Best model for the job" cards come from the `JOBS` array:

```js
{
  id: 'coding',
  icon: '⌘',
  title: 'Coding & agents',
  color: 'var(--amber)',
  filter: m => m.tools,                  // optional: candidate pool
  score: m => (m.tools ? 32 : 0)
           + Math.min(30, Math.log10(m.context + 1) * 5)
           + (/deepseek|qwen|gpt-oss/i.test(mid(m)) ? 26 : 0),
}
```

Rules:

- `score(m)` returns a number; higher wins. Only `m.available` models are ranked.
- `filter(m)` restricts candidates. Omit it to consider all available models.
- Use `mid(m)` (provider stripped) for name matching. Matching on `m.id` is a bug:
  the `opencode/` prefix contains `code`.
- Tie-break is newest `released` first.
- Cards show the top pick plus up to two alternates.

### Adding a job

```js
{
  id: 'translation',
  icon: '⇄',
  title: 'Translation',
  color: 'var(--cyan)',
  filter: m => hasIn(m, 'text'),
  score: m => Math.log10(m.context + 1) * 10
           + (/qwen|allam|gpt-oss/i.test(mid(m)) ? 20 : 0),
}
```

No other wiring is needed: `buildJobs()` iterates `JOBS`, renders the cards, and
attaches click-to-filter through event delegation on `#jobs`.

The PDF guide keeps a Python mirror of this scoring in `make_pdf.py` (`JOB_DEFS`).
When you add or retune a job, update both lists and run `make test`; the tests
compare the category titles and order and exercise the ranking filters.

### Filtering the table from a card

Clicking a job card sets the search box to the winning model's ID and re-renders.
To change that behavior, edit the `#jobs` click listener.

### Shared helpers

| Helper | Purpose |
|---|---|
| `mid(m)` | Model ID without the `provider/` prefix |
| `params(m)` | Parameter count parsed from the name (`120b` → `120`) |
| `hasIn(m, 'image')` | Input-modality test |
| `whyTags(m)` | Fit tags shown on cards (context, tools, modalities, cost) |
| `compact(n)` | Human-readable number (`1.2M`, `200K`) |
| `esc(s)` | HTML escaping for injected strings |

## Adding a column or metric

1. Add the field to `normalize()` in `build.py`.
2. Add it to the usage/model record.
3. Update the header row and row template in `render()`.
4. Run `./refresh.sh` and `make check`.
5. Document the field in `docs/API.md`.

Keep the embedded JSON escaping intact: `render_html()` already escapes `</` and
`<!--`, so `esc()` on user-visible strings is the remaining requirement.

## Model status and availability

- `available` is `false` for models used in past sessions but absent from the live
  catalog. They stay in the table, greyed out, so historical usage is not lost.
- `status` comes from OpenCode (`active`, `beta`, `unavailable`) and is shown as a
  pill.
- To hide unavailable models entirely, filter them out in `render()` — note that this
  also hides their usage.

## Data source and normalization

`build.py` maps OpenCode's raw payload:

| Snapshot field | Source |
|---|---|
| `context` | `limit.context` |
| `output` | `limit.output` |
| `input` / `outputTypes` | `modalities.*` |
| `tools` / `reasoning` | model capability flags |
| `costIn` / `costOut` / `cacheRead` | `cost.*` |
| `usage.*` | summed from `/api/session` `tokens.*` |

If OpenCode changes its schema, update `normalize()` and re-check `docs/API.md`.

## Running without OpenCode

If the CLI is unavailable, `build.py` falls back to `models.raw.json`. You can craft
that file by hand for a demo; the rest of the pipeline works unchanged. Session
usage falls back to empty when `sessions.raw.json` is missing.

## Verifying changes

```sh
make check          # compile + template/JSON/id checks
./refresh.sh
python3 run.py restart
curl -s http://127.0.0.1:8765/health
```

`make check` also runs in CI on push and pull request.
