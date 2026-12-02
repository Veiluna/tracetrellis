# v1.0.0 — Verified investigation bundles

A SHA-256 manifest verifies every investigation payload before restoring native spans and named queries in one transaction. Tampering and conflicting restores leave no partial data.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
