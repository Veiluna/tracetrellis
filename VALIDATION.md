# v1.20.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 86 cumulative tests passed.
- Python 3.14.7: 86 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `7df7acc8bb75a9a18c214676d12eb7f12738f8cf752cbd7130f08392e9610906`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo handoff`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
