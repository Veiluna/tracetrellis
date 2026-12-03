# v1.8.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 61 cumulative tests passed.
- Python 3.14.7: 61 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `ef89c5f52d68f89616058d4b95d9a507be2f4b8ba1759e422d49a2e3848343d9`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo depths`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
