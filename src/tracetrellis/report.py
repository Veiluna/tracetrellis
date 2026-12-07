"""A self-contained comparison report with no script or external resources."""
from html import escape

from .compare import compare
from .outputs import write_bytes


def render_report(spans, before, after):
    data = compare(spans, before, after)
    def text(value):
        return escape(str(value), quote=True)
    def timing(value):
        return "未知" if value is None else text(f"{value / 1000000:.3f} ms")
    def cell(group):
        if group is None:
            return "未出现"
        return f'{timing(group["total_duration_ns"])}<small>{group["count"]} 个 span · {group["known"]} / {group["unknown"]} 已知 / 未知<br>p50 {timing(group["p50_ns"])} · p95 {timing(group["p95_ns"])} · {group["errors"]} 个错误</small>'
    rows = []
    for row in data["groups"]:
        rows.append(f'<tr><td>{text(row["service"])}<small>{text(row["name"])}</small></td><td>{cell(row["before"])}</td><td>{cell(row["after"])}</td><td>{timing(row["duration_delta_ns"])}</td></tr>')
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'"><title>TraceTrellis 运行对比</title><style>body{max-width:1100px;margin:50px auto;padding:0 25px;background:#f5f3ed;color:#244334;font:14px Segoe UI,Arial}h1{font:42px Georgia,serif}p{color:#6c8068}table{width:100%;border-collapse:collapse;margin-top:30px}th,td{text-align:left;padding:18px 10px;border-bottom:1px solid #c5cfba}th{font-size:11px;text-transform:uppercase;letter-spacing:1px}small{display:block;font-size:11px;color:#78876f;line-height:1.9;margin-top:6px}footer{margin-top:35px;color:#78876f;font-size:11px}</style><h1>两个 run 的并列对比</h1><p>TraceTrellis · ' + text(before) + ' → ' + text(after) + '</p><table><thead><tr><th>服务 / 操作</th><th>基线总耗时</th><th>候选总耗时</th><th>耗时差值</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table><footer>总耗时为已观察 span 耗时之和，可能包含重叠工作。分位数仅对已知耗时使用最近秩（nearest-rank）方法计算，未知和未出现分别标注。报告含服务与操作名，分享前请检查。不加载网络资源或脚本。</footer></html>'


def write_report(path, spans, before, after):
    write_bytes(path, render_report(spans, before, after).encode("utf-8"))
    return {"output": str(path)}

