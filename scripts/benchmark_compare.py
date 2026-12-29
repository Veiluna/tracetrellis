"""对指定的可信 TraceTrellis 发行包，单独测量内存中的 compare()。"""

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns


def workload(groups, per_group):
    for run in ("base", "next"):
        for n in range(groups * per_group):
            operation = n % groups
            yield {
                "run_id": run,
                "trace_id": f"request-{n}",
                "span_id": "1",
                "service": f"service-{operation % 10}",
                "name": f"operation-{operation}",
                "start_ns": 2**60,
                "end_ns": None if n % 19 == 0 else 2**60 + n + int(run == "next"),
                "status": "error" if n % 53 == 0 else "ok",
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="本机可信的 tracetrellis.pyz 路径")
    parser.add_argument("--groups", type=int, default=500, help="操作分组个数")
    parser.add_argument("--per-group", type=int, default=40, help="每侧每组的 span 数")
    parser.add_argument("--repeat", type=int, default=5, help="预热后的重复次数")
    args = parser.parse_args()
    if min(args.groups, args.per_group, args.repeat) < 1:
        parser.error("分组数、样本数和重复次数均须大于 0")
    archive = args.archive.resolve(strict=True)
    sys.path.insert(0, str(archive))
    import tracetrellis
    from tracetrellis.compare import compare

    if archive not in Path(tracetrellis.__file__).parents:
        raise RuntimeError("载入的模块不属于指定程序包。")
    spans = list(workload(args.groups, args.per_group))
    reference = compare(spans, "base", "next")
    if len(reference["groups"]) != args.groups:
        raise RuntimeError("实际分组数与输入不符。")
    times = []
    for _ in range(args.repeat):
        start = perf_counter_ns()
        result = compare(spans, "base", "next")
        times.append((perf_counter_ns() - start) / 1_000_000)
        if result != reference:
            raise RuntimeError("多轮比较结果不一致。")
    encoded = json.dumps(reference, sort_keys=True, separators=(",", ":")).encode()
    print(
        json.dumps(
            {
                "version": tracetrellis.__version__,
                "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                "python": platform.python_version(),
                "platform": platform.system() + " " + platform.machine(),
                "spans": len(spans),
                "groups": args.groups,
                "per_group_per_run": args.per_group,
                "elapsed_ms": times,
                "median_ms": median(times),
                "result_sha256": hashlib.sha256(encoded).hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
