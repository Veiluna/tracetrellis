"""Compare the observed number of database calls per HTTP request."""

from collections import Counter, defaultdict

from .analysis import percentile
from .db_input import observations, read_batches, valid_route, valid_service
from .errors import TraceError
from .outputs import check_output, write_bytes
from .publication import preflight_outputs


def add_command(commands):
    parser = commands.add_parser(
        "db-check",
        help="按 HTTP 接口检查数据库调用次数是否上升",
        description="比较两批 OTLP JSON / JSONL，或运行内置 SQLite 订单实验。",
        allow_abbrev=False,
    )
    parser.add_argument("baseline", nargs="?", help="基线导出")
    parser.add_argument("candidate", nargs="?", help="候选导出")
    parser.add_argument("--demo", choices=("regression", "fixed"), help="运行退化或修复样例")
    parser.add_argument("--min-requests", type=int, default=20, help="每侧最少请求数，默认 20")
    parser.add_argument("--max-extra", type=int, default=0, help="P95 允许多出的调用次数，默认 0")
    parser.add_argument("--service", help="只比较指定服务，精确匹配")
    parser.add_argument("--route", help="只比较指定 http.route 模板，精确匹配")
    parser.add_argument("--html", help="将独立中文报告保存到新文件")


def _summarize(counts):
    distribution = Counter(counts)
    return {
        "requests": len(counts),
        "db_spans": sum(counts),
        "zero_requests": distribution[0],
        "p50": percentile(counts, 50),
        "p95": percentile(counts, 95),
        "max": max(counts),
        "distribution": [[n, distribution[n]] for n in sorted(distribution)],
    }


def _measure(index, duplicates, policy, namespaces):
    file_spans = len(index)
    # Keep the complete parent chain for every potentially relevant trace.
    if policy["service"] is not None:
        relevant = {
            key[0] for key, item in index.items() if item.service in (None, policy["service"])
        }
        index = {key: item for key, item in index.items() if key[0] in relevant}
    # Use a forest walk so that batch order and deep middleware stacks have no effect.
    children = defaultdict(list)
    pending = []
    for key, item in index.items():
        if (
            item.service
            and (item.endpoint or item.database)
            and item.namespace is not None
            and namespaces.setdefault(item.service, item.namespace) != item.namespace
        ):
            raise TraceError("同名服务的 service.namespace 不一致，请按命名空间分开导出。")
        if item.parent in index:
            children[item.parent].append(key)
        else:
            pending.append((key, None))

    calls = {}
    unattributed = 0
    incomplete = 0
    visited = 0
    while pending:
        key, owner = pending.pop()
        visited += 1
        item = index[key]
        incomplete += int(item.incomplete)
        if item.server:
            # Nested servers own their own requests. Never charge an outer route
            # for a child server whose HTTP template could not be identified.
            owner = key if item.endpoint else None
            if owner is not None:
                calls[owner] = 0
        if item.database:
            if owner is None or item.service != index[owner].service:
                unattributed += 1
            else:
                calls[owner] += 1
        pending.extend((child, owner) for child in children.get(key, ()))
    # Nodes with no path to a root (cycles and their descendants) are not samples.
    incomplete += len(index) - visited

    by_endpoint = defaultdict(list)
    for key, count in calls.items():
        endpoint = index[key].endpoint
        service, _, route = endpoint
        if policy["service"] is not None and service != policy["service"]:
            continue
        if policy["route"] is not None and route != policy["route"]:
            continue
        by_endpoint[endpoint].append(count)
    summary = {
        "spans": file_spans,
        "duplicates": duplicates,
        "unattributed": unattributed,
        "incomplete": incomplete,
        "requests": sum(map(len, by_endpoint.values())),
    }
    return summary, {k: _summarize(v) for k, v in by_endpoint.items()}


