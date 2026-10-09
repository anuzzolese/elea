# ELEA test suite

This directory contains the automated tests for the **current modular ELEA architecture**. Legacy application files are intentionally outside the test scope.

## Layout

```text
tests/
├── conftest.py
├── unit/
└── integration/
```

- `unit/` contains isolated component and contract tests.
- `integration/` contains tests that cross component/service boundaries while remaining self-contained.

## Quick commands

Install the development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run everything:

```bash
python -m pytest
```

Run unit tests only:

```bash
python -m pytest tests/unit
```

Run integration tests only:

```bash
python -m pytest -m integration
```

Run with coverage:

```bash
python -m pytest --cov --cov-config=.coveragerc --cov-report=term-missing
```

For the complete testing strategy, coverage configuration, CI workflow, contract-drift checks, and contribution guidance, see [`docs/testing.md`](../docs/testing.md).
