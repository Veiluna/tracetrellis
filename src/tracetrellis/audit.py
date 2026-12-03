"""Compare saved audit summaries without a database or raw span attributes."""

import json

from .errors import TraceError
from .playbook import digest


def save_receipt(result):
    body = {
        "format": "tracetrellis-audit/1",
        "sections": [
            {k: s[k] for k in ("name", "config", "scope_runs", "summary")}
            for s in result["sections"]
        ],
    }
    return {"payload": body, "sha256": digest(body)}


def read_receipt(receipt):
    if isinstance(receipt, dict) and receipt.get("format") == "tracetrellis-playbook/1":
        body = {k: v for k, v in receipt.items() if k != "integrity_sha256"}
        if receipt.get("integrity_sha256") != digest(body):
            raise TraceError("invalid native report integrity")
        receipt = save_receipt(receipt)
    if (
        not isinstance(receipt, dict)
        or set(receipt) != {"payload", "sha256"}
        or digest(receipt["payload"]) != receipt["sha256"]
    ):
        raise TraceError("invalid audit checksum")
    payload = receipt["payload"]
    if (
        not isinstance(payload, dict)
        or payload.get("format") != "tracetrellis-audit/1"
        or not isinstance(payload.get("sections"), list)
        or not payload["sections"]
    ):
        raise TraceError("invalid audit format")
    result = {}
    for section in payload["sections"]:
        if not isinstance(section, dict) or set(section) != {
            "name",
            "config",
            "scope_runs",
            "summary",
        }:
            raise TraceError("invalid audit section")
        name = section["name"]
        if not isinstance(name, str) or not name or name in result:
            raise TraceError("duplicate or invalid audit section")
        summary = section["summary"]
        if (
            not isinstance(section["config"], dict)
            or not isinstance(section["scope_runs"], list)
            or not isinstance(summary, dict)
        ):
            raise TraceError("invalid audit evidence")
        for field in ("matched", "errors", "unknown_duration", "known_status"):
            if type(summary.get(field)) is not int or summary[field] < 0:
                raise TraceError("invalid count in audit evidence")
        if (
            summary["errors"] > summary["matched"]
            or summary["unknown_duration"] > summary["matched"]
            or summary["known_status"] > summary["matched"]
        ):
            raise TraceError("inconsistent audit counts")
        if summary.get("max_ns") is not None and (
            type(summary["max_ns"]) is not int or summary["max_ns"] < 0
        ):
            raise TraceError("invalid maximum duration")
        if not isinstance(summary.get("services"), list) or any(
            not isinstance(v, str) for v in summary["services"]
        ):
            raise TraceError("invalid services")
        if not isinstance(summary.get("operations"), list) or any(
            not isinstance(v, (list, tuple))
            or len(v) != 2
            or any(not isinstance(x, str) for x in v)
            for v in summary["operations"]
        ):
            raise TraceError("invalid operations")
        service_counts = summary.get("service_counts")
        if service_counts is not None and (
            not isinstance(service_counts, dict)
            or any(
                not isinstance(k, str) or type(v) is not int or v < 0
                for k, v in service_counts.items()
            )
            or sum(service_counts.values()) != summary["matched"]
        ):
            raise TraceError("invalid service count evidence")
        identities = summary.get("error_identities")
        if identities is not None and (
            not isinstance(identities, list)
            or any(
                not isinstance(v, str)
                or len(v) != 64
                or any(c not in "0123456789abcdef" for c in v)
                for v in identities
            )
            or len(set(identities)) != len(identities)
            or len(identities) != summary["errors"]
        ):
            raise TraceError("invalid error identity evidence")
        validate_observations(section)
        result[name] = section
    return result


def compare_receipts(before, after):
    left, right = read_receipt(before), read_receipt(after)
    rows = []
    for name in sorted(left.keys() | right.keys()):
        a, b = left.get(name), right.get(name)
        comparable = (
            a is not None
            and b is not None
            and a["config"] == b["config"]
            and a["scope_runs"] == b["scope_runs"]
        )
        comparable = comparable and all(run_observed(section) for section in (a, b))
        row = {
            "section": name,
            "comparable": comparable,
            "reason": None if comparable else "section/config/scope changed",
        }
        if comparable:
            row["matched_delta"] = b["summary"]["matched"] - a["summary"]["matched"]
            for field, function in METRICS.items():
                row[field] = function(a["summary"], b["summary"])
            row.update(error_changes(a["summary"], b["summary"]))
        rows.append(row)
    return {"format": "tracetrellis-audit-diff/1", "sections": rows, "raw_values_included": False}


