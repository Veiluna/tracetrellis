# v0.5.0 — Events keep their order

Nanosecond event ordering uses deterministic span keys and original event indices to break ties; missing timestamps stay unknown.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
