# TraceTrellis v3.50.0 · 发现每次请求多出的数据库调用

订单列表返回的 20 笔数据完全相同，读取明细却从一次批量查询变成了 20 次逐笔查询。现在可以在本机和 CI 中检查这样的变化。

[试用查询退化与修复对照](https://veiluna.github.io/tracetrellis/) · [下载单文件程序](https://github.com/Veiluna/tracetrellis/releases/download/v3.50.0/tracetrellis.pyz) · [接入自己的测试](https://github.com/Veiluna/tracetrellis/blob/v3.50.0/docs/DB_CHECK.md)

```sh
python tracetrellis.pyz db-check --demo regression --html regression.html
python tracetrellis.pyz db-check --demo fixed --html fixed.html
```

第一条命令实际执行合成订单的 SQLite 查询，发现 2 → 21 次，预期退出码为 `1`。第二条恢复批量读取，查询次数回到 2，预期退出码为 `0`。打开两个 HTML 文件即可按接口查看分布和复测建议。

- `db-check` 支持 OTLP JSON / JSONL，处理跨批次、乱序和重复投递。报告按服务、方法与路由模板计算每请求调用次数 P95。观测不足时单独报告，缺失的调用记录不会自动判定通过。
- [Flask 与 OpenTelemetry 实验](https://github.com/Veiluna/tracetrellis/tree/v3.50.0/examples/flask-sqlite)可使用真实的本机 HTTP 请求、SQLite 回调和自动插桩交叉核对结果。
- 原有 `compare` 按服务和操作一次分组，减少重复扫描。可查看[三档内存微基准及复现命令](https://github.com/Veiluna/tracetrellis/blob/v3.50.0/VALIDATION.md)。
- 继续使用 Python 3.11+ 标准库，文本换行归一化后，3.11 与 3.14 构建产物一致。独立程序 SHA-256 为 `f7a539593e5b9915f6d6c3c2b3a1e11fcaa5dd264d7ca843a5522055df7d4559`。
