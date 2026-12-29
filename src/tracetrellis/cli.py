import argparse
import json
import sqlite3
import sys
from importlib.resources import files

from . import __version__, db_check
from .errors import TraceError
from .importer import load_file
from .store import Store


def build_parser():
    parser = argparse.ArgumentParser(prog="tracetrellis", description="A local trace notebook")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", default="tracetrellis.sqlite")
    commands = parser.add_subparsers(dest="command", required=True)
    db_check.add_command(commands)
    imp = commands.add_parser("import", help="Import native trace JSON")
    imp.add_argument("file")
    imp.add_argument("--run", default="default", help="Run identifier for OTLP files")
    listing = commands.add_parser("list", help="List persisted spans as JSON")
    sample = commands.add_parser("sample", help="Write bundled synthetic sample")
    sample.add_argument("-o", "--output", required=True)
    tree = commands.add_parser("tree", help="Parent forest and orphan/cycle diagnostics")
    tree.add_argument("--run")
    events = commands.add_parser("timeline", help="Events in stable nanosecond order")
    events.add_argument("--run")
    health = commands.add_parser("health", help="Status and exception evidence")
    health.add_argument("--run")
    for flag in ("run", "service", "status", "min-ms"):
        listing.add_argument("--" + flag)
    export = commands.add_parser("export", help="Lossless native span export")
    export.add_argument("-o", "--output", required=True)
    export.add_argument("--run")
    web = commands.add_parser("serve", help="Open a loopback-only browser workbench")
    web.add_argument("--port", type=int, default=8765)
    compare = commands.add_parser("compare", help="Aggregate two runs by service and operation")
    compare.add_argument("before")
    compare.add_argument("after")
    stats = commands.add_parser("stats", help="Nearest-rank p50/p95 with known/unknown counts")
    stats.add_argument("--run")
    tokens = commands.add_parser("tokens", help="Reported, partial and unknown LLM usage")
    tokens.add_argument("--run")
    exclusive = commands.add_parser("self-time", help="Exclusive duration from clipped child interval unions")
    exclusive.add_argument("--run")
    query = commands.add_parser("query", help="Save and rerun named SQLite queries")
    queries = query.add_subparsers(dest="query_command", required=True)
    save = queries.add_parser("save")
    save.add_argument("name")
    for flag in ("run", "service", "status", "min-ms"):
        save.add_argument("--" + flag)
    rerun = queries.add_parser("run")
    rerun.add_argument("name")
    queries.add_parser("list")
    redact = commands.add_parser("redact", help="Write an explicitly scoped redacted native copy")
    redact.add_argument("-o", "--output", required=True)
    redact.add_argument("--key", action="append", required=True, help="Exact attribute key; repeat to select more")
    redact.add_argument("--run")
    report = commands.add_parser("report", help="Write a standalone offline HTML comparison")
    report.add_argument("before")
    report.add_argument("after")
    report.add_argument("-o", "--output", required=True)
    check = commands.add_parser("check", help="Evaluate CI rules with exit status 0/1/2")
    check.add_argument("--rules", required=True)
    check.add_argument("--run")
    bundle = commands.add_parser("bundle", help="Pack or restore a SHA-256 verified investigation")
    bundles = bundle.add_subparsers(dest="bundle_command", required=True)
    pack = bundles.add_parser("pack")
    pack.add_argument("-o", "--output", required=True)
    restore = bundles.add_parser("restore")
    restore.add_argument("file")
    from .analysis import FEATURES
    for command in ("analyze", "analyze-demo"):
        analysis = commands.add_parser(command, help="Offline diagnostic catalogue")
        analysis.add_argument("kind", choices=sorted(FEATURES))
        analysis.add_argument("--run")
        analysis.add_argument("--before")
        analysis.add_argument("--after")
        analysis.add_argument("--limit", type=int, default=10)
    return parser


