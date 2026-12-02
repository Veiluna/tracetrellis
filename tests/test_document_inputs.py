"""Regression tests using the CLI's public argument and document formats."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.cli import main


class DocumentInputTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.db = self.folder / "trace.sqlite"

    def cli(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            actual = main(["--db", str(self.db), *map(str, args)])
        self.assertEqual(actual, code, (stdout.getvalue(), stderr.getvalue()))
        return json.loads(stdout.getvalue()) if stdout.getvalue() else None

    def import_document(self, document):
        path = self.folder / "input.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        self.cli("import", path)

    def import_measurement(self):
        self.import_document({
            "format": "tracetrellis/1",
            "spans": [{"run_id": "measured", "trace_id": "t", "span_id": "s", "name": "request",
                       "service": "api", "start_ns": 0, "end_ns": 1_000_000}],
        })

    def test_minimum_duration_exactly_at_and_above_boundary(self):
        self.import_measurement()
        for threshold, count in [("1", 1), ("1.000000000000000000000000000000000001", 0),
                                 ("1e999999", 0), ("1e-999999", 1)]:
            with self.subTest(threshold=threshold):
                self.assertEqual(len(self.cli("list", "--min-ms", threshold)), count)
