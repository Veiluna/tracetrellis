import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.cli import main


class ReadOnlyNotebook(unittest.TestCase):
    def invoke(self, args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(args)

    def test_missing_notebook_and_bad_plan_never_create_database(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            plan = root / "plan.json"
            plan.write_text(
                json.dumps({"name": "p", "sections": [{"name": "s", "analysis": "runs"}]})
            )
            database = root / "absent.sqlite"
            self.assertEqual(self.invoke(["playbook", str(plan), "--db", str(database)]), 2)
            self.assertFalse(database.exists())
            self.assertEqual(
                self.invoke(["playbook", str(root / "bad-plan.json"), "--db", str(database)]), 2
            )
            self.assertFalse(database.exists())

    def test_existing_wrong_database_is_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            database = root / "unrelated.sqlite"
            con = sqlite3.connect(database)
            con.execute("CREATE TABLE unrelated(value TEXT)")
            con.commit()
            con.close()
            original = database.read_bytes()
            plan = root / "plan.json"
            plan.write_text(
                json.dumps({"name": "p", "sections": [{"name": "s", "analysis": "runs"}]})
            )
            self.assertEqual(self.invoke(["playbook", str(plan), "--db", str(database)]), 2)
            self.assertEqual(database.read_bytes(), original)
