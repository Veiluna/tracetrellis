# v0.2.0 — Import once, inspect again

Exact repeats are idempotent. Conflicting IDs roll back the entire batch, including new spans earlier in the batch.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
