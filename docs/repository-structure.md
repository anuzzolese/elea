# Repository structure

For visual views of the same architecture, see the [architecture diagrams](diagrams/index.md).

This document describes the structure of the **current modular ELEA codebase** and the responsibility of each source area. It is intended for developers who need to navigate the repository, locate a component, understand how modules depend on one another, or decide where new code should be added.

For installation and a high-level introduction, see the project [`README.md`](../README.md). For end-user tasks, see the [user manual](user-manual/index.md). For the Python implementation, see the [developer documentation](developer/index.md). For the REST API contract, see [`openapi.md`](openapi.md); for workflow WebSockets, see [`asyncapi.md`](asyncapi.md). For automated verification and CI, see [`testing.md`](testing.md).

## Scope

The structure documented here is the canonical modular architecture started by `web/src/main.py`. The public-release baseline contains only the current modular implementation. Historical monolithic source files and duplicate templates/assets have been removed rather than merely excluded from the documentation.

## Canonical repository tree

```text
.
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── CHANGELOG.md
├── .env.example
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── .coveragerc
├── .gitignore
├── .dockerignore
├── .github/
│   └── workflows/
│       └── tests.yml
│
├── dags/
│   └── dagfactoryV2.py
│
├── db/
│   └── init.sql
│
├── docs/
│   ├── openapi.md
│   ├── openapi.json
│   ├── openapi.yaml
│   ├── rest-api.md
│   ├── asyncapi.md
│   ├── asyncapi.json
│   ├── asyncapi.yaml
│   ├── websocket-api.md
│   ├── testing.md
│   ├── release.md
│   ├── repository-structure.md
│   ├── user-manual/
│   │   ├── index.md
│   │   ├── getting-started.md
│   │   ├── workflows.md
│   │   ├── configurations.md
│   │   ├── execution.md
│   │   ├── outputs-and-services.md
│   │   └── troubleshooting.md
│   └── developer/
│       ├── index.md
│       ├── architecture.md
│       ├── service-registry.md
│       ├── workflow-manager.md
│       ├── ingestion.md
│       ├── triplification.md
│       ├── store-manager.md
│       ├── airflow-integration.md
│       └── semantic-model.md
│
├── graphdb/
│   ├── init-repositories.sh
│   ├── repositories/
│   │   ├── workflows-config.ttl
│   │   └── data-config.ttl
│   └── home/
│       └── .gitkeep
│
├── logs/
│   └── .gitkeep
│
├── scripts/
│   ├── generate_openapi.py
│   ├── generate_asyncapi.py
│   └── release_check.py
│
├── tests/
│   ├── README.md
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_api_models.py
│   │   ├── test_authentication.py
│   │   ├── test_dcat.py
│   │   ├── test_openapi.py
│   │   ├── test_asyncapi.py
│   │   ├── test_service_registry.py
│   │   ├── test_websocket_components.py
│   │   ├── test_store_manager.py
│   │   ├── test_workflow_configuration.py
│   │   └── test_workflow_rdf.py
│   └── integration/
│       ├── test_graphdb_http_contract.py
│       ├── test_workflow_execution.py
│       ├── test_openapi_contract.py
│       └── test_asyncapi_contract.py
│
└── web/
    ├── Dockerfile
    ├── .dockerignore
    └── src/
        ├── main.py
        ├── manage_users.py
        ├── namespaces.py
        ├── requirements.txt
        │
        ├── api/
        │   ├── api.py
        │   ├── authentication.py
        │   ├── dcat.py
        │   ├── openapi.py
        │   └── asyncapi.py
        │
        ├── web/
        │   ├── rest.py
        │   ├── conf/
        │   │   ├── props.json
        │   │   └── props_ws.json
        │   ├── static/
        │   └── templates/
        │
        ├── workflow_manager/
        │   ├── core.py
        │   ├── rest.py
        │   ├── conf/
        │   │   └── props.json
        │   └── templates/
        │
        ├── ingestion/
        │   ├── core.py
        │   ├── rest.py
        │   ├── ws.py
        │   ├── conf/
        │   │   └── props.json
        │   ├── data/
        │   │   └── .gitkeep
        │   └── meta/
        │       └── .gitkeep
        │
        ├── triplifier/
        │   ├── core.py
        │   ├── rest.py
        │   ├── ws.py
        │   ├── conf/
        │   │   └── props.json
        │   ├── graphs/
        │   │   └── .gitkeep
        │   └── rml/
        │       └── .gitkeep
        │
        └── store_manager/
            ├── core.py
            ├── ws.py
            ├── conf/
            │   └── props.json
            └── graphs/
                └── .gitkeep
```

