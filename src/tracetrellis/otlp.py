"""Documented OTLP/JSON trace subset, mapped to lossless native records."""
import copy
import math
import re

from .errors import TraceError
from .model import validate_span


def sequence(value, name):
    if not isinstance(value, list):
        raise TraceError(name + " must be an array")
    return value


def obj(value, name):
    if not isinstance(value, dict):
        raise TraceError(name + " must be an object")
    return value


def any_value(value):
    obj(value, "AnyValue")
    if len(value) != 1:
        raise TraceError("AnyValue requires one supported value")
    key, raw = next(iter(value.items()))
    if key == "stringValue" and isinstance(raw, str):
        return raw
    if key == "boolValue" and isinstance(raw, bool):
        return raw
    if key == "intValue" and isinstance(raw, (str, int)) and not isinstance(raw, bool):
        if not re.fullmatch(r"-?[0-9]+", str(raw)):
            raise TraceError("Invalid intValue")
        result = int(raw)
        if not -(2**63) <= result < 2**63:
            raise TraceError("intValue exceeds int64")
        return result
    if key == "doubleValue" and isinstance(raw, (int, float)) and not isinstance(raw, bool) and math.isfinite(raw):
        return raw
    if key == "bytesValue" and isinstance(raw, str):
        return {"bytesValue": raw}
    if key == "arrayValue":
        return [any_value(v) for v in sequence(obj(raw, "arrayValue").get("values", []), "values")]
    if key == "kvlistValue":
        return attributes(obj(raw, "kvlistValue").get("values", []))
    raise TraceError("Unsupported or invalid OTLP AnyValue: " + key)


def attributes(values):
    result = {}
    for pair in sequence(values, "attributes"):
        obj(pair, "attribute")
        key = pair.get("key")
        if not isinstance(key, str) or key in result:
            raise TraceError("Attribute keys must be unique strings")
        result[key] = any_value(pair.get("value"))
    return result


def identifier(value, width, optional=False):
    if optional and value in (None, ""):
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{" + str(width) + r"}", value) or set(value) == {"0"}:
        raise TraceError("OTLP ID has invalid hex width or is zero")
    return value.lower()


def timestamp(value):
    if value is None:
        return None
    if not isinstance(value, (str, int)) or isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise TraceError("OTLP nanoseconds require decimal integer strings")
    result = int(value)
    if result >= 2**64:
        raise TraceError("OTLP nanoseconds exceed uint64")
    return result


def decode(document, run_id):
    result = []
    for resource_span in sequence(document.get("resourceSpans"), "resourceSpans"):
        obj(resource_span, "resourceSpan")
        resource = obj(resource_span.get("resource", {}), "resource")
        service = attributes(resource.get("attributes", [])).get("service.name", "unknown-service")
        if not isinstance(service, str) or not service:
            raise TraceError("service.name must be nonempty text")
        for scope_span in sequence(resource_span.get("scopeSpans", []), "scopeSpans"):
            obj(scope_span, "scopeSpan")
            scope = obj(scope_span.get("scope", {}), "scope")
            for original in sequence(scope_span.get("spans", []), "spans"):
                obj(original, "span")
                raw_status = obj(original.get("status", {}), "status")
                code = raw_status.get("code", 0)
                if not isinstance(code, int) or isinstance(code, bool):
                    raise TraceError("OTLP status code must be numeric")
                events = []
                for event in sequence(original.get("events", []), "events"):
                    obj(event, "event")
                    events.append({"name": event.get("name", ""), "at_ns": timestamp(event.get("timeUnixNano")), "attributes": attributes(event.get("attributes", []))})
                span = {"run_id": run_id, "trace_id": identifier(original.get("traceId"), 32), "span_id": identifier(original.get("spanId"), 16), "parent_id": identifier(original.get("parentSpanId"), 16, True), "service": service, "name": original.get("name", "unnamed"), "start_ns": timestamp(original.get("startTimeUnixNano")), "end_ns": timestamp(original.get("endTimeUnixNano")), "status": {0: "unset", 1: "ok", 2: "error"}.get(code, "unknown"), "status_message": raw_status.get("message", ""), "attributes": attributes(original.get("attributes", [])), "events": events, "otlp": {"span": copy.deepcopy(original), "resource": copy.deepcopy(resource), "scope": copy.deepcopy(scope)}}
                result.append(validate_span(span))
    return result
