"""Restore must reject invalid Unicode before opening the destination database."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


class BundleTextTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.db = self.folder / "target.sqlite"
        self.archive = self.folder / "case.zip"
        self.span = {"run_id": "任务", "trace_id": "t", "span_id": "s",
                     "name": "検証", "service": "服务", "extension": [{"城市": "東京🌲"}]}

    def archive_with(self, span, queries):
        payloads = {"spans.json": {"format": "tracetrellis/1", "spans": [span]},
                    "queries.json": {"format": "tracetrellis/queries/1", "queries": queries}}
        entries = {name: json.dumps(doc, ensure_ascii=True).encode("ascii")
                   for name, doc in payloads.items()}
        manifest = {"format": "tracetrellis/bundle/1", "files": {
            name: {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            for name, raw in entries.items()
        }}
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            for name, raw in entries.items():
                archive.writestr(name, raw)

    def cli(self, *args):
        src = Path(__file__).resolve().parents[1] / "src"
        app = os.environ.get("TRACETRELLIS_TEST_ZIPAPP")
        cmd = [sys.executable, app] if app else [sys.executable, "-m", "tracetrellis"]
        return subprocess.run([*cmd, "--db", str(self.db), *map(str, args)],
                              cwd=self.folder, env=dict(os.environ, PYTHONPATH=str(src), PYTHONUTF8="1"),
                              capture_output=True, encoding="utf-8", check=False)

    def assert_invalid(self, span, queries):
        self.archive_with(span, queries)
        result = self.cli("bundle", "restore", self.archive)
        self.assertEqual(result.returncode, 2, result)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(self.db.exists(), "Invalid bundle created the destination database")

    def test_surrogate_in_identity(self):
        self.assert_invalid({**self.span, "run_id": "\ud800"}, {})

    def test_surrogate_in_nested_extension(self):
        self.assert_invalid({**self.span, "extension": [{"deep": {"key": "\ud800"}}]}, {})

    def test_surrogate_in_query_name(self):
        self.assert_invalid(self.span, {"\ud800": {"service": "正常"}})

    def test_surrogate_in_query_criteria(self):
        self.assert_invalid(self.span, {"正常": {"service": "\ud800"}})

    def test_non_ascii_text_round_trips(self):
        self.archive_with(self.span, {"検索🌲": {"service": self.span["service"]}})
        result = self.cli("bundle", "restore", self.archive)
        self.assertEqual(result.returncode, 0, result)
        result = self.cli("query", "run", "検索🌲")
        self.assertEqual(result.returncode, 0, result)
        self.assertEqual(json.loads(result.stdout), [self.span])
