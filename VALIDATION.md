# v1.19.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 84 cumulative tests passed.
- Python 3.14.7: 84 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `f6b6652e55752bce628c25af5e76b56b95dc59c2e71b090440d7d0ef5607cbbb`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo dependency-diff --before baseline --after candidate`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
