import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.cli import main
from tracetrellis.playbook import digest


class DemoNativeFile(unittest.TestCase):
    def test_saved_preview_and_receipt_are_readable(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            native = Path(folder) / "native.json"
            receipt = Path(folder) / "receipt.json"
            arguments = ["playbook-demo", "-o", str(native)]
            arguments.extend(["--receipt", str(receipt)])
            self.assertEqual(main(arguments), 0)
            payload = json.loads(native.read_text(encoding="utf-8"))
            self.assertTrue(payload["plan_preview"]["valid"])
            checksum = payload.pop("integrity_sha256")
            self.assertEqual(checksum, digest(payload))
            self.assertEqual(main(["audit", str(native), str(receipt)]), 0)
