# 本机 Flask 查询回归实验

三轮请求使用同一个 Flask 服务、同一个 SQLite 内存库和 20 笔合成订单。基线先取订单，再一次取齐明细。候选改成每笔订单各取一次明细。修复恢复批量读取，重新发起全部请求。每轮交替访问两个接口，列表请求 20 次，详情按 20 个不同编号各请求一次。脚本逐次比较状态码和完整 JSON 响应，并核对 SQLite 回调和 SDK 的计数。

## 在 PowerShell 中复现

从仓库根目录进入 `examples/flask-sqlite`。示例使用 Python 3.14 和单独的虚拟环境。安装示例依赖后，采集和检查均可离线执行。运行根目录的独立程序无需安装这些包。

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -m unittest -v test_capture
& $py capture.py results
& $py ../../tracetrellis.pyz db-check results/baseline.jsonl results/candidate.jsonl --html regression.html
$LASTEXITCODE
& $py ../../tracetrellis.pyz db-check results/baseline.jsonl results/fixed.jsonl --html fixed.html
$LASTEXITCODE
```

## 在 macOS 或 Linux 中复现

同样从 `examples/flask-sqlite` 目录运行。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v test_capture
.venv/bin/python capture.py results
.venv/bin/python ../../tracetrellis.pyz db-check results/baseline.jsonl results/candidate.jsonl --html regression.html
echo $?
.venv/bin/python ../../tracetrellis.pyz db-check results/baseline.jsonl results/fixed.jsonl --html fixed.html
echo $?
```

## 核对结果

输出目录和报告文件须使用新路径。脚本只在 127.0.0.1 上开临时端口，通过真实 HTTP 逐次收发数据。控制台 JSON 给出 SQLite 逐请求读取次数。每个 JSONL 文件含 40 行，一行对应一次请求的 OTLP 批次。预期两次检查分别返回 1 和 0。

| 接口 | 基线每请求读取 | 候选每请求读取 | 修复每请求读取 |
|---|---:|---:|---:|
| `GET /orders` | 2 | 21 | 2 |
| `GET /orders/<int:order_id>` | 1 | 1 | 1 |

初次采集默认可见 `http.method` 和 `db.system`。如需验证新版字段，在新的 PowerShell 窗口使用以下命令。

```powershell
$env:OTEL_SEMCONV_STABILITY_OPT_IN = "database,http"
.\.venv\Scripts\python.exe capture.py stable
```

## 证据边界

Python 3.14.7、SQLite 3.50.4、Flask 3.1.3、OpenTelemetry SDK 1.46.2 和官方 Flask、SQLite 插桩 0.67b2 下，默认与新版字段两轮结果相同。每套共 120 个独立请求，各阶段分别产生 100、480、100 个 span。这里用原生 SQL 明确切换读取方式，未测试 ORM、线上流量、并发或生产采样策略。外部 trace 的调用次数增长只能提示排查方向。

[SQLite 官方插桩](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/sqlite3/sqlite3.html)要求显式创建游标。实测同一个已插桩的连接上，`conn.execute("SELECT 1")` 和 `conn.cursor().execute("SELECT 1")` 的 [SQLite 执行回调](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.set_trace_callback) 都触发一次，SDK 分别记录 0 和 1 个 span。采集自己的服务时，请用数据库侧计数核实插桩覆盖率。单看 trace 可能漏掉部分调用。

[Flask 插桩](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/flask/flask.html)提供路由模板。脚本通过 [SDK 导出器](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.export.html)在内存中获取完成的 span，调用官方 `encode_spans` 和 [Protobuf 的 MessageToDict](https://googleapis.dev/python/protobuf/latest/google/protobuf/json_format.html) 编码，按 [OTLP JSON 规范](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding) 使用十六进制 ID 和整数枚举，仅保留 HTTP 方法、模板和数据库类型这几类 span 属性。原始自动插桩数据可能包含 SQL 和地址，示例只处理自带的合成数据，切勿把它当作任意输入的通用脱敏器。
