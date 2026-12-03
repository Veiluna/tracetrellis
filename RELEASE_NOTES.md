# v1.10.0 — Errors by service

新增：按服务统计错误。本版新增独立分析 `service-errors`，保留此前所有命令与分析。

New behavior: Errors by service. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (66 / 66 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `6e8a706121f3545ce8d810e97abdb1a1836845d2b1538c69de99c03dbef5c972`. Independent review required before publication.
