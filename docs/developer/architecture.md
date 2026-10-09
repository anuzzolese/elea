# Python architecture

This document describes the Python-level architecture of the current modular ELEA application.

## Application assembly

The canonical entry point is:

```text
web/src/main.py
```

`main.py` imports each service package using `pkgutil.iter_modules()` and `importlib.import_module()`. Importing modules activates the decorators that register components, REST views, and WebSocket handlers.

The current startup order is:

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

The order is significant because registration can request an already registered provider. For example, `WorkflowManagerImpl` depends on `TripleStoreManager`, while `SimpleIngestion` receives the registered `WebApp` provider.

After registration, `main.py` resolves and starts:

```python
websocket_app = service_registry.get(WebSocketApp)
websocket_app.do_job(None)

app = service_registry.get(WebApp)
app.do_job(None)
```

The WebSocket server is started first in a daemon thread; the Flask application is then started in its own thread.

## Layered view

```mermaid
flowchart TB
    MAIN[main.py] --> REG[ServiceRegistry]

    REG --> WEB[RESTApp / WebSocketAppImpl]
    REG --> WM[WorkflowManagerImpl]
    REG --> ING[SimpleIngestion]
    REG --> MAP[PYRMLMapper]
    REG --> STORE[GraphDBManager]

    WEB --> VIEWS[MethodView providers]
    WEB --> WSH[WebSocket handlers]

    WM --> STORE
    WM --> AIRFLOW[Airflow REST API]

    ING --> DCAT[DCAT/RDF]
    MAP --> PYRML[PyRML]
    STORE --> GDB[(GraphDB)]

    AIRFLOW --> WSH
    WSH --> ING
    WSH --> MAP
    WSH --> STORE
```

## Architectural contracts

### Component contract

`Component` is the common abstract base:

```python
class Component(ABC):
    def __init__(self, configuration): ...

    @abstractmethod
    def do_job(self, input): ...
```

Specific interfaces narrow the responsibility:

- `Ingestion`
- `Mapper`
- `TripleStoreManager`
- `WorkflowManager`
- `WebApp`
- `WebSocketApp`

`WebSocketComponent` adds:

```python
def execute(self, message: bytes, *args, **kwargs) -> str
```

The WebSocket adapters use this method as the workflow execution boundary.

### Configuration contract

Most components use `ComponentConfiguration`, which reads a JSON file and supports environment-variable overrides.

For a property such as:

```text
store.url
```

the corresponding environment variable is:

```text
ELEA_STORE_URL
```

Non-alphanumeric characters are converted to underscores and the result is uppercased. Boolean, integer, and float values are converted to the type of the JSON default.

The triplifier currently uses its own `MapperConfiguration` class rather than `ComponentConfiguration`; its values are loaded directly from `triplifier/conf/props.json`.

### REST contract

REST and browser routes are class-based Flask `MethodView`s registered through `ServiceRegistry.register_view()`.

The route registry stores:

- Flask rule;
- endpoint name;
- allowed HTTP methods;
- blueprint metadata;
- dependency providers;
- optional OpenAPI metadata.

`RESTApp` materializes these definitions into Flask routes during startup.

### WebSocket contract

Workflow activities do not call component implementations directly. Airflow's `WHOWOperator` connects to the endpoint configured for the activity, sends one JSON message, waits for one response, and closes the connection.

The current response envelope is:

```json
{
  "status": "success",
  "content": {}
}
```

A successful activity returns `content`; that value is placed in Airflow XCom and becomes input to the following activity.

### RDF contract

Workflow structure, workflow configuration, and dataset metadata are represented with `rdflib.Graph` objects.

The main namespaces are:

```text
flow:  https://w3id.org/whow/onto/flow/
ex:    https://example.org/resource/
dcat:  http://www.w3.org/ns/dcat#
dct:   http://purl.org/dc/terms/
```

See [Semantic model](semantic-model.md) for details.

## Execution sequence

```mermaid
sequenceDiagram
    actor User
    participant Web as Flask / Workflow Manager
    participant GDB as GraphDB
    participant AF as Airflow
    participant Op as WHOWOperator
    participant WS as ELEA WebSocket service

    User->>Web: Execute workflow configuration
    Web->>GDB: CONSTRUCT configuration graph
    GDB-->>Web: RDF graph
    Web->>Web: Convert RDF to bound_services JSON
    Web->>AF: POST /api/v1/dags/{dag_id}/dagRuns
    AF->>Op: Run activity task
    Op->>WS: JSON over WebSocket
    WS-->>Op: {status, content}
    Op->>AF: XCom content
    AF->>Op: Next activity with previous XCom
```

## Error boundaries

The main external boundaries are:

- MySQL authentication;
- GraphDB SPARQL/RDF4J HTTP APIs;
- Airflow REST API;
- external distribution downloads;
- external RML mapping downloads;
- WebSocket component communication;
- PyRML transformation.

The code currently uses a mix of explicit HTTP error propagation (`raise_for_status()`), component response envelopes, and uncaught exceptions. When extending the platform, keep errors at component boundaries explicit and test them independently.

## Threading model

`WebSocketAppImpl.start()` starts a daemon thread with its own `asyncio` event loop. `RESTApp.start()` starts Flask in a separate thread.

The component providers registered with `ServiceRegistry.register()` are singletons, while registered REST views and WebSocket adapters are factories. Developers adding mutable state to singleton components must therefore consider concurrent access from HTTP and WebSocket handling.
