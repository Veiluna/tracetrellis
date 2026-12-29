"""Regression tests for comparisons with many distinct operations."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.compare import aggregate


class CompareAggregationTests(unittest.TestCase):
    def test_one_pass_for_all_service_operation_groups(self):
        visited = []

        class Spans:
            def __iter__(self):
                for n in range(1200):
                    visited.append(n)
                    yield {
                        "service": "shop",
                        "name": f"route-{n % 300}",
                        "start_ns": 2**60,
                        "end_ns": 2**60 + n,
                    }

        groups = aggregate(Spans())
        self.assertEqual(len(groups), 300)
        self.assertEqual(groups["shop", "route-0"]["p95_ns"], 900)
        self.assertEqual(len(visited), 1200)

    def test_mixed_unknown_zero_and_explicit_errors(self):
        rows = [
            {"service": "a", "name": "list", "start_ns": 0, "end_ns": 0},
            {"service": "a", "name": "list", "start_ns": 1, "end_ns": 10},
            {"service": "a", "name": "list", "status": "error"},
            {"service": "b", "name": "list", "status": "unset"},
        ]
        groups = aggregate(iter(rows))
        self.assertEqual(
            groups["a", "list"],
            {
                "count": 3,
                "known": 2,
                "unknown": 1,
                "errors": 1,
                "total_duration_ns": 9,
                "p50_ns": 0,
                "p95_ns": 9,
                "method": "nearest-rank",
            },
        )
        self.assertEqual(
            groups["b", "list"],
            {
                "count": 1,
                "known": 0,
                "unknown": 1,
                "errors": 0,
                "total_duration_ns": None,
                "p50_ns": None,
                "p95_ns": None,
                "method": "nearest-rank",
            },
        )
        self.assertEqual(aggregate([]), {})
