"""隔离示例验收。只向本机环回地址发出 HTTP 请求。"""

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from capture import capture


def fields(record):
    return {a["key"]: a["value"]["stringValue"] for a in record["attributes"]}


class CaptureTest(unittest.TestCase):
    def test_capture(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            out = Path(tmp) / "results"
            actual = capture(out)
            seen = set()
            for phase, queries in (("baseline", 2), ("candidate", 21), ("fixed", 2)):
                expected = {"/orders": queries, "/orders/<int:order_id>": 1}
                self.assertEqual(actual[phase], {key: [n] * 20 for key, n in expected.items()})
                text = (out / f"{phase}.jsonl").read_text(encoding="utf-8")
                self.assertNotRegex(
                    text,
                    r"(?i)db\.statement|db\.query\.text|SELECT |127\.0\.0\.1|/orders/\d+",
                )
                routes = Counter()
                for line in text.splitlines():
                    (resource,) = json.loads(line)["resourceSpans"]
                    self.assertEqual(fields(resource["resource"]), {"service.name": "shop-api"})
                    spans = [s for scope in resource["scopeSpans"] for s in scope["spans"]]
                    (root,) = [s for s in spans if s["kind"] == 2]
                    attrs = fields(root)
                    self.assertEqual(
                        attrs.get("http.request.method", attrs.get("http.method")),
                        "GET",
                    )
                    route = attrs["http.route"]
                    routes[route] += 1
                    self.assertRegex(root["traceId"], r"^[0-9a-f]{32}$")
                    self.assertNotIn(root["traceId"], seen)
                    seen.add(root["traceId"])
                    self.assertEqual(len(spans), 1 + expected[route])
                    self.assertEqual(len({s["spanId"] for s in spans}), len(spans))
                    for span in spans:
                        self.assertRegex(span["spanId"], r"^[0-9a-f]{16}$")
                        self.assertEqual(span["traceId"], root["traceId"])
                        if span is not root:
                            self.assertIn(span["kind"], (1, 3))
                            self.assertEqual(span["parentSpanId"], root["spanId"])
                            attrs = fields(span)
                            self.assertIn(
                                attrs.get("db.system.name", attrs.get("db.system")),
                                ("sqlite", "sqlite3"),
                            )
                self.assertEqual(routes, {key: 20 for key in expected})
            self.assertEqual(len(seen), 120)
            with self.assertRaises(FileExistsError):
                capture(out)

    def test_rejects_partial_capture(self):
        from unittest.mock import patch

        from capture import InMemorySpanExporter

        original = InMemorySpanExporter.get_finished_spans
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            out = Path(tmp) / "results"
            with (
                patch.object(
                    InMemorySpanExporter,
                    "get_finished_spans",
                    lambda exporter: original(exporter)[1:],
                ),
                self.assertRaisesRegex(RuntimeError, "SQLite"),
            ):
                capture(out)
            self.assertFalse(list(out.glob("*.jsonl")), "采集不完整时不能留下看似可用的样本")
