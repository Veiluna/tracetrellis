"""Render only the public comparison fields, with no data in executable contexts."""

from base64 import b64encode
from hashlib import sha256
from html import escape
from importlib.resources import files

STATES = {"fail": "超限", "unknown": "证据不足", "pass": "通过"}
REASONS = {
    "missing_baseline": "缺少基线请求。请检查服务名、方法和路由模板能否对应。",
    "missing_candidate": "缺少本次请求。请检查本次采集范围及路由模板。",
    "too_few_requests": "样本不足。请按相同条件补采请求，直到两侧都达到最低样本数。",
    "no_db_evidence": "部分或全部请求未观测到数据库调用，可能是缓存命中或插桩缺失。请检查采样范围。",
    "incomplete_trace": "链路不完整。请补齐缺失的调用记录，再重新比较。",
}


def _asset(extension):
    asset = files("tracetrellis").joinpath("web").joinpath(f"db_report.{extension}")
    text = asset.read_text(encoding="utf-8").replace("\r\n", "\n")
    digest = b64encode(sha256(text.encode()).digest()).decode()
    return text, f"'sha256-{digest}'"


def _num(value):
    return "—" if value is None else str(int(value))


def _change(group):
    delta = group["delta"]
    return f"+{int(delta)}" if delta and delta > 0 else _num(delta)


def _endpoint(group):
    return (
        f'<bdi class="method">{escape(group["method"])}</bdi> '
        f'<bdi class="route">{escape(group["route"])}</bdi> '
        f'<bdi class="service">{escape(group["service"])}</bdi>'
    )


