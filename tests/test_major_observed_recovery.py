import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.audit import compare_receipts, gate, save_receipt
from tracetrellis.playbook import digest, execute_plan
from tracetrellis.portable_cli import demo_inputs


class ObservedRecovery(unittest.TestCase):
    def setUp(self):
        self.spans, self.plan = demo_inputs()
        self.plan["sections"] = [{"name": "scope", "analysis": "runs", "run": "synthetic"}]
        self.before = self.receipt(self.spans)

    def receipt(self, spans):
        return save_receipt(execute_plan(spans, self.plan))

    def test_null_missing_or_unset_never_proves_recovery(self):
        for status in (None, "unset", {"vendor": 1}, "span removed"):
            with self.subTest(status=status):
                spans = copy.deepcopy(self.spans)
                if status == "span removed":
                    spans.pop(1)
                else:
                    spans[1]["status"] = status
                result = compare_receipts(self.before, self.receipt(spans))
                row = result["sections"][0]
                self.assertEqual(row["recovered_errors"], 0)
                self.assertEqual(row["no_longer_observed_errors"], 1)
                self.assertEqual(gate(result), 2)

    def test_absent_selected_run_is_incomparable(self):
        after = self.receipt([dict(self.spans[0], run_id="other")])
        for before in (self.before, after):
            result = compare_receipts(before, after)
            self.assertFalse(result["sections"][0]["comparable"])
            self.assertEqual(gate(result), 2)

    def test_recovery_requires_explicit_ok_for_the_same_identity(self):
        self.spans[1]["status"] = "ok"
        after = self.receipt(self.spans)
        result = compare_receipts(self.before, after)
        self.assertEqual(result["sections"][0]["recovered_errors"], 1)
        self.assertEqual(result["sections"][0]["no_longer_observed_errors"], 0)
        self.assertEqual(gate(result), 0)
        self.spans[0]["status"] = "error"
        result = compare_receipts(self.before, self.receipt(self.spans))
        self.assertEqual(result["sections"][0]["new_errors"], 1)
        self.assertEqual(gate(result), 1)

    def test_missing_legacy_confirmation_stays_unknown(self):
        self.spans[1]["status"] = "ok"
        after = self.receipt(self.spans)
        after["payload"]["sections"][0]["summary"].pop("ok_identities", None)
        after["sha256"] = digest(after["payload"])
        result = compare_receipts(self.before, after)
        self.assertIsNone(result["sections"][0]["recovered_errors"])
        self.assertEqual(gate(result), 2)
