# v1.17.0 — Known positive call gaps

新增：已知调用正间隔。本版新增独立分析 `gaps`，保留此前所有命令与分析。

New behavior: Known positive call gaps. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (80 / 80 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `28639e38aef5ae69d6373391afc5a190ae06632f765e3f7303cc08102ecbf297`. Independent review required before publication.
