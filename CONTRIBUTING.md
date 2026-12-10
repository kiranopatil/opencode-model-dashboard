# Contributing

Thanks for improving the OpenCode Model Dashboard. This project is intentionally
small: standard-library Python plus a single HTML template.

## Ground rules

- Edit `template.html`, **not** `dashboard.html` (generated).
- Never commit `sessions.raw.json`, `__pycache__/`, or other runtime/secret files.
- Keep the app dependency-free unless there is a strong reason.
- Preserve cross-platform behavior (Linux, macOS, Windows).

## Requirements

- Python 3.8+
- the `opencode` CLI on `PATH` and its local service running (for live data)
- no `pip install` step

## Local workflow

```sh
git clone https://github.com/kiranopatil/opencode-model-dashboard.git
cd opencode-model-dashboard

make check       # byte-compile Python + template/data wiring checks
make refresh     # rebuild dashboard.html from live OpenCode data
make guide       # regenerate the PDF guide (needs Chrome/Chromium/Edge)
make start       # start the server, then open http://127.0.0.1:8765/
make status
make stop
```

Windows equivalents: `refresh.bat`, `guide.bat`, `serve.bat start|status|stop`,
or `py run.py <action>`.

## What to edit

| Change | File |
|---|---|
| Layout, CSS, gauges, job cards, client JS | `template.html` |
| Data fetching, normalization, usage aggregation | `build.py` |
| HTTP endpoints, sync loop, caching | `serve.py` |
| Process management / CLI flags | `run.py` |
| Launchers | `serve.sh`, `refresh.sh`, `serve.bat`, `refresh.bat` |
| PDF guide content | `make_pdf.py` |
| Docs | `README.md`, `docs/` |

After editing `template.html`:

```sh
make refresh
make check
```

## Adding or tuning a job recommendation

Job cards live in the `JOBS` array in `template.html`.

```js
{
  id: 'coding',
  icon: '⌘',
  title: 'Coding & agents',
  color: 'var(--amber)',
  filter: m => m.tools,                 // optional candidate filter
  score: m => (m.tools ? 32 : 0)
           + Math.min(30, Math.log10(m.context + 1) * 5)
           + (/deepseek|qwen|gpt-oss/i.test(mid(m)) ? 26 : 0),
}
```

Guidelines:

- `score(m)` returns a number; higher is better. Only available models are ranked.
- `filter(m)` narrows the candidate pool (for example `hasIn(m, 'image')`).
- Use `mid(m)` for model-name matching, never `m.id` — the ID starts with the
  provider, so `"opencode"` would match `"code"`.
- `whyTags(m)` builds the fit tags shown on the card; job-specific tags can be
  added by defining a `why` function.
- Aim for stable, explainable picks; avoid hardcoding a single model unless the job
  is definitionally tied to it (for example prompt-guard models).

## Data and generated files

- `models.raw.json` — last `/api/model` response (tracked).
- `sessions.raw.json` — last `/api/session` response; contains local metadata and is
  **gitignored**.
- `snapshot.json` — normalized snapshot; the server only rewrites it when the data
  changes.
- `dashboard.html` — generated page; standalone `file://` viewing still works.

If a change alters the normalized schema, update:

1. `build.normalize()` in `build.py`
2. `template.html` rendering
3. `docs/API.md` and `docs/ARCHITECTURE.md`
4. `make check` / CI expectations

## Checks

`make check` runs:

- `make test` (unit tests for normalization, usage totals, signatures, and job
  ranking)
- `python3 -m py_compile` on all Python files
- template placeholder and DOM-id sanity checks
- embedded JSON parsing for `dashboard.html` when present
- a demo snapshot sanity check
- repository hygiene checks

The same checks run in CI. See [docs/CI.md](docs/CI.md) for the GitHub Actions
workflow and the required `workflow` token scope. You can also run the tests alone
with `make test`.

## Style

- Python: 4-space indent, standard library only, type-free but readable.
- JS/CSS/HTML: 2-space indent; no framework or build step.
- Keep user-facing text plain and concise.
- Preserve UTF-8 and LF line endings (`.gitattributes` enforces this; `.bat` files
  stay CRLF).

## Commits and pull requests

- Use short imperative commit subjects, e.g. `Add PDF extraction job card`.
- Keep generated-artifact churn separate from behavior changes when practical.
- Describe the user-visible change and how you verified it.
- Reference an issue if one exists.

## Publishing with GitHub CLI

If you need to authenticate for pushes:

```sh
gh auth login --web --hostname github.com --git-protocol https --scopes repo
gh auth setup-git
gh auth status
git push -u origin main
```

`gh` stores the credential in its own keychain/hosts file, not in this repo's
`.git/config`.

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE).
