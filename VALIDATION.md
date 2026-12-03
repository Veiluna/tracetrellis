# v1.7.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 59 cumulative tests passed.
- Python 3.14.7: 59 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `28978b1e4ea6b20dab9922e0226cf74c923a1350c13c08b6c0f62b215783488d`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo repeats`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