The tree above is intentionally **architectural rather than exhaustive**: it shows the files and directories that belong to the current modular implementation and omits ordinary generated/cache files. Historical monolithic implementation files have been removed from the public-release baseline.

## Architectural organization

ELEA separates the application into a small set of components that communicate through shared interfaces registered in a central service registry.

```mermaid
flowchart LR
    MAIN[main.py] --> API[api / ServiceRegistry]

    API --> WEB[web]
    API --> STORE[store_manager]
    API --> WM[workflow_manager]
    API --> TRI[triplifier]
    API --> ING[ingestion]

    WEB --> REST[REST / HTML]
    WEB --> WS[WebSocket server]

    WM --> STORE
    WM --> AIRFLOW[Airflow]
    ING --> DCAT[DCAT datasets]
    TRI --> RML[RML / PyRML]
    STORE --> GDB[(GraphDB)]

    AIRFLOW --> WS
    WS --> ING
    WS --> TRI
    WS --> STORE
```

The key design rule is that component implementations depend on the interfaces in `api/`, rather than directly constructing one another. `ServiceRegistry` binds the interfaces to their implementations and provides the registered REST views and WebSocket handlers to the application layer.

## Root-level files

### `README.md`

The GitHub landing page. It explains ELEA's purpose, high-level architecture, quick start, configuration, API documentation, tests, and current limitations.

### `docker-compose.yml`

Defines the development/deployment stack used by the repository. The current Compose configuration includes:

- the modular ELEA web/WebSocket application;
- MySQL for ELEA users and roles;
- phpMyAdmin for database inspection;
- GraphDB and an initialization service;
- PostgreSQL for Airflow;
- Redis as the Celery broker;
- Airflow webserver, scheduler, worker, triggerer, initialization service, CLI profile, and Flower.

The Compose file also provides the environment-variable overrides that make component-local configuration usable inside the container network.

### `Dockerfile`

Builds the extended Apache Airflow image. The image installs the Python dependencies required by ELEA's DAG execution environment and installs PyRML from its Git repository.

### `requirements.txt`

Python dependencies installed in the Airflow image.

### `requirements-dev.txt`

Dependencies used for development and testing from the repository root, including `pytest`, `pytest-cov`, and supporting packages.

### `pytest.ini`

Central pytest configuration, including markers used to distinguish integration tests.

### `.coveragerc`

Defines branch-coverage measurement for the current modular packages only. The historical root-level implementation is intentionally outside the coverage source set.

### `.github/workflows/tests.yml`

Defines continuous integration for Python 3.11. GitHub Actions installs the development dependencies, compiles the modular source, runs pytest with coverage, regenerates OpenAPI and AsyncAPI, checks generated-contract drift, and uploads `coverage.xml` as a workflow artifact.

### `.gitignore`

Defines the boundary between source-controlled material and local/generated state. In particular, it excludes GraphDB runtime data and licences, Airflow logs, downloaded ingestion data, generated store-manager graphs, local environments, caches, and IDE metadata.

## `web/`: modular ELEA application

The `web/` directory contains the application image and all Python code for the current modular ELEA server.

### `web/Dockerfile`

Builds the Python 3.11 application image. It copies `web/src`, installs the application's dependencies, exposes ports `8000` and `8765`, and starts:

```text
python main.py
```

### `web/src/main.py`

The canonical application entry point.

`main.py` dynamically imports the component packages in dependency order:

```text
web
  ↓
store_manager
  ↓
workflow_manager
  ↓
triplifier
  ↓
ingestion
```

Importing the modules activates their `ServiceRegistry` decorators. Once registration is complete, `main.py` obtains the registered `WebSocketApp` and `WebApp` implementations and starts both services.

This means module import is part of application assembly: a new component must be imported during startup for its implementation, routes, or WebSocket handlers to become available.

### `web/src/namespaces.py`

