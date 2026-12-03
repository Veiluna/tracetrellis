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
        plan["sections"][0]["missing_duration"] = True
        self.assertEqual(execute_plan(spans, plan)["sections"][0]["summary"]["matched"], 1)
        plan["sections"][0]["missing_duration"] = 1
        with self.assertRaises(TraceError):
            execute_plan(spans, plan)

    def test_boundary_and_immutability(self):
        spans, plan = inputs()
        original = copy.deepcopy((spans, plan))
        result = execute_plan(spans, plan)
        self.assertNotIn("secret-value", json.dumps(result))
        self.assertEqual((spans, plan), original)
        plan["sections"].append(copy.deepcopy(plan["sections"][0]))
        with self.assertRaises(TraceError):
            validate_plan(plan)
