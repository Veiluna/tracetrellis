# v1.9.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 64 cumulative tests passed.
- Python 3.14.7: 64 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `cc20722968c79d6f77098a87be8cef46d8d640e73aa418e4dfa779c36b6ee4bc`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo children`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
