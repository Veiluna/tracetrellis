# v1.10.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 66 cumulative tests passed.
- Python 3.14.7: 66 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `6e8a706121f3545ce8d810e97abdb1a1836845d2b1538c69de99c03dbef5c972`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo service-errors`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
