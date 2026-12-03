# v1.8.0 — Parent depth distribution

新增：父链深度分布。本版新增独立分析 `depths`，保留此前所有命令与分析。

New behavior: Parent depth distribution. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (61 / 61 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `ef89c5f52d68f89616058d4b95d9a507be2f4b8ba1759e422d49a2e3848343d9`. Independent review required before publication.
