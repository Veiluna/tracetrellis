import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tracetrellis.audit import compare_receipts, save_receipt
from tracetrellis.errors import TraceError
from tracetrellis.playbook import digest, execute_plan
from tracetrellis.portable_cli import demo_inputs


class ReceiptBoundaries(unittest.TestCase):
    def test_empty_rechecksummed_artifact_is_invalid(self):
        before = save_receipt(execute_plan(*demo_inputs()))
        after = {"payload": {"format": "tracetrellis-audit/1", "sections": []}}
        after["sha256"] = digest(after["payload"])
        with self.assertRaises(TraceError):
            compare_receipts(before, after)
