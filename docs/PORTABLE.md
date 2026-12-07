# TraceTrellis 可迁移工作流

[English](PORTABLE.en.md)

将以下计划保存为 `plan.json`：

```json
{
  "name": "Local checklist",
  "sections": [
    {
      "name": "overview",
      "analysis": "runs"
    }
  ]
}
```

可选分区筛选可组合使用：

- `run`：精确 run 标识，如 `synthetic`。
- `service`：精确服务名，如 `api`。
- `status`：明确报告的状态，如 `error`。
- `operation`：精确操作名，如 `request`。
- `missing_duration`：`true` 选择缺失时间区间，`false` 选择已知时间区间。
- `min_ns`：非负整数纳秒阈值；排除未知时间区间。

## 显式本地笔记本

```sh
python tracetrellis.pyz sample -o traces.json
python tracetrellis.pyz --db notebook.sqlite import traces.json
python tracetrellis.pyz playbook plan.json --db notebook.sqlite -o result.json --receipt receipt.json
```

用自己的 native `tracetrellis/1` 或 OTLP JSON 替换 `traces.json`，数据保留在本地。计划允许多个唯一分区名及受支持的分析名，如 `runs`、`handoff`；不包含成对 dependency-diff。未知测量保持未知。没有 run 筛选时使用全部已导入 run；明确筛选仅作用于对应分区。

`playbook` 仅以 SQLite 只读模式打开已有且含 spans 表的笔记本。路径不存在或拼错不会创建空数据库。筛选计数使用选中 span；图与拓扑诊断保留完整声明 run 上下文，并在 `diagnostic_scope` 单列范围，避免筛选凭空制造缺失父节点。

## 分离后的回执对比

改变显式本地输入后，使用新的 `--receipt after.json` 路径再次运行。将首份回执命名为 `before.json`，只复制独立程序和两份回执到另一目录：

```sh
python tracetrellis.pyz audit before.json after.json -o changes.json --gate --html report.html
```

此命令不需要原始输入或运行中的服务。不得覆盖、编辑回执。SHA256 校验只验证内容完整性，不保证作者可信。相同入口也能直接读取 native v2 `-o` 结果：

```sh
python tracetrellis.pyz audit before-result.json after-result.json -o native-changes.json --gate
```

明确 run 筛选只比较声明范围；无关 run 不影响该比较。旧结果缺少的 `service_counts` 或错误身份证据保持 `null`。错误门禁以相同声明范围和配置中新增的精确导入 `(run_id, trace_id, span_id)` 错误身份为依据；匹配使用哈希而不输出原标识，不推断跨 run 身份稳定性、因果关系或匿名化。`errors_delta` 仍单独表示净计数变化，恢复一个错误不能抵销新增错误。身份证据缺失或范围变化时，`--gate` 退出 2。

恢复要求新选择中存在相同 span 身份并明确为 `ok`。原错误消失或状态未知计入 `no_longer_observed_errors`，门禁退出 2。旧报告缺少区分消失与恢复的证据时，恢复计数保持 `null`。明确选中的 run 必须在两侧均有观测。
