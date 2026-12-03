"""Offline diagnostics over imported spans; no inferred measurements."""

from collections import Counter, defaultdict

from .errors import TraceError
from .graph import forest, key
from .model import duration_ns, validate_span


def identity(span):
    return dict(zip(("run_id", "trace_id", "span_id"), key(span)))


def parents(spans):
    index = {key(s): s for s in spans}
    return [
        (index.get((s["run_id"], s["trace_id"], s.get("parent_id"))), s)
        for s in spans
        if s.get("parent_id") and s["parent_id"] != s["span_id"]
    ]


def counts(rows, fields):
    tally = Counter(tuple(r.get(f) for f in fields) for r in rows)
    return [
        dict(zip(fields, k), count=v) for k, v in sorted(tally.items(), key=lambda p: repr(p[0]))
    ]


def percentile(values, percent):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[(len(ordered) * percent + 99) // 100 - 1]


def analyze(spans, kind, *, run=None, before=None, after=None, limit=10):
    if kind not in FEATURES:
        raise TraceError("unknown analysis: " + str(kind))
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise TraceError("limit must be an integer from 1 to 1000")
    checked = [validate_span(s) for s in spans]
    identities = [key(s) for s in checked]
    if len(identities) != len(set(identities)):
        raise TraceError("duplicate span identity")
    selected = sorted((s for s in checked if run is None or s["run_id"] == run), key=key)
    return {
        "analysis": kind,
        "source": "offline imported spans",
        "span_count": len(selected),
        "run": run,
        "data": FEATURES[kind](selected, before=before, after=after, limit=limit),
    }


def runs(spans, **options):
    result = []
    for run in sorted({s["run_id"] for s in spans}):
        rows = [s for s in spans if s["run_id"] == run]
        result.append(
            {
                "run_id": run,
                "spans": len(rows),
                "traces": len({s["trace_id"] for s in rows}),
                "services": sorted({s["service"] for s in rows}),
                "known_duration": sum(duration_ns(s) is not None for s in rows),
                "unknown_duration": sum(duration_ns(s) is None for s in rows),
            }
        )
    return result


def fanout(spans, **options):
    grouped = {s["service"]: set() for s in spans}
    unknown = Counter()
    for parent, child in parents(spans):
        if parent is None:
            unknown[child["service"]] += 1
        elif parent["service"] != child["service"]:
            grouped[parent["service"]].add(child["service"])
    return {
        "services": [
            {"service": service, "child_services": sorted(children), "fanout": len(children)}
            for service, children in sorted(grouped.items())
        ],
        "unresolved_parent_spans": sum(unknown.values()),
    }


def edges(spans, **options):
    tally = Counter(
        (parent["service"], child["service"])
        for parent, child in parents(spans)
        if parent is not None and parent["service"] != child["service"]
    )
    return {
        "edges": [{"from": a, "to": b, "calls": n} for (a, b), n in sorted(tally.items())],
        "unresolved_parent_spans": sum(p is None for p, c in parents(spans)),
    }


def roots(spans, **options):
    return [
        identity(s) | {"service": s["service"], "name": s["name"]}
        for s in spans
        if not s.get("parent_id")
    ]


def orphans(spans, **options):
    return [
        identity(child) | {"missing_parent": child["parent_id"]}
        for parent, child in parents(spans)
        if parent is None
    ]


def leaves(spans, **options):
    used = {key(parent) for parent, child in parents(spans) if parent is not None}
    return [
        identity(s) | {"service": s["service"], "name": s["name"]}
        for s in spans
        if key(s) not in used
    ]


def repeats(spans, **options):
    rows = counts(spans, ("run_id", "trace_id", "service", "name"))
    return sorted(
        (r for r in rows if r["count"] > 1),
        key=lambda r: (-r["count"], r["run_id"], r["trace_id"], r["service"], r["name"]),
    )


def depths(spans, **options):
    nodes = forest(spans)["nodes"]
    known = [n for n in nodes if n["depth"] is not None and n["orphan_ancestor"] is None]
    tally = Counter(n["depth"] for n in known)
    return {
        "depths": [{"depth": d, "spans": n} for d, n in sorted(tally.items())],
        "known": len(known),
        "unknown": len(nodes) - len(known),
    }


def children(spans, **options):
    tally = Counter(key(parent) for parent, child in parents(spans) if parent is not None)
    return sorted(
        (identity(s) | {"children": tally[key(s)]} for s in spans),
        key=lambda r: (-r["children"], r["run_id"], r["trace_id"], r["span_id"]),
    )


def service_errors(spans, **options):
    return counts([s for s in spans if s.get("status") == "error"], ("service",))


def operation_errors(spans, **options):
    return counts([s for s in spans if s.get("status") == "error"], ("service", "name"))


def status_coverage(spans, **options):
    result = []
    for service in sorted({s["service"] for s in spans}):
        rows = [s for s in spans if s["service"] == service]
        known = sum(s.get("status") in ("ok", "error", "unset") for s in rows)
        result.append(
            {
                "service": service,
                "total": len(rows),
                "recognized": known,
                "unknown": len(rows) - known,
                "coverage": known / len(rows),
            }
        )
    return result


def unknown_durations(spans, **options):
    return [
        identity(s) | {"missing": [f for f in ("start_ns", "end_ns") if s.get(f) is None]}
        for s in spans
        if duration_ns(s) is None
    ]


def operation_latency(spans, **options):
    groups = defaultdict(list)
    for span in spans:
        groups[(span["service"], span["name"])].append(duration_ns(span))
    result = []
    for (service, name), values in sorted(groups.items()):
        known = [v for v in values if v is not None]
        result.append(
            {
                "service": service,
                "name": name,
                "known": len(known),
                "unknown": len(values) - len(known),
                "p50_ns": percentile(known, 50),
                "p95_ns": percentile(known, 95),
            }
        )
    return result


def slowest(spans, **options):
    known = [s for s in spans if duration_ns(s) is not None]
    rows = sorted(known, key=lambda s: (-duration_ns(s), key(s)))[: options["limit"]]
    return {
        "spans": [
            identity(s)
            | {"service": s["service"], "name": s["name"], "duration_ns": duration_ns(s)}
            for s in rows
        ],
        "known": len(known),
        "unknown": len(spans) - len(known),
        "limit": options["limit"],
    }


def concurrency(spans, **options):
    result = []
    for run in sorted({s["run_id"] for s in spans}):
        rows = [s for s in spans if s["run_id"] == run]
        changes = Counter()
        for s in rows:
            if duration_ns(s) is not None and s["end_ns"] > s["start_ns"]:
                changes[s["start_ns"]] += 1
                changes[s["end_ns"]] -= 1
        active = peak = 0
        for at, delta in sorted(changes.items()):
            active += delta
            peak = max(peak, active)
        known = sum(duration_ns(s) is not None for s in rows)
        unknown = len(rows) - known
        result.append(
            {
                "run_id": run,
                "peak": peak if known else None,
                "known": known,
                "unknown": unknown,
                "interval": "[start_ns,end_ns)",
                "measurement": "known intervals only; unknown intervals excluded",
                "peak_is_lower_bound": bool(unknown),
            }
        )
    return result


def gaps(spans, **options):
    groups = defaultdict(list)
    for span in spans:
        groups[(span["run_id"], span["trace_id"], span["service"])].append(span)
    result = []
    for group, rows in sorted(groups.items()):
        known = sorted(
            (s for s in rows if duration_ns(s) is not None), key=lambda s: (s["start_ns"], key(s))
        )
        frontier = None
        intervals = []
        for span in known:
            if frontier is not None and span["start_ns"] > frontier:
                intervals.append(
                    {
                        "from_ns": frontier,
                        "to_ns": span["start_ns"],
                        "gap_ns": span["start_ns"] - frontier,
                    }
                )
            frontier = max(frontier if frontier is not None else span["end_ns"], span["end_ns"])
        result.append(
            dict(
                zip(("run_id", "trace_id", "service"), group),
                gaps=intervals,
                known=len(known),
                unknown=len(rows) - len(known),
                measurement="gaps between known intervals only; not proof of actual idle time",
            )
        )
    return result


def overflows(spans, **options):
    result, unknown, unresolved = [], 0, 0
    for parent, child in parents(spans):
        if parent is None:
            unresolved += 1
            continue
        if duration_ns(parent) is None or duration_ns(child) is None:
            unknown += 1
            continue
        before = max(0, parent["start_ns"] - child["start_ns"])
        after = max(0, child["end_ns"] - parent["end_ns"])
        if before or after:
            result.append(
                identity(child)
                | {"parent_id": parent["span_id"], "before_ns": before, "after_ns": after}
            )
    return {"overflows": result, "unknown_pairs": unknown, "unresolved_parents": unresolved}


def dependency_diff(spans, **options):
    before, after = options["before"], options["after"]
    if (
        not isinstance(before, str)
        or not before
        or not isinstance(after, str)
        or not after
        or before == after
    ):
        raise TraceError("dependency-diff needs distinct --before and --after run names")
    available = {s["run_id"] for s in spans}
    if before not in available or after not in available:
        raise TraceError("comparison run is absent from selection")

    def tally(run):
        return Counter(
            (p["service"], c["service"])
            for p, c in parents([s for s in spans if s["run_id"] == run])
            if p is not None and p["service"] != c["service"]
        )

    left, right = tally(before), tally(after)

    def coverage(run):
        rows = [s for s in spans if s["run_id"] == run]
        return {
            "run": run,
            "span_count": len(rows),
            "unresolved_parent_spans": sum(p is None for p, c in parents(rows)),
            "self_parent_spans": sum(s.get("parent_id") == s["span_id"] for s in rows),
        }

    return {
        "measurement": "observed edges only; absence does not prove dependency removal",
        "before": coverage(before),
        "after": coverage(after),
        "edges": [
            {
                "from": a,
                "to": b,
                "before_observed": left[(a, b)],
                "after_observed": right[(a, b)],
                "delta_observed": right[(a, b)] - left[(a, b)],
                "observation": "both"
                if (a, b) in left and (a, b) in right
                else "before_only"
                if (a, b) in left
                else "after_only",
            }
            for a, b in sorted(left.keys() | right.keys())
        ],
    }


def handoff(spans, **options):
    return {
        "runs": runs(spans),
        "dependencies": edges(spans),
        "errors": service_errors(spans),
        "duration_unknown": len(unknown_durations(spans)),
        "graph": depths(spans),
        "raw_attributes_included": False,
        "raw_events_included": False,
        "measurement": "imported evidence only; no live service measurement",
    }


FEATURES = {
    "runs": runs,
    "fanout": fanout,
    "edges": edges,
    "roots": roots,
    "orphans": orphans,
    "leaves": leaves,
    "repeats": repeats,
    "depths": depths,
    "children": children,
    "service-errors": service_errors,
    "operation-errors": operation_errors,
    "status-coverage": status_coverage,
    "unknown-durations": unknown_durations,
    "operation-latency": operation_latency,
    "slowest": slowest,
    "concurrency": concurrency,
    "gaps": gaps,
    "overflows": overflows,
    "dependency-diff": dependency_diff,
    "handoff": handoff,
}
