# Python developer documentation

This section documents the **current modular Python implementation of ELEA**. It is intended for developers who need to understand, extend, test, or integrate the codebase.

The documentation deliberately focuses on the modular application started by `web/src/main.py`. Historical implementations that may still exist in the repository are outside the scope of this documentation.

## Documents

- [Architecture](architecture.md) — Python-level component model, startup sequence, dependency flow, and runtime boundaries.
- [Service registry](service-registry.md) — dependency registration, component providers, REST routes, WebSocket handlers, configuration, and OpenAPI metadata.
- [Workflow manager](workflow-manager.md) — workflow/domain models, RDF serialization, configuration handling, GraphDB queries, and Airflow execution.
- [Ingestion](ingestion.md) — DCAT-based acquisition, local dataset storage, `DataCollection` creation, REST retrieval, and WebSocket contract.
- [Triplification](triplification.md) — mapper input model, RML acquisition, PyRML execution, generated graph persistence, REST retrieval, and WebSocket contract.
- [Store manager](store-manager.md) — GraphDB/SPARQL abstraction, named graphs, RDF upload/deletion, and storage WebSocket contract.
- [Airflow integration](airflow-integration.md) — semantic DAG construction, `WHOWOperator`, XCom propagation, WebSocket invocation, and workflow triggering.
- [Semantic model](semantic-model.md) — RDF model used by the Python code for workflows, configurations, datasets, and service bindings.

For directory-level orientation, see [Repository structure](../repository-structure.md). For HTTP operations, see the [REST API guide](../rest-api.md) and [OpenAPI implementation documentation](../openapi.md). For workflow-execution WebSockets, see the [WebSocket component API](../websocket-api.md) and [AsyncAPI implementation documentation](../asyncapi.md). For automated verification, coverage, and GitHub Actions, see [Testing and continuous integration](../testing.md).

## Core design idea

ELEA treats workflow structure and workflow execution configuration as semantic resources. Python components translate between four representations:

```text
Python domain objects
        ↕
       RDF
        ↕
GraphDB / SPARQL
        ↓
Airflow execution configuration
        ↓
WebSocket component messages
```

The modular Python layer therefore has two responsibilities:

1. **semantic management** — create, query, reconstruct, and transform RDF descriptions of workflows and configurations;
2. **execution orchestration** — bind semantic activities to concrete component endpoints and move data between ingestion, triplification, and storage.

## Main interfaces

The shared interfaces are defined in `web/src/api/api.py`.

| Interface | Current implementation | Responsibility |
|---|---|---|
| `WebApp` | `RESTApp` | Flask application and registered REST/HTML routes |
| `WebSocketApp` | `WebSocketAppImpl` | WebSocket server and dispatch |
| `WorkflowManager` | `WorkflowManagerImpl` | Semantic workflow/configuration management and Airflow execution |
| `Ingestion` | `SimpleIngestion` | Dataset acquisition and local publication |
| `Mapper` | `PYRMLMapper` | RML/PyRML triplification |
| `TripleStoreManager` | `GraphDBManager` | GraphDB query and RDF persistence |

Implementations are not instantiated directly by `main.py`. They are registered through `ServiceRegistry` and resolved by interface.

## Shared data objects

The principal Python data-transfer/domain objects are:

- `Reference` — URI wrapper used by data sources and RML references;
- `DataSource` — one logical input with identifier, filename, and reference URI;
- `DataCollection` — collection of `DataSource` objects propagated between workflow activities;
- `DCATCatalog`, `DCATDataset`, `DCATDistribution` — RDF-aware DCAT domain objects;
- `Workflow`, `Activity`, `WorkflowConfiguration` — workflow and execution-configuration models;
- `MapperInput`, `MappingConfInput` — mapper-specific input model.

## Adding a new component

A new processing component should normally follow the same pattern as the existing components:

1. define or reuse an interface extending `Component` in `api/api.py`;
2. implement the interface in `<component>/core.py`;
3. register the implementation with `@service_registry.register(...)`;
4. optionally expose HTTP behavior in `<component>/rest.py` with `@service_registry.register_view(...)`;
5. optionally expose workflow-execution behavior in `<component>/ws.py` with `@service_registry.register_web_socket(...)`;
6. add the package to the startup sequence in `main.py` if it is not imported transitively;
7. add unit tests for component logic and integration tests for external boundaries.

The interface should remain the dependency boundary: components should request providers for interfaces rather than constructing concrete implementations directly.


See also the [architecture diagram set](../diagrams/index.md).
