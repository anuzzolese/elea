# Workflow manager

The workflow manager is the semantic and orchestration core of ELEA. Its implementation is mainly in:

```text
web/src/workflow_manager/core.py
web/src/workflow_manager/rest.py
```

`WorkflowManagerImpl` depends on `TripleStoreManager` and on the Airflow REST API configured for the application.

## Responsibilities

The module is responsible for:

- representing workflow definitions as Python objects;
- serializing workflow definitions to RDF;
- parsing workflow-configuration forms;
- serializing workflow configurations to RDF;
- reconstructing workflow configurations from RDF;
- querying workflows/configurations from GraphDB;
- converting RDF configurations to the JSON payload used by Airflow;
- triggering Airflow DAG runs;
- rendering workflow/configuration pages and exposing selected machine-facing operations.

## Workflow model

### `Activity`

```python
@dataclass
class Activity:
    activity_name: str
    service: str
    activity_description: str | None
```

`service` is expected to contain the URI of the semantic service bound to the activity.

### `Workflow`

The `Workflow` dataclass contains identifiers and descriptive/execution metadata, plus activities and configurations.

Important fields include:

- `workflow_id`;
- `name`;
- `description`;
- `base_uri`;
- `dag_id`;
- `schedule`;
- `retries`;
- `activities`;
- `configurations`.

`Workflow.as_graph()` serializes the workflow as RDF. It creates a `flow:Plan`, one `flow:Activity` per non-empty activity, service bindings, and explicit sequencing triples.

Conceptually:

```text
flow:Plan
   │
   ├── flow:hasFirstActivity ──► Activity 1
   │                              │
   │                              ├── flow:hasBoundService ─► Service
   │                              └── flow:hasNextActivity
   │                                           │
   │                                           ▼
   └── flow:hasLastActivity ───► Activity N
```

Workflow identifiers and labels use Dublin Core Terms and RDFS. `slugify()` is used when constructing URI path fragments.

## Workflow configuration model

`WorkflowConfiguration` contains optional configuration sections for:

- ingestion;
- preprocessing;
- triplification;
- metadating;
- validation;
- storing.

Helper dataclasses include:

- `Distribution`;
- `GraphMapping`;
- `MetadatingConfig`.

### Form → Python

`WorkflowConfiguration.from_form()` reads the HTML form and builds the Python model. Repeated form fields are normalized through helper builders for distributions, graph mappings, and metadating configurations.

The method accumulates validation messages internally while constructing the model. Callers should not assume that the current implementation raises validation exceptions for every invalid form; server-side validation can be strengthened independently of RDF generation.

### Python → RDF

`WorkflowConfiguration.as_rdf()` produces a graph rooted at:

```text
https://example.org/resource/workflow/{workflow_id}/config/{config_id}
```

The root is a `flow:WorkflowConfiguration`. Activity-specific configuration nodes are `flow:ActivityConfiguration` resources connected with `flow:hasPart`.

Settings are represented through `flow:Setting` resources using:

```text
flow:hasSetting
flow:hasParameter
flow:hasValue
```

Workflow configurations are stored as **named graphs**, using the configuration URI as the graph/context identifier. This allows configuration deletion to map directly to GraphDB named-graph deletion.

### RDF → Python

`WorkflowConfigurationBuilder.from_graph()` reconstructs a `WorkflowConfiguration` from an RDF graph. It identifies activity-configuration resources by their URI conventions and reads nested `flow:Setting` structures.

This path is used when displaying or editing an existing configuration in the Web UI.

## RDF configuration → Airflow JSON

`WorkflowConfigurationJSONConverter` translates a semantic configuration graph into the execution structure expected by the Airflow DAG.

Output shape:

```json
{
  "bound_services": {
    "https://w3id.org/whow/onto/flow/ingestion": {
      "endpoint": "ws://.../ingestion",
      "data": {}
    },
    "https://w3id.org/whow/onto/flow/mapping": {
      "endpoint": "ws://.../mapping",
      "data": {}
    }
  }
}
```

The converter currently handles these semantic service keys:

- `flow:ingestion`;
- `flow:preprocessing` when configured;
- `flow:mapping` for the triplification section;
- metadating when configured;
- validation when configured;
- storing/storage when configured.

For ingestion, the payload contains dataset title/description and distribution descriptors. Distribution identifiers can also be propagated to preprocessing. For mapping, each configured graph contains an ID and one or more RML descriptor URIs.

This converter is a critical compatibility boundary: Airflow does not interpret the full configuration RDF itself; it consumes this normalized JSON structure.

## `WorkflowManagerImpl`

The implementation is registered as the singleton provider for `WorkflowManager`.

### `workflows_dump()`

Executes a SPARQL `CONSTRUCT` query and returns an RDF graph containing workflow structure and bound services. This representation is used by the workflow catalogue endpoint when an RDF response is requested and by the Airflow DAG factory when it retrieves workflows.

### `workflows()`

Executes a SPARQL `SELECT` query and converts results into dictionaries suitable for the HTML workflow list.

### `get_workflow()` / `workflow_configurations()` / `workflow_activities()`

Retrieve workflow metadata, configurations, and activity/service bindings from GraphDB.

### `get_workflow_configuration()`

Builds a configuration subgraph using a SPARQL `CONSTRUCT` query that traverses `flow:hasPart*` and `flow:hasSetting*`.

### `execute_workflow()`

Execution proceeds as follows:

1. construct the configuration URI;
2. retrieve the RDF configuration graph;
3. convert it with `WorkflowConfigurationJSONConverter`;
4. normalize the workflow ID into the Airflow DAG ID;
5. POST a new DAG run using the Airflow REST API;
6. query recent DAG runs;
7. return the most recent state, or `no status` if none is available.

HTTP calls use Basic Authentication, a 30-second timeout, and `raise_for_status()`.

## REST/browser layer

`workflow_manager/rest.py` defines the workflow pages and operations. The principal routes include:

- workflow catalogue;
- workflow creation;
- workflow detail;
- configuration creation;
- configuration detail/editing;
- configuration deletion;
- workflow execution.

The machine-facing deletion operation is included in OpenAPI:

```text
DELETE /workflow/{workflow_id}/configuration/{configuration_id}
```

Configuration deletion delegates to:

```python
TripleStoreManager.delete_graph(config_uri)
```

## Authentication

Routes that require authentication use `login_required` from `api/api.py`. It accepts either an authenticated Flask session or HTTP Basic Authentication.

The authentication backend is MySQL-based. New and reset passwords are stored with Werkzeug's `scrypt` password hashing. Legacy 32-character MD5 hashes are accepted only as a migration path: after a successful legacy login, the stored hash is transparently replaced with a modern hash.

Administrators can create accounts or reset passwords with `web/src/manage_users.py`; Docker users normally invoke it with `docker compose exec web python manage_users.py ...`.

## Tests

Relevant tests include:

```text
tests/unit/test_workflow_rdf.py
tests/unit/test_workflow_configuration.py
tests/integration/test_workflow_execution.py
```

The integration test exercises the important boundary:

```text
RDF configuration
    ↓
WorkflowConfigurationJSONConverter
    ↓
Airflow dag_run.conf
    ↓
Airflow HTTP request
```
