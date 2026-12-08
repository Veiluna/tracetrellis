# TraceTrellis v3.30.0 · 计算直接孩子覆盖并集

[下载本版独立程序](https://github.com/Veiluna/tracetrellis/releases/download/v3.30.0/tracetrellis.pyz) · [本地候选产物](tracetrellis.pyz) · [English](README.en.md) · Python 3.11+ · MIT

页面默认简体中文。典型任务是用单个下载产物检查本地合成证据。下面的命令启动工作台并打开指定的本地数据库。父窗样例可从下方链接另行下载。

```sh
python tracetrellis.pyz --db investigation.sqlite3 serve --port 8765
# 打开 http://127.0.0.1:8765/
```

维护人实发通用攻略：https://gist.github.com/Veiluna/1f0e3235d7e26d18eb5b4f601e8943e0

下载 [父窗合成样例](samples/parent-window.json)。选择该文件，点击“预览文件”和“确认导入”。打开 **demo / parallel / root**，点击“检查父窗覆盖”。同一入口适用于你自己的 native trace 或 OTLP JSON。

操作 **检查父窗覆盖**。

实测结果 **覆盖 90 ns / 父窗 100 ns，报告 8 个直接孩子。**

所有输入示例均为显式合成数据。页面、预览和错误默认中文；机器字段名、命令、版本哈希和用户输入保持原样。缺失测量及缺少观测保持未知，不能推断为零、成功或已匹配。

仅绑定数字回环地址，不访问上游服务。所有操作通过正常工作台入口完成，导出与打印摘要均注明实际范围；生成清单不等于人工评审。

## 父窗与草稿操作

- v3.30.0 · 计算直接孩子覆盖并集

## 本轮累积操作

- v3.10.0：空库和已有数据的可操作入门导航
- v3.11.0：下载合成 trace，文件预览并确认后导入
- v3.12.0：聚焦同 run/trace 并退出
- v3.13.0：对返回集合即时搜索操作名
- v3.14.0：只看明确错误并恢复全部
- v3.15.0：按已知耗时降序，未知另列
- v3.16.0：只看耗时未知并检查证据
- v3.17.0：按已观察服务筛选并查看范围计数
- v3.18.0：打开最长的可信耗时 span
- v3.19.0：跳到同 run/trace 的有效父节点
- v3.20.0：列出直接孩子并逐个导航
- v3.21.0：只看异常事件并恢复全部事件
- v3.22.0：按属性键搜索并清除
- v3.23.0：导出标明各部分的组合身份
- v3.24.0：在会话调查清单保留所选 span
- v3.25.0：导出默认省略属性与事件正文的证据清单
- v3.26.0：对照两个 span，未知耗时不参与差值
- v3.27.0：跨 run 保留可适用筛选并一键清空
- v3.28.0：生成已知与未知计数的可打印范围摘要
- v3.29.0：按服务显示失败率与有效分母并返回匹配集合

## 其他既有入口

运行 `python tracetrellis.pyz --help` 可查看完整命令。可迁移计划与回执对比见 [中文用法](docs/PORTABLE.md)，英文历史完整说明见 [English](README.en.md)。数据库保留在用户明确指定的本地路径。

## 验证与构建

`python -m unittest discover -s tests` 运行累积测试。Windows Python 3.11 使用 UTF-8 模式。`python scripts/build.py` 构建独立程序，固定时间戳、权限与排序；Python 3.11 和 3.14 生成相同字节。浏览器截图来自本版实际 pyz、数字回环地址及外部合成文件，见 [工作台截图](docs/workbench.png)。
