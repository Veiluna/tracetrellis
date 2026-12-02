"""Exclusive duration from the clipped union of direct child intervals."""
from .graph import forest, key
from .model import duration_ns


def self_times(spans):
    result = []
    cyclic = {key(node) for node in forest(spans)["nodes"] if node["depth"] is None}
    for parent in spans:
        children = [s for s in spans if s["run_id"] == parent["run_id"] and s["trace_id"] == parent["trace_id"] and s.get("parent_id") == parent["span_id"]]
        unknown = sum(duration_ns(s) is None for s in children)
        total = duration_ns(parent)
        covered = None
        upper = None
        invalid_graph = key(parent) in cyclic
        if total is not None and not invalid_graph:
            intervals = sorted((max(parent["start_ns"], s["start_ns"]), min(parent["end_ns"], s["end_ns"])) for s in children if duration_ns(s) is not None)
            merged = []
            for start, end in intervals:
                if end <= start:
                    continue
                if merged and start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
                else:
                    merged.append((start, end))
            covered = sum(end - start for start, end in merged)
            upper = total - covered
        result.append({"run_id": parent["run_id"], "trace_id": parent["trace_id"], "span_id": parent["span_id"], "duration_ns": total, "covered_child_ns": covered, "self_ns": upper if not unknown else None, "self_upper_bound_ns": upper, "unknown_children": unknown, "diagnostics": ["cyclic_ancestry"] if invalid_graph else []})
    return result