Defines the shared `FLOW` and `EX` RDF namespace constants used by workflow, ingestion, and test code.

### `web/src/manage_users.py`

Administration CLI for creating ELEA accounts and resetting passwords. It delegates hashing and database operations to `api.authentication.Authentication` and is intended to be run inside the web container for Docker deployments.

## `web/src/api/`: shared contracts and infrastructure

The `api` package is the common architectural layer used by all components.

### `api/api.py`

Defines the main abstractions and the central `ServiceRegistry`.

Important interfaces and models include:

- `Component` — common base abstraction for executable ELEA components;
- `WebSocketComponent` — base abstraction for WebSocket-exposed components;
- `Mapper` — triplification interface;
- `Ingestion` — ingestion interface;
- `TripleStoreManager` — RDF store interface;
- `WorkflowManager` — semantic workflow-management interface;
- `WebApp` and `WebSocketApp` — application-server abstractions;
- `Reference`, `DataSource`, and `DataCollection` — shared data-transfer/domain objects;
- `ComponentConfiguration` — JSON-backed component configuration with environment-variable overrides;
- `ServiceRegistry` — dependency registration, REST-route registration, WebSocket registration, and the OpenAPI/AsyncAPI sources of truth.

The registry stores four related kinds of information:

```text
component interface → implementation provider
REST endpoint       → MethodView provider
WebSocket path      → WebSocket component provider
REST route          → OpenAPI metadata
WebSocket path      → AsyncAPI metadata
```

### `api/authentication.py`

Contains authentication support used by protected REST/UI operations. User data is stored in the MySQL database initialized under `db/`.

### `api/dcat.py`

Contains the DCAT-oriented model used by ingestion and workflow configuration code to describe datasets and distributions as RDF resources.

### `api/openapi.py`

Contains typed OpenAPI metadata objects and the generator that transforms registered ELEA routes into an OpenAPI 3.1 document. `api/asyncapi.py` provides the corresponding metadata and generator for WebSocket components and AsyncAPI 3.0.

## `web/src/web/`: HTTP and WebSocket application infrastructure

This package provides the concrete application servers that expose registered component functionality.

### `web/app.py`

Registers the implementations of `WebApp` and `WebSocketApp`.

The REST application collects routes registered by the component packages and mounts them in Flask. It also exposes the generated OpenAPI document, Swagger UI, and the live AsyncAPI JSON contract for the WebSocket layer.

The WebSocket application resolves registered paths through `ServiceRegistry` and dispatches messages to the corresponding component.

### `web/rest.py`

Contains application-level browser routes such as the home/login functionality. Component-specific REST routes live with their respective component packages.

### `web/conf/`

Contains defaults for the two application servers:

- `props.json` — REST host and port;
- `props_ws.json` — WebSocket host and port.

Defaults can be overridden through `ELEA_*` environment variables, as described in the main README.

### `web/templates/` and `web/static/`

Contain the HTML/Jinja templates and static assets used by the current user interface.

## `web/src/workflow_manager/`: semantic workflow management

The workflow manager is the orchestration-facing domain component.

### `workflow_manager/core.py`

Contains the Python domain model and implementation used to move between RDF workflow resources and executable workflows.

Its responsibilities include:

- representing workflows and activities;
- representing workflow configurations and activity settings;
- serializing workflow/configuration models to RDF;
- reconstructing models from GraphDB query results;
- retrieving workflows and configurations through `TripleStoreManager`;
- converting RDF workflow configurations into the `bound_services` structure consumed by Airflow;
- triggering DAG executions through the Airflow REST API;
- retrieving execution status.

Core domain classes include `Workflow`, `Activity`, `WorkflowConfiguration`, configuration-specific helper classes, builders, `WorkflowManagerImpl`, and `WorkflowConfigurationJSONConverter`.

### `workflow_manager/rest.py`

Registers workflow-related HTTP views, including the workflow catalogue, workflow/configuration pages, workflow execution actions, and configuration deletion.

Machine-oriented routes that carry OpenAPI metadata become part of the generated REST contract; browser-only form/navigation routes are intentionally not exposed as API operations.

### `workflow_manager/conf/props.json`

Contains defaults for Airflow connectivity and workflow-manager endpoints. Docker Compose overrides the Airflow endpoint to use the internal `airflow-webserver` service.

