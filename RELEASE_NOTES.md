# v1.6.0 — Leaf span inventory

新增：叶子 span 目录。本版新增独立分析 `leaves`，保留此前所有命令与分析。

New behavior: Leaf span inventory. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (57 / 57 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `cde7dee354e9b92657aa4f38080e5c1e780f6db2e5c969b844a48e248c4a8708`. Independent review required before publication.
