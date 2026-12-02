# v0.15.0 — Account for overlapping children

Exclusive duration subtracts a clipped union of child intervals. Unknown child endpoints keep exact self-time unknown and expose a measured upper bound.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
