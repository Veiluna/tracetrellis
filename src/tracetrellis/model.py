"""Native trace validation. Stored JSON remains the source of truth."""
import json

from .errors import TraceError


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError) as error:
        raise TraceError("Data must be finite JSON") from error


def integer(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise TraceError(field + " must be a nonnegative integer")
    return value


def validate_span(span):
    if not isinstance(span, dict):
        raise TraceError("Each span must be an object")
    for key in ("run_id", "trace_id", "span_id", "service", "name"):
        if not isinstance(span.get(key), str) or not span[key].strip():
            raise TraceError(key + " must be a nonempty string")
    if span.get("parent_id") is not None and not isinstance(span["parent_id"], str):
        raise TraceError("parent_id must be a string or null")
    for key in ("start_ns", "end_ns"):
        if span.get(key) is not None:
            integer(span[key], key)
    if span.get("start_ns") is not None and span.get("end_ns") is not None and span["end_ns"] < span["start_ns"]:
        raise TraceError("end_ns precedes start_ns")
    if not isinstance(span.get("attributes", {}), dict):
        raise TraceError("attributes must be an object")
    if not isinstance(span.get("events", []), list):
        raise TraceError("events must be an array")
    for event in span.get("events", []):
        if not isinstance(event, dict) or not isinstance(event.get("name"), str):
            raise TraceError("Each event needs a string name")
        if event.get("at_ns") is not None:
            integer(event["at_ns"], "event at_ns")
        if not isinstance(event.get("attributes", {}), dict):
            raise TraceError("event attributes must be an object")
    canonical(span)
    return span


def native_document(document):
    if not isinstance(document, dict) or document.get("format") != "tracetrellis/1" or not isinstance(document.get("spans"), list):
        raise TraceError("Expected format tracetrellis/1 and spans array")
    return [validate_span(span) for span in document["spans"]]


def duration_ns(span):
    start, end = span.get("start_ns"), span.get("end_ns")
    return None if start is None or end is None else end - start