def _compare_endpoint(endpoint, baseline, candidate, policy, incomplete):
    service, method, route = endpoint
    limit = baseline["p95"] + policy["max_extra"] if baseline else None
    state = "unknown"
    delta = None
    if baseline is None:
        reason = "missing_baseline"
    elif candidate is None:
        reason = "missing_candidate"
    elif incomplete:
        reason = "incomplete_trace"
    elif min(baseline["requests"], candidate["requests"]) < policy["min_requests"]:
        reason = "too_few_requests"
    elif baseline["zero_requests"] or candidate["zero_requests"]:
        reason = "no_db_evidence"
    else:
        delta = candidate["p95"] - baseline["p95"]
        state, reason = (
            ("fail", "over_budget") if candidate["p95"] > limit else ("pass", "within_budget")
        )
    return {
        "service": service,
        "method": method,
        "route": route,
        "state": state,
        "reason": reason,
        "baseline": baseline,
        "candidate": candidate,
        "delta": delta,
        "limit": limit,
    }


def _compare(before, after, policy, demo):
    namespaces = {}
    left, duplicates = observations(before, "基线")
    trace_ids = {trace for trace, _ in left}
    baseline, first = _measure(left, duplicates, policy, namespaces)
    del left
    right, duplicates = observations(after, "候选")
    if any(trace in trace_ids for trace, _ in right):
        raise TraceError("两侧含相同的 trace ID，请分别采集独立批次，避免将重放当成复测。")
    candidate, second = _measure(right, duplicates, policy, namespaces)
    incomplete = any(s["incomplete"] or s["unattributed"] for s in (baseline, candidate))
    rows = [
        _compare_endpoint(endpoint, first.get(endpoint), second.get(endpoint), policy, incomplete)
        for endpoint in sorted(first.keys() | second.keys())
    ]
    states = {row["state"] for row in rows}
    if "fail" in states:
        state, code = "fail", 1
    elif states == {"pass"}:
        state, code = "pass", 0
    else:
        state, code = "unknown", 2
    return {
        "format": "tracetrellis-db-check/1",
        "state": state,
        "exit_code": code,
        "policy": policy,
        "demo": demo,
        "baseline": baseline,
        "candidate": candidate,
        "groups": rows,
    }


def run(args):
    if args.min_requests < 1 or args.max_extra < 0:
        raise TraceError("--min-requests 至少为 1，--max-extra 不能为负数。")
    if any(v is not None and not v.strip() for v in (args.service, args.route)):
        raise TraceError("服务和路由筛选值不能为空。")
    if args.service is not None and not valid_service(args.service):
        raise TraceError("请使用明确的服务名，避免网址或 SDK 默认占位名。")
    if args.route is not None and not valid_route(args.route):
        raise TraceError("请使用以 / 开头的 HTTP 路由模板，去掉域名、查询参数与片段。")
    if args.html is not None:
        if not args.html.strip():
            raise TraceError("请为 --html 指定新文件。")
        try:
            preflight_outputs([args.html], (args.db, args.baseline, args.candidate))
            check_output(args.html, (args.db,))
        except (ValueError, OSError, RuntimeError):
            raise TraceError("报告路径已存在、保留或不可用，请在已有目录中选择新文件。") from None
    policy = {
        "min_requests": args.min_requests,
        "max_extra": args.max_extra,
        "service": args.service,
        "route": args.route,
    }
    if args.demo:
        if args.baseline is not None or args.candidate is not None:
            raise TraceError("演示模式与文件输入不能同时使用。")
        from .db_demo import run_demo

        baseline, candidate, demo = run_demo(args.demo)
        report = _compare([baseline], [candidate], policy, demo)
    else:
        if not args.baseline or not args.candidate:
            raise TraceError("请提供基线和候选两个文件，或使用 --demo regression 运行示例。")
        report = _compare(read_batches(args.baseline), read_batches(args.candidate), policy, None)
    if args.html:
        from .db_report import render_db_report

        content = render_db_report(report).encode("utf-8")
        try:
            write_bytes(args.html, content)
        except (ValueError, OSError):
            raise TraceError("无法写入报告，请检查文件名、目录权限与硬链接支持。") from None
    return report
