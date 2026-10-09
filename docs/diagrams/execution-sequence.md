# Workflow execution sequence

This sequence shows the typical current ELEA execution path for an ingestion → triplification → storage workflow.

```mermaid
sequenceDiagram
    actor User
    participant Web as ELEA Web / Workflow Manager
    participant WG as GraphDB workflows
    participant AF as Airflow REST / DAG
    participant ING as WebSocket /ingestion
    participant MAP as WebSocket /mapping
    participant STORE as WebSocket /triplestore
    participant DG as GraphDB data

    User->>Web: Run workflow configuration
    Web->>WG: Retrieve workflow + configuration RDF
    WG-->>Web: RDF graphs
    Web->>Web: Convert configuration to bound_services JSON
    Web->>AF: POST DAG run with dag_run.conf
    AF-->>Web: DAG run created

    AF->>ING: JSON ingestion configuration
    ING-->>AF: success + DataCollection
    Note over AF: DataCollection stored in XCom

    AF->>MAP: previous XCom + graph/RML configuration
    MAP-->>AF: success + generated graph references
    Note over AF: Mapping output stored in XCom

    AF->>STORE: previous XCom + storage configuration
    STORE->>DG: Upload RDF graph(s)
    DG-->>STORE: HTTP success
    STORE-->>AF: success response

    Web-->>User: Redirect to browser-facing Airflow DAG page
```

## Data propagation

The DAG operator sends one JSON request over WebSocket and waits for one JSON response. On success, the response `content` becomes XCom output and is passed to the following activity.

The semantic workflow determines activity order and service identity; the workflow configuration supplies concrete service endpoints and settings used for that execution.

See [Airflow integration](../developer/airflow-integration.md) and the [WebSocket API](../websocket-api.md).
