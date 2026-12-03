# v1.13.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 72 cumulative tests passed.
- Python 3.14.7: 72 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `06447224e6cc777c1ba688b8e13a9ae7440f4370afcc9a611a2bfcaa612bf8a5`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo unknown-durations`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
