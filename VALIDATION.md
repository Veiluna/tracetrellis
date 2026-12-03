# v1.14.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 74 cumulative tests passed.
- Python 3.14.7: 74 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `63ccf9fb13c97ae1c56834528588286de53fee6278c1f71fa1e2c0fac94237a7`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo operation-latency`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
