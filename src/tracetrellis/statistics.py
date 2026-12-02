"""Nearest-rank percentiles over known durations only."""
from .model import duration_ns


def statistics(spans):
    values = sorted(v for s in spans if (v := duration_ns(s)) is not None)
    def percentile(percent):
        return values[(percent * len(values) + 99) // 100 - 1] if values else None
    return {"count": len(spans), "known": len(values), "unknown": len(spans) - len(values), "p50_ns": percentile(50), "p95_ns": percentile(95), "method": "nearest-rank"}
