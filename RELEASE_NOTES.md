# v1.18.0 — Parent-child interval overflow

新增：父子区间溢出。本版新增独立分析 `overflows`，保留此前所有命令与分析。

New behavior: Parent-child interval overflow. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (82 / 82 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `c88d009bd65e92f61ff835f7ae41c9d596bf9bfb772b0358756b23f18c7d990e`. Independent review required before publication.
