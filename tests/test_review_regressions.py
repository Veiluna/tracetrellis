import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.cli import main
from tracetrellis.errors import TraceError
from tracetrellis.store import Store


def sample(sid="a", **fields):
    value = {"run_id": "run", "trace_id": "trace", "span_id": sid, "service": "api", "name": "request", "start_ns": 10, "end_ns": 30, "status": "ok"}
    value.update(fields)
    return value


class OutputSafetyTests(unittest.TestCase):
    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main(list(map(str, args)))

    def test_sample_protects_not_yet_created_database_and_sidecar(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "trace.sqlite"
            self.assertEqual(self.invoke("--db", db, "sample", "-o", db), 2)
            self.assertFalse(db.exists())
            self.assertEqual(self.invoke("--db", db, "sample", "-o", str(db) + "-wal"), 2)
            self.assertFalse(db.exists())
            self.assertFalse(Path(str(db) + "-wal").exists())

    def test_existing_files_and_aliases_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "trace.sqlite"
            store = Store(db)
            store.add([sample()])
            store.close()
            original = db.read_bytes()
            alias = Path(directory) / "alias.sqlite"
            os.link(db, alias)
            for target in (db, alias, db.parent / "." / db.name):
                self.assertEqual(self.invoke("--db", db, "sample", "-o", target), 2)
                self.assertEqual(db.read_bytes(), original)
            try:
                symbolic = Path(directory) / "symbolic.sqlite"
                symbolic.symlink_to(db)
            except OSError:
                pass
            else:
                self.assertEqual(self.invoke("--db", db, "sample", "-o", symbolic), 2)
                self.assertEqual(db.read_bytes(), original)

    def test_failed_publish_leaves_no_partial_output(self):
        from tracetrellis.outputs import write_bytes
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "copy.json"
            with patch("tracetrellis.outputs.os.link", side_effect=OSError("synthetic publish failure")):
                with self.assertRaises(OSError):
                    write_bytes(target, b"complete payload")
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_all_output_commands_protect_database_and_input_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "trace.sqlite"
            store = Store(db)
            store.add([sample(run_id="before"), sample("b", run_id="after")])
            store.close()
            original = db.read_bytes()
            commands = [['export'], ['redact', '--key', 'user.email'], ['report', 'before', 'after'], ['bundle', 'pack']]
            for command in commands:
                self.assertEqual(self.invoke("--db", db, *command, "-o", db), 2)
                self.assertEqual(db.read_bytes(), original)
            output = Path(directory) / "existing.json"
            output.write_bytes(b"untouched input")
            for command in commands:
                self.assertEqual(self.invoke("--db", db, *command, "-o", output), 2)
                self.assertEqual(output.read_bytes(), b"untouched input")


class FilterGraphTests(unittest.TestCase):
    def test_filter_does_not_hide_real_parent_from_diagnostics(self):
        import threading
        import urllib.request
        from tracetrellis.server import create_server
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "trace.sqlite"
            store = Store(db)
            store.add([sample("parent", service="gateway"), sample("child", service="worker", parent_id="parent"), sample("orphan", service="worker", parent_id="missing")])
            store.close()
            server = create_server(db, 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                data = json.load(urllib.request.urlopen("http://127.0.0.1:" + str(server.server_port) + "/api/spans?service=worker"))
                self.assertEqual(len(data["spans"]), 2)
                self.assertEqual([o["span"][2] for o in data["diagnostics"]["orphans"]], ["orphan"])
            finally:
                server.shutdown()
                server.server_close()


class CycleSelfTimeTests(unittest.TestCase):
    def test_cycle_has_no_exact_self_time(self):
        from tracetrellis.selftime import self_times
        rows = self_times([sample("self", parent_id="self"), sample("x", parent_id="y"), sample("y", parent_id="x")])
        self.assertTrue(all(row["self_ns"] is None for row in rows))
        self.assertTrue(all(row["self_upper_bound_ns"] is None for row in rows))
        self.assertTrue(all("cyclic_ancestry" in row["diagnostics"] for row in rows))


class RedactionBranchTests(unittest.TestCase):
    def test_native_key_value_shape_does_not_skip_other_branches(self):
        from tracetrellis.redaction import redact
        suspicious = {"key": "user.email", "value": "unselected scalar", "user.email": "sample@example.test", "nested": {"user.email": "sample@example.test"}}
        original = sample(attributes=suspicious, events=[{"name": "event", "attributes": suspicious}], otlp={"resource": {"attributes": [{"key": "user.email", "value": {"stringValue": "sample@example.test"}, "user.email": "sample@example.test"}]}})
        redacted = redact([original], ["user.email"])
        self.assertNotIn("sample@example.test", json.dumps(redacted))
        self.assertIn("sample@example.test", json.dumps(original))
        self.assertEqual(redacted[0]["attributes"]["value"], "unselected scalar")
        nested = sample(otlp={"span": {"attributes": [{"key": "payload", "value": {"arrayValue": {"values": [{"kvlistValue": {"values": [{"key": "user.email", "value": {"stringValue": "nested@example.test"}}]}}]}}}]}})
        self.assertNotIn("nested@example.test", json.dumps(redact([nested], ["user.email"])))


class RuleEvidenceTests(unittest.TestCase):
    def test_proven_excess_wins_over_incomplete_evidence(self):
        from tracetrellis.rules import evaluate
        self.assertEqual(evaluate([sample(status="error"), sample("u", status="unknown")], {"max_errors": 0})["exit_code"], 1)
        self.assertEqual(evaluate([sample(end_ns=2000010), sample("u", end_ns=None)], {"max_duration_ms": 1})["exit_code"], 1)
        self.assertEqual(evaluate([sample(status="error", end_ns=None)], {"max_errors": 0, "max_duration_ms": 1})["exit_code"], 1)

    def test_extreme_and_precise_decimal_thresholds(self):
        from tracetrellis.rules import evaluate
        self.assertEqual(evaluate([sample()], {"max_duration_ms": "1e999999"})["exit_code"], 0)
        self.assertEqual(evaluate([sample()], {"max_duration_ms": "0.000019999999999999999999999999999999999999"})["exit_code"], 1)
        self.assertEqual(evaluate([sample()], {"max_duration_ms": "0.00002"})["exit_code"], 0)
        with self.assertRaises(TraceError):
            evaluate([sample()], {"max_duration_ms": "1e999999999999999999999999"})


class BundleSnapshotTests(unittest.TestCase):
    def test_pack_freezes_spans_and_queries_in_one_read_snapshot(self):
        from tracetrellis.bundle import pack, restore
        from tracetrellis.saved import list_queries, save_query
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "trace.sqlite"
            source = Store(db)
            source.connection.execute("PRAGMA journal_mode=WAL")
            source.add([sample()])
            save_query(source, "old", {"service": "api"})
            original = source.spans
            def spans_then_concurrent_commit():
                spans = original()
                writer = Store(db)
                writer.add([sample("new")])
                save_query(writer, "new", {"service": "worker"})
                writer.close()
                return spans
            source.spans = spans_then_concurrent_commit
            path = Path(directory) / "case.zip"
            pack(source, path)
            target = Store(":memory:")
            restore(target, path)
            self.assertEqual([s["span_id"] for s in target.spans()], ["a"])
            self.assertEqual(set(list_queries(target)), {"old"})
            source.close()
            target.close()
