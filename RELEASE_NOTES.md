# v1.7.0 — Repeated-operation hotspots

新增：重复操作热点。本版新增独立分析 `repeats`，保留此前所有命令与分析。

New behavior: Repeated-operation hotspots. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (59 / 59 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `28978b1e4ea6b20dab9922e0226cf74c923a1350c13c08b6c0f62b215783488d`. Independent review required before publication.
