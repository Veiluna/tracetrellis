import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.playbook import execute_plan


class StructuredStatus(unittest.TestCase):
    def test_unknown_json_status_is_counted_without_coercion(self):
        status = {"vendor": [1, True]}
        span = {
            "run_id": "r",
            "trace_id": "t",
            "span_id": "s",
            "service": "api",
            "name": "request",
            "status": status,
        }
        plan = {"name": "local", "sections": [{"name": "overview", "analysis": "runs"}]}
        result = execute_plan([span], plan)
        evidence = result["sections"][0]["summary"]["status_counts"]
        self.assertEqual(evidence["reported"], [{"status": status, "count": 1}])
        self.assertEqual(result["sections"][0]["summary"]["known_status"], 0)
