# Airflow integration

Apache Airflow executes the semantic workflow structure defined in ELEA. The integration has two complementary sides:

1. **DAG discovery/construction** in `dags/dagfactoryV2.py`;
2. **DAG triggering/configuration** in `WorkflowManagerImpl.execute_workflow()`.

## DAG discovery

The repository mounts:

```text
./dags → /opt/airflow/dags
```

into the Airflow containers. Airflow therefore imports `dags/dagfactoryV2.py` during DAG discovery.

At import time, the module retrieves the workflow catalogue as Turtle from ELEA's `/workflows` endpoint, parses it into an `rdflib.Graph`, and passes the graph to `DAGFactory.create()`.

The DAG-side catalogue URL and credentials are supplied through environment variables: `ELEA_WORKFLOWS_URL`, `ELEA_API_USERNAME`, and `ELEA_API_PASSWORD`. Docker Compose passes them to all Airflow services. No ELEA username/password is embedded in the DAG source.

If the catalogue is temporarily unavailable or authentication has not yet been configured, DAG discovery logs the failure and returns an empty graph rather than making the entire Airflow DAG bag fail to load. Subsequent scheduler scans can discover the workflows once ELEA becomes reachable.

## Semantic DAG construction

`DAGFactory.create(graph)` locates every RDF resource of type:

```text
flow:Plan
```

and uses its `dct:identifier` as the Airflow DAG ID.

It obtains the first activity through:

```text
flow:hasFirstActivity
```

and recursively follows:

```text
flow:hasNextActivity
```

Each activity with a `flow:hasBoundService` becomes a `WHOWOperator` task.

```mermaid
flowchart LR
    PLAN[flow:Plan] -->|hasFirstActivity| A1[flow:Activity]
    A1 -->|hasBoundService| S1[flow:ingestion]
    A1 -->|hasNextActivity| A2[flow:Activity]
    A2 -->|hasBoundService| S2[flow:mapping]
    A2 -->|hasNextActivity| A3[flow:Activity]
    A3 -->|hasBoundService| S3[flow:storage]
```

The task dependencies created in Airflow reproduce this semantic sequence.

## `WHOWOperator`

`WHOWOperator` stores the semantic service URI associated with one activity.

During `execute(context)` it:

1. pulls upstream XCom data;
2. reads `dag_run.conf["bound_services"]`;
3. looks up the configuration for its semantic service URI;
4. merges activity-specific configuration with upstream data;
5. opens a WebSocket connection to the configured endpoint;
6. sends the merged JSON message;
7. waits for the component response;
8. returns the response `content` if `status == "success"`.

The returned value becomes the task's XCom value and can be merged into the next activity's message.

## Bound-service configuration

The workflow manager converts RDF configuration into a structure such as:

```json
{
  "bound_services": {
    "https://w3id.org/whow/onto/flow/ingestion": {
      "endpoint": "ws://web:8765/ingestion",
      "data": {
        "title": "Example",
        "distributions": []
      }
    },
    "https://w3id.org/whow/onto/flow/mapping": {
      "endpoint": "ws://web:8765/mapping",
      "data": {
        "graphs": []
      }
    }
  }
}
```

The important separation is:

```text
RDF workflow         determines task order and semantic service identity
RDF configuration    determines endpoint and per-service data
Airflow XCom          propagates output produced at runtime
```

## Triggering a workflow

`WorkflowManagerImpl.execute_workflow()` calls:

```text
POST {airflow.endpoint}/api/v1/dags/{dag_id}/dagRuns
```

with:

```json
{
  "conf": {
    "bound_services": { ... }
  }
}
```

The configured Airflow credentials are supplied with HTTP Basic Authentication.

After triggering, the workflow manager performs:

```text
GET {airflow.endpoint}/api/v1/dags/{dag_id}/dagRuns?order_by=-start_date
```

and returns the state of the most recent run.

## Component communication

`communicate_with()` uses the `websockets` package. One connection currently corresponds to one activity invocation:

```text
connect
  ↓
send one JSON message
  ↓
receive one JSON response
  ↓
close
```

The WebSocket server disables ping timeouts for these workflow calls.

## Operational considerations

- Airflow DAGs are paused when created (`is_paused_upon_creation=True`).
- The current DAG factory uses `schedule_interval=None`; execution is externally triggered.
- `retries` is `0` in the current DAG factory defaults.
- A component must return JSON with `status` and `content` for `WHOWOperator` to propagate data.
- A bound service missing from `dag_run.conf` results in no output for that task.
- If neither upstream data nor activity configuration exists, the operator returns `None` without contacting the service.

## Testing boundary

`tests/integration/test_workflow_execution.py` validates the workflow-manager side of the integration without requiring a real Airflow deployment. A future end-to-end suite can additionally run a minimal Airflow DAG against the ELEA WebSocket server.
