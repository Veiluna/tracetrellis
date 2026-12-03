# v1.11.0 — Errors by operation

新增：按操作统计错误。本版新增独立分析 `operation-errors`，保留此前所有命令与分析。

New behavior: Errors by operation. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (68 / 68 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `7fc07a7202ca3afa423c6b2a4727d10fa7bfc7c08aa70f10733bb242091631fc`. Independent review required before publication.
