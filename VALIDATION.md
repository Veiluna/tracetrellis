# v3.34.0 验证记录

真实 Chromium 通过独立 pyz 正常入口操作本版合成样例，工作目录位于检出目录外，页面默认简体中文，外部请求为 0。用浏览器在旧版复现了新增动作不可用，在本版验证样例实际结果。

Python 3.11 与 3.14 累积 unittest、变更 Python 文件 Ruff、JavaScript 语法检查均通过。两个解释器独立构建字节相同。

构建校验字段：same standalone SHA256 `a161d996627692a076d97f8519f37f9914d370cb493f6f1eea84dc9c7abc7013`
