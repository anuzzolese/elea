# ELEA

ELEA is a modular, Semantic Web–based workflow orchestration platform for defining, configuring, and executing data-processing workflows as RDF resources.

The current architecture combines **RDF/SPARQL**, **GraphDB**, **Apache Airflow**, **Flask**, **WebSockets**, **DCAT**, and **RML/PyRML**. Workflow definitions and configurations are represented semantically, translated into executable Airflow workflows, and bound at runtime to modular services for data ingestion, triplification, and RDF storage.

> **Development status**
> ELEA is currently a research/development system. The included Docker Compose topology is a development/reference deployment and must be complemented with production-grade TLS, network isolation, secret management, authorization, backup, and observability controls before production use.

## Main capabilities

- Define workflows as RDF `flow:Plan` resources composed of ordered `flow:Activity` instances.
- Bind workflow activities to executable services through `flow:hasBoundService`.
- Represent workflow configurations as RDF, including activity-specific settings.
- Describe datasets and distributions using DCAT.
- Acquire input datasets through the ingestion component.
- Transform heterogeneous data into RDF using RML mappings and PyRML.
- Store workflow metadata and generated RDF graphs in dedicated GraphDB repositories.
- Translate semantic workflow definitions into Apache Airflow DAGs.
- Execute modular processing components through WebSocket interfaces.
- Expose machine-facing REST operations with an automatically generated OpenAPI 3.1 contract and Swagger UI.
- Validate core behavior through unit and integration tests.

## Architecture

```mermaid
flowchart TD
    U[User / API client] --> REST[Flask REST & Web application]
    REST --> WM[Workflow Manager]
    REST --> SR[Service Registry]

    WM -->|SPARQL / RDF| GW[(GraphDB: workflows)]
    WM -->|Airflow REST API| AF[Apache Airflow]

    AF --> DAG[Semantic workflow DAG]
    DAG --> WS[WebSocket application]

    WS --> ING[Ingestion]
    WS --> MAP[Triplification / PyRML]
    WS --> STORE[Store Manager]

    ING -->|DataCollection| MAP
    MAP -->|RDF graph| STORE
    STORE --> GD[(GraphDB: data)]

    SR -. registers .-> WM
    SR -. registers .-> ING
    SR -. registers .-> MAP
    SR -. registers .-> STORE
    SR -. registers .-> REST
    SR -. registers .-> WS
```

At startup, `web/src/main.py` loads the modular services and registers their implementations, REST views, and WebSocket endpoints through the central `ServiceRegistry`.

For the complete visual architecture set, see [Architecture diagrams](docs/diagrams/index.md), including deployment, semantic-model, execution-sequence, and interface views.

A typical execution path is:

```text
RDF workflow definition
        ↓
Workflow configuration (RDF)
        ↓
Workflow Manager
        ↓
Airflow DAG / dag_run.conf
        ↓
WebSocket-bound activities
        ↓
Ingestion → Triplification → Storage
```

## Semantic model

ELEA uses the WHOW Flow namespace:

```text
https://w3id.org/whow/onto/flow/
```

The main concepts used by the current implementation include:

- `flow:Plan` — a workflow definition;
- `flow:Activity` — a workflow activity;
- `flow:hasFirstActivity`, `flow:hasLastActivity`, `flow:hasNextActivity` — activity sequencing;
- `flow:hasBoundService` — binding between a semantic activity and an executable service;
- `flow:WorkflowConfiguration` — configuration of a workflow execution;
- `flow:ActivityConfiguration` — configuration associated with an activity;
- `flow:Setting` — individual configuration settings.

ELEA also uses DCAT and Dublin Core Terms to describe datasets, distributions, titles, descriptions, identifiers, and related metadata.

## Repository overview

The main source areas are:

```text
.
├── .github/workflows/          # GitHub Actions continuous integration
├── dags/                       # Airflow DAG factory deployed to Airflow
├── db/                         # MySQL initialization
├── docs/                       # User, developer, API, testing, and architecture documentation
├── graphdb/                    # GraphDB repository initialization
├── scripts/                    # Development/documentation utilities
├── tests/                      # Unit and integration tests
├── web/
│   └── src/
│       ├── api/                # Shared interfaces, models, registry, DCAT, OpenAPI/AsyncAPI
│       ├── ingestion/          # Dataset acquisition component
│       ├── store_manager/      # GraphDB access and RDF storage
│       ├── triplifier/         # RML/PyRML transformation component
│       ├── web/                # REST/WebSocket application infrastructure
│       ├── workflow_manager/   # Workflow/configuration management and execution
│       └── main.py             # Modular ELEA entry point
├── .coveragerc                  # Modular-code coverage configuration
├── docker-compose.yml
├── Dockerfile                  # Extended Airflow image
└── README.md
```

