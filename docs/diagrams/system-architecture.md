# System architecture

This diagram shows the principal ELEA subsystems and the main control/data flows between them.

```mermaid
flowchart TB
    USER[User / API client]

    subgraph ELEA[ELEA modular application]
        REST[Flask Web + REST application]
        REG[ServiceRegistry]
        WM[Workflow Manager]
        WS[WebSocket application]
        ING[Ingestion]
        MAP[Triplification / PyRML]
        STORE[Store Manager]
    end

    subgraph SEM[Semantic persistence]
        GW[(GraphDB|Virtuoso|Etc.<br/>workflows repository)]
        GD[(GGraphDB|Virtuoso|Etc.<br/>data repository)]
    end

    AF[Apache Airflow]
    EXT[External datasets / RML mappings]

    USER -->|HTML / HTTP| REST
    REST --> WM

    REG -. registers .-> REST
    REG -. registers .-> WM
    REG -. registers .-> WS
    REG -. registers .-> ING
    REG -. registers .-> MAP
    REG -. registers .-> STORE

    WM <-->|SPARQL / RDF| GW
    WM -->|Airflow REST API| AF

    AF -->|JSON over WebSocket| WS
    WS --> ING
    WS --> MAP
    WS --> STORE

    ING <-->|download| EXT
    MAP <-->|RML| EXT
    STORE -->|RDF upload| GD
```

## Reading the diagram

The **control plane** starts with the Web/REST application and the Workflow Manager. Workflow definitions and configurations are persisted semantically in GraphDB and converted into an Airflow execution payload.

The **execution plane** starts when Airflow tasks invoke concrete ELEA component endpoints over WebSockets. Outputs from one activity are propagated by Airflow and become input to the next activity.

The Service Registry assembles the modular application at startup. It is responsible for dependency resolution as well as REST and WebSocket registration; it does not itself execute workflow activities.

See also:

- [Python component architecture](component-architecture.md)
- [Workflow execution sequence](execution-sequence.md)
- [Developer architecture](../developer/architecture.md)
