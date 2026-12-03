import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.errors import TraceError
from tracetrellis.playbook import execute_plan, validate_plan


def inputs():
    spans = [
        {
            "run_id": "r",
            "trace_id": "t",
            "span_id": "a",
            "service": "api",
            "name": "get",
            "start_ns": 0,
            "end_ns": 100,
            "status": "ok",
            "attributes": {"private": "secret-value"},
        },
        {
            "run_id": "r",
            "trace_id": "t",
            "span_id": "b",
            "service": "worker",
            "name": "work",
            "status": "error",
        },
        {
            "run_id": "other",
            "trace_id": "t",
            "span_id": "c",
            "service": "api",
            "name": "get",
            "start_ns": 20,
            "end_ns": 70,
        },
    ]
    plan = {
        "name": "checklist",
        "sections": [
            {"name": "all", "analysis": "runs"},
            {"name": "health", "analysis": "handoff"},
        ],
    }
    return spans, plan


class Acceptance(unittest.TestCase):
    def test_behavior(self):
        spans, plan = inputs()
        from tracetrellis.audit import compare_receipts, save_receipt

        before = save_receipt(execute_plan(spans, plan))
        spans[0]["status"] = "error"
        after = save_receipt(execute_plan(spans, plan))
        result = compare_receipts(before, after)
        from tracetrellis.audit import report

        text = report(result)
        self.assertIn("Trace audit summary", text)
        self.assertNotIn("secret-value", text)
        self.assertNotIn("worker", text)

    def test_boundary_and_immutability(self):
        spans, plan = inputs()
        original = copy.deepcopy((spans, plan))
        result = execute_plan(spans, plan)
        self.assertNotIn("secret-value", json.dumps(result))
        self.assertEqual((spans, plan), original)
        plan["sections"].append(copy.deepcopy(plan["sections"][0]))
        with self.assertRaises(TraceError):
            validate_plan(plan)
