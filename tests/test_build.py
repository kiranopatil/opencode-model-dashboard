"""Unit tests for snapshot normalization and usage aggregation."""

import copy
import unittest
from unittest import mock

import build


def api_model(**overrides):
    model = {
        "providerID": "opencode",
        "modelID": "alpha",
        "name": "Alpha",
        "limit": {"context": 1000, "output": 100},
        "cost": [{"input": 0, "output": 0, "cache": {"read": 0}}],
        "capabilities": {
            "input": ["text", "image"],
            "output": ["text"],
            "tools": True,
            "reasoning": False,
        },
        "variants": [{"id": "low"}, {"id": "high"}],
        "time": {"released": 123},
        "status": "active",
        "enabled": True,
        "type": "chat",
    }
    model.update(overrides)
    return model


def session(
    model_id,
    *,
    input=0,
    output=0,
    reasoning=0,
    cache_read=0,
    cache_write=0,
    cost=0.0,
    updated=0,
):
    provider, _, model = model_id.partition("/")
    return {
        "model": {"providerID": provider, "id": model},
        "tokens": {
            "input": input,
            "output": output,
            "reasoning": reasoning,
            "cache": {"read": cache_read, "write": cache_write},
        },
        "cost": cost,
        "time": {"updated": updated},
    }


class UsageTotalsTests(unittest.TestCase):
    def test_aggregates_multiple_sessions_per_model(self):
        payload = {
            "data": [
                session(
                    "opencode/alpha",
                    input=10,
                    output=5,
                    reasoning=2,
                    cache_read=50,
                    cache_write=1,
                    cost=0.001234,
                    updated=10,
                ),
                session(
                    "opencode/alpha",
                    input=1,
                    output=2,
                    reasoning=3,
                    cache_read=4,
                    cost=0.002,
                    updated=20,
                ),
                session("groq/beta", input=7, updated=5),
            ]
        }

        usage = build.usage_totals(payload)

        self.assertEqual(
            usage["opencode/alpha"],
            {
                "input": 11,
                "output": 7,
                "reasoning": 5,
                "cacheRead": 54,
                "cacheWrite": 1,
                "cost": 0.003234,
                "sessions": 2,
                "lastUsed": 20,
                "total": 23,
            },
        )
        self.assertEqual(usage["groq/beta"]["total"], 7)
        self.assertEqual(usage["groq/beta"]["sessions"], 1)

    def test_missing_fields_become_zero(self):
        usage = build.usage_totals({"data": [{}]})
        self.assertEqual(usage["unknown/unknown"]["total"], 0)
        self.assertEqual(usage["unknown/unknown"]["cost"], 0.0)
        self.assertEqual(usage["unknown/unknown"]["lastUsed"], 0)

    def test_accepts_empty_payload(self):
        self.assertEqual(build.usage_totals({}), {})


class NormalizeTests(unittest.TestCase):
    def make_info(self):
        payload = {
            "location": {"directory": "/home/demo"},
            "data": [api_model()],
        }
        sessions = {
            "data": [
                session(
                    "opencode/alpha",
                    input=10,
                    output=5,
                    reasoning=2,
                    cache_read=50,
                    cost=0.01,
                    updated=99,
                ),
                session(
                    "opencode/retired",
                    input=1,
                    output=2,
                    reasoning=3,
                    cache_read=4,
                    cost=0.02,
                    updated=100,
                ),
            ]
        }
        with mock.patch.object(build, "version", return_value="test-version"):
            return build.normalize(payload, sessions)

    def test_attaches_usage_to_offered_model(self):
        info = self.make_info()
        alpha = info["models"][0]

        self.assertEqual(alpha["id"], "opencode/alpha")
        self.assertTrue(alpha["available"])
        self.assertEqual(alpha["context"], 1000)
        self.assertEqual(alpha["output"], 100)
        self.assertEqual(alpha["variants"], ["low", "high"])
        self.assertEqual(alpha["usage"]["total"], 17)
        self.assertEqual(alpha["usage"]["cacheRead"], 50)
        self.assertEqual(alpha["usage"]["sessions"], 1)

    def test_appends_retired_model_with_usage(self):
        info = self.make_info()
        retired = info["models"][1]

        self.assertEqual(retired["id"], "opencode/retired")
        self.assertFalse(retired["available"])
        self.assertEqual(retired["status"], "unavailable")
        self.assertEqual(retired["context"], 0)
        self.assertEqual(retired["usage"]["total"], 6)

    def test_computes_global_totals(self):
        info = self.make_info()

        self.assertEqual(info["directory"], "/home/demo")
        self.assertEqual(info["version"], "test-version")
        self.assertEqual(info["syncSeconds"], 300)
        self.assertEqual(info["availableTokens"], 1000)
        self.assertEqual(info["sessionCount"], 2)
        self.assertEqual(info["usedModels"], 2)
        self.assertEqual(info["usage"]["total"], 23)
        self.assertEqual(info["usage"]["sessions"], 2)
        self.assertEqual(info["usage"]["cacheRead"], 54)
        self.assertEqual(info["usage"]["cost"], 0.03)
        self.assertEqual(info["usage"]["lastUsed"], 100)

    def test_available_models_sort_before_retired(self):
        info = self.make_info()
        self.assertEqual(
            [m["available"] for m in info["models"]],
            [True, False],
        )

    def test_no_sessions_produces_zero_usage(self):
        payload = {"data": [api_model()]}
        with mock.patch.object(build, "version", return_value="test-version"):
            info = build.normalize(payload, {})

        self.assertEqual(info["sessionCount"], 0)
        self.assertEqual(info["usedModels"], 0)
        self.assertEqual(info["usage"]["total"], 0)
        self.assertEqual(info["models"][0]["usage"]["total"], 0)


class SignatureTests(unittest.TestCase):
    def test_generated_timestamp_does_not_change_signature(self):
        info = {
            "generated": "2026-01-01T00:00:00+00:00",
            "models": [],
            "usage": {"total": 1},
        }
        later = copy.deepcopy(info)
        later["generated"] = "2026-01-02T00:00:00+00:00"

        self.assertEqual(
            build.content_signature(info),
            build.content_signature(later),
        )

    def test_usage_change_changes_signature(self):
        info = {"generated": "x", "models": [], "usage": {"total": 1}}
        changed = copy.deepcopy(info)
        changed["usage"]["total"] = 2

        self.assertNotEqual(
            build.content_signature(info),
            build.content_signature(changed),
        )


if __name__ == "__main__":
    unittest.main()
