import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.analysis import analyze
from tracetrellis.errors import TraceError


def span(sid, **changes):
    value = {
        "run_id": "r",
        "trace_id": "t",
        "span_id": sid,
        "service": "api",
        "name": "request",
        "start_ns": 0,
        "end_ns": 10,
    }
    value.update(changes)
    return value


class Acceptance(unittest.TestCase):
    def test_behavior_and_boundary(self):
        rows = [
            span("a", end_ns=100, status="ok", attributes={"private": "secret-value"}),
            span(
                "b",
                parent_id="a",
                service="db",
                name="query",
                start_ns=10,
                end_ns=50,
                status="error",
            ),
            span("c", parent_id="a", end_ns=None),
            span("d", parent_id="absent"),
        ]
        original = copy.deepcopy(rows)
        data = analyze(rows, "concurrency")["data"]
        self.assertEqual(data[0]["peak"], 2)
        adjacent = [span("x", start_ns=0, end_ns=10), span("y", start_ns=10, end_ns=20)]
        self.assertEqual(analyze(adjacent, "concurrency")["data"][0]["peak"], 1)
        self.assertEqual(analyze([span("x", end_ns=0)], "concurrency")["data"][0]["peak"], 0)
        self.assertIsNone(analyze([span("x", end_ns=None)], "concurrency")["data"][0]["peak"])
        self.assertTrue(data[0]["peak_is_lower_bound"])
        self.assertEqual(rows, original)

    def test_isolation_and_identity(self):
        with self.assertRaises(TraceError):
            analyze([span("a"), span("a")], "concurrency")
        with self.assertRaises(TraceError):
            analyze([span("a", start_ns=True)], "concurrency")
