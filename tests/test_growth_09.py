import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.analysis import analyze
from tracetrellis.errors import TraceError


def span(sid, **changes):
    value = {
        "run_id": "r",
        "trace_id": "t",
        "span_id": sid,
        "service": "api",
        "name": "request",
        "start_ns": 0,
        "end_ns": 10,
    }
    value.update(changes)
    return value


class Acceptance(unittest.TestCase):
    def test_behavior_and_boundary(self):
        rows = [
            span("a", end_ns=100, status="ok", attributes={"private": "secret-value"}),
            span(
                "b",
                parent_id="a",
                service="db",
                name="query",
                start_ns=10,
                end_ns=50,
                status="error",
            ),
            span("c", parent_id="a", end_ns=None),
            span("d", parent_id="absent"),
        ]
        original = copy.deepcopy(rows)
        data = analyze(rows, "children")["data"]
        self.assertEqual(data[0]["span_id"], "a")
        self.assertEqual(data[0]["children"], 2)
        self.assertEqual(data[-1]["children"], 0)
        self.assertEqual(rows, original)

    def test_isolation_and_identity(self):
        with self.assertRaises(TraceError):
            analyze([span("a"), span("a")], "children")
        with self.assertRaises(TraceError):
            analyze([span("a", start_ns=True)], "children")

    def test_self_parent_real_cli(self):
        import os
        import subprocess
        import tempfile

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        with tempfile.TemporaryDirectory() as folder:
            database = str(Path(folder) / "local.sqlite")
            source = Path(folder) / "spans.json"
            source.write_text(
                json.dumps(
                    {
                        "format": "tracetrellis/1",
                        "spans": [
                            span("self", parent_id="self"),
                            span("root", parent_id="root"),
                            span("child", parent_id="root"),
                        ],
                    }
                ),
                encoding="utf-8",
            )
            cli = str(Path(__file__).resolve().parents[1] / "src/tracetrellis")
            env["PYTHONPATH"] = str(Path(cli).parent)
            base = [sys.executable, "-m", "tracetrellis", "--db", database]
            imported = subprocess.run(
                base + ["import", str(source)], capture_output=True, text=True, env=env, check=False
            )
            self.assertEqual(imported.returncode, 0, imported.stderr)
            result = subprocess.run(
                base + ["analyze", "children"], capture_output=True, text=True, env=env, check=False
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            rows = json.loads(result.stdout)["data"]
            self.assertEqual(
                {row["span_id"]: row["children"] for row in rows},
                {"child": 0, "root": 1, "self": 0},
            )
