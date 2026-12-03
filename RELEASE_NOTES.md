# v1.9.0 — Direct-child ranking

新增：直接子调用排名。本版新增独立分析 `children`，保留此前所有命令与分析。

New behavior: Direct-child ranking. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (64 / 64 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `cc20722968c79d6f77098a87be8cef46d8d640e73aa418e4dfa779c36b6ee4bc`. Independent review required before publication.
