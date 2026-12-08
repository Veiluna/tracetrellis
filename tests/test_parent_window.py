import unittest

from tracetrellis.parent_window import trace_windows, window_observations


def observation(run, trace, span, parent=None, start=9007199254741100, end=None):
    return {"run_id": run, "trace_id": trace, "span_id": span, "parent_id": parent,
            "service": "synthetic", "name": "synthetic", "start_ns": start, "end_ns": end,
            "attributes": {"sample": "omit" }, "events": [{"name": "sample"}]}


class ParentWindowTests(unittest.TestCase):
    def test_observations_isolate_composite_identity_and_omit_payload(self):
        parent = observation("a", "t", "root", "root")
        direct = observation("a", "t", "direct", "root")
        other_run = observation("b", "t", "wrong1", "root")
        other_trace = observation("a", "other", "wrong2", "root")
        descendant = observation("a", "t", "deep", "direct")
        result = window_observations([parent, direct, descendant, other_run, other_trace], ("a", "t", "root"))
        self.assertEqual(["direct"], [child["span_id"] for child in result["children"]])
        self.assertEqual(result["children"][0]["start_ns"], 9007199254741100)
        self.assertIsNone(result["children"][0]["end_ns"])
        self.assertEqual(result["self_links"], 1)
        self.assertNotIn("attributes", result["parent"])
        self.assertNotIn("events", result["children"][0])

    def test_missing_parent_is_unknown(self):
        self.assertIsNone(window_observations([], ("a", "t", "root")))

    def test_trace_scan_excludes_self_only_span(self):
        self_only = observation("a", "t", "self-only", "self-only")
        parent = observation("a", "t", "parent", "parent")
        child = observation("a", "t", "child", "parent")
        parents = trace_windows([self_only, parent, child], "a", "t")
        self.assertEqual(["parent"], [row["parent"]["span_id"] for row in parents])
        self.assertEqual(parents[0]["self_links"], 1)
        self.assertEqual(["child"], [row["span_id"] for row in parents[0]["children"]])
