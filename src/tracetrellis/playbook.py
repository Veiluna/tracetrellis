from collections import Counter

"""Portable diagnostic playbooks over explicit imported evidence."""
import copy
import hashlib

from .analysis import analyze
from .errors import TraceError
from .model import canonical, duration_ns, validate_span


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def named(value, field):
    if not isinstance(value, str) or not value.strip():
        raise TraceError(field + " must be a nonempty string")


def validate_plan(plan):
    canonical(plan)
    if not isinstance(plan, dict) or set(plan) != {"name", "sections"}:
        raise TraceError("playbook needs name and sections only")
    named(plan["name"], "name")
    if not isinstance(plan["sections"], list) or not plan["sections"]:
        raise TraceError("sections must be a nonempty array")
    seen = set()
    for section in plan["sections"]:
        if not isinstance(section, dict) or set(section) - ({"name", "analysis"} | set(SELECTORS)):
            raise TraceError("unknown section field")
        named(section.get("name"), "section.name")
        if section["name"] in seen:
            raise TraceError("duplicate section name")
        seen.add(section["name"])
        # Pair comparisons need explicit runs and are outside a single selection.
        from .analysis import FEATURES

        if section.get("analysis") not in set(FEATURES) - {"dependency-diff"}:
            raise TraceError("unsupported section analysis")
        for field, validator in SELECTORS.items():
            if field in section:
                validator(section[field])
    return copy.deepcopy(plan)


def execute_plan(spans, plan, *, include_preview=False):
    plan = validate_plan(plan)
    checked = [validate_span(s) for s in spans]
    # analyze validates identities across the complete input before selection.
    analyze(checked, "runs")
    sections = []
    for section in plan["sections"]:
        context = [s for s in checked if "run" not in section or s["run_id"] == section["run"]]
        rows = checked
        for field, predicate in FILTERS.items():
            if field in section:
                rows = [s for s in rows if predicate(s, section[field])]
        measured = [duration_ns(s) for s in rows if duration_ns(s) is not None]
        summary = {
            "matched": len(rows),
            "errors": sum(s.get("status") == "error" for s in rows),
            "error_identities": sorted(
                digest([s["run_id"], s["trace_id"], s["span_id"]])
                for s in rows
                if s.get("status") == "error"
            ),
            "unknown_duration": len(rows) - len(measured),
            "services": sorted({s["service"] for s in rows}),
            "operations": sorted({(s["service"], s["name"]) for s in rows}),
            "max_ns": max(measured) if measured else None,
            "known_status": sum(s.get("status") in ("ok", "error", "unset") for s in rows),
        }
        summary["ok_identities"] = sorted(
            digest([s["run_id"], s["trace_id"], s["span_id"]])
            for s in rows
            if s.get("status") == "ok"
        )
        if "run" in section:
            summary["run_observed"] = bool(context)
        for field, aggregate in AGGREGATES.items():
            summary[field] = aggregate(rows)
        topology = section["analysis"] in {
            "fanout",
            "edges",
            "roots",
            "orphans",
            "leaves",
            "depths",
            "children",
            "overflows",
            "handoff",
        }
        diagnostic_rows = context if topology else rows
        sections.append(
            {
                "name": section["name"],
                "config": section,
                "scope_runs": [section["run"]]
                if "run" in section
                else sorted({s["run_id"] for s in checked}),
                "summary": summary,
                "diagnostic_scope": {
                    "kind": "complete run context" if topology else "selected spans",
                    "span_count": len(diagnostic_rows),
                },
                "diagnostic": analyze(diagnostic_rows, section["analysis"])["data"],
            }
        )
    result = {
        "format": "tracetrellis-playbook/1",
        "name": plan["name"],
        "source": "offline imported evidence",
        "sections": sections,
    }
    if include_preview:
        result["plan_preview"] = preview_plan(plan)
    result["integrity_sha256"] = digest(result)
    return result


SELECTORS = {}
FILTERS = {}
AGGREGATES = {}


def run_selector(value):
    named(value, "run")


SELECTORS["run"] = run_selector
FILTERS["run"] = lambda span, value: span["run_id"] == value


def service_selector(value):
    named(value, "service")


SELECTORS["service"] = service_selector
FILTERS["service"] = lambda span, value: span["service"] == value


def status_selector(value):
    named(value, "status")


SELECTORS["status"] = status_selector
FILTERS["status"] = lambda span, value: span.get("status") == value


def operation_selector(value):
    named(value, "operation")


SELECTORS["operation"] = operation_selector
FILTERS["operation"] = lambda span, value: span["name"] == value


def missing_selector(value):
    if type(value) is not bool:
        raise TraceError("missing_duration must be a boolean")


SELECTORS["missing_duration"] = missing_selector
FILTERS["missing_duration"] = lambda span, value: (duration_ns(span) is None) == value


def minimum_selector(value):
    if type(value) is not int or value < 0:
        raise TraceError("min_ns must be a nonnegative integer")


SELECTORS["min_ns"] = minimum_selector
FILTERS["min_ns"] = lambda span, value: duration_ns(span) is not None and duration_ns(span) >= value


def service_counts(rows):
    return dict(sorted(Counter(s["service"] for s in rows).items()))


AGGREGATES["service_counts"] = service_counts


def status_counts(rows):
    import json

    counts = Counter(canonical(s["status"]) for s in rows if s.get("status") is not None)
    return {
        "missing": sum(s.get("status") is None for s in rows),
        "reported": [{"status": json.loads(k), "count": v} for k, v in sorted(counts.items())],
    }


AGGREGATES["status_counts"] = status_counts


def preview_plan(plan):
    checked = validate_plan(plan)
    return {
        "valid": True,
        "name": checked["name"],
        "sections": [s["name"] for s in checked["sections"]],
        "plan_sha256": digest(checked),
    }
