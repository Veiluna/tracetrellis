"""Scoped redaction on deep copies; KeyValue handling uses OTLP contexts."""
import copy

MARKER = "[redacted]"


def redact(spans, keys):
    keys = set(keys)
    def scrub(value):
        if isinstance(value, list):
            return [scrub(v) for v in value]
        if isinstance(value, dict):
            return {k: MARKER if k in keys else scrub(v) for k, v in value.items()}
        return value

    def fields(value, handlers):
        if not isinstance(value, dict):
            return scrub(value)
        result = {}
        for key, child in value.items():
            if key in handlers:
                result[key] = handlers[key](child)
            else:
                result[key] = MARKER if key in keys else scrub(child)
        return result

    def items(values, visit):
        return [visit(value) for value in values] if isinstance(values, list) else scrub(values)

    def typed_value(value):
        return fields(value, {
            "arrayValue": lambda array: fields(array, {
                "values": lambda values: items(values, typed_value),
            }),
            "kvlistValue": lambda kvlist: fields(kvlist, {"values": attributes}),
            **{kind: scrub for kind in (
                "stringValue", "boolValue", "intValue", "doubleValue", "bytesValue",
            )},
        })

    def attribute(pair):
        if not isinstance(pair, dict) or not isinstance(pair.get("key"), str):
            return scrub(pair)
        def redact_value(value):
            return {"stringValue": MARKER} if pair["key"] in keys else typed_value(value)
        return fields(pair, {"key": lambda key: key, "value": redact_value})

    def attributes(values):
        return items(values, attribute)

    def with_attributes(container):
        return fields(container, {"attributes": attributes})

    def otlp_metadata(value):
        def span_metadata(span):
            return fields(span, {
                "attributes": attributes,
                "events": lambda events: items(events, with_attributes),
                "links": lambda links: items(links, with_attributes),
            })
        return fields(value, {
            "resource": with_attributes, "scope": with_attributes, "span": span_metadata,
        })


    def free_text(value):
        if isinstance(value, list):
            return [free_text(v) for v in value]
        if isinstance(value, dict):
            return {k: MARKER if k in {"name", "message"} and isinstance(v, str) else free_text(v) for k, v in value.items()}
        return value

    result = copy.deepcopy(spans)
    for span in result:
        span["name"] = MARKER
        if "status_message" in span:
            span["status_message"] = MARKER
        if "attributes" in span:
            span["attributes"] = scrub(span["attributes"])
        for event in span.get("events", []):
            event["name"] = MARKER
            if "attributes" in event:
                event["attributes"] = scrub(event["attributes"])
        if "otlp" in span:
            span["otlp"] = free_text(otlp_metadata(span["otlp"]))
    return result
