# v1.16.0 — Half-open span overlap peaks

新增：半开区间并发峰值。本版新增独立分析 `concurrency`，保留此前所有命令与分析。

New behavior: Half-open span overlap peaks. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (78 / 78 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `1e761e3216b74ad330839ce0b02dea1a2a89c1deaede0edb1469c1e0c3357c5c`. Independent review required before publication.
