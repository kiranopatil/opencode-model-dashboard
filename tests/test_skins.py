"""Guards for the dashboard skin system.

The skins live in `template.html`: one token block per skin plus a small
controller that sets `data-skin` on <html> and remembers the choice.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template.html"
README = ROOT / "README.md"

SKINS = ["cockpit", "aurora", "ember", "forest", "orchid", "daylight"]
LAYOUTS = ["cockpit", "meters", "rings", "terminal", "compact"]

REQUIRED_TOKENS = [
    "--bg", "--bg-top", "--panel", "--surface", "--surface-2", "--ink",
    "--thead", "--job-a", "--job-b", "--line", "--line-soft", "--track",
    "--text", "--muted", "--faint",
    "--amber", "--orange", "--cyan", "--green", "--red", "--violet", "--pink",
    "--amber-rgb", "--orange-rgb", "--cyan-rgb", "--green-rgb",
    "--white-rgb", "--tick-rgb",
    "--accent-ink", "--odo-a", "--odo-b",
    "--wash-a", "--wash-b", "--wash-c",
    "--cluster-a", "--cluster-b", "--cluster-1", "--cluster-2",
    "--grid", "--hair", "--logo-1", "--logo-2",
    "--gauge-track", "--gauge-hub", "--tick-major", "--tick-minor", "--gauge-unit",
    "--shadow",
]


def template_text():
    return TEMPLATE.read_text(encoding="utf-8")


def style_text(text):
    return text[text.index("<style>") + len("<style>"):text.index("</style>")]


def token_block(style):
    match = re.search(r"  :root\{(.*?)\n  \}", style, re.S)
    if not match:
        raise AssertionError("template.html has no :root token block")
    return match.group(1)


def skin_blocks(style):
    return dict(
        re.findall(r'  html\[data-skin="([a-z0-9-]+)"\]\{(.*?)\n  \}', style, re.S)
    )


class SkinTokenTests(unittest.TestCase):
    def test_default_is_cockpit(self):
        text = template_text()
        self.assertIn("dataset.skin = skin", text)
        self.assertIn("'cockpit'", text)
        self.assertIn("SKINS = ['cockpit'", text)

    def test_every_skin_has_the_full_token_set(self):
        style = style_text(template_text())
        blocks = {"cockpit": token_block(style), **skin_blocks(style)}
        self.assertEqual(list(blocks), SKINS)
        for name, block in blocks.items():
            for token in REQUIRED_TOKENS:
                self.assertRegex(
                    block,
                    re.escape(token) + r"\s*:",
                    f"{name} is missing {token}",
                )

    def test_rgb_tokens_are_triplets(self):
        style = style_text(template_text())
        blocks = [token_block(style), *skin_blocks(style).values()]
        for block in blocks:
            for token in ("--amber-rgb", "--cyan-rgb", "--green-rgb",
                          "--white-rgb", "--tick-rgb"):
                match = re.search(re.escape(token) + r"\s*:\s*([^;]+);", block)
                self.assertIsNotNone(match, f"{token} is not set")
                parts = [p.strip() for p in match.group(1).split(",")]
                self.assertEqual(len(parts), 3, f"{token} is not an RGB triplet")
                for part in parts:
                    self.assertTrue(part.isdigit(), f"{token} has a non-numeric part")
                    self.assertLessEqual(int(part), 255, f"{token} is out of range")

    def test_components_use_tokens_not_literal_accents(self):
        style = style_text(template_text())
        clean = re.sub(r"  :root\{.*?\n  \}", "", style, count=1, flags=re.S)
        clean = re.sub(r'  html\[data-skin="[a-z0-9-]+"\]\{.*?\n  \}', "", clean, flags=re.S)
        for literal in (
            "rgba(255,184,77,",
            "rgba(79,216,255,",
            "rgba(91,224,143,",
            "rgba(255,92,108,",
            "#ffb84d",
            "#4fd8ff",
            "#5be08f",
        ):
            self.assertNotIn(literal, clean, f"component CSS still hard-codes {literal}")


class SkinPickerTests(unittest.TestCase):
    def test_select_lists_every_skin_in_order(self):
        text = template_text()
        select = re.search(r'<select id="skin".*?</select>', text, re.S)
        self.assertIsNotNone(select, "top bar has no #skin select")
        options = re.findall(r'<option value="([a-z0-9-]+)"', select.group(0))
        self.assertEqual(options, SKINS)

    def test_controller_persists_and_deep_links(self):
        text = template_text()
        self.assertIn("opencode-dashboard.skin", text)
        self.assertIn("localStorage.setItem", text)
        self.assertIn("localStorage.getItem", text)
        self.assertIn("new URLSearchParams(location.search)", text)
        self.assertIn("history.replaceState", text)
        self.assertIn("sideKey = ''", text)  # sidebar gradients repaint on change

    def test_gauge_colours_are_read_from_tokens(self):
        text = template_text()
        self.assertIn("const cssVar =", text)
        self.assertIn("cssVar('--cyan'", text)
        self.assertIn("cssVar('--amber'", text)
        self.assertIn("cssVar('--green'", text)
        self.assertNotIn("fill=\"#070a10\"", text)
        self.assertNotIn("stroke=\"rgba(226,235,250", text)


class LayoutPickerTests(unittest.TestCase):
    def test_select_lists_every_layout_in_order(self):
        text = template_text()
        select = re.search(r'<select id="layout".*?</select>', text, re.S)
        self.assertIsNotNone(select, "top bar has no #layout select")
        options = re.findall(r'<option value="([a-z0-9-]+)"', select.group(0))
        self.assertEqual(options, LAYOUTS)

    def test_controller_keeps_layout_separate_from_skin(self):
        text = template_text()
        self.assertIn("opencode-dashboard.layout", text)
        self.assertIn("LAYOUTS = ['cockpit'", text)
        self.assertIn("function applyLayout(", text)
        self.assertIn("document.documentElement.dataset.layout", text)
        self.assertIn("params.get('layout')", text)
        self.assertIn("url.searchParams.set(param, value)", text)

    def test_each_layout_has_a_renderer(self):
        text = template_text()
        for snippet in (
            "function meterCard(",
            "function ringCard(",
            "function statCard(",
            "const blockBar",
            "layout-meters",
            "layout-rings",
            "layout-terminal",
            "layout-compact",
        ):
            self.assertIn(snippet, text, f"missing layout renderer {snippet!r}")

    def test_terminal_layout_hides_the_odometer(self):
        text = template_text()
        self.assertIn(
            'html[data-layout="terminal"] .odometer{display:none}', text
        )

    def test_layout_switch_repaints_dependent_views(self):
        text = template_text()
        self.assertIn("function repaint()", text)
        self.assertIn("sideKey = ''", text)
        self.assertIn("buildCluster();", text)
        self.assertIn("buildSide();", text)
        self.assertIn("buildJobs();", text)


class DocsTests(unittest.TestCase):
    def test_readme_documents_every_skin(self):
        text = README.read_text(encoding="utf-8")
        for skin in SKINS:
            self.assertIn(f"`{skin}`", text, f"README does not mention {skin}")
        self.assertIn("docs/dashboard-skins.png", text)
        self.assertTrue((ROOT / "docs" / "dashboard-skins.png").exists())

    def test_readme_documents_every_layout(self):
        text = README.read_text(encoding="utf-8")
        for layout in LAYOUTS:
            self.assertIn(f"`{layout}`", text, f"README does not mention {layout}")
        self.assertIn("docs/dashboard-layouts.png", text)
        self.assertTrue((ROOT / "docs" / "dashboard-layouts.png").exists())


if __name__ == "__main__":
    unittest.main()
