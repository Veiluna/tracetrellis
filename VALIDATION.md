# v1.12.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 70 cumulative tests passed.
- Python 3.14.7: 70 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `a2e99c46653b2cf699c95865ff9328e796c733bb4000c0e5caa65141da34a432`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo status-coverage`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