### `workflow_manager/templates/`

Contains workflow-specific presentation templates used by the UI.

## `web/src/ingestion/`: acquisition of dataset distributions

The ingestion component converts semantically described dataset distributions into local resources that can be passed to downstream activities.

### `ingestion/core.py`

Implements the `Ingestion` interface. Its main responsibilities are:

- reading DCAT dataset/distribution information;
- acquiring remote distributions;
- storing downloaded resources under the configured data directory;
- maintaining metadata needed to retrieve acquired datasets;
- producing `DataCollection` objects for downstream processing.

### `ingestion/rest.py`

Exposes retrieval of acquired datasets through HTTP and attaches the corresponding OpenAPI description to the route registration.

### `ingestion/ws.py`

Registers the ingestion activity as a WebSocket service. This is the interface used when Airflow executes an ingestion activity in a semantic workflow.

### `ingestion/conf/props.json`

Defines local data/metadata folders, catalogue location, and the public base URL used to construct dataset references.

### `ingestion/data/` and `ingestion/meta/`

Runtime directories. Downloaded data and generated metadata are ignored by Git; `.gitkeep` files preserve the directory structure in a clean checkout.

## `web/src/triplifier/`: RML transformation

The triplifier transforms acquired heterogeneous data into RDF.

### `triplifier/core.py`

Implements the `Mapper` interface through PyRML. It prepares mapping inputs, resolves ingested data references, executes RML mappings, and writes generated RDF graphs.

### `triplifier/rest.py`

Exposes generated RDF graphs through HTTP and documents the operation in OpenAPI.

### `triplifier/ws.py`

Registers the mapping/triplification activity as a WebSocket service for Airflow-driven execution.

### `triplifier/conf/props.json`

Defines RML and generated-graph locations and the HTTP endpoint used to expose generated mappings/graphs.

### `triplifier/graphs/` and `triplifier/rml/`

Runtime locations for generated RDF graphs and downloaded RML descriptors. They are excluded from source control; the mapper creates the directories when needed.

## `web/src/store_manager/`: GraphDB access and RDF persistence

The store manager isolates ELEA from GraphDB's HTTP/SPARQL details.

### `store_manager/core.py`

Implements `TripleStoreManager`. Its responsibilities include:

- executing SPARQL queries;
- uploading RDF graphs;
- selecting repository endpoints;
- storing data in named graph contexts;
- deleting named graphs.

Other components should use the `TripleStoreManager` interface instead of reproducing GraphDB HTTP calls.

### `store_manager/ws.py`

Registers the triplestore activity as a WebSocket service. During workflow execution, Airflow can pass generated RDF output to this service for persistence.

### `store_manager/conf/props.json`

Defines the GraphDB base URL, default repository (`workflows`), and local graph directory.

### `store_manager/graphs/`

Runtime storage for generated graph files. Its contents are ignored by Git except for the `.gitkeep` placeholder.

## Common component layout

The modular packages follow a recurring convention:

```text
<component>/
├── core.py       # domain logic / interface implementation
├── rest.py       # HTTP exposure, where applicable
├── ws.py         # WebSocket exposure, where applicable
└── conf/
    └── props.json
```

Not every component requires every file. The convention keeps business logic separate from transport-specific adapters:

```mermaid
flowchart LR
    REST[rest.py] --> CORE[core.py]
    WS[ws.py] --> CORE
    CONF[conf/props.json] --> CORE
    CORE --> API[api interfaces]
```

When adding functionality, domain behavior should normally go in `core.py`; `rest.py` and `ws.py` should remain thin adapters around that behavior.

## `dags/`: Airflow integration

### `dags/dagfactoryV2.py`

This directory is mounted into Airflow at `/opt/airflow/dags` by Docker Compose.

The DAG factory bridges ELEA's semantic workflow model and Airflow execution. Activities are mapped to Airflow tasks, and each task resolves the service associated with its semantic `flow:hasBoundService` binding. The resulting task invokes that service through ELEA's WebSocket layer and propagates activity output to the next task.

The execution boundary can therefore be summarized as:

```text
RDF Plan / Activity
       ↓
Airflow DAG / task
       ↓
bound service identifier
       ↓
ELEA WebSocket path
       ↓
component implementation
```

