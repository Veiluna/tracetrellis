"""A self-contained comparison report with no script or external resources."""
from html import escape

from .compare import compare
from .outputs import write_bytes


def render_report(spans, before, after):
    data = compare(spans, before, after)
    def text(value):
        return escape(str(value), quote=True)
    def timing(value):
        return "unknown" if value is None else text(f"{value / 1000000:.3f} ms")
    def cell(group):
        if group is None:
            return "absent"
        return f'{timing(group["total_duration_ns"])}<small>{group["count"]} spans · {group["known"]} / {group["unknown"]} known / unknown<br>p50 {timing(group["p50_ns"])} · p95 {timing(group["p95_ns"])} · {group["errors"]} errors</small>'
    rows = []
    for row in data["groups"]:
        rows.append(f'<tr><td>{text(row["service"])}<small>{text(row["name"])}</small></td><td>{cell(row["before"])}</td><td>{cell(row["after"])}</td><td>{timing(row["duration_delta_ns"])}</td></tr>')
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'"><title>TraceTrellis comparison</title><style>body{max-width:1100px;margin:50px auto;padding:0 25px;background:#f5f3ed;color:#244334;font:14px Segoe UI,Arial}h1{font:42px Georgia,serif}p{color:#6c8068}table{width:100%;border-collapse:collapse;margin-top:30px}th,td{text-align:left;padding:18px 10px;border-bottom:1px solid #c5cfba}th{font-size:11px;text-transform:uppercase;letter-spacing:1px}small{display:block;font-size:11px;color:#78876f;line-height:1.9;margin-top:6px}footer{margin-top:35px;color:#78876f;font-size:11px}</style><h1>Two runs, side by side.</h1><p>TraceTrellis · ' + text(before) + ' → ' + text(after) + '</p><table><thead><tr><th>Service / operation</th><th>Baseline total</th><th>Candidate total</th><th>Duration delta</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table><footer>Duration totals sum observed spans and may include overlapping work. Percentiles: nearest-rank over known durations only. Unknown and absent values are explicit. This report contains service and operation names; inspect before sharing. No network resources or scripts.</footer></html>'


def write_report(path, spans, before, after):
    write_bytes(path, render_report(spans, before, after).encode("utf-8"))
    return {"output": str(path)}
