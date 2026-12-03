# v1.1.0 — Run inventory

新增：运行目录。本版新增独立分析 `runs`，保留此前所有命令与分析。

New behavior: Run inventory. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (46 / 46 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `e30b510991786a5fc9970e0d304c2f99c5e712fddf65f04d28f02527ae226c1a`. Independent review required before publication.