## `graphdb/`: repository bootstrap, not persisted data

The GraphDB directory contains only source-controlled initialization material plus an empty runtime mount point.

### `graphdb/repositories/workflows-config.ttl`

GraphDB repository configuration for `workflows`, which stores semantic workflow definitions and workflow configurations.

### `graphdb/repositories/data-config.ttl`

GraphDB repository configuration for `data`, intended for generated knowledge graphs/data.

### `graphdb/init-repositories.sh`

Idempotent initialization script used by the `graphdb-init` Compose service. It waits for GraphDB and creates the required repositories when they do not yet exist.

### `graphdb/home/`

GraphDB runtime home mounted into the container. Its persisted contents are deliberately excluded from version control. A repository checkout therefore contains only `.gitkeep` until GraphDB is started.

GraphDB licence files are also local deployment artefacts and must not be committed to the repository.

## `db/`: ELEA user database bootstrap

### `db/init.sql`

Initializes the MySQL schema used by ELEA authentication and creates the supported roles. It does not create a default ELEA user; local users are provisioned explicitly as described in the main README.

## `tests/`: automated verification

The test tree mirrors two levels of verification.

### `tests/unit/`

Tests behavior in isolation, including:

- shared API/domain models;
- DCAT handling;
- `ServiceRegistry` behavior;
- OpenAPI generation;
- AsyncAPI generation;
- WebSocket component request/response envelopes;
- GraphDB manager behavior with mocked boundaries;
- workflow RDF generation;
- workflow-configuration conversion.

### `tests/integration/`

Tests interactions across component boundaries without requiring the complete Docker stack. The current integration tests cover:

- the GraphDB HTTP contract for named graphs;
- RDF workflow configuration → Airflow execution payload and execution-status behavior;
- generated OpenAPI and AsyncAPI public contracts.

### `tests/conftest.py`

Provides common fixtures and test-environment setup.

For commands, coverage, CI, and test conventions, see [`testing.md`](testing.md) and [`tests/README.md`](../tests/README.md).

## `docs/`: maintained technical documentation

The `docs/` directory contains documentation that is more detailed or more machine-oriented than the top-level README.

Current contents are:

- `repository-structure.md` — this document;
- `openapi.md` — how REST operations are annotated and converted into OpenAPI;
- `openapi.yaml` / `openapi.json` — generated static OpenAPI contracts;
- `websocket-api.md` — human-readable workflow WebSocket contract;
- `asyncapi.md` — AsyncAPI annotation and generation model;
- `asyncapi.yaml` / `asyncapi.json` — generated static AsyncAPI contracts;
- `testing.md` — test suite, coverage, CI, and release-hygiene checks;
- `release.md` — first-public-release checklist and owner decisions;
- `user-manual/` — task-oriented end-user documentation;
- `developer/` — Python and architecture documentation;
- `diagrams/` — maintained Mermaid architecture views.

The OpenAPI and AsyncAPI files are generated artifacts whose sources of truth are the route and WebSocket metadata registered in the Python modules.

## `scripts/`: repository utilities

### `scripts/generate_openapi.py`

Loads the modular route registrations and regenerates `docs/openapi.yaml` and `docs/openapi.json` from the `ServiceRegistry` metadata.

Run it after changing an OpenAPI-annotated REST operation:

```bash
python scripts/generate_openapi.py
```

After changing an AsyncAPI-annotated WebSocket component, regenerate the WebSocket contract with:

```bash
python scripts/generate_asyncapi.py
```

### `scripts/release_check.py`

Checks the release baseline for committed secrets/runtime artefacts, forbidden legacy paths, unexpectedly large files, and required release documentation. CI runs the non-strict form; `--strict` additionally requires the project licence, `CITATION.cff`, and final `VERSION`.

## Source-controlled files versus runtime state

A useful way to understand the repository is to distinguish **declarative/source material** from **mutable runtime state**.

