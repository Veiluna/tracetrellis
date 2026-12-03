# v1.3.0 — Cross-service call edges

新增：跨服务调用边。本版新增独立分析 `edges`，保留此前所有命令与分析。

New behavior: Cross-service call edges. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (50 / 50 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `262b7c6c9ba5cfa1889f14a4c79780c07ed992abef32c7d89fedb3779b07c379`. Independent review required before publication.
