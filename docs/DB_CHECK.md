# 按接口检查每请求数据库调用次数

[返回首页](../README.md) · [查看退化](https://veiluna.github.io/tracetrellis/) · [查看修复](https://veiluna.github.io/tracetrellis/fixed.html) · [本机 Flask 采集示例](../examples/flask-sqlite/)

## 什么时候用

一次订单查询原本只需读取订单和明细各一次。若改成遍历订单逐一读取明细，接口依然可能返回完全正确的 JSON。通过比较相同工作负载下每次请求发出的数据库调用数，可以在合并前发现变化。请求量加倍本身不会让每请求计数加倍。

`db-check` 读取两个本地导出文件。每次检查独立执行，不创建 SQLite 笔记本。若需要逐条查看原始 span、事件、并发及时间窗口，使用[交互工作台](../README.zh-CN.md)。

## 准备两次独立采集

1. 在基线与候选版本上分别执行相同的接口测试，固定订单数、分页、缓存预热和重试策略。优先在可控测试环境完整采集。每个接口、每一侧默认至少 20 个请求。
2. 使用 [OpenTelemetry Collector 文件导出器](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/exporter/fileexporter/README.md)的未压缩 JSON 模式，或保存等价的 OTLP 请求对象。支持 UTF-8 单文档和每行一个完整对象的 JSONL，允许空行及文件开头的 BOM。每个对象须有 `resourceSpans`。二进制 protobuf、Jaeger 原生格式和自定义日志需要先转换。
3. 检查 HTTP 服务与数据库客户端都有插桩。使用数据库侧计数对照一小批已知请求。若 SQLite 使用连接的快捷执行方式，部分插桩版本可能漏掉调用，详见[显式游标实验](../examples/flask-sqlite/README.md)。两侧出现相同的 trace ID 时，工具拒绝把重放用作新的对照。

|观测|必需字段与处理|
|---|---|
|服务身份|资源 `service.name`。同名服务的 `service.namespace` 需要一致。资源完整时空字符串与省略等价。若资源记录了属性丢失且命名空间缺席，按证据不足处理。请按命名空间拆分冲突的导出。|
|HTTP 请求|`kind=2`（SERVER），`http.request.method` 或旧 `http.method`，以及 `http.route` 模板。使用 `/orders/{id}` 等模板，保留模板写法，不按具体 URL 推断。|
|数据库调用|`kind=3`（CLIENT）或 `kind=1`（INTERNAL），含 `db.system.name` 或旧 `db.system`。每个符合条件的 span 计一次。|
|关系|`traceId` 为 32 位十六进制，`spanId` 和可选的 `parentSpanId` 为 16 位十六进制。允许子 span 先到，也允许父子分散在多个批次。|

协议依据见 [OTLP JSON 编码](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding)、[服务身份](https://opentelemetry.io/docs/specs/semconv/resource/service/)、[HTTP 语义](https://opentelemetry.io/docs/specs/semconv/http/http-spans/)和[数据库语义](https://opentelemetry.io/docs/specs/semconv/db/database-spans/)。

## 放进 CI 或 Agent 流程

把独立程序放在工作目录，令前一步分别输出两次测试的链路。以下脚本将 JSON 写到本次构建目录，保留退出码并生成可归档的单文件 HTML。每次运行使用新的目录。用同一命令重跑时，已有证据不会被悄悄替换。

```sh
set -eu
mkdir query-check
result=0
python tracetrellis.pyz db-check baseline.jsonl candidate.jsonl \
  --service shop-api --route /orders --min-requests 20 --max-extra 0 \
  --html query-check/report.html > query-check/result.json || result=$?
exit "$result"
```

需要把报告附到 CI 任务时，设置归档步骤在检查失败时也运行。Agent 可以从 JSON 的 `groups` 中读取 `service`、`method`、`route`、`state`、`reason`、`delta` 与 `limit`。无法读取文件或身份冲突时，命令以 `2` 退出，只写标准错误。内置演示可以代替文件运行，实验元数据在 `demo`，外部输入对应 `null`。

## 判断规则

- 先按单侧的 `(traceId, spanId)` 去重。内容相同的重复投递只计一次，内容冲突直接报错。构建父子索引，迭代遍历父链，调用归入最近的同服务 HTTP SERVER 请求。遇到嵌套 SERVER 会切换归属。跨服务且缺失自身 SERVER 的数据库调用留作未归属。
- 服务名、HTTP 方法、路由模板完全一致才会进入同组。每个请求贡献一次计数。升序排列后取第 `ceil(0.95 × n)` 项为 P95。默认 `--max-extra 0`，等于上限通过。例子中基线为 2、预算为 1 时，3 次通过，4 次超限。P95 可能忽略极少数异常，另看 `max` 与 `distribution`，后者每项是 `[调用次数, 请求数]`。
- 缺边、样本不足，或任一请求没有观测到数据库调用时，该组为 `unknown`。缓存命中、无数据库访问与插桩缺失都可能造成零观测。此时 `delta` 为 `null`，报告中观测到的 0 只代表记录数。
- `--service` 排除能够确认属于其他服务的独立 trace。保留与目标服务有关或身份未知的完整链路。`--route` 限定请求分组，保留链路上下文。保留范围内有环、丢弃的 span 属性、不完整身份或未归属的 DB 调用时，保守地标为证据不足。确认超限的组与另一个缺边或样本不足的组并存时，退出码为 `1`。
- 两侧摘要中的 `spans` 是全文件去重后的数量，`duplicates` 是全文件额外投递数，`requests` 是筛选后的请求数。`unattributed` 与 `incomplete` 按保留链路计算。JSONL 分批解码，仍需在内存索引一侧的 span 和跨侧查重所需的 trace ID。
- 保留服务名和路由是为了能定位代码。请在采集端保证它们不含用户标识或密钥。工具拦截明显的网址和查询串，无法从任意路径判断某一段是否为个人数据。原始导出可含 SQL 或请求属性，请按项目的数据规则保管。HTML 使用同目录硬链接排他保存，需要支持硬链接的本地目录。

## 排查一个超限

先在两侧查看请求数和分布，核实返回条数一致。再对比循环中的关联查询、分页、重试和缓存路径。一处常见修复是把逐行读取改为预加载，在 Django 可参考 [prefetch_related](https://docs.djangoproject.com/en/5.2/ref/models/querysets/#prefetch-related)，在 EF Core 可参考[高效查询](https://learn.microsoft.com/en-us/ef/core/performance/efficient-querying)。修复后在相同数据上重跑，核对响应内容、调用数及实际耗时。
