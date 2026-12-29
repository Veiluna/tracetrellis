import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.errors import TraceError
from tracetrellis.importer import parse_document
from tracetrellis.store import Store


def make_span(sid="a", **changes):
    value = {"run_id": "run", "trace_id": "trace", "span_id": sid, "service": "api",
             "name": "request", "start_ns": 10, "end_ns": 30}
    value.update(changes)
    return value


def native(*spans):
    return {"format": "tracetrellis/1", "spans": list(spans)}


class PersistenceTests(unittest.TestCase):
    def test_import_persists_across_connections(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.sqlite"
            store = Store(path)
            store.add(parse_document(native(make_span())))
            store.close()
            store = Store(path)
            self.assertEqual(store.spans(), [make_span()])
            store.close()

    def test_invalid_time_rejected(self):
        with self.assertRaises(TraceError):
            parse_document(native(make_span(start_ns=True)))
        with self.assertRaises(TraceError):
            parse_document(native(make_span(start_ns=31)))


class TransactionTests(unittest.TestCase):
    def test_exact_duplicates_and_conflict_rollback(self):
        store = Store(":memory:")
        self.assertEqual(store.add([make_span()]), {"inserted": 1, "unchanged": 0})
        self.assertEqual(store.add([make_span()]), {"inserted": 0, "unchanged": 1})
        with self.assertRaises(TraceError):
            store.add([make_span("new"), make_span(name="conflict")])
        self.assertEqual(store.spans(), [make_span()])
        store.close()


class OtlpTests(unittest.TestCase):
    def test_resource_scope_and_nanoseconds(self):
        source = {"resourceSpans": [{"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "model"}}]}, "scopeSpans": [{"scope": {"name": "test"}, "spans": [{"traceId": "a" * 32, "spanId": "b" * 16, "name": "complete", "startTimeUnixNano": "1700000000000000001", "endTimeUnixNano": "1700000000000000010", "status": {"code": 2}, "events": [{"name": "exception", "timeUnixNano": "1700000000000000002", "attributes": [{"key": "exception.type", "value": {"stringValue": "Timeout"}}]}]}]}]}]}
        span = parse_document(source, "otlp-run")[0]
        self.assertEqual(span["service"], "model")
        self.assertEqual(span["end_ns"] - span["start_ns"], 9)
        self.assertEqual(span["status"], "error")
        self.assertEqual(span["events"][0]["at_ns"], 1700000000000000002)
        self.assertEqual(span["otlp"]["span"]["traceId"], "a" * 32)
        source["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["spanId"] = "wrong"
        with self.assertRaises(TraceError):
            parse_document(source)


class GraphTests(unittest.TestCase):
    def test_unordered_orphan_cycle(self):
        from tracetrellis.graph import forest
        data = [make_span("child", parent_id="root"), make_span("root"), make_span("orphan", parent_id="missing"), make_span("x", parent_id="y"), make_span("y", parent_id="x")]
        result = forest(data)
        self.assertEqual(next(n for n in result["nodes"] if n["span_id"] == "child")["depth"], 1)
        self.assertEqual(len(result["orphans"]), 1)
        self.assertEqual(len(result["cycles"]), 1)
        self.assertEqual(result, forest(list(reversed(data))))


class TimelineTests(unittest.TestCase):
    def test_nanosecond_stable_order_and_unknown(self):
        from tracetrellis.timeline import timeline
        events = [{"name": "first", "at_ns": 9007199254740993}, {"name": "second", "at_ns": 9007199254740993}, {"name": "unknown"}]
        result = timeline([make_span("b", events=events), make_span("a", events=[events[0]])])
        self.assertEqual([e["name"] for e in result], ["first", "first", "second", "unknown"])
        self.assertEqual([e["span_id"] for e in result[:2]], ["a", "b"])
        self.assertEqual(result[0]["at_ns"], 9007199254740993)


class StatusTests(unittest.TestCase):
    def test_unknown_unset_and_exception(self):
        from tracetrellis.health import inspect_span
        self.assertEqual(inspect_span(make_span())["status"], "unknown")
        self.assertEqual(inspect_span(make_span(status="unset"))["status"], "unset")
        result = inspect_span(make_span(status="ok", events=[{"name": "exception"}]))
        self.assertEqual(result, {"status": "ok", "failed": False, "exception_events": 1})
        self.assertTrue(inspect_span(make_span(status="error"))["failed"])


class QueryTests(unittest.TestCase):
    def test_composed_filters_exclude_unknown_duration(self):
        from tracetrellis.query import select
        data = [make_span("a", end_ns=10000010, status="ok"), make_span("b", end_ns=None, status="ok"), make_span("c", service="worker", end_ns=10000010, status="ok")]
        self.assertEqual([s["span_id"] for s in select(data, service="api", status="ok", min_ms="10")], ["a"])
        with self.assertRaises(TraceError):
            select(data, min_ms="NaN")


class ExportTests(unittest.TestCase):
    def test_unknown_fields_events_roundtrip(self):
        from tracetrellis.exporter import document
        value = make_span(attributes={"nested": {"future": [1, None]}}, events=[{"name": "event", "at_ns": 20, "future": {"value": True}}], future={"keep": 99})
        store = Store(":memory:")
        store.add(parse_document(native(value)))
        self.assertEqual(parse_document(document(store.spans())), [value])
        store.close()


class ServerTests(unittest.TestCase):
    def test_loopback_list_detail_and_host_boundary(self):
        import threading
        import urllib.error
        import urllib.request

        from tracetrellis.server import create_server
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.sqlite"
            store = Store(path)
            store.add([make_span(name="<script>alert(1)</script>")])
            store.close()
            server = create_server(path, 0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = "http://127.0.0.1:" + str(server.server_port)
                with urllib.request.urlopen(url + "/api/spans") as response:
                    payload = json.load(response)
                self.assertEqual(payload["spans"][0]["name"], "<script>alert(1)</script>")
                self.assertEqual(payload["spans"][0]["start_ns"], "10")
                request = urllib.request.Request(url + "/api/spans", headers={"Host": "evil.invalid"})
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(request)
                with error.exception:
                    self.assertEqual(error.exception.code, 403)
                with urllib.request.urlopen(url + "/app.js") as response:
                    self.assertIn(b"textContent", response.read())
            finally:
                server.shutdown()
                server.server_close()


class BrowserImportTests(unittest.TestCase):
    def test_preview_commit_and_csrf(self):
        import threading
        import urllib.error
        import urllib.request

        from tracetrellis.server import create_server
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.sqlite"
            server = create_server(path, 0)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = "http://127.0.0.1:" + str(server.server_port)
            def post(endpoint, body, token=True):
                headers = {"Content-Type": "application/json", "Origin": url}
                if token:
                    headers["X-TraceTrellis-Token"] = server.token
                request = urllib.request.Request(url + endpoint, json.dumps(body).encode(), headers)
                with urllib.request.urlopen(request) as response:
                    return json.load(response)
            try:
                body = {"document_text": json.dumps(native(make_span(start_ns=1700000000000000001, end_ns=1700000000000000009))), "run_id": "browser"}
                preview = post("/api/preview", body)
                self.assertEqual(preview["spans"], 1)
                store = Store(path)
                self.assertEqual(store.spans(), [])
                store.close()
                with self.assertRaises(urllib.error.HTTPError) as rejected:
                    post("/api/import", {**body, "digest": preview["digest"]}, False)
                rejected.exception.close()
                self.assertEqual(post("/api/import", {**body, "digest": preview["digest"]})["inserted"], 1)
                self.assertEqual(post("/api/import", {**body, "digest": preview["digest"]})["unchanged"], 1)
                with self.assertRaises(urllib.error.HTTPError) as changed:
                    post("/api/import", {**body, "digest": "changed"})
                changed.exception.close()
            finally:
                server.shutdown()
                server.server_close()


class WaterfallTests(unittest.TestCase):
    def test_concurrent_offsets_and_unknown(self):
        from tracetrellis.waterfall import waterfall
        result = waterfall([make_span("root", start_ns=100, end_ns=200), make_span("a", start_ns=120, end_ns=180), make_span("b", start_ns=130, end_ns=190), make_span("unknown", start_ns=None)])
        rows = {r["span_id"]: r for r in result["rows"]}
        self.assertEqual(rows["a"]["offset_pct"], 20)
        self.assertEqual(rows["b"]["offset_pct"], 30)
        self.assertEqual(rows["a"]["width_pct"], 60)
        self.assertIsNone(rows["unknown"]["width_pct"])


class CompareTests(unittest.TestCase):
    def test_service_operation_group_union(self):
        from tracetrellis.compare import compare
        data = [make_span("a", run_id="before"), make_span("b", run_id="after", end_ns=50), make_span("c", run_id="after", name="extra", end_ns=None)]
        result = compare(data, "before", "after")
        row = next(r for r in result["groups"] if r["name"] == "request")
        self.assertEqual(row["duration_delta_ns"], 20)
        extra = next(r for r in result["groups"] if r["name"] == "extra")
        self.assertIsNone(extra["before"])
        self.assertEqual(extra["after"]["unknown"], 1)
        with self.assertRaises(TraceError):
            compare(data, "absent", "after")


class StatisticsTests(unittest.TestCase):
    def test_nearest_rank_and_unknown_denominator(self):
        from tracetrellis.statistics import statistics
        result = statistics([make_span(str(i), start_ns=0, end_ns=i) for i in range(1, 21)] + [make_span("unknown", end_ns=None)])
        self.assertEqual(result, {"count": 21, "known": 20, "unknown": 1, "p50_ns": 10, "p95_ns": 19, "method": "nearest-rank"})
        self.assertIsNone(statistics([])["p95_ns"])


class TokenTests(unittest.TestCase):
    def test_partial_unknown_and_reported(self):
        from tracetrellis.tokens import token_usage
        data = [make_span("a", attributes={"gen_ai.usage.input_tokens": 10, "gen_ai.usage.output_tokens": 3}), make_span("b", attributes={"gen_ai.usage.input_tokens": 8}), make_span("c"), make_span("d", attributes={"gen_ai.usage.input_tokens": True})]
        result = token_usage(data)
        self.assertEqual((result["reported"], result["partial"], result["unknown"]), (1, 1, 2))
        self.assertEqual(result["reported_input_tokens"], 18)
        self.assertEqual(result["reported_output_tokens"], 3)
        self.assertEqual(result["invalid_fields"], 1)


class SelfTimeTests(unittest.TestCase):
    def test_union_clip_and_unknown_child(self):
        from tracetrellis.selftime import self_times
        spans = [make_span("p", start_ns=100, end_ns=200), make_span("a", parent_id="p", start_ns=80, end_ns=150), make_span("b", parent_id="p", start_ns=130, end_ns=170), make_span("c", parent_id="p", start_ns=190, end_ns=220)]
        row = next(r for r in self_times(spans) if r["span_id"] == "p")
        self.assertEqual(row["covered_child_ns"], 80)
        self.assertEqual(row["self_ns"], 20)
        spans.append(make_span("u", parent_id="p", start_ns=None))
        row = next(r for r in self_times(spans) if r["span_id"] == "p")
        self.assertIsNone(row["self_ns"])
        self.assertEqual(row["self_upper_bound_ns"], 20)
        self.assertEqual(row["unknown_children"], 1)


class SavedQueryTests(unittest.TestCase):
    def test_reopen_and_rerun_current_data(self):
        from tracetrellis.saved import list_queries, run_query, save_query
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.sqlite"
            store = Store(path)
            save_query(store, "slow", {"service": "api", "min_ms": "1"})
            store.close()
            store = Store(path)
            store.add([make_span("a", end_ns=2000010)])
            self.assertEqual(len(run_query(store, "slow")), 1)
            store.add([make_span("b", end_ns=3000010)])
            self.assertEqual(len(run_query(store, "slow")), 2)
            self.assertEqual(list_queries(store)["slow"]["min_ms"], "1")
            store.close()


class RedactionTests(unittest.TestCase):
    def test_events_metadata_and_original_unchanged(self):
        from tracetrellis.redaction import redact
        original = make_span(name="private operation", status_message="secret", attributes={"user.email": "a@example.invalid", "keep": 1}, events=[{"name": "secret event", "attributes": {"user.email": "b@example.invalid"}}], otlp={"span": {"name": "secret", "events": [{"name": "secret", "attributes": [{"key": "user.email", "value": {"stringValue": "c@example.invalid"}}]}]}})
        copy = redact([original], ["user.email"])[0]
        self.assertNotIn("@example.invalid", json.dumps(copy))
        self.assertEqual(copy["name"], "[redacted]")
        self.assertEqual(copy["attributes"]["keep"], 1)
        self.assertEqual(original["attributes"]["user.email"], "a@example.invalid")
        self.assertEqual(original["events"][0]["name"], "secret event")


class ReportTests(unittest.TestCase):
    def test_offline_report_escapes_untrusted_text(self):
        from tracetrellis.report import render_report
        html = render_report([make_span("a", run_id="before", name="<img src=x onerror=alert(1)>"), make_span("b", run_id="after", name="<img src=x onerror=alert(1)>")], "before", "after")
        self.assertIn("&lt;img", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<script", html)
        self.assertIn("已知 / 未知", html)
        self.assertIn("nearest-rank", html)


class RuleTests(unittest.TestCase):
    def test_codes_pass_violation_unknown_invalid(self):
        from tracetrellis.rules import evaluate
        self.assertEqual(evaluate([make_span(status="ok")], {"max_errors": 0, "max_duration_ms": 1})["exit_code"], 0)
        self.assertEqual(evaluate([make_span(status="error")], {"max_errors": 0})["exit_code"], 1)
        self.assertEqual(evaluate([make_span(end_ns=None)], {"max_duration_ms": 1})["exit_code"], 2)
        self.assertEqual(evaluate([], {"max_errors": 0})["exit_code"], 2)
        with self.assertRaises(TraceError):
            evaluate([make_span()], {"max_errors": True})
        with self.assertRaises(TraceError):
            evaluate([make_span()], {"unsupported": 1})


class BundleTests(unittest.TestCase):
    def test_restore_fresh_notebook_and_reject_tamper(self):
        import zipfile

        from tracetrellis.bundle import pack, restore
        from tracetrellis.saved import run_query, save_query
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "investigation.zip"
            source = Store(":memory:")
            source.add([make_span(events=[{"name": "e", "at_ns": 20}])])
            save_query(source, "api", {"service": "api"})
            pack(source, path)
            target = Store(":memory:")
            self.assertEqual(restore(target, path)["inserted"], 1)
            self.assertEqual(target.spans(), source.spans())
            self.assertEqual(len(run_query(target, "api")), 1)
            self.assertEqual(restore(target, path)["unchanged"], 1)
            with zipfile.ZipFile(path) as archive:
                entries = {n: archive.read(n) for n in archive.namelist()}
            entries["spans.json"] += b" "
            with zipfile.ZipFile(path, "w") as archive:
                for name, data in entries.items():
                    archive.writestr(name, data)
            clean = Store(":memory:")
            with self.assertRaises(TraceError):
                restore(clean, path)
            self.assertEqual(clean.spans(), [])
            clean.close()
            target.close()
            source.close()

    def test_query_conflict_rolls_back_spans(self):
        from tracetrellis.bundle import pack, restore
        from tracetrellis.saved import save_query
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.zip"
            source, target = Store(":memory:"), Store(":memory:")
            source.add([make_span()])
            save_query(source, "focus", {"service": "api"})
            save_query(target, "focus", {"service": "other"})
            pack(source, path)
            with self.assertRaises(TraceError):
                restore(target, path)
            self.assertEqual(target.spans(), [])
            source.close()
            target.close()
