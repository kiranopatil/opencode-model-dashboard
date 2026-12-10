"""Unit tests for the job-ranking mirror used by the generated PDF guide."""

import html
import re
import unittest
from pathlib import Path

import make_pdf

ROOT = Path(__file__).resolve().parents[1]


def model(model_id, **overrides):
    base = {
        "id": model_id,
        "name": model_id.split("/")[-1],
        "context": 128000,
        "output": 32000,
        "tools": False,
        "reasoning": False,
        "status": "active",
        "costIn": 0,
        "costOut": 0,
        "input": ["text"],
        "released": 0,
    }
    base.update(overrides)
    return base


def score_for(title, candidate):
    for job_title, _note, filt, score in make_pdf.JOB_DEFS:
        if html.unescape(job_title) != title:
            continue
        if filt and not filt(candidate):
            return None
        return score(candidate)
    raise AssertionError(f"unknown job category: {title}")


class JobScoringTests(unittest.TestCase):
    def test_vision_filter_and_family_bonus(self):
        vision = model(
            "opencode/vl-vision",
            input=["text", "image"],
            context=128000,
        )
        generic = model(
            "opencode/image-general",
            input=["text", "image"],
            context=128000,
        )
        text_only = model("opencode/plain", input=["text"])

        self.assertIsNone(score_for("Vision & screenshots", text_only))
        self.assertGreater(
            score_for("Vision & screenshots", vision),
            score_for("Vision & screenshots", generic),
        )

    def test_fast_free_chat_rejects_paid_models(self):
        free_flash = model("opencode/fast-flash")
        free_plain = model("opencode/free-plain")
        paid_flash = model("opencode/paid-flash", costIn=1, costOut=2)

        self.assertIsNone(score_for("Fast free chat", paid_flash))
        self.assertGreater(
            score_for("Fast free chat", free_flash),
            score_for("Fast free chat", free_plain),
        )

    def test_tool_calling_requires_tool_support(self):
        tool_model = model("opencode/tool-7b", tools=True)
        no_tools = model("opencode/no-tools", tools=False)

        self.assertIsNone(score_for("Tool calling", no_tools))
        self.assertGreater(score_for("Tool calling", tool_model), 0)

    def test_safety_and_arabic_filters(self):
        guard = model("opencode/guard-86m")
        allam = model("opencode/allam-7b")
        plain = model("opencode/plain")

        self.assertIsNone(score_for("Safety guardrails", plain))
        self.assertIsNone(score_for("Arabic & multilingual", plain))
        self.assertIsNotNone(score_for("Safety guardrails", guard))
        self.assertIsNotNone(score_for("Arabic & multilingual", allam))


class JobRowsTests(unittest.TestCase):
    def test_categories_match_template(self):
        template = (ROOT / "template.html").read_text(encoding="utf-8")
        titles = re.findall(
            r"\{\s*id:'[^']+',\s*icon:'[^']*',\s*title:'([^']+)'",
            template,
        )
        expected = [html.unescape(title) for title, *_ in make_pdf.JOB_DEFS]
        self.assertEqual(titles, expected)
        self.assertEqual(len(titles), 10)

    def test_renders_one_row_per_category(self):
        catalog = [
            model("opencode/coder-7b", tools=True, context=200000, output=64000),
            model(
                "opencode/vl-vision",
                name="VL Vision",
                input=["text", "image"],
            ),
            model(
                "opencode/pdf-reader",
                name="PDF Reader",
                input=["text", "pdf"],
                context=256000,
            ),
            model(
                "opencode/media-max",
                name="Media Max",
                input=["text", "video", "audio"],
            ),
            model("opencode/guard-86m", name="Guard 86M", context=32000),
            model("opencode/allam-7b", name="Allam 7B", context=32000),
            model("opencode/fast-flash", name="Fast Flash"),
        ]

        rows = make_pdf.job_rows(catalog)
        plain = html.unescape(rows)

        self.assertEqual(rows.count("<tr>"), 10)
        for title, *_ in make_pdf.JOB_DEFS:
            self.assertIn(html.unescape(title), plain)


if __name__ == "__main__":
    unittest.main()