def execute(args):
    from .outputs import check_output, write_bytes
    if args.command == "db-check":
        return db_check.run(args)
    if getattr(args, "output", None) is not None:
        check_output(args.output, (args.db,))
    if args.command == "sample":
        write_bytes(args.output, files("tracetrellis").joinpath("samples/demo.json").read_bytes())
        return {"output": args.output}
    if args.command == "bundle" and args.bundle_command == "restore":
        from .bundle import apply_bundle, read_bundle
        spans, queries = read_bundle(args.file)
        store = Store(args.db, initialize=False)
        try:
            return apply_bundle(store, spans, queries)
        finally:
            store.close()
    if args.command == "analyze-demo":
        from .analysis import analyze
        from .model import native_document
        spans = native_document(json.loads(files("tracetrellis").joinpath("samples/analysis-demo.json").read_text(encoding="utf-8")))
        return analyze(spans, args.kind, run=args.run, before=args.before, after=args.after, limit=args.limit)
    store = Store(args.db)
    try:
        if args.command == "analyze":
            from .analysis import analyze
            return analyze(store.spans(), args.kind, run=args.run, before=args.before, after=args.after, limit=args.limit)
        if args.command == "import":
            return store.add(load_file(args.file, args.run))
        if args.command == "list":
            from .query import select
            return select(store.spans(), run=args.run, service=args.service, status=args.status, min_ms=args.min_ms)
        if args.command == "tree":
            from .graph import forest
            return forest([s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "timeline":
            from .timeline import timeline
            return timeline([s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "health":
            from .health import inspect_span
            return [{"run_id": s["run_id"], "trace_id": s["trace_id"], "span_id": s["span_id"], **inspect_span(s)} for s in store.spans() if not args.run or s["run_id"] == args.run]
        if args.command == "export":
            from .exporter import write_native
            return write_native(args.output, [s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "serve":
            from .server import serve
            serve(args.db, args.port)
            return None
        if args.command == "compare":
            from .compare import compare
            return compare(store.spans(), args.before, args.after)
        if args.command == "stats":
            from .statistics import statistics
            return statistics([s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "tokens":
            from .tokens import token_usage
            return token_usage([s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "self-time":
            from .selftime import self_times
            return self_times([s for s in store.spans() if not args.run or s["run_id"] == args.run])
        if args.command == "query":
            from .saved import list_queries, run_query, save_query
            if args.query_command == "save":
                return save_query(store, args.name, {"run": args.run, "service": args.service, "status": args.status, "min_ms": args.min_ms})
            if args.query_command == "run":
                return run_query(store, args.name)
            return list_queries(store)
        if args.command == "redact":
            from .exporter import write_native
            from .redaction import redact
            spans = [s for s in store.spans() if not args.run or s["run_id"] == args.run]
            return write_native(args.output, redact(spans, args.key))
        if args.command == "report":
            from .report import write_report
            return write_report(args.output, store.spans(), args.before, args.after)
        if args.command == "check":
            from .rules import evaluate
            with open(args.rules, encoding="utf-8-sig") as source:
                rules = json.load(source, parse_float=str)
            return evaluate([s for s in store.spans() if not args.run or s["run_id"] == args.run], rules)
        if args.command == "bundle":
            from .bundle import pack
            return pack(store, args.output)
    finally:
        store.close()


def main(argv=None):
    from .portable_cli import COMMANDS
    from .portable_cli import main as portable_main
    arguments = sys.argv[1:] if argv is None else argv
    if arguments and arguments[0] in COMMANDS:
        try:
            return portable_main(arguments)
        except (ValueError, OSError, TypeError, KeyError, RecursionError, sqlite3.Error) as error:
            print(str(error), file=sys.stderr)
            return 2
    try:
        args = build_parser().parse_args(argv)
        result = execute(args)
        if result is not None:
            # Preserve non-ASCII endpoint labels even in a legacy Windows CI pipe.
            print(json.dumps(result, ensure_ascii=args.command == "db-check", indent=2, allow_nan=False))
        return result["exit_code"] if args.command in {"check", "db-check"} else 0
    except (TraceError, OSError, sqlite3.Error, ValueError, TypeError, RecursionError) as error:
        print("tracetrellis: " + str(error), file=sys.stderr)
        return 2
