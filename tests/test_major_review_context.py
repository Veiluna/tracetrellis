import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.playbook import execute_plan


class ContextEvidence(unittest.TestCase):
    def test_service_selection_does_not_invent_missing_parent(self):
        parent = {"run_id": "r", "trace_id": "t", "span_id": "p", "service": "a", "name": "parent"}
        child = {
            "run_id": "r",
            "trace_id": "t",
            "span_id": "c",
            "parent_id": "p",
            "service": "b",
            "name": "child",
        }
        plan = {"name": "p", "sections": [{"name": "s", "analysis": "orphans", "service": "b"}]}
        section = execute_plan([parent, child], plan)["sections"][0]
        self.assertEqual(section["summary"]["matched"], 1)
        self.assertEqual(section["diagnostic"], [])
        self.assertEqual(
            section["diagnostic_scope"], {"kind": "complete run context", "span_count": 2}
        )

    def test_explicit_run_scope_excludes_unrelated_runs(self):
        row = {"run_id": "r", "trace_id": "t", "span_id": "p", "service": "a", "name": "parent"}
        other = dict(row, run_id="unrelated")
        plan = {"name": "p", "sections": [{"name": "s", "analysis": "runs", "run": "r"}]}
        self.assertEqual(execute_plan([row, other], plan)["sections"][0]["scope_runs"], ["r"])
