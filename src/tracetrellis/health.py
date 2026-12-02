"""Explicit status classification; exceptions do not invent a span status."""
def inspect_span(span):
    value = span.get("status")
    status = value if isinstance(value, str) and value in {"ok", "error", "unset"} else "unknown"
    return {"status": status, "failed": status == "error", "exception_events": sum(e.get("name") == "exception" for e in span.get("events", []))}
