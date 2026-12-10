# Continuous integration

`make check` (and `python3 scripts/check.py`) runs the full local check suite:

- runs the unit tests in `tests/` (`python3 -m unittest discover`)
- byte-compiles every Python file
- verifies `template.html` has its `__DATA__` placeholder and required snippets
- parses the embedded JSON in `dashboard.html`
- checks required DOM IDs, duplicate IDs, and unresolved `getElementById` targets
- validates the checked-in `demo/snapshot.json`
- confirms `sessions.raw.json` is gitignored and not tracked
- validates launcher scripts

The project has no third-party dependencies, so CI needs only Python.

## GitHub Actions

A ready-to-use copy is in `docs/ci.yml`. Copy it to `.github/workflows/ci.yml`
(through the GitHub web UI or after refreshing scope) to enable the GitHub Actions
badge. The README currently uses a `make check` badge; swap it for the Actions
badge after the workflow is active. Changes to a workflow file must be pushed with
a token that has the **`workflow`** scope; a plain `repo`-scoped OAuth token is
rejected with:

```
refusing to allow an OAuth App to create or update workflow
.github/workflows/ci.yml without `workflow` scope
```

Authenticate with the extra scope first:

```sh
gh auth refresh -h github.com -s workflow
```

Or add the file through the GitHub web UI (**Add file → Create new file**).

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  check:
    name: Python ${{ matrix.python }} on ${{ matrix.os }}
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        python: ["3.12"]
        include:
          - os: ubuntu-latest
            python: "3.8"
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}

      - name: Unit tests
        run: python -m unittest discover -s tests -t . -v

      - name: Byte-compile
        run: python -m py_compile build.py serve.py run.py make_pdf.py

      - name: Repository checks
        run: python scripts/check.py

      - name: Validate launchers (POSIX)
        if: runner.os != 'Windows'
        run: |
          bash -n serve.sh
          bash -n refresh.sh
          test -x serve.sh && test -x refresh.sh

      - name: Validate launchers (Windows)
        if: runner.os == 'Windows'
        shell: cmd
        run: |
          findstr /C:"run.py" serve.bat
          findstr /C:"build.py" refresh.bat
```

## Other CI systems

Run the same commands on any runner with Python 3.8+:

```sh
python3 -m unittest discover -s tests -t . -v
python3 -m py_compile build.py serve.py run.py make_pdf.py
python3 scripts/check.py
```

No OpenCode CLI is required for these checks — they validate the template, the
generated page, demo data, ranking logic, and repository hygiene, not live data.
