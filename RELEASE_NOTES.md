# v1.19.0 — Cross-run dependency comparison

新增：跨运行依赖比较。本版新增独立分析 `dependency-diff`，保留此前所有命令与分析。

New behavior: Cross-run dependency comparison. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (84 / 84 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `f6b6652e55752bce628c25af5e76b56b95dc59c2e71b090440d7d0ef5607cbbb`. Independent review required before publication.
