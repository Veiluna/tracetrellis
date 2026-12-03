# v1.13.0 — Missing duration evidence

新增：缺失时长证据。本版新增独立分析 `unknown-durations`，保留此前所有命令与分析。

New behavior: Missing duration evidence. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (72 / 72 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `06447224e6cc777c1ba688b8e13a9ae7440f4370afcc9a611a2bfcaa612bf8a5`. Independent review required before publication.
