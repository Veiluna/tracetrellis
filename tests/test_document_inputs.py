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
