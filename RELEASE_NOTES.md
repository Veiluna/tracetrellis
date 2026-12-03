# v3.5.0

Adds max_delta_ns to the portable trace playbook and audit workflow.

# Validation v3.5.0

Python 3.11.17 and 3.14.7 each passed 128 tests. Ruff passed on all changed Python files. Both interpreters built the same standalone SHA256 `00b346c1ab002674ffd513c8a881ee191ffa5edb4350283be7ea2b988134eeb4`. Both ran the bundled demo from an empty directory. The standalone CLI also saved and read local artifacts. Final regression, build and workflow logs are under the private round2 and e2e records.
