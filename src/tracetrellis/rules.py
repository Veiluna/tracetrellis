"""CI decisions: 0 pass, 1 measured violation, 2 invalid/indeterminate."""
from decimal import Decimal, InvalidOperation

from .errors import TraceError
from .health import inspect_span
from .model import duration_ns
from .query import milliseconds


def evaluate(spans, rules):
    if not isinstance(rules, dict) or not rules or set(rules) - {"max_errors", "max_duration_ms"}:
        raise TraceError("Rules must contain max_errors and/or max_duration_ms only")
    results = []
    if "max_errors" in rules:
        limit = rules["max_errors"]
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
            raise TraceError("max_errors must be a nonnegative integer")
        known = [inspect_span(s) for s in spans]
        unknown = sum(s["status"] in {"unknown", "unset"} for s in known)
        value = sum(s["failed"] for s in known)
        state = "fail" if value > limit else "unknown" if not spans or unknown else "pass"
        results.append({"rule": "max_errors", "limit": limit, "observed": value, "unknown": unknown, "state": state})
    if "max_duration_ms" in rules:
        try:
            limit = Decimal(str(rules["max_duration_ms"]))
        except InvalidOperation as error:
            raise TraceError("max_duration_ms must be a finite nonnegative number") from error
        if not limit.is_finite() or limit < 0:
            raise TraceError("max_duration_ms must be a finite nonnegative number")
        values = [duration_ns(s) for s in spans]
        known = [v for v in values if v is not None]
        unknown = len(values) - len(known)
        maximum = max(known) if known else None
        # Construct milliseconds exactly, without context-limited arithmetic.
        measured_ms = milliseconds(maximum) if maximum is not None else None
        state = "fail" if measured_ms is not None and measured_ms > limit else "unknown" if not spans or unknown else "pass"
        results.append({"rule": "max_duration_ms", "limit": str(limit), "observed_max_ns": maximum, "unknown": unknown, "state": state})
    code = 1 if any(r["state"] == "fail" for r in results) else 2 if any(r["state"] == "unknown" for r in results) else 0
    return {"exit_code": code, "selected_spans": len(spans), "rules": results}
