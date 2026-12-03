# v1.16.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 78 cumulative tests passed.
- Python 3.14.7: 78 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `1e761e3216b74ad330839ce0b02dea1a2a89c1deaede0edb1469c1e0c3357c5c`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo concurrency`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
