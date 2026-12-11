#!/usr/bin/env python3
"""Lightweight repository checks used by `make check` and CI.

Standard library only, so it also runs on a bare GitHub Actions runner.
"""

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template.html"
DASHBOARD = ROOT / "dashboard.html"
GUIDE = ROOT / "opencode-raspberry-pi-guide.html"
GUIDE_PDF = ROOT / "opencode-raspberry-pi-guide.pdf"
DEMO = ROOT / "demo" / "snapshot.json"
GITIGNORE = ROOT / ".gitignore"

REQUIRED_IDS = [
    "rows",
    "gauges",
    "odometer",
    "indicators",
    "jobs",
    "leaders",
    "mix",
    "mixLegend",
    "donut",
    "donutTotal",
    "provLegend",
    "providers",
    "search",
    "sort",
    "count",
    "version",
    "generated",
    "directory",
    "syncState",
    "syncText",
    "footerCount",
    "skin",
    "layout",
    "layoutName",
]

REQUIRED_SNIPPETS = [
    "function gauge(",
    "function buildJobs(",
    "const JOBS = [",
    "SYNC_MS = 300000",
    'id="data"',
    'html[data-skin="aurora"]',
    "applySkin(",
    'html[data-layout="terminal"]',
    "applyLayout(",
]

errors = []


class IdCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id" and value:
                self.ids.append(value)


def fail(message):
    errors.append(message)


def check_template():
    if not TEMPLATE.exists():
        fail("template.html is missing")
        return
    text = TEMPLATE.read_text(encoding="utf-8")
    if "__DATA__" not in text:
        fail("template.html has no __DATA__ placeholder")
    for snippet in REQUIRED_SNIPPETS:
        if snippet not in text:
            fail(f"template.html is missing {snippet!r}")


def check_dashboard():
    if not DASHBOARD.exists():
        fail("dashboard.html is missing (run ./refresh.sh)")
        return
    html = DASHBOARD.read_text(encoding="utf-8")
    if "__DATA__" in html:
        fail("dashboard.html still contains the __DATA__ placeholder")
    match = re.search(
        r'<script id="data" type="application/json">(.*?)</script>', html, re.S
    )
    if not match:
        fail("dashboard.html has no embedded data script")
        return
    try:
        payload = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        fail(f"embedded JSON does not parse: {exc}")
        return
    for key in ("models", "usage", "generated", "availableTokens"):
        if key not in payload:
            fail(f"embedded JSON is missing {key!r}")
    if not isinstance(payload.get("models"), list):
        fail("embedded JSON models is not a list")

    parser = IdCollector()
    parser.feed(html)
    missing = sorted(set(REQUIRED_IDS) - set(parser.ids))
    if missing:
        fail("dashboard.html is missing ids: " + ", ".join(missing))
    duplicates = sorted({i for i in parser.ids if parser.ids.count(i) > 1})
    if duplicates:
        fail("dashboard.html has duplicate ids: " + ", ".join(duplicates))

    refs = set(re.findall(r"getElementById\('([^']+)'\)", html))
    unresolved = sorted(refs - set(parser.ids))
    if unresolved:
        fail("getElementById targets not found: " + ", ".join(unresolved))


def check_guide():
    if not GUIDE.exists():
        fail("opencode-raspberry-pi-guide.html is missing")
        return
    text = GUIDE.read_text(encoding="utf-8")
    for snippet in (
        "Best model for the job",
        "The cockpit at a glance",
        "docs/dashboard-cockpit-hero.png",
        "docs/CUSTOMIZATION.md",
        "curl -fsSL https://opencode.ai/v2/install | bash</code></pre>",
        "<pre><code>opencode --version</code></pre>",
    ):
        if snippet not in text:
            fail(f"guide HTML is missing {snippet!r}")
    if "9 / 9" not in text:
        fail("guide HTML does not show the 9-page footer")
    if not GUIDE_PDF.exists():
        fail("opencode-raspberry-pi-guide.pdf is missing (run python3 make_pdf.py)")
    elif GUIDE_PDF.stat().st_size < 50_000:
        fail("opencode-raspberry-pi-guide.pdf looks empty")


def check_demo():
    if not DEMO.exists():
        fail("demo/snapshot.json is missing (demo mode will not start)")
        return
    try:
        info = json.loads(DEMO.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        fail(f"demo/snapshot.json is not valid JSON: {exc}")
        return
    for key in (
        "generated",
        "version",
        "directory",
        "models",
        "usage",
        "availableTokens",
        "sessionCount",
        "usedModels",
        "syncSeconds",
    ):
        if key not in info:
            fail(f"demo/snapshot.json is missing {key!r}")
    if not info.get("demo"):
        fail("demo/snapshot.json is missing \"demo\": true")
    if not info.get("models"):
        fail("demo/snapshot.json has no models")
    if not any(model.get("available") for model in info.get("models", [])):
        fail("demo/snapshot.json has no available models")
    if "/home/admin" in str(info.get("directory", "")):
        fail("demo/snapshot.json contains a local user directory")


def check_gitignore():
    if not GITIGNORE.exists():
        fail(".gitignore is missing")
        return
    text = GITIGNORE.read_text(encoding="utf-8")
    for needle in ("sessions.raw.json", "__pycache__/", "*.pyc"):
        if needle not in text:
            fail(f".gitignore is missing {needle!r}")


def check_not_tracked():
    try:
        tracked = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "sessions.raw.json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
    except OSError:
        return
    if tracked.returncode == 0:
        fail("sessions.raw.json is tracked; it contains local session metadata")


def main():
    check_template()
    check_dashboard()
    check_guide()
    check_demo()
    check_gitignore()
    check_not_tracked()
    if errors:
        print("check failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    print("checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
