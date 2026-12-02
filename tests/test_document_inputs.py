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

    def test_otlp_link_redaction_preserves_typed_structure_and_stored_input(self):
        def pair(key, value):
            return {"key": key, "value": value}

        def string(value):
            return {"stringValue": value}

        nested = {"kvlistValue": {"values": [pair("secret", string("private-inner")),
                                              pair("visible", string("public"))]}}
        link = {"traceId": "a" * 32, "spanId": "b" * 16, "attributes": [
            pair("secret", string("private-direct")),
            pair("items", {"arrayValue": {"values": [nested]}}),
        ]}
        original = {"name": "operation", "traceId": "c" * 32, "spanId": "d" * 16, "links": [link]}
        self.import_document({"resourceSpans": [{"scopeSpans": [{"spans": [original]}]}]})
        output = self.folder / "redacted.json"
        self.cli("redact", "--key", "secret", "-o", output)
        exported = json.loads(output.read_text(encoding="utf-8"))
        saved_link = exported["spans"][0]["otlp"]["span"]["links"][0]
        self.assertEqual(saved_link["attributes"][0]["value"], string("[redacted]"))
        items = saved_link["attributes"][1]["value"]["arrayValue"]["values"][0]
        self.assertEqual(items["kvlistValue"]["values"], [
            pair("secret", string("[redacted]")), pair("visible", string("public")),
        ])
        self.assertEqual(saved_link["traceId"], link["traceId"])
        self.assertEqual(self.cli("list")[0]["otlp"]["span"]["links"], [link])

    def test_selecting_key_or_value_preserves_unrelated_otlp_wrappers(self):
        attributes = [{"key": k, "value": {"stringValue": v}} for k, v in
                      [("key", "private-key"), ("value", "private-value"), ("other", "public")]]
        original = {"name": "op", "traceId": "c" * 32, "spanId": "d" * 16,
                    "attributes": attributes, "extension": {"key": "private-extension"}}
        self.import_document({"resourceSpans": [{"scopeSpans": [{"spans": [original]}]}]})
        output = self.folder / "safe.json"
        self.cli("redact", "--key", "key", "--key", "value", "-o", output)
        raw = json.loads(output.read_text(encoding="utf-8"))["spans"][0]["otlp"]["span"]
        self.assertEqual(raw["attributes"], [
            {"key": "key", "value": {"stringValue": "[redacted]"}},
            {"key": "value", "value": {"stringValue": "[redacted]"}}, attributes[2],
        ])
        self.assertEqual(raw["extension"]["key"], "[redacted]")

    def test_unquoted_json_rule_numbers_retain_exponent_and_precision(self):
        self.import_measurement()
        rules = self.folder / "rules.json"
        for token, run, code in [
            ("1e999999", "measured", 0), ("1", "measured", 0),
            ("0.999999999999999999999999999999999999", "measured", 1),
            ("1e-999999", "measured", 1), ("1", "missing", 2),
            ("1e99999999999999999999999", "measured", 2),
        ]:
            with self.subTest(token=token, run=run):
                rules.write_text('{"max_duration_ms": ' + token + '}', encoding="utf-8")
                self.cli("check", "--run", run, "--rules", rules, code=code)

    def test_invalid_bundle_does_not_create_target(self):
        archive = self.folder / "corrupt.zip"
        archive.write_bytes(b"invalid bundle")
        self.cli("bundle", "restore", archive, code=2)
        self.assertFalse(self.db.exists())

    def test_restore_span_conflict_rolls_back_schema_creation(self):
        import sqlite3
        self.import_measurement()
        archive = self.folder / "source.zip"
        self.cli("bundle", "pack", "-o", archive)
        self.db = self.folder / "target.sqlite"
        self.import_document({
            "format": "tracetrellis/1",
            "spans": [{"run_id": "measured", "trace_id": "t", "span_id": "s",
                       "name": "different", "service": "api"}],
        })
        self.cli("bundle", "restore", archive, code=2)
        with contextlib.closing(sqlite3.connect(self.db)) as connection:
            names = list(connection.execute("SELECT name FROM sqlite_schema WHERE type='table'"))
            self.assertEqual(names, [("spans",)])
        self.assertEqual(self.cli("list")[0]["name"], "different")

    def test_conflicting_records_with_valid_checksums_do_not_create_target(self):
        import hashlib
        import zipfile
        self.import_measurement()
        original = self.cli("list")[0]
        self.db = self.folder / "new.sqlite"
        archive = self.folder / "conflicting.zip"
        payloads = {
            "spans.json": json.dumps({
                "format": "tracetrellis/1", "spans": [original, {**original, "name": "changed"}],
            }).encode(),
            "queries.json": b'{"format": "tracetrellis/queries/1", "queries": {}}',
        }
        manifest = {"format": "tracetrellis/bundle/1", "files": {
            name: {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
            for name, raw in payloads.items()
        }}
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("manifest.json", json.dumps(manifest))
            for name, raw in payloads.items():
                bundle.writestr(name, raw)
        self.cli("bundle", "restore", archive, code=2)
        self.assertFalse(self.db.exists())
