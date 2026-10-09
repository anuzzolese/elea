# Changelog

All notable changes to ELEA should be documented in this file. Until the first tagged release, changes are recorded under **Unreleased**.

## Unreleased

### Added

- Modular service architecture documentation and repository guide.
- Unit and integration test suite with GitHub Actions and coverage checks.
- Generated OpenAPI 3.1 REST contract and Swagger UI.
- Generated AsyncAPI 3.0 WebSocket contract.
- Task-oriented user manual and Mermaid architecture diagrams.
- GraphDB repository bootstrap for clean Docker deployments.
- User-management CLI for creating accounts and resetting passwords.
- Public-release hygiene checks and environment template.

### Changed

- Docker now launches the modular ELEA implementation.
- Credentials and application/database secrets are supplied through environment configuration rather than committed defaults.
- User passwords use modern Werkzeug password hashes; legacy MD5 development accounts are upgraded transparently after successful login.
- Airflow workflow-catalogue access is environment-configurable and no longer contains hard-coded ELEA credentials.
- The Airflow image contains only dependencies required by DAG discovery/execution.

### Removed

- Legacy monolithic Python implementation and duplicate templates/assets from the release baseline.
- Persisted GraphDB runtime state, licences, Airflow logs, and generated ingestion/store artefacts.
