"""Serializable, composable selection criteria."""
from decimal import Decimal, InvalidOperation

from .errors import TraceError
from .health import inspect_span
from .model import duration_ns


def criteria(run=None, service=None, status=None, min_ms=None):
    if status is not None and status not in {"ok", "error", "unset", "unknown"}:
        raise TraceError("Invalid status filter")
    threshold = None
    if min_ms is not None:
        try:
            threshold = Decimal(str(min_ms))
        except InvalidOperation as error:
            raise TraceError("min_ms must be a finite nonnegative number") from error
        if not threshold.is_finite() or threshold < 0:
            raise TraceError("min_ms must be a finite nonnegative number")
    for value in (run, service):
        if value is not None and not isinstance(value, str):
            raise TraceError("Run and service filters must be text")
    return {"run": run, "service": service, "status": status, "min_ms": str(threshold) if threshold is not None else None}


def milliseconds(nanoseconds):
    """Shift exact integer nanoseconds into milliseconds without context rounding."""
    return Decimal(f"{nanoseconds}e-6")


def select(spans, **filters):
    filters = criteria(**filters)
    threshold = Decimal(filters["min_ms"]) if filters["min_ms"] is not None else None
    result = []
    for span in spans:
        if filters["run"] is not None and span["run_id"] != filters["run"]:
            continue
        if filters["service"] is not None and span["service"] != filters["service"]:
            continue
        if filters["status"] is not None and inspect_span(span)["status"] != filters["status"]:
            continue
        duration = duration_ns(span)
        if threshold is not None and (duration is None or milliseconds(duration) < threshold):
            continue
        result.append(span)
    return result
