# v1.5.0 validation

- Acceptance introduced before implementation; preceding implementation failed it.
- Python 3.11.7: 54 cumulative tests passed.
- Python 3.14.7: 54 cumulative tests passed.
- Cross-interpreter reproducible PYZ: identical SHA256 `4748b4d5e2899cc292c2739277e34db5822c6fc5ca52b5258c8aca543cb384c7`.
- Download-only empty-directory demo ran on both interpreters, parsed as JSON and created no other files.
- CLI: `python tracetrellis.pyz analyze-demo orphans`.
- Independent fresh-session review pending.

- Ruff check passed for all new analysis code and cumulative acceptance tests.
- Demo uses dedicated invented analysis fixtures; prior sample/demo commands retained.
