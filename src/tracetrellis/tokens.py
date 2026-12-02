"""Only count explicitly reported gen_ai usage; no token estimates."""
KEYS = ("gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens")


def token_usage(spans):
    result = {"reported": 0, "partial": 0, "unknown": 0, "reported_input_tokens": 0, "reported_output_tokens": 0, "invalid_fields": 0, "spans": []}
    for span in spans:
        attrs = span.get("attributes", {})
        values = []
        for key in KEYS:
            value = attrs.get(key)
            valid = isinstance(value, int) and not isinstance(value, bool) and value >= 0
            if key in attrs and not valid:
                result["invalid_fields"] += 1
            values.append(value if valid else None)
        present = sum(v is not None for v in values)
        state = {0: "unknown", 1: "partial", 2: "reported"}[present]
        result[state] += 1
        if values[0] is not None:
            result["reported_input_tokens"] += values[0]
        if values[1] is not None:
            result["reported_output_tokens"] += values[1]
        result["spans"].append({"run_id": span["run_id"], "trace_id": span["trace_id"], "span_id": span["span_id"], "state": state, "input_tokens": values[0], "output_tokens": values[1]})
    return result
