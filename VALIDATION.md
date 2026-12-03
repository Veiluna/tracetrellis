# v1.11.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 68 cumulative tests passed.
- Python 3.14.7: 68 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `7fc07a7202ca3afa423c6b2a4727d10fa7bfc7c08aa70f10733bb242091631fc`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo operation-errors`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