| Area | Source controlled | Runtime generated | Purpose |
|---|---:|---:|---|
| `web/src/*/*.py` | Yes | No | Application/component code |
| `web/src/*/conf/*.json` | Yes | No | Default component configuration |
| `graphdb/repositories/*.ttl` | Yes | No | GraphDB repository definitions |
| `docs/openapi.*` | Yes | Generated intentionally | Published REST API contract |
| `docs/asyncapi.*` | Yes | Generated intentionally | Published WebSocket API contract |
| `tests/` | Yes | No | Automated verification |
| `graphdb/home/` | No | Yes | GraphDB persistent state |
| `logs/` | No | Yes | Airflow logs |
| `ingestion/data/` | No | Yes | Downloaded source data |
| `ingestion/meta/` | No | Yes | Generated ingestion metadata |
| `store_manager/graphs/` | No | Yes | Store-manager generated graph files |
| `triplifier/graphs/` | No | Yes | Triplifier generated RDF graphs |
| `triplifier/rml/` | No | Yes | Downloaded RML descriptors |
| `.env` | No | Local | Local secrets/configuration |
| GraphDB licence files | No | Local | Deployment-specific licence material |

This separation is important when creating commits, issue reproductions, release archives, or backups. Runtime data should not be used as an implicit application prerequisite.

## Configuration flow

Each component loads defaults from its own JSON configuration. `ComponentConfiguration` maps each property to an optional environment override.

For example:

```text
store.url
   ↓
ELEA_STORE_URL
```

Docker Compose uses this mechanism to replace host-local defaults with container-network addresses, such as:

```text
http://graphdb:7200
http://airflow-webserver:8080
http://web:8000
```

As a result, component code does not need separate configuration files for host and Compose execution.

## Registration and startup flow

Understanding import-time registration is essential when navigating or extending the codebase.

```mermaid
sequenceDiagram
    participant M as main.py
    participant P as component package
    participant R as ServiceRegistry
    participant W as WebApp / WebSocketApp

    M->>P: import package modules
    P->>R: @register implementation
    P->>R: @register_view REST views
    P->>R: @register_web_socket handlers
    M->>R: get(WebSocketApp)
    M->>W: start WebSocket server
    M->>R: get(WebApp)
    M->>W: start Flask application
```

The decorators therefore serve as the composition mechanism for the application. A component that is implemented but never imported during startup will not be registered.

## Where to add new code

Use the following rule of thumb when extending ELEA:

| Need | Location |
|---|---|
| New cross-component interface or shared transport model | `web/src/api/` |
| New workflow semantics/execution behavior | `web/src/workflow_manager/` |
| Dataset acquisition behavior | `web/src/ingestion/` |
| RML/RDF generation behavior | `web/src/triplifier/` |
| GraphDB/SPARQL persistence behavior | `web/src/store_manager/` |
| Browser/application infrastructure | `web/src/web/` |
| Airflow task/DAG behavior | `dags/` |
| New REST operation | Relevant component's `rest.py` |
| New workflow-executable WebSocket operation | Relevant component's `ws.py` |
| Component defaults | Relevant component's `conf/props.json` |
| Unit test | `tests/unit/` |
| Cross-boundary/integration test | `tests/integration/` |
| User-facing usage documentation | `docs/user-manual/` |
| Generated API specification | Do not edit manually; regenerate via `scripts/generate_openapi.py` |

When introducing a new top-level component, follow the existing `core.py` / `rest.py` / `ws.py` / `conf/` convention, define its cross-component abstraction in `api/api.py` when one is needed, register the implementation through `ServiceRegistry`, and ensure its package is loaded by `main.py` in a dependency-safe position.

## Dependency boundaries to preserve

The following boundaries keep the modular architecture maintainable:

1. **Business logic should not depend on Flask views.** REST modules adapt HTTP requests to component methods.
2. **Workflow logic should access GraphDB through `TripleStoreManager`.** Avoid duplicating repository-specific HTTP code elsewhere.
3. **Airflow should execute semantic activities through registered service bindings.** Avoid hard-coding component implementations into DAGs.
4. **REST API metadata should live beside the route registration.** `docs/openapi.yaml` and `docs/openapi.json` are generated outputs.
5. **Configuration should remain external to business logic.** Add defaults under `conf/` and use environment overrides for deployment-specific values.
6. **Runtime files should not become application dependencies.** A clean clone should be bootstrappable from source-controlled configuration.
7. **New behavior should be covered at the lowest meaningful test level.** Use unit tests for isolated logic and integration tests for component/protocol boundaries.

These rules also define the structure that the more detailed Python/developer documentation will build on.
