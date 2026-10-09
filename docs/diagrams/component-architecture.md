# Python component architecture

This view focuses on the current modular Python implementation under `web/src/`.

```mermaid
flowchart TB
    MAIN[main.py]
    REG[ServiceRegistry<br/>api/api.py]
    CONTRACTS[Shared interfaces and models<br/>Component · WorkflowManager · Mapper · Ingestion<br/>TripleStoreManager · WebApp · WebSocketApp]

    subgraph WEB[web package]
        RESTAPP[RESTApp]
        WSAPP[WebSocketAppImpl]
    end

    subgraph WM[workflow_manager package]
        WMREST[REST views]
        WMCORE[WorkflowManagerImpl]
        CONV[WorkflowConfigurationJSONConverter]
    end

    subgraph ING[ingestion package]
        INGREST[REST view]
        INGWS[WebSocket adapter]
        INGCORE[SimpleIngestion]
    end

    subgraph MAP[triplifier package]
        MAPREST[REST view]
        MAPWS[WebSocket adapter]
        MAPCORE[PYRMLMapper]
    end

    subgraph STORE[store_manager package]
        STOREWS[WebSocket adapter]
        STORECORE[GraphDBManager]
    end

    MAIN -->|imports packages| REG
    CONTRACTS --> REG

    REG --> RESTAPP
    REG --> WSAPP
    REG --> WMCORE
    REG --> INGCORE
    REG --> MAPCORE
    REG --> STORECORE

    RESTAPP --> WMREST
    RESTAPP --> INGREST
    RESTAPP --> MAPREST

    WSAPP --> INGWS
    WSAPP --> MAPWS
    WSAPP --> STOREWS

    WMREST --> WMCORE
    WMCORE --> CONV
    WMCORE --> STORECORE

    INGREST --> INGCORE
    INGWS --> INGCORE
    MAPREST --> MAPCORE
    MAPWS --> MAPCORE
    STOREWS --> STORECORE
```

## Startup dependency order

`main.py` imports the service packages in this order:

```text
web → store_manager → workflow_manager → triplifier → ingestion
```

Importing the modules activates registration decorators. After registration, `main.py` resolves `WebSocketApp` and `WebApp` from the registry and starts the two application surfaces.

## Architectural rule

Component implementations should depend on shared interfaces rather than reaching into another component's internal implementation. REST and WebSocket adapters form transport boundaries around the domain/service components.

See [Service registry](../developer/service-registry.md) and [Python architecture](../developer/architecture.md).
