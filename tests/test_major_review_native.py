import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.audit import compare_receipts
from tracetrellis.playbook import digest, execute_plan
from tracetrellis.portable_cli import demo_inputs


class NativeReports(unittest.TestCase):
    def test_native_saved_report_is_read_without_wrapper(self):
        values = demo_inputs()
        report = execute_plan(*values)
        result = compare_receipts(report, report)
        self.assertTrue(all(s["comparable"] for s in result["sections"]))
        self.assertTrue(all(s["matched_delta"] == 0 for s in result["sections"]))

    def test_explicit_run_comparison_ignores_unrelated_run(self):
        rows, plan = demo_inputs()
        plan["sections"][0]["run"] = "synthetic"
        before = execute_plan(rows, plan)
        rows.append(dict(rows[0], run_id="unrelated"))
        after = execute_plan(rows, plan)
        section = next(
            s
            for s in compare_receipts(before, after)["sections"]
            if s["section"] == plan["sections"][0]["name"]
        )
        self.assertTrue(section["comparable"])

    def test_optional_old_count_evidence_remains_missing(self):
        report = execute_plan(*demo_inputs())
        older = copy.deepcopy(report)
        for section in older["sections"]:
            section["summary"].pop("service_counts", None)
        older.pop("integrity_sha256")
        older["integrity_sha256"] = digest(older)
        result = compare_receipts(older, report)
        self.assertTrue(result["sections"][0]["comparable"])
        if "service_deltas" in result["sections"][0]:
            self.assertIsNone(result["sections"][0]["service_deltas"])
