# v1.15.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 76 cumulative tests passed.
- Python 3.14.7: 76 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `5ffaba8e223fc1dccda2475c4893ac049f1bf8a44e8e4b67039c8e6a1fd0e4de`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo slowest`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
