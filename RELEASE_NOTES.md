# v1.5.0 — Unresolved parent references

新增：未解析父引用。本版新增独立分析 `orphans`，保留此前所有命令与分析。

New behavior: Unresolved parent references. Evidence is offline and synthetic where demonstrated; no network calls or arbitrary code evaluation.

Acceptance test added and observed failing before implementation. Python 3.11.7 and 3.14.7 cumulative suites passed (54 / 54 tests). PYZ builds identical across interpreters. Isolated download demo succeeded on both.

SHA256 `4748b4d5e2899cc292c2739277e34db5822c6fc5ca52b5258c8aca543cb384c7`. Independent review required before publication.