METRICS = {}

METRICS["errors_delta"] = lambda a, b: b["errors"] - a["errors"]


METRICS["unknown_delta"] = lambda a, b: b["unknown_duration"] - a["unknown_duration"]


METRICS["services"] = lambda a, b: {
    "added": sorted(set(b["services"]) - set(a["services"])),
    "removed": sorted(set(a["services"]) - set(b["services"])),
}


METRICS["operations"] = lambda a, b: {
    "added": sorted(set(map(tuple, b["operations"])) - set(map(tuple, a["operations"]))),
    "removed": sorted(set(map(tuple, a["operations"])) - set(map(tuple, b["operations"]))),
}


METRICS["max_delta_ns"] = lambda a, b: (
    None if a["max_ns"] is None or b["max_ns"] is None else b["max_ns"] - a["max_ns"]
)


METRICS["status_coverage"] = lambda a, b: {
    "before_known": a["known_status"],
    "before_total": a["matched"],
    "after_known": b["known_status"],
    "after_total": b["matched"],
}


METRICS["service_deltas"] = lambda a, b: (
    None
    if a.get("service_counts") is None or b.get("service_counts") is None
    else [
        {"service": s, "delta": b["service_counts"].get(s, 0) - a["service_counts"].get(s, 0)}
        for s in sorted(a["service_counts"].keys() | b["service_counts"].keys())
    ]
)


def validate_observations(section):
    summary = section["summary"]
    if "run_observed" in summary and (
        type(summary["run_observed"]) is not bool
        or (not summary["run_observed"] and summary["matched"])
    ):
        raise TraceError("invalid selected run evidence")
    ok = summary.get("ok_identities")
    if ok is None:
        return
    if not isinstance(ok, list) or any(
        not isinstance(v, str) or len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
        for v in ok
    ):
        raise TraceError("invalid ok identity evidence")
    if (
        len(set(ok)) != len(ok)
        or len(ok) + summary["errors"] > summary["known_status"]
        or set(ok).intersection(summary.get("error_identities") or ())
    ):
        raise TraceError("inconsistent ok identity evidence")


def run_observed(section):
    if "run" not in section["config"]:
        return True
    return section["summary"].get("run_observed", section["summary"]["matched"] > 0)


def error_changes(before, after):
    unknown = {"new_errors": None, "recovered_errors": None, "no_longer_observed_errors": None}
    if before.get("error_identities") is None or after.get("error_identities") is None:
        return unknown
    previous, current = set(before["error_identities"]), set(after["error_identities"])
    disappeared = previous - current
    changes = dict(unknown, new_errors=len(current - previous))
    if disappeared and after.get("ok_identities") is None:
        return changes
    recovered = disappeared.intersection(after.get("ok_identities") or ())
    return dict(
        changes,
        recovered_errors=len(recovered),
        no_longer_observed_errors=len(disappeared - recovered),
    )


def gate(result):
    if any(
        not row["comparable"]
        or row.get("new_errors") is None
        or row.get("no_longer_observed_errors") != 0
        for row in result["sections"]
    ):
        return 2
    return int(any(row["new_errors"] > 0 for row in result["sections"]))


def report(result):
    from html import escape

    rows = result["sections"]
    safe = {
        "sections": len(rows),
        "comparable": sum(r["comparable"] for r in rows),
        "new_error_sections": sum(
            r.get("new_errors") is not None and r["new_errors"] > 0 for r in rows
        ),
        "unknown_identity_sections": sum(
            r.get("new_errors") is None or r.get("no_longer_observed_errors") != 0 for r in rows
        ),
    }
    return (
        "<!doctype html><html><meta charset=utf-8><title>Trace audit summary</title><h1>Trace audit summary</h1><pre>"
        + escape(json.dumps(safe, sort_keys=True))
        + "</pre></html>"
    )