See [Repository structure](docs/repository-structure.md) for a detailed description of the current modular codebase and its directory responsibilities. For the Python implementation, start with the [Python developer documentation](docs/developer/index.md).

## Requirements

The recommended way to run ELEA is through Docker Compose.

You need:

- Docker Engine / Docker Desktop with Docker Compose;
- at least **4 GB of memory** available to Docker (Airflow's initialization script checks this requirement);
- enough disk space for Airflow, GraphDB, MySQL, PostgreSQL, and generated data;
- Internet access while building the images, because PyRML is installed from GitHub;
- a GraphDB setup used in accordance with the applicable Ontotext licensing terms.

The modular web application uses Python 3.11 in its container. The Airflow image currently uses Python 3.9.

## Quick start with Docker Compose

### 1. Clone the repository

```bash
git clone <repository-url>
cd <repository-directory>
```

### 2. Configure local environment variables

Copy the release-safe template and replace every `CHANGE_ME` value before starting the stack:

```bash
cp .env.example .env
```

On Linux, set `AIRFLOW_UID` in `.env` to the current host user ID (`id -u`) so Airflow-created files are not owned by `root`. Generate independent random values for the Flask secret, database passwords, Airflow administrator password, and Fernet key; the comments in `.env.example` include example commands.

The `.env` file is ignored by Git and must never be committed.

### 3. Validate, build, and start the stack

Validate the Compose configuration first:

```bash
docker compose config
```

Then build and start the development/reference stack:

```bash
docker compose up --build -d
```

On first startup, Docker Compose initializes:

- MySQL and the ELEA user/role schema;
- the GraphDB `workflows` repository;
- the GraphDB `data` repository;
- PostgreSQL, Redis, and Apache Airflow;
- the modular ELEA REST and WebSocket applications.

Check the running services with:

```bash
docker compose ps
```

### 4. Create ELEA accounts

The database initialization creates roles but intentionally creates **no default ELEA users**. Use the bundled administration CLI, which stores new passwords with Werkzeug's modern `scrypt` password hashing:

```bash
docker compose exec web \
  python manage_users.py create --username admin --role admin
```

The command prompts for the password without echoing it.

Airflow also needs an ELEA service account to retrieve the RDF workflow catalogue during DAG discovery. Create the account using the username configured as `ELEA_API_USERNAME` in `.env` and enter the matching `ELEA_API_PASSWORD` when prompted. For the template defaults:

```bash
docker compose exec web \
  python manage_users.py create --username airflow-service --role visualizer
```

Airflow may report an authentication error while discovering DAGs before this service account exists; DAG discovery is resilient and will retry on subsequent scheduler scans.

Existing development databases containing legacy 32-character MD5 password hashes remain login-compatible: after the first successful login, ELEA transparently replaces the legacy hash with a modern one. New passwords are never created as MD5 hashes.

### 5. Open ELEA

With the default Compose port mapping:

- **ELEA Web UI:** <http://localhost:8080/>
- **Swagger / REST API documentation:** <http://localhost:8080/docs>
- **OpenAPI document:** <http://localhost:8080/openapi.json>
- **AsyncAPI document:** <http://localhost:8080/asyncapi.json>
- **GraphDB Workbench:** <http://localhost:7200/>
- **Apache Airflow:** <http://localhost:8081/>
- **phpMyAdmin:** <http://localhost:9090/>
- **Flower:** <http://localhost:5555/>

The WebSocket service is exposed on port `8765`. Its request/response contracts are documented with AsyncAPI 3.0.

## REST API and Swagger

ELEA generates its OpenAPI 3.1 contract directly from metadata attached to routes registered through the modular `ServiceRegistry`.

When ELEA is running, open:

```text
http://localhost:8080/docs
```

for interactive Swagger documentation.

The live specification is available at:

```text
http://localhost:8080/openapi.json
```

The repository also contains generated static copies:

```text
docs/openapi.yaml
docs/openapi.json
```

Regenerate them after changing API annotations with:

```bash
python scripts/generate_openapi.py
```

See [`docs/rest-api.md`](docs/rest-api.md) for the REST API guide and [`docs/openapi.md`](docs/openapi.md) for the annotation model and generation process. WebSocket execution contracts are documented in [`docs/websocket-api.md`](docs/websocket-api.md) and generated as AsyncAPI from [`docs/asyncapi.md`](docs/asyncapi.md).

## WebSocket API and AsyncAPI

Airflow executes bound ELEA workflow activities through the WebSocket server on port `8765`. The current public workflow-execution channels are:

```text
/ingestion
/mapping
/triplestore
```

Each connection exchanges one JSON request and one JSON response. Successful responses use a common envelope whose `content` value is propagated through Airflow XCom to the next activity.

ELEA generates an AsyncAPI 3.0 contract from metadata attached directly to `register_web_socket()` declarations. The live contract is available at:

```text
http://localhost:8080/asyncapi.json
```

Static copies are stored in:

```text
docs/asyncapi.yaml
docs/asyncapi.json
```

Regenerate them after changing a WebSocket contract with:

```bash
python scripts/generate_asyncapi.py
```

See [`docs/websocket-api.md`](docs/websocket-api.md) for payload examples and runtime semantics, and [`docs/asyncapi.md`](docs/asyncapi.md) for the annotation/generation model.

### RDF content negotiation

The workflow catalogue endpoint can return RDF serializations according to the HTTP `Accept` header. Supported formats include:

```text
text/turtle
application/rdf+xml
application/ld+json
application/n-triples
```

For example:

```bash
curl -u USER:PASSWORD \
  -H 'Accept: text/turtle' \
  http://localhost:8080/workflows
```

## Workflow execution model

A workflow definition is stored in the `workflows` GraphDB repository as RDF. Its activities are ordered semantically and may be associated with bound services.

A workflow configuration is also represented in RDF and stored as a named graph. At execution time, the workflow manager:

1. retrieves the semantic workflow and configuration;
2. converts the configuration into the `bound_services` payload expected by the Airflow DAG;
3. triggers the corresponding Airflow DAG through the Airflow REST API;
4. Airflow invokes the bound ELEA services over WebSockets;
5. outputs are propagated between activities;
6. generated RDF can be persisted through the store manager in the `data` repository.

The principal processing components are:

### Ingestion

Retrieves dataset distributions described through DCAT, stores the acquired files locally, and exposes them as ELEA `DataCollection` resources.

### Triplification

Applies RML mappings with PyRML to transform ingested data into RDF. Generated graphs are persisted as N-Triples files and can be retrieved through the REST layer.

### Store manager

Encapsulates SPARQL/RDF communication with GraphDB and manages graph upload, retrieval, querying, and named-graph deletion.

### Workflow manager

Manages workflow definitions, activities, semantic configurations, RDF conversion, Airflow execution payloads, and workflow execution.

## Configuration

Component defaults are stored in JSON files under each component's `conf/` directory. Components that use `ComponentConfiguration` can override each property with an environment variable generated using this rule:

```text
ELEA_<PROPERTY_NAME_IN_UPPERCASE>
```

Dots and other non-alphanumeric characters become underscores.

Examples:

| Configuration property | Environment variable | Docker Compose value |
|---|---|---|
| `store.url` | `ELEA_STORE_URL` | `http://graphdb:7200` |
| `airflow.endpoint` | `ELEA_AIRFLOW_ENDPOINT` | `http://airflow-webserver:8080` |
| `website.airflow.endpoint` | `ELEA_WEBSITE_AIRFLOW_ENDPOINT` | browser-facing Airflow URL |
| `airflow.user` | `ELEA_AIRFLOW_USER` | Airflow API user |
| `airflow.pwd` | `ELEA_AIRFLOW_PWD` | Airflow API password |
| `RESTApp.host` | `ELEA_RESTAPP_HOST` | `0.0.0.0` |
| `RESTApp.port` | `ELEA_RESTAPP_PORT` | `8000` |
| `websocket.host` | `ELEA_WEBSOCKET_HOST` | `0.0.0.0` |
| `websocket.port` | `ELEA_WEBSOCKET_PORT` | `8765` |
| `ingestion.public_base_url` | `ELEA_INGESTION_PUBLIC_BASE_URL` | `http://web:8000` |

The Flask session secret is required through `ELEA_FLASK_SECRET_KEY`; ELEA no longer falls back to a committed development secret. Database and Airflow credentials are also supplied through `.env`/Compose environment variables. The triplifier currently uses its own `MapperConfiguration` loader, so its `rml.folder`, `graphs.folder`, and `http.endpoint` values are read directly from `triplifier/conf/props.json` rather than through the `ELEA_*` override mechanism.

## Testing and continuous integration

Install the development dependencies from the repository root:

```bash
python -m pip install -r requirements-dev.txt
```

Run the complete suite:

```bash
python -m pytest
```

Run only unit tests:

```bash
python -m pytest tests/unit
```

Run only integration tests:

```bash
python -m pytest -m integration
```

Run the suite with the same coverage configuration used by CI:

```bash
python -m pytest \
  --cov \
  --cov-config=.coveragerc \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml
```

GitHub Actions runs the modular Python suite automatically on pushes and pull requests using Python 3.11. CI also regenerates OpenAPI and AsyncAPI and fails if the committed specifications are out of sync with the code.

See [`docs/testing.md`](docs/testing.md) for the complete testing and CI guide and [`tests/README.md`](tests/README.md) for the test-directory quick reference.

Before publishing or tagging a release, also run:

```bash
python scripts/release_check.py
```

See [Release preparation](docs/release.md) for the strict pre-tag checklist.

## Development notes

### Service registration

The modular application is assembled dynamically. `web/src/main.py` loads service packages in dependency order, and implementations register themselves through `ServiceRegistry`.

This registry is also the source of truth for:

- dependency resolution;
- REST route registration;
- WebSocket component registration;
- OpenAPI metadata.

### Generated and runtime files

Runtime data such as Airflow logs, GraphDB home data, ingestion downloads, generated RDF graphs, caches, and local environment files are excluded through `.gitignore`.

## Current limitations

The current Docker Compose topology is a development/reference deployment rather than a hardened production topology. Remaining production concerns include:

- applying explicit role-based authorization rules to protected UI/API operations;
- adding authentication/authorization to the WebSocket execution surface where required by the deployment model;
- defining production TLS, network isolation, secret-management, backup, and observability practices;
- protecting or isolating development administration surfaces such as GraphDB Workbench, phpMyAdmin, Flower, and Airflow;
- extending integration/end-to-end tests to a complete running GraphDB + Airflow stack;
- pinning PyRML to an immutable release/commit if reproducible builds require stronger supply-chain guarantees.

## Documentation

Currently available:

- [User manual](docs/user-manual/index.md)
  - [Getting started](docs/user-manual/getting-started.md)
  - [Working with workflows](docs/user-manual/workflows.md)
  - [Workflow configurations](docs/user-manual/configurations.md)
  - [Executing workflows](docs/user-manual/execution.md)
  - [Outputs and supporting services](docs/user-manual/outputs-and-services.md)
  - [Troubleshooting](docs/user-manual/troubleshooting.md)
- [Repository structure](docs/repository-structure.md)
- [Architecture diagrams](docs/diagrams/index.md)
  - [System architecture](docs/diagrams/system-architecture.md)
  - [Python component architecture](docs/diagrams/component-architecture.md)
  - [Docker deployment](docs/diagrams/deployment.md)
  - [Semantic workflow model](docs/diagrams/semantic-workflow-model.md)
  - [Workflow execution sequence](docs/diagrams/execution-sequence.md)
  - [Interface surfaces](docs/diagrams/interface-surfaces.md)
- [REST API guide](docs/rest-api.md)
- [OpenAPI annotation and generation](docs/openapi.md)
- [Python developer documentation](docs/developer/index.md)
  - [Python architecture](docs/developer/architecture.md)
  - [Service registry](docs/developer/service-registry.md)
  - [Workflow manager](docs/developer/workflow-manager.md)
  - [Ingestion](docs/developer/ingestion.md)
  - [Triplification](docs/developer/triplification.md)
  - [Store manager](docs/developer/store-manager.md)
  - [Airflow integration](docs/developer/airflow-integration.md)
  - [Semantic model](docs/developer/semantic-model.md)
- [OpenAPI support](docs/openapi.md)
- [Generated OpenAPI YAML](docs/openapi.yaml)
- [WebSocket component API](docs/websocket-api.md)
- [AsyncAPI annotation and generation](docs/asyncapi.md)
- [Generated AsyncAPI YAML](docs/asyncapi.yaml)
- [Testing and continuous integration](docs/testing.md)
- [Release preparation](docs/release.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Test-suite quick reference](tests/README.md)

The main user-facing and developer-facing documentation layers are now available.

## License

### License

ELEA is released under the **European Union Public Licence (EUPL), version 1.2** (`EUPL-1.2`), an open-source licence approved by the European Commission.
The licence permits the use, modification, and redistribution of the software under its terms, promoting transparency, collaboration, and reuse.

For further details, see the [EUPL 1.2 licence text](https://interoperable-europe.ec.europa.eu/collection/eupl/eupl-text-eupl-12) and the `LICENSE` file in the repository.