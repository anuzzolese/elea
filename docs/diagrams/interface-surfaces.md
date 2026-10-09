# ELEA interface surfaces

ELEA exposes several distinct interfaces. This diagram shows which consumer uses each surface and which documentation contract describes it.

```mermaid
flowchart TB
    USER[Human user]
    CLIENT[HTTP API client]
    AIRFLOW[Airflow WHOWOperator]
    SEMDEV[Semantic client / developer]

    UI[HTML Web UI<br/>Flask templates]
    REST[REST API<br/>HTTP]
    WS[Component API<br/>WebSocket]
    CORE[ELEA workflow and component services]
    RDF[RDF / SPARQL persistence]

    OPENAPI[OpenAPI 3.1<br/>/openapi.json + /docs]
    ASYNCAPI[AsyncAPI 3.0<br/>/asyncapi.json]
    SEMDOC[Semantic model documentation]

    USER --> UI
    CLIENT --> REST
    AIRFLOW --> WS
    SEMDEV --> RDF

    UI --> CORE
    REST --> CORE
    WS --> CORE
    CORE --> RDF

    REST -. described by .-> OPENAPI
    WS -. described by .-> ASYNCAPI
    RDF -. described by .-> SEMDOC
```

## Interface responsibilities

- **HTML Web UI** is the task-oriented interface for end users. It is documented by the [User manual](../user-manual/index.md).
- **REST API** exposes machine-facing HTTP operations and is documented through [OpenAPI](../openapi.md) and the [REST API guide](../rest-api.md).
- **WebSocket API** is the execution interface used by Airflow tasks and is documented through [AsyncAPI](../asyncapi.md) and the [WebSocket API guide](../websocket-api.md).
- **RDF/SPARQL** is the semantic persistence and interoperability layer and is documented by the [Semantic model](../developer/semantic-model.md).

The four surfaces should not be conflated: browser routes do not automatically constitute public REST operations, and semantic service identifiers are not equivalent to network endpoints.
