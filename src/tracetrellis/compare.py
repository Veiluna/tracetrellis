"""Compare two runs by service/operation, disclosing missing groups."""
from collections import defaultdict

from .errors import TraceError
from .health import inspect_span
from .model import duration_ns
from .statistics import statistics


def aggregate(spans):
    # Partition once. Scanning the input again for each operation also
    # produced empty percentiles for single-use iterators.
    buckets = defaultdict(list)
    for span in spans:
        buckets[span["service"], span["name"]].append(span)
    groups = {}
    for identity, batch in buckets.items():
        stats = statistics(batch)
        total = sum(t for s in batch if (t := duration_ns(s)) is not None)
        groups[identity] = {
            "count": stats["count"],
            "known": stats["known"],
            "unknown": stats["unknown"],
            "total_duration_ns": total if stats["known"] else None,
            "errors": sum(inspect_span(s)["failed"] for s in batch),
            "p50_ns": stats["p50_ns"],
            "p95_ns": stats["p95_ns"],
            "method": stats["method"],
        }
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
