# TraceTrellis v3.50.0 验证记录

## 端到端实验

|来源|采集与对照|核验结果|
|---|---|---|
|内存 SQLite 订单实验|合成 HTTP 请求结构，每侧 3 个接口各 20 次。SQLite 实际执行并用跟踪回调计数，另用测试连接子类交叉核验|订单列表从 2 次读取增至 21 次，恢复批量查询后回到 2 次。详情、客户列表保持 2 次、1 次。逐请求返回值一致|
|本机 Flask + OpenTelemetry|用独立虚拟环境的默认字段与新版字段各跑一次，每次 3 阶段、每阶段 40 个真实环回 HTTP 请求。核对每次 HTTP 响应与 SQLite 执行数|两套各产生 100、480、100 条 span。列表接口为 2 → 21 → 2，详情接口始终为 1。独立程序对每套都返回 1、0|
|离线浏览器|检出目录外执行单文件程序，Chromium 159.0.8154.6 在 1280 和 360 CSS 像素宽度打开报告和公开演示文件|搜索、筛选、键盘选择、切换修复场景、证据不足与打印模式通过。1440 缩至 320 像素后图表可用键盘滚动，离线报告外部请求与脚本错误均为 0|

浏览器使用桌面 Chromium 的响应式视口。链路数据与订单都是本地实验输入。Flask 使用显式 SQL，项目未测量生产流量、实际用户收益或 ORM 的自动修复能力。[实测回执](BROWSER_VALIDATION.json) · [Flask 实验与采集限制](examples/flask-sqlite/README.md)

## 复现分组性能

旧版在为每个服务与操作计算分位数时重复扫描整批 span。本版先按服务与操作分桶，再在各桶内计算统计量。分桶占用额外的记录引用空间，换取消除对每个分组的全量回扫。分位数仍需要组内排序。

在同一台 Windows AMD64 机器上，用 Python 3.14.7 运行两个独立发行包。每档使用共 40,000 条合成 span，基线和候选各 20,000 条，预热一次，随后串行测量五次取中位数。每档的完整比较结果规范化后，两个版本的 SHA-256 相同。

|服务与操作分组数|每侧每组条数|v3.49.0 中位耗时|v3.50.0 中位耗时|
|---:|---:|---:|---:|
|1|20,000|55.91 ms|41.29 ms|
|50|400|197.60 ms|45.49 ms|
|500|40|1,369.10 ms|47.96 ms|

计时只覆盖已有的内存 `compare()`。500 组样本上，旧版耗时约为新版的 28.5 倍。文件读取、启动、SQLite、浏览器和新增的 `db-check` 都在计时范围外。不同机器和分组分布会改变结果。[六组原始数据和摘要](docs/compare-benchmark.json) · [测量脚本](scripts/benchmark_compare.py)

下载[上版程序](https://github.com/Veiluna/tracetrellis/releases/download/v3.49.0/tracetrellis.pyz)，保存为 `previous.pyz`。在本版仓库根目录分别运行以下命令。脚本会加载所指定程序中的 Python 模块，请使用可信的发行包。

```sh
python scripts/benchmark_compare.py previous.pyz
python scripts/benchmark_compare.py tracetrellis.pyz
```

默认测 500 组。另两档分别加 `--groups 1 --per-group 20000` 或 `--groups 50 --per-group 400`。检查输出中的 `result_sha256` 和 `median_ms`。

## 构建与测试

```sh
python -X utf8 -B scripts/build.py
python -X utf8 -B scripts/render_demo.py
python -X utf8 -B -m unittest discover -s tests
```

Python 3.11.17 与 3.14.7 各通过 189 项测试。构建将包内文本统一为 LF，并固定条目顺序、权限和时间。两个解释器生成的 `tracetrellis.pyz` 均为 216,644 字节，SHA-256 为 `f7a539593e5b9915f6d6c3c2b3a1e11fcaa5dd264d7ca843a5522055df7d4559`。改动的 Python 文件通过 Ruff，新增浏览器脚本通过 `node --check`。
