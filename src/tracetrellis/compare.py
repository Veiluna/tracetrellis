"""Compare two runs by service/operation, disclosing missing groups."""
from .errors import TraceError
from .health import inspect_span
from .model import duration_ns


def aggregate(spans):
    groups = {}
    for span in spans:
        identity = (span["service"], span["name"])
        group = groups.setdefault(identity, {"count": 0, "known": 0, "unknown": 0, "total_duration_ns": 0, "errors": 0})
        group["count"] += 1
        group["errors"] += int(inspect_span(span)["failed"])
        duration = duration_ns(span)
        if duration is None:
            group["unknown"] += 1
        else:
            group["known"] += 1
            group["total_duration_ns"] += duration
    for group in groups.values():
        if not group["known"]:
            group["total_duration_ns"] = None
    from .statistics import statistics
    for identity, group in groups.items():
        group.update(statistics([s for s in spans if (s["service"], s["name"]) == identity]))
    return groups


def compare(spans, before, after):
    runs = {s["run_id"] for s in spans}
    if before == after or before not in runs or after not in runs:
        raise TraceError("Choose two different existing runs")
    left = aggregate([s for s in spans if s["run_id"] == before])
    right = aggregate([s for s in spans if s["run_id"] == after])
    rows = []
    for service, name in sorted(left.keys() | right.keys()):
        a, b = left.get((service, name)), right.get((service, name))
        known = a is not None and b is not None and a["total_duration_ns"] is not None and b["total_duration_ns"] is not None
        rows.append({"service": service, "name": name, "before": a, "after": b, "duration_delta_ns": b["total_duration_ns"] - a["total_duration_ns"] if known else None})
    return {"before": before, "after": after, "groups": rows}
