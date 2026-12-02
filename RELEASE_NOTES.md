# v0.10.0 — Preview before the write

Browser-selected local JSON is validated without writes, then confirmed through the same all-or-nothing importer using a preview digest and same-origin token.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
