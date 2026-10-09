# Testing and continuous integration

ELEA uses `pytest` for automated tests and GitHub Actions for continuous integration. The test suite targets the **current modular architecture** under `web/src/`. Legacy monolithic application files have been removed from the public-release baseline rather than excluded from coverage.

## Test layers

The suite is divided into two layers:

- **Unit tests** under `tests/unit/` exercise individual models, registries, converters, REST/OpenAPI metadata, AsyncAPI metadata, and WebSocket components in isolation.
- **Integration tests** under `tests/integration/` exercise boundaries between ELEA components, including GraphDB HTTP operations, workflow execution through the Airflow REST contract, and generated OpenAPI/AsyncAPI contracts.

The current integration tests use local HTTP test servers and mocks where appropriate. They therefore do not require a running GraphDB or Airflow installation.

## Development dependencies

Create or activate a Python 3.11 environment, then install the development requirements from the repository root:

```bash
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` includes the modular application dependencies together with `pytest`, `pytest-cov`, and the YAML tooling used to generate the checked-in API contracts.

## Running the complete suite

```bash
python -m pytest
```

## Unit tests only

```bash
python -m pytest tests/unit
```

## Integration tests only

```bash
python -m pytest -m integration
```

or equivalently:

```bash
python -m pytest tests/integration
```

## Running a single test module

```bash
python -m pytest tests/unit/test_workflow_configuration.py
```

Use `-k` to select tests by name:

```bash
python -m pytest -k openapi
```

## Coverage

Coverage is configured in `.coveragerc` and intentionally measures only the modular packages:

```text
web/src/api/
web/src/ingestion/
web/src/store_manager/
web/src/triplifier/
web/src/web/
web/src/workflow_manager/
```

Run the same coverage command used by CI with:

```bash
python -m pytest \
  --cov \
  --cov-config=.coveragerc \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml
```

For a browsable local HTML report:

```bash
python -m pytest \
  --cov \
  --cov-config=.coveragerc \
  --cov-report=html
```

Then open:

```text
htmlcov/index.html
```

CI enforces a conservative **45% minimum total coverage** for the modular source set. The threshold is intentionally below the current measured baseline so that it prevents substantial regressions without forcing superficial tests merely to increase a percentage. It can be raised as coverage expands.

## OpenAPI and AsyncAPI contract checks

The REST and WebSocket contracts are generated from annotations in the modular code. After changing a REST route or WebSocket contract, regenerate both specifications:

```bash
python scripts/generate_openapi.py
python scripts/generate_asyncapi.py
```

CI runs these generators and then verifies that the following checked-in files have not changed:

```text
docs/openapi.json
docs/openapi.yaml
docs/asyncapi.json
docs/asyncapi.yaml
```

If the CI contract-drift check fails, regenerate the files locally, review the changes, and commit the updated specifications together with the code change.

## GitHub Actions workflow

The workflow is defined in:

```text
.github/workflows/tests.yml
```

It runs on:

- every push;
- every pull request;
- manual `workflow_dispatch` runs.

The workflow uses Python 3.11, matching the modular ELEA web container. It performs the following steps:

1. installs the development dependencies;
2. byte-compiles the modular Python source, DAG, and documentation-generation scripts;
3. runs the complete pytest suite with branch coverage;
4. regenerates OpenAPI and AsyncAPI;
5. fails if the generated API contracts differ from the committed versions;
6. runs the repository release-hygiene check;
7. uploads `coverage.xml` as a workflow artifact.

The workflow does **not** start Docker Compose, GraphDB, Airflow, MySQL, or Redis. Full deployment-level end-to-end testing remains a future layer beyond the current integration suite.


## Release hygiene check

The repository includes a lightweight release check:

```bash
python scripts/release_check.py
```

It rejects legacy implementation paths, committed `.env`/GraphDB licence/runtime files, large unexpected artefacts, and several classes of hard-coded credentials. CI runs the non-strict check on every push and pull request.

Before an actual tagged public release, run:

```bash
python scripts/release_check.py --strict
```

The strict mode additionally requires the project-level `LICENSE`, final `CITATION.cff`, and a `VERSION` file containing the selected release version; those values intentionally remain project-owner decisions until their authoritative metadata are supplied.

## Adding tests

Place tests according to the boundary they exercise:

```text
tests/
├── unit/
│   └── test_<component>.py
└── integration/
    └── test_<interaction>.py
```

Mark integration tests with:

```python
import pytest

pytestmark = pytest.mark.integration
```

or mark an individual test:

```python
@pytest.mark.integration
def test_example():
    ...
```

Prefer deterministic fixtures, temporary directories, local test servers, and mocked external calls. Unit tests should not depend on a running ELEA deployment or external network services.

## CI status badge

Once the final GitHub repository owner/name is fixed, GitHub can generate the exact workflow-status badge for `.github/workflows/tests.yml` from **Actions → Tests → Create status badge**. This avoids committing a badge URL with an incorrect repository name while the documentation package is still being prepared.

## Current testing boundary

The automated suite currently focuses on the semantic model, component contracts, API generation, GraphDB HTTP interaction, and Airflow execution payloads. A later extension can add deployment-level tests that start the complete Docker Compose stack and exercise an ingestion → triplification → storage workflow against real supporting services.
