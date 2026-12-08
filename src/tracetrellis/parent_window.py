"""Select local timing observations without copying span payloads."""
from .graph import key


def coordinates(span):
    return {
        "run_id": span["run_id"],
        "trace_id": span["trace_id"],
        "span_id": span["span_id"],
        "service": span["service"],
        "name": span["name"],
        "start_ns": span.get("start_ns"),
        "end_ns": span.get("end_ns"),
    }


def window_observations(spans, target):
    parent = next((span for span in spans if key(span) == target), None)
    if parent is None:
        return None
    children = [
        span for span in spans
        if key(span)[:2] == target[:2] and span.get("parent_id") == target[2]
    ]
    return report_window(parent, children)


def report_window(parent, children):
    target = key(parent)
    return {
        "parent": coordinates(parent),
        "children": [coordinates(child) for child in children if key(child) != target],
        "self_links": sum(key(child) == target for child in children),
    }


def trace_windows(spans, run_id, trace_id):
    parents = {}
    children = {}
    for span in spans:
        if span["run_id"] != run_id or span["trace_id"] != trace_id:
            continue
        parents[span["span_id"]] = span
        parent_id = span.get("parent_id")
        if parent_id is not None:
            children.setdefault(parent_id, []).append(span)
    return [
        report_window(span, group)
        for span_id, span in parents.items()
        if (group := children.get(span_id)) and any(child["span_id"] != span_id for child in group)
    ]
