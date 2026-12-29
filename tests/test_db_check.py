"""End-to-end contracts for the two-export database call check."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.cli import main


def attributes(**items):
    return [{"key": key, "value": {"stringValue": value}} for key, value in items.items()]


def span(trace, sid, parent=None, *, kind=1, **fields):
    value = {
        "traceId": f"{trace:032x}",
        "spanId": f"{sid:016x}",
        "name": "private-order-value",
        "kind": kind,
        "attributes": attributes(**fields),
    }
    if parent is not None:
        value["parentSpanId"] = f"{parent:016x}"
    return value


def request(trace, count, route="/orders", method="GET"):
    root = span(trace, 1, kind=2, **{"http.route": route, "http.request.method": method})
    return [
        root,
        span(trace, 2, 1),
        *[
            span(
                trace,
                i + 3,
                2,
                kind=3,
                **{"db.system.name": "postgresql", "db.query.text": "SECRET QUERY"},
            )
            for i in range(count)
        ],
    ]


def document(spans, service="shop"):
    return {
        "resourceSpans": [
            {
                "resource": {"attributes": attributes(**{"service.name": service})},
                "scopeSpans": [{"spans": spans}],
            }
        ]
    }


def batch(first, counts, route="/orders"):
    return [item for i, n in enumerate(counts) for item in request(first + i, n, route)]


class DatabaseCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.left = self.root / "baseline.json"
        self.right = self.root / "candidate.json"
        self.db = self.root / "never-created.sqlite"
        self.report = self.root / "result.html"

    def call(self, *args):
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(["--db", str(self.db), "db-check", *map(str, args)])
            except SystemExit as exc:
                code = exc.code
        self.assertFalse(self.db.exists())
        self.assertNotIn("SECRET QUERY", out.getvalue() + err.getvalue())
        self.assertNotIn("private-order-value", out.getvalue() + err.getvalue())
        return code, out.getvalue(), err.getvalue()

    def compare(self, before, after, *args, expected=0):
        for path, data in [(self.left, before), (self.right, after)]:
            if isinstance(data, list):
                data = document(data)
            if not isinstance(data, str):
                data = json.dumps(data, ensure_ascii=False, indent=2)
            path.write_text(data, encoding="utf-8")
        code, text, error = self.call(self.left, self.right, *args)
        self.assertEqual(code, expected, error)
        self.assertFalse(error, error)
        result = json.loads(text)
        self.assertEqual(result["format"], "tracetrellis-db-check/1")
        self.assertEqual(result["exit_code"], code)
        self.assertEqual(result["state"], ["pass", "fail", "unknown"][code])
        self.assertIsNone(result["demo"])
        return result

    def test_per_request_not_total_and_nearest_rank(self):
        left = batch(1, [2] * 20)
        right = batch(100, [2] * 38 + [6, 9])
        result = self.compare(left, right)
        (row,) = result["groups"]
        self.assertEqual(row["baseline"]["db_spans"], 40)
        self.assertEqual(
            row["candidate"],
            {
                "requests": 40,
                "db_spans": 91,
                "zero_requests": 0,
                "p50": 2,
                "p95": 2,
                "max": 9,
                "distribution": [[2, 38], [6, 1], [9, 1]],
            },
        )
        self.assertEqual(row["reason"], "within_budget")
        self.assertEqual(
            result["policy"],
            {
                "min_requests": 20,
                "max_extra": 0,
                "service": None,
                "route": None,
            },
        )

    def test_inclusive_budget_and_a_measured_breach_outranks_a_missing_group(self):
        left = batch(1, [2] * 20)
        right = batch(101, [4] * 20)
        ok = self.compare(left, right, "--max-extra", "2")
        self.assertEqual(ok["groups"][0]["limit"], 4)
        result = self.compare(
            left, right + request(222, 1, "/other"), "--max-extra", "1", expected=1
        )
        row, missing = result["groups"]
        self.assertEqual((row["delta"], row["limit"], row["reason"]), (2, 3, "over_budget"))
        self.assertEqual(missing["reason"], "missing_baseline")
        self.assertIsNone(missing["baseline"])
        self.assertIsNone(missing["delta"])
        self.assertIsNone(missing["limit"])

    def test_interleaved_batches_same_ids_in_different_traces_and_redelivery(self):
        first, second = request(1, 1), request(2, 2)
        parts = [
            document(first[1:] + second[1:]),
            document(second[:1] + first[:1]),
            document(first),
        ]
        before = "\ufeff\n" + "\n\n".join(json.dumps(part) for part in parts)
        result = self.compare(before, request(11, 2), "--min-requests", "1")
        self.assertEqual(
            result["baseline"],
            {
                "spans": 7,
                "duplicates": 3,
                "unattributed": 0,
                "incomplete": 0,
                "requests": 2,
            },
        )
        self.assertEqual(result["groups"][0]["baseline"]["distribution"], [[1, 1], [2, 1]])
        self.assertNotIn(first[0]["traceId"], json.dumps(result))

    def test_nested_servers_legacy_names_and_internal_sqlite(self):
        outer = request(1, 1)
        inner = [
            span(1, 8, 2, kind=2, **{"http.route": "/items", "http.method": "POST"}),
            span(1, 9, 8, **{"db.system": "sqlite"}),
        ]
        before = {
            "resourceSpans": document(outer)["resourceSpans"]
            + document(inner, "items")["resourceSpans"]
        }
        after = request(2, 2)
        result = self.compare(before, after, "--min-requests", "1", expected=1)
        groups = {r["route"]: r for r in result["groups"]}
        self.assertEqual(groups["/orders"]["baseline"]["p95"], 1)
        self.assertEqual(groups["/items"]["baseline"]["p95"], 1)
        self.assertEqual(groups["/items"]["method"], "POST")
        self.assertEqual(groups["/items"]["service"], "items")
        self.assertEqual(groups["/items"]["reason"], "missing_candidate")
        filtered = self.compare(
            before,
            after,
            "--service",
            "shop",
            "--route",
            "/orders",
            "--min-requests",
            "1",
            expected=1,
        )
        self.assertEqual(len(filtered["groups"]), 1)
        self.assertEqual(filtered["baseline"]["requests"], 1)
        self.assertEqual(filtered["baseline"]["unattributed"], 0)

    def test_insufficient_sample_missing_data_and_empty_selection_cannot_pass(self):
        left = request(1, 1)
        right = request(2, 1)
        too_few = self.compare(left, right, expected=2)
        self.assertEqual(too_few["groups"][0]["reason"], "too_few_requests")
        absent = self.compare(left, request(2, 0), "--min-requests", "1", expected=2)
        self.assertEqual(absent["groups"][0]["reason"], "no_db_evidence")
        self.assertEqual(absent["groups"][0]["candidate"]["zero_requests"], 1)
        self.assertIsNone(absent["groups"][0]["delta"])
        filtered = self.compare(left, right, "--route", "/unknown", expected=2)
        self.assertEqual(filtered["groups"], [])
        empty = self.compare([], [], expected=2)
        self.assertEqual(empty["groups"], [])

    def test_orphans_dont_jump_between_traces_or_silently_drop_from_the_gate(self):
        other = span(3, 3, 2, kind=3, **{"db.system": "mysql"})
        result = self.compare(
            request(1, 1), request(2, 1) + [other], "--min-requests", "1", expected=2
        )
        self.assertEqual(result["candidate"]["unattributed"], 1)
        self.assertEqual(result["groups"][0]["candidate"]["p95"], 1)
        self.assertEqual(result["groups"][0]["reason"], "incomplete_trace")

    def test_cycles_and_dropped_attributes_block_pass(self):
        for extra in [
            [span(4, 4, 5), span(4, 5, 4, kind=3, **{"db.system": "mysql"})],
            [span(4, 4, 4)],
            [dict(span(4, 4), droppedAttributesCount=2)],
        ]:
            with self.subTest(extra=extra):
                result = self.compare(
                    request(1, 1), request(2, 1) + extra, "--min-requests", "1", expected=2
                )
                self.assertGreater(result["candidate"]["incomplete"], 0)

    def test_a_dropped_resource_field_can_hide_the_namespace(self):
        left, right = document(request(1, 1)), document(request(2, 1))
        resource = right["resourceSpans"][0]["resource"]
        resource["droppedAttributesCount"] = 1
        result = self.compare(left, right, "--min-requests", "1", expected=2)
        self.assertEqual(result["groups"][0]["reason"], "incomplete_trace")
        for batch_input in (left, right):
            batch_input["resourceSpans"][0]["resource"]["attributes"].extend(
                attributes(**{"service.namespace": "test-team"})
            )
        self.compare(left, right, "--min-requests", "1")

    def test_lost_namespace_is_unknown_not_a_known_cross_namespace_conflict(self):
        known = document(request(1, 1))
        known["resourceSpans"][0]["resource"]["attributes"].extend(
            attributes(**{"service.namespace": "billing"})
        )
        lost = document(request(2, 1))
        lost["resourceSpans"][0]["resource"]["droppedAttributesCount"] = 1
        for position, (baseline, candidate) in enumerate(((known, lost), (lost, known))):
            html = self.root / f"missing-{position}.html"
            result = self.compare(
                baseline, candidate, "--min-requests", "1", "--html", html, expected=2
            )
            self.assertEqual(result["groups"][0]["reason"], "incomplete_trace")
            self.assertIsNone(result["groups"][0]["delta"])
            self.assertIn("证据不足", html.read_text(encoding="utf-8"))

        # An unknown entry must not erase a known conflict in the same input.
        other = document(request(3, 1))
        other["resourceSpans"][0]["resource"]["attributes"].extend(
            attributes(**{"service.namespace": "catalog"})
        )
        mixed = {"resourceSpans": lost["resourceSpans"] + other["resourceSpans"]}
        self.left.write_text(json.dumps(known), encoding="utf-8")
        self.right.write_text(json.dumps(mixed), encoding="utf-8")
        code, output, error = self.call(self.left, self.right, "--min-requests", "1")
        self.assertEqual((code, output), (2, ""))
        self.assertIn("namespace", error)

    def test_incomplete_route_never_falls_back_to_url_or_span_name(self):
        root = span(3, 1, kind=2, **{"http.method": "GET", "url.path": "/orders/SECRET QUERY"})
        result = self.compare(
            request(1, 1), request(2, 1) + [root], "--min-requests", "1", expected=2
        )
        self.assertEqual(result["candidate"]["incomplete"], 1)
        self.assertEqual(len(result["groups"]), 1)

    def test_partial_missing_db_traces_and_sampling_gaps_cannot_pass(self):
        first = batch(1, [1] * 20)
        second = batch(101, [1] * 19 + [0])
        (row,) = self.compare(first, second, expected=2)["groups"]
        self.assertEqual(row["reason"], "no_db_evidence")
        self.assertEqual(row["candidate"]["zero_requests"], 1)
        self.assertIsNone(row["delta"])

    def test_incomplete_db_or_http_markers_never_disappear_from_evidence(self):
        for attrs in (
            {"db.query.text": "SECRET QUERY"},
            {"db.statement": "SECRET QUERY"},
            {"db.operation.name": "SELECT"},
            {"db.operation": "select"},
        ):
            with self.subTest(attrs=attrs):
                extra = span(2, 4, 2, kind=3, **attrs)
                result = self.compare(
                    request(1, 1), request(2, 1) + [extra], "--min-requests", "1", expected=2
                )
                self.assertEqual(result["candidate"]["incomplete"], 1)
                self.assertEqual(result["groups"][0]["reason"], "incomplete_trace")
        unknown_http = span(3, 1, kind=2, **{"http.response.status_code": "200", "url.path": "/"})
        result = self.compare(
            request(1, 1), request(2, 1) + [unknown_http], "--min-requests", "1", expected=2
        )
        self.assertEqual(result["candidate"]["incomplete"], 1)

    def test_unknown_service_and_other_method_cannot_define_a_comparison(self):
        for service, method in [
            ("unknown_service", "GET"),
            ("unknown_service:python", "GET"),
            ("shop", "_OTHER"),
        ]:
            with self.subTest(service=service, method=method):
                result = self.compare(
                    document(request(1, 1, method=method), service),
                    document(request(2, 1, method=method), service),
                    "--min-requests",
                    "1",
                    expected=2,
                )
                self.assertEqual(result["groups"], [])
                self.assertEqual(result["candidate"]["incomplete"], 1)

    def test_route_values_cannot_smuggle_a_query_into_the_filter_or_group_label(self):
        for route in [
            "/orders?PRIVATE",
            "/orders?key=PRIVATE",
            "/orders#PRIVATE",
            "https://PRIVATE/orders",
            "//PRIVATE/orders",
            "/orders/:id?PRIVATE",
        ]:
            with self.subTest(route=route):
                result = self.compare(
                    request(1, 1, route), request(2, 1, route), "--min-requests", "1", expected=2
                )
                self.assertNotIn("PRIVATE", json.dumps(result))
                code, out, err = self.call(self.left, self.right, "--route", route)
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertNotIn("PRIVATE", err)
        route = "/orders/:id?"
        result = self.compare(
            request(1, 1, route), request(2, 1, route), "--min-requests", "1", "--route", route
        )
        self.assertEqual(result["groups"][0]["route"], route)

    def test_namespace_mismatch_or_private_identity_does_not_merge(self):
        west = document(request(1, 1))
        east = document(request(2, 1))
        for doc, namespace in [(west, "west"), (east, "east")]:
            doc["resourceSpans"][0]["resource"]["attributes"].extend(
                attributes(**{"service.namespace": namespace})
            )
        self.left.write_text(json.dumps(west), encoding="utf-8")
        self.right.write_text(json.dumps(east), encoding="utf-8")
        code, output, error = self.call(self.left, self.right, "--min-requests", "1")
        self.assertEqual((code, output), (2, ""))
        self.assertIn("namespace", error)
        for service, method in [("https://PRIVATE/a", "GET"), ("shop", "GET /?token=PRIVATE")]:
            result = self.compare(
                document(request(1, 1, method=method), service),
                document(request(2, 1, method=method), service),
                "--min-requests",
                "1",
                expected=2,
            )
            self.assertNotIn("PRIVATE", json.dumps(result))
        code, output, error = self.call(self.left, self.right, "--service", "https://PRIVATE")
        self.assertEqual((code, output), (2, ""))
        self.assertNotIn("PRIVATE", error)

    def test_namespace_default_and_optional_route_parameters(self):
        for route in ("/orders/{id?}", "/orders/:id?/items", "/orders/{id:int?}"):
            with self.subTest(route=route):
                first = document(request(1, 1, route))
                first["resourceSpans"][0]["resource"]["attributes"].extend(
                    attributes(**{"service.namespace": ""})
                )
                result = self.compare(
                    first, request(2, 1, route), "--min-requests", "1", "--route", route
                )
                self.assertEqual(result["groups"][0]["route"], route)

    def test_same_name_in_two_namespaces_with_competing_distributions_is_ambiguous(self):
        for path, start, count in [(self.left, 1, 1), (self.right, 201, 5)]:
            resources = []
            for namespace, offset, calls in [("west", 0, count), ("east", 100, 10)]:
                resource = document(batch(start + offset, [calls] * 20))["resourceSpans"][0]
                resource["resource"]["attributes"].extend(
                    attributes(**{"service.namespace": namespace})
                )
                resources.append(resource)
            path.write_text(json.dumps({"resourceSpans": resources}), encoding="utf-8")
        code, text, error = self.call(self.left, self.right)
        self.assertEqual((code, text), (2, ""))
        self.assertIn("namespace", error)

    def test_service_filter_excludes_other_services_but_cannot_relabel_their_database(self):
        before = document(request(1, 1))
        after = document(request(2, 3))
        other = [
            span(5, 1, kind=2, **{"http.method": "GET"}),
            span(5, 2, kind=3, **{"db.system": "sqlite"}),
        ]
        after["resourceSpans"].extend(document(other, "unrelated")["resourceSpans"])
        result = self.compare(before, after, "--service", "shop", "--min-requests", "1", expected=1)
        self.assertEqual(result["candidate"]["incomplete"], 0)
        self.assertEqual(result["candidate"]["unattributed"], 0)
        cross = document(request(2, 0))
        cross["resourceSpans"].extend(document(request(2, 1)[2:], "other")["resourceSpans"])
        result = self.compare(before, cross, "--min-requests", "1", expected=2)
        self.assertEqual(result["candidate"]["unattributed"], 1)

    def test_filtered_report_keeps_file_totals_and_narrows_the_request_count(self):
        a = document(request(1, 1))
        other = document(request(2, 1), "unrelated")
        batches = "\n".join(json.dumps(part) for part in (a, other, other))
        result = self.compare(batches, request(3, 1), "--service", "shop", "--min-requests", "1")
        self.assertEqual(result["baseline"]["requests"], 1)
        self.assertEqual(result["baseline"]["spans"], 6)
        self.assertEqual(result["baseline"]["duplicates"], 3)

    def test_cli_can_redirect_unicode_service_names_to_a_narrow_pipe(self):
        name = "订单-🛒"
        for path, offset in [(self.left, 1), (self.right, 101)]:
            path.write_text(json.dumps(document(batch(offset, [1] * 20), name)), encoding="utf-8")
        raw = io.BytesIO()
        with io.TextIOWrapper(raw, encoding="ascii", write_through=True) as out:
            with redirect_stdout(out):
                code = main(["db-check", str(self.left), str(self.right)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(raw.getvalue())["groups"][0]["service"], name)

    def test_obviously_missing_kind_or_query_in_route_never_produces_a_green_check(self):
        for extra in [
            span(4, 4, kind=0, **{"db.system.name": "mysql"}),
            span(4, 4, kind=0, **{"http.method": "GET"}),
            span(
                4, 4, kind=2, **{"http.method": "GET", "http.route": "/orders?token=SECRET QUERY"}
            ),
        ]:
            with self.subTest(kind=extra["kind"]):
                result = self.compare(
                    request(1, 1), request(2, 1) + [extra], "--min-requests", "1", expected=2
                )
                self.assertEqual(result["candidate"]["incomplete"], 1)
                self.assertEqual(len(result["groups"]), 1)

    def test_invalid_utf8_blank_html_and_existing_files_are_handled_cleanly(self):
        self.left.write_bytes(b"\xff")
        self.right.write_text("{}", encoding="utf-8")
        for args in [(self.left, self.right), ("--demo", "fixed", "--html", "")]:
            code, text, error = self.call(*args)
            self.assertEqual(code, 2)
            self.assertFalse(text)
            self.assertTrue(error)
            self.assertNotIn(str(self.root), error)
        self.report.write_text("preserve", encoding="utf-8")
        code, _, error = self.call("--demo", "fixed", "--html", self.report)
        self.assertEqual(code, 2)
        self.assertIn("已存在", error)
        self.assertEqual(self.report.read_text(encoding="utf-8"), "preserve")

    def test_deep_parent_walk_is_iterative(self):
        first = request(1, 0) + [span(1, n, n - 1) for n in range(3, 1505)]
        first.append(span(1, 1505, 1504, kind=3, **{"db.system.name": "postgresql"}))
        result = self.compare(first[::-1], request(2, 1), "--min-requests", "1")
        self.assertEqual(result["groups"][0]["baseline"]["p95"], 1)

    def test_conflict_invalid_json_oversharing_and_reused_trace_are_rejected(self):
        self.left.write_text(json.dumps(document(request(1, 1))), encoding="utf-8")
        for value in [
            document(request(1, 1)),
            document(request(2, 1) + [span(2, 1)]),
            document([span(3, 1, kind=True)]),
            document([span(4, 1, kind=3, **{"db.system.name": "db", "db.system": "other"})]),
            '{"resourceSpans": [], "resourceSpans": []}',
            '{"resourceSpans": []}\nSECRET QUERY',
            '{"resourceSpans": [], "debug": NaN}',
            '{"format":"tracetrellis/1", "spans":[]}',
            "",
            "[]",
        ]:
            with self.subTest(value=str(value)[:40]):
                text = value if isinstance(value, str) else json.dumps(value)
                self.right.write_text(text, encoding="utf-8")
                code, out, err = self.call(self.left, self.right, "--html", self.report)
                self.assertEqual(code, 2)
                self.assertFalse(out)
                self.assertTrue(err)
                self.assertFalse(self.report.exists())

    def test_demo_conflicts_existing_output_and_invalid_modes(self):
        self.report.write_text("keep", encoding="utf-8")
        for args in [
            (),
            ("--demo", "regression", self.left, self.right),
            ("--demo", "fixed", "--min-requests", "0"),
            ("--demo", "fixed", "--max-extra", "-1"),
            ("--demo", "fixed", "--route", " "),
            ("--demo", "fixed", "--html", self.report),
            ("--demo", "fixed", "--html", str(self.db) + "-wal"),
        ]:
            with self.subTest(args=args):
                code, out, err = self.call(*args)
                self.assertEqual(code, 2)
                self.assertFalse(out)
                self.assertTrue(err)
                self.assertEqual(self.report.read_text(encoding="utf-8"), "keep")
                self.assertFalse(Path(str(self.db) + "-wal").exists())

    def test_demo_cli_writes_offline_report_and_fixed_passes(self):
        for mode, expected, p95 in [("regression", 1, 21), ("fixed", 0, 2)]:
            path = self.root / (mode + ".html")
            code, text, error = self.call("--demo", mode, "--html", path)
            self.assertEqual(code, expected, error)
            result = json.loads(text)
            self.assertEqual(result["demo"]["mode"], mode)
            self.assertTrue(result["demo"]["equal_results"])
            row = next(r for r in result["groups"] if r["route"] == "/orders")
            self.assertEqual((row["baseline"]["p95"], row["candidate"]["p95"]), (2, p95))
            self.assertIn("zh-CN", path.read_text(encoding="utf-8"))
