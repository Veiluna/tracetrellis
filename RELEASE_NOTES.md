# v0.17.0 — Make a scoped sharing copy

Redact selected attribute keys in native attributes, events and retained OTLP metadata, plus documented free-text names/messages, without changing stored spans.

Validation: cumulative unittest suite, Python 3.11, normal CLI import/list, reproducible zipapp.

Pre-publication review: added output collision protection and applicable graph, redaction, CI threshold and investigation snapshot regressions.
