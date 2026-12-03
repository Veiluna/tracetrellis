# v1.2.0 — Service fanout

新增：服务扇出。本版新增独立分析 `fanout`，保留此前所有命令与分析。

New behavior: Service fanout. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (48 / 48 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `cf4cfecad9ad4e6cba56a26b597282429a999a27bb7f4b6dc9061073e4f3e9e4`. Independent review required before publication.
