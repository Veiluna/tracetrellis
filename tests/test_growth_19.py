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
        # comparison selects two runs explicitly below
        pair = rows + [dict(row, run_id="next") for row in rows if row["span_id"] != "b"]
        result = analyze(pair, "dependency-diff", before="r", after="next")["data"]
        self.assertEqual(result["edges"][0]["observation"], "before_only")
        self.assertEqual(result["edges"][0]["delta_observed"], -1)
        unresolved = [
            dict(row, run_id="next", parent_id="missing")
            if row["span_id"] == "b"
            else dict(row, run_id="next")
            for row in rows
        ]
        report = analyze(rows + unresolved, "dependency-diff", before="r", after="next")["data"]
        self.assertEqual(report["after"]["unresolved_parent_spans"], 2)
        self.assertEqual(report["edges"][0]["after_observed"], 0)
        with self.assertRaises(TraceError):
            analyze(rows, "dependency-diff", before="r", after="missing")
        self.assertEqual(rows, original)

    def test_isolation_and_identity(self):
        with self.assertRaises(TraceError):
            analyze([span("a"), span("a")], "dependency-diff")
        with self.assertRaises(TraceError):
            analyze([span("a", start_ns=True)], "dependency-diff")
