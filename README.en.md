# TraceTrellis v3.50.0 · Catch database call regressions before a merge

[Download the Python 3.11+ zipapp](https://github.com/Veiluna/tracetrellis/releases/download/v3.50.0/tracetrellis.pyz) · [Interactive example in Chinese](https://veiluna.github.io/tracetrellis/) · [中文](README.md)

Two versions return exactly the same 20 orders. The second version fetches line items once per order, taking the number of SQLite reads from 2 to 21 per request. Run both scenarios locally with the Python standard library.

```sh
python tracetrellis.pyz db-check --demo regression --html regression.html
python tracetrellis.pyz db-check --demo fixed --html fixed.html
```

The first command deliberately exits 1. Open the resulting report, then run the second command to check the batched fix (exit 0). The demo runs real SQLite statements with synthetic requests. The optional [Flask example](examples/flask-sqlite/) uses loopback HTTP and OpenTelemetry instrumentation.

For a test of your own, export two independent OTLP JSON or JSONL batches. Use matching workloads and sampling settings. The default requires at least 20 requests per endpoint on each side and permits no increase in P95 database spans per request.

```sh
python tracetrellis.pyz db-check baseline.jsonl candidate.jsonl --service shop-api --route /orders --html review.html
```

Read the JSON on stdout or use the process status in CI. Exit 2 indicates insufficient evidence or invalid input/output. Group identity uses service, HTTP method and route template. Zero observed calls can indicate incomplete instrumentation. When counts increase, investigate workload size, retries and per-record queries. Reports contain service names and route templates, so check them before sharing. [Input and policy details in Chinese](docs/DB_CHECK.md)

## Earlier workflows

### TraceTrellis v3.49.0 · Find parent windows above an observed-gap threshold

[Download the standalone release](https://github.com/Veiluna/tracetrellis/releases/download/v3.49.0/tracetrellis.pyz) · [中文工作台](README.md)

Load [the synthetic trace](samples/parent-window.json), open demo / parallel / root, then inspect the parent window. For the version-specific steps and observed results, see the Chinese guide.

---

# TraceTrellis v3.29.0 · Service failure rates with valid denominator

[Download v3.29.0: tracetrellis.pyz](https://github.com/Veiluna/tracetrellis/releases/download/v3.29.0/tracetrellis.pyz) · [Candidate file / 本地候选产物](tracetrellis.pyz) · Python 3.11+ · MIT

**按服务显示失败率与有效分母并返回匹配集合**

Typical task / 典型任务：inspect local synthetic evidence using one standalone download / 用单个下载产物检查本地合成证据。

```sh
python tracetrellis.pyz sample -o synthetic-trace.json
python tracetrellis.pyz --db investigation.sqlite3 serve --port 8765
# Open http://127.0.0.1:8765/
```

Maintainer workflow guide / 维护人实发通用攻略: https://gist.github.com/Veiluna/1f0e3235d7e26d18eb5b4f601e8943e0

Select `synthetic-trace.json` → Preview file → Confirm import. Observe 7 spans across baseline/candidate and one unknown duration. Select a run and open a span. Preview alone stores nothing. Use your own external native trace or OTLP JSON through the same file selector.

选择生成的 `synthetic-trace.json` → Preview file → Confirm import，可看到 baseline/candidate 两个 run 共 7 个 span，其中 1 个耗时未知。选择 run 后打开 span。仅预览不写入。自己的外部 native trace 或 OTLP JSON 也走同一文件选择入口。

Current release demonstration / 本版可判定演示：Summarize observed failure rates: model is 1 failed / 2 known; clicking its row returns the corresponding 2 spans. / 服务失败率中 model 为 1/2，点击返回对应 2 项证据。

Cumulative operations / 累积操作:
- v3.10.0: Actionable empty and populated onboarding / 空库和已有数据的可操作入门导航
- v3.11.0: Downloadable synthetic trace for deliberate import / 下载合成 trace，文件预览并确认后导入
- v3.12.0: Composite run/trace focus and exit / 聚焦同 run/trace 并退出
- v3.13.0: Instant operation search in returned spans / 对返回集合即时搜索操作名
- v3.14.0: Explicit error-only filter / 只看明确错误并恢复全部
- v3.15.0: Known duration ranking with separate unknowns / 按已知耗时降序，未知另列
- v3.16.0: Unknown-duration evidence filter / 只看耗时未知并检查证据
- v3.17.0: Observed service counts and selector / 按已观察服务筛选并查看范围计数
- v3.18.0: Deterministic longest-known-span navigation / 打开最长的可信耗时 span
- v3.19.0: Verified parent navigation in same run/trace / 跳到同 run/trace 的有效父节点
- v3.20.0: Direct child navigation / 列出直接孩子并逐个导航
- v3.21.0: Exception-only event view / 只看异常事件并恢复全部事件
- v3.22.0: Attribute key search and clear / 按属性键搜索并清除
- v3.23.0: Composite identity export / 导出标明各部分的组合身份
- v3.24.0: Session investigation selection / 在会话调查清单保留所选 span
- v3.25.0: Minimal selected evidence export / 导出默认省略属性与事件正文的证据清单
- v3.26.0: Two-span known/unknown comparison / 对照两个 span，未知耗时不参与差值
- v3.27.0: Preserved run-switch filters and clear / 跨 run 保留可适用筛选并一键清空
- v3.28.0: Printable scoped known/unknown handoff / 生成已知与未知计数的可打印范围摘要
- v3.29.0: Service failure rates with valid denominator / 按服务显示失败率与有效分母并返回匹配集合

---

# TraceTrellis v3.9.0 — Shareable audit summaries / 可分享审计摘要

[Download standalone pyz / 下载独立程序](https://github.com/Veiluna/tracetrellis/releases/download/v3.9.0/tracetrellis.pyz) · Python 3.11+ · MIT

Single-file demo in an empty directory / 空目录只放一个 pyz：

```sh
python tracetrellis.pyz audit-demo --html report.html
```

Use your own local data / 使用自己的本地数据：

```sh
python tracetrellis.pyz playbook plan.json --db notebook.sqlite -o result.json --receipt receipt.json
```

Compare two saved artifacts without a running service or original database. / 无需运行服务或原数据库即可比较两份已保存产物。 The command also writes report.html with aggregate counts only. / 同时生成仅含聚合计数的 report.html。

Actual output, selected fields / 实际输出节选（[完整输出](docs/DEMO.json)）：

```json
{
  "format": "tracetrellis-audit-diff/1",
  "first_change": {
    "section": "errors",
    "comparable": true,
    "reason": null,
    "matched_delta": 0,
    "errors_delta": 1,
    "unknown_delta": 0,
    "services": {
      "added": [],
      "removed": []
    },
    "operations": {
      "added": [],
      "removed": []
    },
    "max_delta_ns": 0,
    "status_coverage": {
      "before_known": 2,
      "before_total": 2,
      "after_known": 2,
      "after_total": 2
    },
    "service_deltas": [
      {
        "service": "api",
        "delta": 0
      },
      {
        "service": "worker",
        "delta": 0
      }
    ],
    "new_errors": 1,
    "recovered_errors": 0,
    "no_longer_observed_errors": 0
  }
}
```

[Input schemas and end-to-end workflow / 输入格式与完整流程](docs/PORTABLE.md)

Compatibility / 兼容说明：v2 adds portable JSON plans while keeping all v1.20 commands and data formats. v3 keeps v2 plan inputs and adds checksummed receipts; no database migration is required. New selectors/checks require the release that introduced them. Receipt hashes detect accidental corruption, not authenticity. Incomparable inputs return 2 only when --gate is used; --gate returns 1 for new failures and 0 for no new failures. v2 has no receipt comparison or --gate command.

本工具只运行显式本地数据和合成演练，不访问上游，不发现凭据。演示不代表真实服务测量。结果文件拒绝覆盖输入和已有文件。收据排除原始属性、请求头和正文；名称/配置仍是用户数据，分享前请审查。身份散列只保证不含原文，不构成匿名化。分享 HTML 仅含计数。

# TraceTrellis v1.20.0

**On-call handoff summary / 值班交接摘要** — offline JSON diagnostics, Python 3.11+, standard library, MIT.

## Run this version / 立即运行本版

[Download v1.20.0: tracetrellis.pyz](https://github.com/Veiluna/tracetrellis/releases/download/v1.20.0/tracetrellis.pyz) · [中文上手](README.zh-CN.md)

The file runs from an otherwise empty directory. 下载后在空目录运行，无需安装或账户。

```sh
python tracetrellis.pyz analyze-demo handoff
```

Bundled data is invented and synthetic; this is not a live service measurement. 实例为内置合成数据，不代表实机或线上测量。
2 runs; 1 unknown duration; attribute values and raw events excluded. / 汇总2次运行，1条时长未知，不含属性值和原始事件。

Verified output excerpt / 已验证输出片段：

```text
{"runs":[{"run_id":"baseline","spans":7,"traces":2,"services":["gateway","model","search","worker"],"known_duration":6,"unknown_duration":1},{"run_id":"candidate","spans":3,"traces":1,"services":["gateway","model","search"],"known_duration":3,"unknown_duration":0}],"dependencies":{"edges":[{"from":"gateway","to":"model","calls":2},{"from":"gateway","to":"search","calls":3},{"from":"gateway","to":"worker","calls":2}],"unresolved_parent_spans":1},"errors":[{"service":"gateway","count":1},{"service":"model","count":1},{"service":"worker","count":1}],"duration_unknown":1,"graph":{"depths":[{"depth":0,"spans":2},{"depth":1,"spans":7}],"known":9,"unknown":1},"raw_attributes_included":false,"raw_events_included":false,"measurement":"imported evidence only; no live service measurement"}
```

Second step / 第二步：

```sh
python tracetrellis.pyz --db demo.sqlite analyze handoff
```

Prepare `demo.sqlite` first with `sample -o demo.json`, then `--db demo.sqlite import demo.json`. Analyses operate on the selected notebook; `--run` scopes every diagnostic. `--limit` is 1–1000 (slowest only); dependency comparison requires both selected runs.

先用 `sample -o demo.json` 和 `--db demo.sqlite import demo.json` 导入。`--run` 限定所选运行；跨运行对比需同时保留两个运行。缺失测量保留未知；空选区返回空目录。

## Cumulative analysis catalogue / 累计诊断目录

- `runs`: Run inventory / 运行目录
- `fanout`: Service fanout / 服务扇出
- `edges`: Cross-service call edges / 跨服务调用边
- `roots`: Root span inventory / 根 span 目录
- `orphans`: Unresolved parent references / 未解析父引用
- `leaves`: Leaf span inventory / 叶子 span 目录
- `repeats`: Repeated-operation hotspots / 重复操作热点
- `depths`: Parent depth distribution / 父链深度分布
- `children`: Direct-child ranking / 直接子调用排名
- `service-errors`: Errors by service / 按服务统计错误
- `operation-errors`: Errors by operation / 按操作统计错误
- `status-coverage`: Status measurement coverage / 状态测量覆盖率
- `unknown-durations`: Missing duration evidence / 缺失时长证据
- `operation-latency`: Operation latency percentiles / 操作时长分位数
- `slowest`: Slowest known spans / 最慢已知 span
- `concurrency`: Half-open span overlap peaks / 半开区间并发峰值
- `gaps`: Known positive call gaps / 已知调用正间隔
- `overflows`: Parent-child interval overflow / 父子区间溢出
- `dependency-diff`: Cross-run dependency comparison / 跨运行依赖比较
- `handoff`: On-call handoff summary / 值班交接摘要


A local trace notebook for following a request across services. Python 3.11+ · standard library · SQLite · MIT.

**v1.0.0 — Verified investigation bundles**

[Download this version](https://github.com/Veiluna/tracetrellis/releases/download/v1.0.0/tracetrellis.pyz) · [All releases](https://github.com/Veiluna/tracetrellis/releases)

## Quick start

```sh
python tracetrellis.pyz sample -o demo.json
python tracetrellis.pyz --db demo.sqlite import demo.json
python tracetrellis.pyz --db demo.sqlite list
```

The sample has two synthetic runs, concurrent child spans and a deliberately missing duration. Data stays in your chosen SQLite file. Importing a native file needs no account or collector.

```sh
python tracetrellis.pyz --db demo.sqlite tree --run baseline
python tracetrellis.pyz --db demo.sqlite timeline --run baseline
python tracetrellis.pyz --db demo.sqlite list --service model --status ok --min-ms 5
python tracetrellis.pyz --db demo.sqlite export -o copy.json
python tracetrellis.pyz --db demo.sqlite serve --port 8765
python tracetrellis.pyz --db demo.sqlite compare baseline candidate
python tracetrellis.pyz --db demo.sqlite stats --run baseline
python tracetrellis.pyz --db demo.sqlite tokens --run baseline
python tracetrellis.pyz --db demo.sqlite self-time --run baseline
python tracetrellis.pyz --db demo.sqlite query save slow --service model --min-ms 5
python tracetrellis.pyz --db demo.sqlite query run slow
python tracetrellis.pyz --db demo.sqlite redact -o redacted.json --key user.email
python tracetrellis.pyz --db demo.sqlite report baseline candidate -o comparison.html
python tracetrellis.pyz --db demo.sqlite check --rules samples/rules.json --run candidate
python tracetrellis.pyz --db demo.sqlite bundle pack -o investigation.zip
python tracetrellis.pyz --db demo.sqlite bundle restore investigation.zip
```

## 中文上手

需要 Python 3.11 或更新版本，无第三方依赖。下载本版 `tracetrellis.pyz`。执行上面的三条命令即可把两次模拟运行导入 SQLite 并查看。数据库路径可自行选择；缺失时间和状态保留为未知。`--help` 和子命令 `--help` 展示参数。

## Native data

A file is `{"format":"tracetrellis/1","spans":[...]}`. Each span requires nonempty `run_id`, `trace_id`, `span_id`, `service` and `name`. Optional `parent_id`, `start_ns`, `end_ns`, `status`, `attributes` and `events` are preserved. Events use `name`, optional `at_ns` and `attributes`. Native IDs are opaque strings, unique as `(run_id, trace_id, span_id)`. Unknown fields remain in stored span JSON. Times must be nonnegative integers; a known end cannot precede a known start.

## Develop and reproduce

```sh
python scripts/build.py
python -m unittest discover -s tests -v
```

Tests load `src` themselves. The zipapp builder uses sorted paths, stored ZIP entries and fixed timestamps. Rebuilding the same source on Python 3.11+ yields identical bytes. The archive includes samples and all resources required by this release, and runs from any directory. `python tracetrellis.pyz sample -o demo.json` writes the bundled synthetic sample. No telemetry or external assets.

Source is split into dedicated modules, with responsibilities growing as features arrive. Each release adds one working behavior; earlier tags do not contain later features.

## OTLP JSON scope

Accepts OTLP/JSON files containing `resourceSpans[].scopeSpans[].spans[]`, lowercase/case-insensitive hex IDs, decimal-string nanoseconds, resource `service.name`, span attributes, events and status codes 0/1/2. Uses `--run NAME` for an OTLP import. AnyValue supports strings, booleans, int64 integers, finite numeric doubles, tagged bytesValue text, arrays and kvlist. Non-finite double strings are outside this file subset. This is a file reader, not an OTLP receiver: no protobuf, gzip, network ingestion, metrics, logs, links analysis or schema URL migration. Original OTLP span/resource/scope fields are retained inside native span `otlp` metadata. [Official JSON mapping](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding), [trace schema](https://github.com/open-telemetry/opentelemetry-proto/blob/main/opentelemetry/proto/trace/v1/trace.proto).

## Local workbench

Open `http://127.0.0.1:8765`. The service binds only to loopback, rejects other Host/Origin values, serves bundled assets and does not make external requests. All span text uses text nodes. Stop with Ctrl+C. Local database contents are readable by local processes; this is a personal workstation tool, not a multi-user service.

## Measurement conventions

Times are integer nanoseconds; missing endpoints remain unknown. Durations are never inferred from events. Percentiles use nearest rank over known durations; `known` and `unknown` counts disclose the denominator. Comparisons group by service and operation, keeping absent groups explicit.

Token totals recognize `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens` only. Nonnegative integer values are reported; incomplete pairs are partial, absent pairs unknown. No estimates or cost calculations.

## Redaction boundary

`redact` replaces values of named keys recursively in span attributes, event attributes and retained OTLP metadata. It also replaces span names, event names, status messages and OTLP free-text names/messages with `[redacted]`. IDs, run names, service names and other unknown native extension fields remain unchanged. It does not detect secrets automatically or scrub free text under unselected keys. Inspect the exported copy before sharing. The database is never modified.

`check` exit codes: 0 all rules pass; 1 measured violation; 2 invalid rule/input or a required measurement is unknown. Rules support `max_errors` and `max_duration_ms`; an empty selection is indeterminate (2).

Investigation ZIPs contain `spans.json`, `queries.json` and `manifest.json`. SHA-256 verifies each exact payload before any database write; duplicates, unknown files, oversized archives and mismatches are rejected. SHA-256 detects corruption, not authorship: anyone able to replace the manifest can forge a package. Imported spans and named queries commit in one transaction. Bundles contain full data; use redacted native JSON for sharing sensitive traces.

## Release downloads

- [v0.1.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.1.0/tracetrellis.pyz)
- [v0.2.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.2.0/tracetrellis.pyz)
- [v0.3.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.3.0/tracetrellis.pyz)
- [v0.4.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.4.0/tracetrellis.pyz)
- [v0.5.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.5.0/tracetrellis.pyz)
- [v0.6.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.6.0/tracetrellis.pyz)
- [v0.7.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.7.0/tracetrellis.pyz)
- [v0.8.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.8.0/tracetrellis.pyz)
- [v0.9.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.9.0/tracetrellis.pyz)
- [v0.10.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.10.0/tracetrellis.pyz)
- [v0.11.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.11.0/tracetrellis.pyz)
- [v0.12.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.12.0/tracetrellis.pyz)
- [v0.13.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.13.0/tracetrellis.pyz)
- [v0.14.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.14.0/tracetrellis.pyz)
- [v0.15.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.15.0/tracetrellis.pyz)
- [v0.16.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.16.0/tracetrellis.pyz)
- [v0.17.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.17.0/tracetrellis.pyz)
- [v0.18.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.18.0/tracetrellis.pyz)
- [v0.19.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.19.0/tracetrellis.pyz)
- [v1.0.0](https://github.com/Veiluna/tracetrellis/releases/download/v1.0.0/tracetrellis.pyz)

## Workbench preview

Actual Chromium capture using the bundled synthetic runs. The shared time axis shows concurrent spans; the selected failed span reports a Timeout exception.

![Waterfall and failed span evidence](docs/workbench.png)

Restore into a separate notebook to replay an investigation:

```sh
python tracetrellis.pyz --db restored.sqlite bundle restore investigation.zip
```

## Safe output files

File-producing commands require a new output path. They reject existing files, hard links, symbolic links, the selected database and its `-wal`, `-shm` and `-journal` sidecars. Complete bytes are flushed to a temporary file and published with an exclusive hard link; a failed write leaves existing files untouched. The destination filesystem must support same-directory hard links. Choose a fresh filename for each export.

Graph diagnostics use the complete stored run/trace graph, even when the list is filtered. Hidden existing parents do not become orphans.

Cyclic parent ancestry makes self-time and its upper bound unknown; the result includes `cyclic_ancestry`.

For upper-bound CI rules, a proven excess returns 1 even if other samples or rules are incomplete. Otherwise incomplete evidence returns 2. Decimal thresholds compare exactly without floating-point or context rounding; finite extreme exponents are supported, and unrepresentable or non-finite thresholds return 2.

Investigation packing reads spans and saved queries within one SQLite read transaction, so replay represents a consistent notebook snapshot.

Measurement scope / 测量范围：并发峰值只使用已知半开区间；全部未知时为 null，混合数据明确为已知样本下界。调用间隔仅为已知区间之间的空白，不能证明实际空闲。依赖对比只比较观察到的边，两侧缺失父引用单列，未观察到不等于确定删除。
