# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Six switchable dashboard skins (`cockpit`, `aurora`, `ember`, `forest`,
  `orchid`, `daylight`) with a top-bar picker, `?skin=` deep links, and
  per-browser persistence.
- Five independent gauge layouts (`cockpit` dials, `meters`, `rings`, `terminal`,
  `compact`) with their own picker, `?layout=` deep links, and per-browser
  persistence; skins and layouts combine freely.
- Demo mode: `python3 run.py demo` serves the checked-in `demo/snapshot.json` on
  port 8766 without the OpenCode CLI, sync loop, or writable runtime files.
- Unit tests for snapshot normalization, usage aggregation, content signatures,
  job filters/ranking, and template/job-category parity (`make test`).
- Animated cockpit GIF and license/Python/local-first badges in the README.
- A ready-to-use GitHub Actions workflow in `docs/ci.yml`; copy it to
  `.github/workflows/ci.yml` after granting the `workflow` token scope.
- `make guide` / `guide.bat` and cross-platform browser discovery for PDF guide
  generation (Chromium, Chrome, or Edge on Linux, macOS, and Windows).

### Changed

- Refreshed the PDF guide (now 9 pages) with the cockpit preview, a
  best-model-for-the-job table, lifetime usage stats, cross-platform commands,
  and links to the dashboard documentation.
- Replaced the README screenshots with current cockpit captures and fixed the
  model table so all columns fit beside the sidebar.

## [0.2.0] - 2026-12-08

### Added

- Cockpit dashboard layout with speedometer-style token-burn gauge, models-online
  and prompt-cache dials, and an odometer strip.
- Per-model lifetime token usage aggregated from OpenCode sessions, including
  input, output, reasoning, cached reads, cost, and session counts.
- "Best model for the job" cards for coding, long documents, reasoning, vision,
  PDFs, video/audio, fast free chat, tool calling, safety guardrails, and
  Arabic/multilingual workloads. Click a card to filter the model table.
- Retired models remain listed with their historical usage.
- Usage leaders, token-mix split, and provider-footprint sidebar.
- Cross-platform `run.py` manager and Windows `serve.bat`/`refresh.bat` wrappers.
- Explicit UTF-8 file handling and Windows-safe OpenCode CLI resolution.
- MIT license, security policy, contributing guide, architecture/API/operations/
  customization docs, `.gitattributes`, `.editorconfig`, `Makefile`, and CI checks.

### Changed

- Sync interval is now 5 minutes (was 2 minutes) for both server and page.
- Dashboard source moved to `template.html`; `dashboard.html` is generated.
- README rewritten with platform, security, configuration, and documentation
  sections.

## [0.1.0] - 2026-11-29

### Added

- Initial live model dashboard for OpenCode: model catalog, context/output limits,
  cost, capabilities, filtering, sorting, and standalone `dashboard.html`.
- Background server with ETag/`304` support, `/health`, and `/api/models`.
- Raspberry Pi PDF guide and screenshots.
