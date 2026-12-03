# v1.4.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 52 cumulative tests passed.
- Python 3.14.7: 52 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `3833b3b8f45df08f73abf963fe4663b5a24e0beb72de529b8b044d2906e67a27`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo roots`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
