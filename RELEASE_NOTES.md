# v1.20.0 — On-call handoff summary

新增：值班交接摘要。本版新增独立分析 `handoff`，保留此前所有命令与分析。

New behavior: On-call handoff summary. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (86 / 86 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `7df7acc8bb75a9a18c214676d12eb7f12738f8cf752cbd7130f08392e9610906`. Independent review required before publication.
