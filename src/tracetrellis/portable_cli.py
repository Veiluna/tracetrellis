"""Offline portable plan and receipt command line."""

import argparse
import json
import sqlite3
from pathlib import Path

PRODUCT = "tracetrellis"
IS_TRACE = PRODUCT == "tracetrellis"
COMMANDS = (
    {"playbook", "playbook-demo", "playbook-preview", "audit", "audit-demo"}
    if IS_TRACE
    else {"plan", "plan-demo", "plan-preview", "receipt-diff", "receipt-demo"}
)
HAS_AUDIT = True
HAS_PREVIEW = True
HAS_GATE = False
HAS_REPORT = False


def read(path):
    if IS_TRACE:
        from .model import canonical

        value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        canonical(value)
        return value
    from .core import loads

    return loads(Path(path).read_text(encoding="utf-8-sig"))


def demo_inputs():
    if IS_TRACE:
        spans = [
            {
                "run_id": "synthetic",
                "trace_id": "t",
                "span_id": "a",
                "service": "api",
                "name": "request",
                "start_ns": 0,
                "end_ns": 100,
                "status": "ok",
            },
            {
                "run_id": "synthetic",
                "trace_id": "t",
                "span_id": "b",
                "service": "worker",
                "name": "prepare",
                "status": "error",
            },
        ]
        plan = {
            "name": "Portable incident checklist",
            "sections": [
                {"name": "overview", "analysis": "runs"},
                {"name": "errors", "analysis": "handoff"},
            ],
        }
        return spans, plan
    scenario = {
        "name": "Synthetic rehearsal",
        "states": ["ready", "done"],
        "initial": "ready",
        "rules": [
            {
                "id": "probe",
                "state": "ready",
                "next": "done",
                "when": {"method": "GET", "path": "/probe"},
                "response": {"status": 200, "body": {"synthetic": True}},
            }
        ],
    }
    cases = [
        {
            "name": "probe-case",
            "steps": [{"request": {"method": "GET", "path": "/probe"}, "expect": {"status": 200}}],
        }
    ]
    plan = {
        "name": "Portable rehearsal",
        "suites": [{"name": "smoke"}, {"name": "repeat-isolated"}],
    }
    return scenario, cases, plan


def artifact(path, text):
    return (path, text.encode("utf-8"))


def main(argv):
    parser = argparse.ArgumentParser(prog=PRODUCT)
    sub = parser.add_subparsers(dest="command", required=True)
    command = "playbook" if IS_TRACE else "plan"
    p = sub.add_parser(command, help="execute an explicit portable JSON plan")
    p.add_argument("plan")
    if IS_TRACE:
        p.add_argument("--db", required=True)
    else:
        p.add_argument("--scenario", required=True)
        p.add_argument("--cases", required=True)
    p.add_argument("-o", "--output")
    p = sub.add_parser(command + "-demo", help="run the bundled offline plan")
    p.add_argument("-o", "--output")
    if HAS_PREVIEW:
        p = sub.add_parser(command + "-preview")
        p.add_argument("plan")
    if HAS_AUDIT:
        for name in (command, command + "-demo"):
            sub.choices[name].add_argument("--receipt", help="save a portable checksummed receipt")
        p = sub.add_parser("audit" if IS_TRACE else "receipt-diff")
        p.add_argument("before")
        p.add_argument("after")
        p.add_argument("-o", "--output")
        if HAS_GATE:
            p.add_argument(
                "--gate",
                action="store_true",
                help="Exit 1 for new observed imported error span identities in identical declared scope; 2 for unknown/incomparable evidence"
                if IS_TRACE
                else "Exit 1 for new failures with identical request prefixes and assertions; 2 for unknown/incomparable evidence",
            )
        if HAS_REPORT:
            p.add_argument("--html")
        p = sub.add_parser("audit-demo" if IS_TRACE else "receipt-demo")
        p.add_argument("-o", "--output")
        if HAS_GATE:
            p.add_argument(
                "--gate",
                action="store_true",
                help="Apply the same declared-identity CI gate as the file comparison command",
            )
        if HAS_REPORT:
            p.add_argument("--html")
    args = parser.parse_args(argv)
    artifacts = []
    inputs = [
        getattr(args, field, None)
        for field in ("plan", "db", "scenario", "cases", "before", "after")
    ]
    inputs = [p for p in inputs if p is not None]
    outputs = [getattr(args, field, None) for field in ("output", "receipt", "html")]
    outputs = [p for p in outputs if p is not None]
    # Preflight all destinations together; no aliasing or overwriting input data.
    resolved = [Path(p).resolve() for p in outputs]
    if (
        len(set(resolved)) != len(resolved)
        or any(p.exists() for p in resolved)
        or any(p in [Path(i).resolve() for i in inputs] for p in resolved)
    ):
        raise ValueError("outputs must be distinct new files and cannot alias inputs")
    from .publication import preflight_outputs, write_new_artifacts

    preflight_outputs(outputs, inputs)
    if IS_TRACE:
        from .outputs import check_output

        for path in outputs:
            check_output(path, inputs)
    from .playbook import execute_plan

    if args.command.endswith("-preview"):
        from .playbook import preview_plan

        result = preview_plan(read(args.plan))
    elif args.command in {command, command + "-demo"}:
        if args.command.endswith("-demo"):
            result = execute_plan(*demo_inputs(), include_preview=HAS_PREVIEW)
        elif IS_TRACE:
            from .playbook import validate_plan

            plan = validate_plan(read(args.plan))
            connection = sqlite3.connect(Path(args.db).resolve().as_uri() + "?mode=ro", uri=True)
            try:
                spans = [
                    json.loads(row[0])
                    for row in connection.execute(
                        "SELECT raw FROM spans ORDER BY run_id, trace_id, span_id"
                    )
                ]
                result = execute_plan(spans, plan)
            finally:
                connection.close()
        else:
            result = execute_plan(read(args.scenario), read(args.cases), read(args.plan))
        if getattr(args, "receipt", None):
            from .audit import save_receipt

            artifacts.append(
                artifact(
                    args.receipt, json.dumps(save_receipt(result), ensure_ascii=True, indent=2)
                )
            )
    else:
        from .audit import compare_receipts, save_receipt

        if args.command.endswith("-demo"):
            values = demo_inputs()
            before = save_receipt(execute_plan(*values))
            if IS_TRACE:
                values[0][0]["status"] = "error"
            else:
                values[0]["rules"][0]["response"]["status"] = 500
            values[0][0]["name"] = "new-operation"
            after = save_receipt(execute_plan(*values))
        else:
            before, after = read(args.before), read(args.after)
        result = compare_receipts(before, after)
        if getattr(args, "html", None):
            from .audit import report

            artifacts.append(artifact(args.html, report(result)))
    text = json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False)
    if getattr(args, "output", None):
        artifacts.append(artifact(args.output, text))
    write_new_artifacts(artifacts, inputs)
    print(text)
    if getattr(args, "gate", False):
        from .audit import gate

        return gate(result)
    return 0
