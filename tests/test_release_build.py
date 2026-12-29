"""The published zipapp should be reproducible from Windows and Unix checkouts."""

import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReleaseBuildTests(unittest.TestCase):
    def test_identical_archives_with_either_checkout_line_ending(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "scripts").mkdir()
            shutil.copyfile(ROOT / "scripts/build.py", root / "scripts/build.py")
            sample = root / "src" / "tracetrellis"
            sample.mkdir(parents=True)
            (sample / "__pycache__").mkdir()
            (sample / "__pycache__" / "skip.pyc").write_bytes(b"cache")
            outputs = []
            for newline in (b"\n", b"\r\n"):
                for suffix in (".py", ".html", ".css", ".js", ".json"):
                    (sample / ("marker" + suffix)).write_bytes(b"a" + newline + b"b" + newline)
                subprocess.run(
                    [sys.executable, "-B", "scripts/build.py"],
                    cwd=root,
                    check=True,
                    capture_output=True,
                )
                archive = root / "tracetrellis.pyz"
                with zipfile.ZipFile(archive) as source:
                    self.assertEqual(len(source.namelist()), 6)
                outputs.append(archive.read_bytes())
            self.assertEqual(outputs[0], outputs[1])
