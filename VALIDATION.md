# v1.6.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 57 cumulative tests passed.
- Python 3.14.7: 57 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `cde7dee354e9b92657aa4f38080e5c1e780f6db2e5c969b844a48e248c4a8708`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo leaves`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
