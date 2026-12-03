# v1.3.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 50 cumulative tests passed.
- Python 3.14.7: 50 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `262b7c6c9ba5cfa1889f14a4c79780c07ed992abef32c7d89fedb3779b07c379`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo edges`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
