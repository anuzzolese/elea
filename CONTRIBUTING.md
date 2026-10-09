# Contributing to ELEA

Thank you for contributing to ELEA. The repository is organised around the modular implementation in `web/src/`; historical implementations are not part of the supported codebase.

## Development setup

Use Python 3.11 for the modular application and test suite. From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

For a complete local stack, copy `.env.example` to `.env`, replace all `CHANGE_ME` values, and use Docker Compose as described in the README.

## Before submitting a change

Run the complete test suite and coverage check:

```bash
python -m pytest \
  --cov \
  --cov-config=.coveragerc \
  --cov-report=term-missing \
  --cov-fail-under=45
```

If REST or WebSocket annotations changed, regenerate the contracts:

```bash
python scripts/generate_openapi.py
python scripts/generate_asyncapi.py
```

Run the repository hygiene check:

```bash
python scripts/release_check.py
```

Documentation changes should keep relative links valid and use the terminology established in `docs/developer/` and `docs/diagrams/`.

## Pull requests

Keep changes focused and explain the user/developer-visible effect. Add or update tests for behavioural changes. Do not commit `.env`, credentials, GraphDB licence files, runtime databases, generated Airflow logs, downloaded datasets, or private data.

## Architecture boundaries

New runtime functionality should be added to the modular packages (`api`, `workflow_manager`, `ingestion`, `triplifier`, `store_manager`, or `web`) and registered through `ServiceRegistry` when applicable. REST contracts belong in OpenAPI annotations; WebSocket contracts belong in AsyncAPI annotations.

## Security issues

Do not report vulnerabilities or credentials in a public issue. Follow `SECURITY.md` instead.
