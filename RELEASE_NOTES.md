# v1.14.0 — Operation latency percentiles

新增：操作时长分位数。本版新增独立分析 `operation-latency`，保留此前所有命令与分析。

New behavior: Operation latency percentiles. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (74 / 74 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `63ccf9fb13c97ae1c56834528588286de53fee6278c1f71fa1e2c0fac94237a7`. Independent review required before publication.
