# v1.18.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 82 cumulative tests passed.
- Python 3.14.7: 82 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `c88d009bd65e92f61ff835f7ae41c9d596bf9bfb772b0358756b23f18c7d990e`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo overflows`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
