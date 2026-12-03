# v1.2.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 48 cumulative tests passed.
- Python 3.14.7: 48 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `cf4cfecad9ad4e6cba56a26b597282429a999a27bb7f4b6dc9061073e4f3e9e4`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo fanout`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
