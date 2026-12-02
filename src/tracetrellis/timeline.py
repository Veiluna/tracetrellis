"""Stable nanosecond timeline, with unknown timestamps after known ones."""
def timeline(spans):
    result = []
    for span in spans:
        for number, event in enumerate(span.get("events", [])):
            result.append({**event, "event_index": number, "run_id": span["run_id"], "trace_id": span["trace_id"], "span_id": span["span_id"]})
    return sorted(result, key=lambda e: (e.get("at_ns") is None, e.get("at_ns") or 0, e["run_id"], e["trace_id"], e["span_id"], e["event_index"]))
