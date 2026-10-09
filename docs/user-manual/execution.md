# Executing workflows

ELEA executes a saved workflow configuration by translating its semantic settings into the configuration expected by the corresponding Apache Airflow DAG.

## Before running

Check that:

- the configuration contains all required endpoint values;
- source-data URLs are reachable from the ingestion service;
- RML mapping URLs are reachable from the triplifier;
- any external preprocessing, metadating, or validation services are running;
- the Airflow stack is running;
- the workflow DAG is available to Airflow.

For the built-in Docker Compose services, the usual execution endpoints are:

```text
Ingestion:      ws://web:8765/ingestion
Triplification: ws://web:8765/mapping
Storage:        ws://web:8765/triplestore
```

## Run a configuration

1. Open the workflow.
2. Open the configuration you want to execute.
3. Select **Run configuration** or **Run**.
4. ELEA creates an Airflow DAG run using the configuration.
5. The browser redirects to the corresponding Airflow DAG grid.

In the default Docker Compose deployment the browser-facing Airflow URL is:

```text
http://localhost:8081
```

If Airflow asks you to sign in, use the Airflow administrator credentials configured in the deployment `.env` file (`AIRFLOW_ADMIN_USERNAME` / `AIRFLOW_ADMIN_PASSWORD`). The repository no longer supplies a default Airflow password.

## What ELEA sends to Airflow

ELEA converts the RDF configuration into a `bound_services` structure. Each workflow activity obtains the endpoint and settings associated with its semantic bound service.

At runtime the data typically flows as follows:

```mermaid
sequenceDiagram
    participant A as Airflow
    participant I as Ingestion
    participant M as Mapping
    participant S as Triplestore

    A->>I: ingestion settings
    I-->>A: DataCollection
    A->>M: DataCollection + RML graph settings
    M-->>A: generated graph references
    A->>S: graph references
    S-->>A: storage status
```

The response `content` from one activity is propagated through Airflow XCom to the following activity.

## Inspect an Airflow run

On the Airflow DAG grid, inspect the state of each task.

Typical task states include:

- **success** — the component returned successfully;
- **failed** — the operator or component raised an error;
- **running** — the task is currently active;
- **queued/scheduled** — Airflow has not started the task yet.

Select a task instance to inspect its Airflow logs. Those logs are the first place to look when a WebSocket endpoint cannot be reached, a dataset cannot be downloaded, or PyRML fails to process a mapping.

## Successful execution

For the standard ingestion → mapping → storage pipeline, a successful run means:

1. source distributions were downloaded by ingestion;
2. the ingestion result was exposed as a `DataCollection`;
3. the mapping service downloaded the configured RML descriptors;
4. PyRML generated RDF graph files;
5. graph references were passed to the storage service;
6. the graphs were loaded through the configured GraphDB manager.

See [Outputs and supporting services](outputs-and-services.md) for where these resources can be inspected.

## Re-running

A saved configuration can be executed more than once. Re-running uses the current resources available at the configured source and mapping URLs, so reproducibility depends on those external resources remaining stable. For research workflows, prefer versioned/persistent URLs where possible.
