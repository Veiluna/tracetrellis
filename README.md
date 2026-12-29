# TraceTrellis

**合并代码前，检查同一个接口是否悄悄多查了数据库。** 把两次测试导出的 OpenTelemetry 链路交给 TraceTrellis，按接口对比每个请求的数据库调用次数。开发者看中文离线报告，CI 和 Agent 读取 JSON 与退出码。

[打开交互演示](https://veiluna.github.io/tracetrellis/) · [看批量修复后的结果](https://veiluna.github.io/tracetrellis/fixed.html) · [下载 v3.50.0 单文件](https://github.com/Veiluna/tracetrellis/releases/download/v3.50.0/tracetrellis.pyz) · [原有链路工作台](README.zh-CN.md) · [English](README.en.md)

![20 笔订单返回结果相同，订单列表的 P95 数据库调用从 2 次升到 21 次，两个对照接口保持稳定](docs/query-regression.png)

## 跑一次退化，再跑一次修复

下载上面的 `tracetrellis.pyz`，在同一目录用 Python 3.11 或更高版本执行。独立程序只使用 Python 标准库。

```sh
python tracetrellis.pyz db-check --demo regression --html regression.html
```

打开 `regression.html`。每次请求都返回相同的 20 笔订单和对应明细。改动前先查一次订单，再批量取明细。改动后在循环里查了 20 次明细。每次共 **2 → 21 次**，程序返回 `1`，表示成功发现超限。

```sh
python tracetrellis.pyz db-check --demo fixed --html fixed.html
```

恢复批量读取后，订单列表回到 **2 次**，所有三组通过，程序返回 `0`。两条命令都实际执行内存 SQLite 查询，并逐次核对返回内容。内置订单、HTTP 请求和链路结构为合成数据。另有[使用真实本机 HTTP 请求与 OpenTelemetry SDK 的 Flask 实验](examples/flask-sqlite/)。

## 用自己的链路检查一次改动

从同一套测试分别采集基线和候选版本，保持数据量、缓存状态和采样配置一致。每侧可以是一个 OTLP JSON 对象，也可以是每行一个导出批次的 JSONL 文件。两次运行使用独立的 trace ID。

```sh
python tracetrellis.pyz db-check before.jsonl after.jsonl --service shop-api --route /orders --min-requests 20 --max-extra 1 --html review.html
```

这条命令要求两侧各至少 20 个请求，候选的每请求数据库调用次数 P95 最多比基线多 1 次。去掉筛选可比较所有接口。报告写入新文件，已有文件受到保护。只需要机器输出时省略 `--html`。

|退出码|含义|下一步|
|---|---|---|
|`0`|可比较的全部选中接口都在预算内|保存本次输入和使用的阈值|
|`1`|至少一个接口有充分证据且超限|在报告中看分布，检查循环查询、重试及输入规模|
|`2`|证据不足或输入、输出有误|查看 JSON 中的 `reason` 或标准错误，补采或修正参数|

输出含服务名、HTTP 方法和路由模板。请先确认这些字段适合分享。报告省略 SQL、请求载荷和 trace ID。工具在本地分析已导出的数据，采集覆盖率会影响结果。仅凭次数增长无法断定 ORM 故障或线上耗时变化。

[输入字段、分组算法与 CI 接入](docs/DB_CHECK.md) · [本版测试和性能复现](VALIDATION.md) · [完整命令与本地笔记本](README.zh-CN.md) · [MIT 许可](LICENSE)
