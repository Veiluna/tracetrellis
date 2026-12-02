"""Position spans on one shared time axis, without inventing endpoints."""
from .model import duration_ns


def waterfall(spans):
    timestamps = [s[k] for s in spans if duration_ns(s) is not None for k in ("start_ns", "end_ns")]
    start = min(timestamps) if timestamps else None
    end = max(timestamps) if timestamps else None
    width = end - start if start is not None else None
    rows = []
    for span in sorted(spans, key=lambda s: (s.get("start_ns") is None, s.get("start_ns") or 0, s["run_id"], s["trace_id"], s["span_id"])):
        duration = duration_ns(span)
        known = duration is not None and width is not None
        rows.append({"run_id": span["run_id"], "trace_id": span["trace_id"], "span_id": span["span_id"], "name": span["name"], "service": span["service"], "duration_ns": duration, "status": span.get("status", "unknown") if isinstance(span.get("status"), str) else "unknown", "offset_pct": (span["start_ns"] - start) / width * 100 if known and width else 0 if known else None, "width_pct": duration / width * 100 if known and width else 0 if known else None})
    return {"start_ns": start, "end_ns": end, "rows": rows}
