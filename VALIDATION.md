# v1.1.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 46 cumulative tests passed.
- Python 3.14.7: 46 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `e30b510991786a5fc9970e0d304c2f99c5e712fddf65f04d28f02527ae226c1a`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo runs`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
