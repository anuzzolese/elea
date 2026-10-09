# Release preparation

This page describes how to turn the current development baseline into a tagged public ELEA release. The repository is technically prepared for publication, but a few **owner decisions** must be made before the first public tag.

## Release blockers that require a project decision

### 1. Select the ELEA software licence

No project-level licence is chosen by this repository. Before a public release, select the intended licence and add it as `LICENSE` (or `LICENSE.md`). Do not infer the ELEA licence from the licences of GraphDB, Airflow, PyRML, or other dependencies.

### 2. Finalise citation metadata

Create `CITATION.cff` once the authoritative software title, author/contributor list, preferred citation, repository URL, and—if applicable—DOI are known. The file should describe the ELEA software, not its third-party dependencies.

### 3. Choose the first release version

The OpenAPI and AsyncAPI generators use `ELEA_API_VERSION`; development builds currently advertise `development`. Choose the release version according to the project's versioning policy (Semantic Versioning is a reasonable option if it matches project governance).

## Pre-release checks

From a clean checkout with Python 3.11 development dependencies installed:

```bash
python -m pytest \
  --cov \
  --cov-config=.coveragerc \
  --cov-report=term-missing \
  --cov-fail-under=45

python scripts/generate_openapi.py
python scripts/generate_asyncapi.py
python scripts/release_check.py
```

Once `LICENSE`, `CITATION.cff`, and a `VERSION` file containing the selected release version are finalised, run the strict check:

```bash
python scripts/release_check.py --strict
```

The strict check intentionally fails until the project-level licence, citation metadata, and release version have been supplied.

## Generate release API contracts

Set the selected release version before regenerating the checked-in API specifications:

```bash
export ELEA_API_VERSION=<release-version>
python scripts/generate_openapi.py
python scripts/generate_asyncapi.py
```

Review and commit the changes under `docs/openapi.*` and `docs/asyncapi.*`.

## Docker smoke test

Start from an empty local Docker state when possible:

```bash
cp .env.example .env
# Replace every CHANGE_ME value in .env.
docker compose config
docker compose up --build -d
docker compose ps
```

Create at least one ELEA administrator and the Airflow service account using the user-management CLI documented in the README. Verify login, workflow listing, Swagger, AsyncAPI, GraphDB repository initialization, and one representative workflow execution.

## Tagging and release notes

Move the relevant `CHANGELOG.md` entries from **Unreleased** into the selected version/date section, then create the Git tag and GitHub release according to project governance. The GitHub release notes should point to the changelog, installation instructions, user manual, developer documentation, OpenAPI contract, and AsyncAPI contract.

## Post-release

After publication, update `SECURITY.md` with the supported release line(s). If the project receives a Zenodo/GitHub DOI or another persistent software identifier, add it to `CITATION.cff` and the README.