def _scale(peak):
    """Five equal intervals, rounded up to 1, 2, 5 or 10 times a power of ten."""
    step = max(1, (peak + 4) // 5)
    power = 10 ** (len(str(step)) - 1)
    return next(n * power for n in (1, 2, 5, 10) if n * power >= step)


def _series(label, sample, maximum):
    if not sample:
        return f'<p class="missing">{label}未观测到请求</p>'
    buckets = []
    for calls, count in sample["distribution"]:
        calls, count = int(calls), int(count)
        # At small scales each segment is a single observed database span.
        separators = ""
        if maximum <= 25 and calls > 1:
            path = "".join(f"M{x} 0V1" for x in range(1, calls))
            separators = f'<path d="{path}" vector-effect="non-scaling-stroke"/>'
        buckets.append(f"""
          <div class="bucket">
            <span>{label}<small>{count} 个请求</small></span>
            <svg viewBox="0 0 {maximum} 1" preserveAspectRatio="none" aria-hidden="true">
              <rect width="{calls}" height="1"/>{separators}
            </svg>
            <b>{calls} 次</b>
          </div>""")
    return '<div class="series">' + "".join(buckets) + "</div>"


def _distribution(before, after):
    observations = [side for side in (before, after) if side]
    step = _scale(max((int(side["max"]) for side in observations), default=0))
    count = sum(len(side["distribution"]) for side in observations)
    hidden = " hidden" if count + 2 - len(observations) <= 4 else ""
    hint = f'<small class="hint"{hidden}>共 {count} 组<span>，滚动查看</span></small>'
    ticks = "".join(f"<span>{i * step}</span>" for i in range(6))
    return f"""
      <figure>
        <figcaption>调用次数分布{hint}<small>横轴为每个请求的调用次数</small></figcaption>
        <div class="plot" tabindex="0" role="region" aria-label="基线与本次的请求分布">
          <div class="baseline">{_series("基线", before, step * 5)}</div>
          <div class="candidate">{_series("本次", after, step * 5)}</div>
          <div class="axis{" wide" if step >= 200 else ""}" aria-hidden="true">{ticks}</div>
        </div>
      </figure>"""


def _advice(group, demo):
    if group["state"] == "unknown":
        return "补采建议", REASONS[group["reason"]]
    if demo and group["route"] == "/orders":
        if demo["mode"] == "fixed":
            return (
                "复测结果",
                "查询 1 次订单列表，再用 1 次查询批量读取全部明细。每个请求共调用 2 次，与基线持平。",
            )
        return (
            "复测建议",
            (
                f"查询 1 次订单列表，再逐笔查询 {int(demo['orders'])} 次明细。"
                "改为批量读取明细后，用相同订单复测，核对返回结果和调用次数。"
            ),
        )
    if group["state"] == "pass":
        return "复测建议", "保留这组样本，后续改动用相同的请求规模和采样设置复测。"
    return (
        "复测建议",
        (
            "检查是否在循环中逐条读取关联数据。用相同请求和采样配置复测，核对返回结果与 P95。"
            "仅凭调用次数无法确认 N+1。"
        ),
    )


def _detail(index, group, demo):
    state = group["state"]
    before, after = group["baseline"], group["candidate"]
    limit = (
        "允许上限未知"
        if group["limit"] is None
        else f"允许上限 <strong>{_num(group['limit'])}</strong> 次 / 请求"
    )
    if group["delta"] is None:
        summary = '<p class="unavailable">暂不可比</p>'
    else:
        summary = f"""
          <p class="score">{_num(before["p95"])} <span>→</span>
            <strong>{_num(after["p95"])}</strong> <small>次</small>
            <em>{_change(group) if group["delta"] else "持平"}</em>
          </p>"""
    advice, text = _advice(group, demo)
    return f"""
    <article id="group-{index}" class="{state}" aria-labelledby="title-{index}">
      <div class="overview">
        <div class="finding">
          <h2 id="title-{index}" tabindex="-1">{_endpoint(group)}</h2>
          <p class="measure">每请求数据库调用次数 · P95</p>
          {summary.lstrip()}
          <div class="verdict"><b>{STATES[state]}</b>
            <span>{limit}</span>
          </div>
        </div>
        {_distribution(before, after).lstrip()}
      </div>
      <aside><b>{advice}</b><span>{text}</span></aside>
    </article>"""


def _row(index, group):
    state = group["state"]
    changed = int(group["delta"] not in (None, 0))
    cells = []
    for side in ("baseline", "candidate"):
        values = group[side]
        cells.append(
            f"<td>{_num(values['p95'])}<small>{_num(values['requests'])} 个请求</small></td>"
            if values
            else "<td>—<small>未观测</small></td>"
        )
    return f"""
      <tr class="{state}" data-changed="{changed}">
        <th scope="row"><button aria-controls="group-{index}">{_endpoint(group)}</button></th>
        {"".join(cells)}
        <td>{_num(group["limit"])}</td>
        <td class="delta">{_change(group)}</td>
        <td><b>{STATES[state]}</b></td>
      </tr>"""


def _listing(groups):
    options = {"all": "全部", "fail": "超限", "changed": "有变化", "unknown": "证据不足"}
    buttons = "".join(
        f'<button data-filter="{key}">{label}</button>' for key, label in options.items()
    )
    return f"""
    <section id="listing" aria-labelledby="list-title">
      <div class="toolbar">
        <h2 id="list-title">接口明细 <span id="count" role="status"></span></h2>
        <div id="filters" role="group" aria-label="筛选接口">{buttons}</div>
        <label class="search">
          <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10" cy="10" r="7"/>
            <path d="m15 15 6 6"/></svg>
          <input type="search" placeholder="搜索路由、服务或方法" aria-label="搜索路由、服务或方法">
        </label>
      </div>
      <table aria-label="各接口的每请求数据库调用次数">
        <thead><tr><th>接口与服务</th><th>基线 P95</th><th>本次 P95</th>
          <th>允许上限</th><th>变化</th><th>结论</th></tr></thead>
        <tbody>{"".join(_row(i, g) for i, g in enumerate(groups))}</tbody>
      </table>
      <div id="empty" hidden>没有匹配的接口。<button>清除筛选</button></div>
    </section>"""


def _source(demo):
    if demo is None:
        return "外部链路观测", "采样或插桩不全可能低估调用次数。"
    equal = "返回结果一致" if demo["equal_results"] else "尚未确认返回结果"
    return "本地 SQLite 实测 · 合成数据", f"{int(demo['orders'])} 笔订单，{equal}"


def _quality(label, stats):
    return (
        f"<p><b>{label}</b> 选中 {_num(stats['requests'])} 个请求 · 全文件去重后 {_num(stats['spans'])} 个 span"
        f" · 重复 {_num(stats['duplicates'])} · 相关链路未归属 {_num(stats['unattributed'])}"
        f" · 不完整 {_num(stats['incomplete'])}</p>"
    )


def _navigation(mode):
    tabs = []
    for key, href, text in (
        ("regression", "index.html", "查询退化"),
        ("fixed", "fixed.html", "批量修复"),
    ):
        current = ' aria-current="page"' if key == mode else ""
        tabs.append(f'<a href="{href}"{current}>{text}</a>')
    return (
        '<nav aria-label="切换实验场景">'
        + "".join(tabs)
        + '<a href="https://github.com/Veiluna/tracetrellis#readme">复现步骤 ↗</a></nav>'
    )


def render_db_report(report, *, published_demo=False):
    """Build one standalone document. Search and print enhancement need no server."""
    css, style_hash = _asset("css")
    js, script_hash = _asset("js")
    policy, demo = report["policy"], report["demo"]
    groups = sorted(
        report["groups"],
        key=lambda g: (
            list(STATES).index(g["state"]),
            -(g["delta"] or 0),
            bool(demo) and g["route"] != "/orders",
        ),
    )
    source, note = _source(demo)
    nav = _navigation(demo["mode"]) if published_demo and demo else ""
    state = report["state"]
    failures = sum(g["state"] == "fail" for g in groups)
    verdict = f"{failures} 个接口超限" if failures else STATES[state]
    filters = "".join(
        f" · {label} <bdi>{escape(policy[key])}</bdi>"
        for key, label in (("service", "服务"), ("route", "路由"))
        if policy.get(key) is not None
    )
    if groups:
        body = "".join(_detail(i, g, demo) for i, g in enumerate(groups)) + _listing(groups)
    else:
        body = '<p class="blank">没有可展示的接口。请检查采集范围、筛选条件和 HTTP 路由模板。</p>'
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none';
    form-action 'none'; style-src {style_hash}; script-src {script_hash}">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>数据库调用回归检查 · TraceTrellis</title>
  <style>{css}</style>
</head>
<body>
  <header><div class="wrap">
    <svg class="logo" viewBox="0 0 32 32" aria-hidden="true">
      <path d="M5 7h22M11 7v18m10-18v18M11 16h10"/>
      <circle cx="5" cy="7" r="3"/><circle cx="27" cy="7" r="3"/>
      <circle cx="11" cy="25" r="3"/><circle cx="21" cy="25" r="3"/>
    </svg>
    <strong>TraceTrellis</strong>{nav or "<span>离线报告</span>"}
    <button id="print"><svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M6 9V3h12v6M6 17H3V9h18v8h-3M6 14h12v7H6z"/></svg>打印全部</button>
  </div></header>
  <main class="wrap">
    <div class="intro">
      <div>
        <h1>数据库调用回归检查 <span class="{state}">{verdict}</span></h1>
        <p>共 {len(groups)} 个接口 · 每侧至少 {_num(policy["min_requests"])} 个请求
          · P95 允许增加 {_num(policy["max_extra"])} 次{filters}</p>
      </div>
      <div class="source"><b>{source}</b><p>{note}</p></div>
    </div>
    {body.lstrip()}
    <footer>
      <h2>统计口径与采集质量</h2>
      <p>按服务、方法和路由模板分组。每个数据库 span 只计入最近的上游 HTTP 服务请求。
        P95 取升序排列后第 95 百分位的最近秩。允许上限为基线 P95 加允许增量。</p>
      <p>采样或链路缺失会影响统计。未观测到调用时，无法确认实际调用为零。
        仅凭次数变化无法判定 N+1。分享前请检查服务名与路由模板。</p>
      {_quality("基线", report["baseline"])}
      {_quality("本次", report["candidate"])}
    </footer>
  </main>
  <script>{js}</script>
</body>
</html>"""
