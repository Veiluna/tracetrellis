# v1.4.0 — Root span inventory

新增：根 span 目录。本版新增独立分析 `roots`，保留此前所有命令与分析。

New behavior: Root span inventory. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (52 / 52 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `3833b3b8f45df08f73abf963fe4663b5a24e0beb72de529b8b044d2906e67a27`. Independent review required before publication.
