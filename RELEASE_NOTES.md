# v1.12.0 — Status measurement coverage

新增：状态测量覆盖率。本版新增独立分析 `status-coverage`，保留此前所有命令与分析。

New behavior: Status measurement coverage. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (70 / 70 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `a2e99c46653b2cf699c95865ff9328e796c733bb4000c0e5caa65141da34a432`. Independent review required before publication.
