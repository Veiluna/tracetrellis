# v1.15.0 — Slowest known spans

新增：最慢已知 span。本版新增独立分析 `slowest`，保留此前所有命令与分析。

New behavior: Slowest known spans. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (76 / 76 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `5ffaba8e223fc1dccda2475c4893ac049f1bf8a44e8e4b67039c8e6a1fd0e4de`. Independent review required before publication.
