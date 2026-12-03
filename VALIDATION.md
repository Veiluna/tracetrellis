# v1.17.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 80 cumulative tests passed.
- Python 3.14.7: 80 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `28639e38aef5ae69d6373391afc5a190ae06632f765e3f7303cc08102ecbf297`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo gaps`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
