import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.audit import compare_receipts, gate
from tracetrellis.playbook import digest, execute_plan
from tracetrellis.portable_cli import demo_inputs


class ErrorIdentityGate(unittest.TestCase):
    def test_recovery_does_not_cancel_new_observed_error(self):
        rows, plan = demo_inputs()
        before = execute_plan(rows, plan)
        rows[0]["status"], rows[1]["status"] = "error", "ok"
        after = execute_plan(rows, plan)
        result = compare_receipts(before, after)
        self.assertEqual(result["sections"][0]["errors_delta"], 0)
        self.assertEqual(result["sections"][0]["new_errors"], 1)
        self.assertEqual(gate(result), 1)
        legacy = copy.deepcopy(before)
        legacy.pop("integrity_sha256")
        for section in legacy["sections"]:
            section["summary"].pop("error_identities")
        legacy["integrity_sha256"] = digest(legacy)
        unknown = compare_receipts(legacy, after)
        self.assertIsNone(unknown["sections"][0]["new_errors"])
        self.assertEqual(gate(unknown), 2)
