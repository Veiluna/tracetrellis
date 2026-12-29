"""The public case must match the scenario run from the tracked release."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tracetrellis.db_report import render_db_report


class PublishedDemoTests(unittest.TestCase):
    def test_public_scenarios_match_the_standalone_cli(self):
        for mode, code, page in [("regression", 1, "index.html"), ("fixed", 0, "fixed.html")]:
            with self.subTest(mode=mode):
                command = [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    str(ROOT / "tracetrellis.pyz"),
                    "db-check",
                    "--demo",
                    mode,
                ]
                run = subprocess.run(command, capture_output=True, check=False)
                self.assertEqual(run.returncode, code, run.stderr)
                data = json.loads(run.stdout)
                self.assertEqual(data["demo"]["mode"], mode)
                self.assertEqual(
                    (ROOT / "docs" / page).read_text(encoding="utf-8"),
                    render_db_report(data, published_demo=True),
                )
