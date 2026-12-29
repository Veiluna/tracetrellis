"""Check the local workload against SQLite, independently of the report code."""

import json
import sqlite3
import sys
import unittest
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis import db_demo, otlp


class DemoTests(unittest.TestCase):
    def inspect_document(self, document):
        traces = defaultdict(list)
        span_ids = set()
        for span in otlp.decode(document, "demo"):
            self.assertEqual(span["service"], "shop-api")
            self.assertEqual(span["otlp"]["scope"]["name"], "tracetrellis.synthetic")
            self.assertNotIn(span["span_id"], span_ids)
            span_ids.add(span["span_id"])
            traces[span["trace_id"]].append(span)
        counts = Counter()
        for spans in traces.values():
            root, handler, *reads = spans
            self.assertIsNone(root["parent_id"])
            self.assertEqual(root["otlp"]["span"]["kind"], 2)
            self.assertEqual(root["attributes"]["http.request.method"], "GET")
            route = root["attributes"]["http.route"]
            self.assertEqual(handler["parent_id"], root["span_id"])
            self.assertEqual(handler["otlp"]["span"]["kind"], 1)
            for read in reads:
                self.assertEqual(read["parent_id"], handler["span_id"])
                self.assertEqual(read["otlp"]["span"]["kind"], 1)
                self.assertEqual(read["attributes"], {"db.system.name": "sqlite"})
            counts[route, len(reads)] += 1
        return set(traces), counts

    def test_both_modes_match_actual_sqlite_reads(self):
        # Count statements outside the production trace callback.
        actual = []

        class ObservedConnection(sqlite3.Connection):
            def set_trace_callback(self, callback):
                if callback is not None:
                    actual.append(0)
                super().set_trace_callback(callback)

            def execute(self, sql, parameters=()):
                cursor = super().execute(sql, parameters)
                if sql.lstrip().upper().startswith("SELECT"):
                    actual[-1] += 1
                return cursor

        connect = sqlite3.connect

        def observe(database):
            self.assertEqual(database, ":memory:")
            return connect(database, factory=ObservedConnection)

        for mode, queries in [("regression", 21), ("fixed", 2)]:
            with self.subTest(mode=mode), patch.object(sqlite3, "connect", observe):
                actual.clear()
                before, after, metadata = db_demo.run_demo(mode)
                self.assertEqual(
                    metadata,
                    {
                        "mode": mode,
                        "orders": 20,
                        "requests_per_route": 20,
                        "equal_results": True,
                    },
                )
                first, baseline = self.inspect_document(before)
                second, candidate = self.inspect_document(after)
                self.assertTrue(first.isdisjoint(second))
                controls = {("/orders/{id}", 2): 20, ("/customers", 1): 20}
                self.assertEqual(baseline, {("/orders", 2): 20, **controls})
                self.assertEqual(candidate, {("/orders", queries): 20, **controls})
                self.assertEqual(actual, [2, queries] * 20 + [2, 2] * 20 + [1, 1] * 20)

    def test_both_loaders_return_every_order_and_its_own_items(self):
        expected = [(i, i, [f"sku-{i}-1", f"sku-{i}-2"]) for i in range(1, 21)]
        with closing(sqlite3.connect(":memory:")) as db:
            db_demo._seed(db)
            for lazy in (False, True):
                self.assertEqual(db_demo._request(db, "/orders", 1, lazy), expected)
                self.assertEqual(db_demo._request(db, "/orders/{id}", 7, lazy), expected[6:7])

    def test_extra_sqlite_read_changes_count_without_disclosing_data(self):
        request = db_demo._request

        def extra_read(db, route, order_id, lazy):
            if route == "/orders" and lazy:
                db.execute("SELECT ?", ("secret-value",)).fetchone()
            return request(db, route, order_id, lazy)

        with patch.object(db_demo, "_request", extra_read):
            _, candidate, _ = db_demo.run_demo("regression")
        self.assertEqual(self.inspect_document(candidate)[1]["/orders", 22], 20)
        self.assertNotRegex(
            json.dumps(candidate), r"(?i)secret-value|sku-|SELECT | FROM |/orders/\d"
        )

    def test_different_response_even_on_last_request_stops_demo(self):
        request = db_demo._request

        def missing_order(db, route, order_id, lazy):
            result = request(db, route, order_id, lazy)
            if route == "/orders" and order_id == 20:
                self.assertEqual(len(result), 20)
                if lazy:
                    return result[:-1]
            return result

        with patch.object(db_demo, "_request", missing_order), self.assertRaises(RuntimeError):
            db_demo.run_demo("regression")

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            db_demo.run_demo("other")
