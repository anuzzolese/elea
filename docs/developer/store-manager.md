# Store manager

The store manager encapsulates communication with GraphDB and provides the RDF persistence boundary used by the workflow manager and workflow execution pipeline.

Source files:

```text
web/src/store_manager/core.py
web/src/store_manager/ws.py
web/src/store_manager/conf/props.json
```

## Interface

`TripleStoreManager`, defined in `api/api.py`, requires:

```python
execute_query(sparql_query, _format=JSON)
upload_graph_to_graphdb(graph, context_graph=None)
delete_graph(context_graph, repository=None)
```

The current implementation is `GraphDBManager`.

## Configuration

| Property | Purpose |
|---|---|
| `store.url` | GraphDB server base URL |
| `store.repository` | Default repository, currently `workflows` |
| `graph.folder` | Local temporary/generated graph directory |

In Docker Compose, `store.url` is overridden with:

```text
ELEA_STORE_URL=http://graphdb:7200
```

ELEA uses two GraphDB repositories:

- `workflows` — semantic workflow definitions/configurations;
- `data` — generated RDF data.

## SPARQL querying

`execute_query()` sends a query to:

```text
{store.url}/repositories/{store.repository}
```

using `SPARQLWrapper`. The caller controls the return format; JSON is the default and Turtle is used for `CONSTRUCT` queries that are parsed into `rdflib.Graph` objects.

## RDF upload

`upload_graph_to_graphdb()` uses the RDF4J statements endpoint:

```text
POST /repositories/{repository}/statements
```

The RDF graph is serialized as Turtle.

If `context_graph` is supplied, the request includes:

```text
context=<graph-iri>
```

This is how ELEA stores workflow configurations as named graphs.

If no repository is explicitly provided, the configured default repository is used.

## Named-graph deletion

`delete_graph()` uses:

```text
DELETE /repositories/{repository}/statements?context=<graph-iri>
```

Workflow-configuration deletion relies on this operation: the configuration URI is also its GraphDB named-graph context.

## Workflow-specific queries

`GraphDBManager` also contains convenience methods for the current workflow model, including:

- `query_graphdb_workflow()`;
- `query_graphdb_workflow_activities()`;
- `get_workflow_configuration()`;
- `delete_configuration()` as a compatibility wrapper around `delete_graph()`.

The canonical workflow-management logic is nevertheless concentrated in `WorkflowManagerImpl`, which uses the generic store-manager interface for most operations.

## Workflow storage adapter

`GraphDBManager.do_job()` processes workflow-execution output.

When input contains:

```json
{
  "graphs": [
    {
      "id": "graph-1",
      "uri": "http://.../graph-1.nt"
    }
  ]
}
```

it:

1. dereferences each N-Triples URI into an `rdflib.Graph`;
2. uploads the graph to the `data` repository.

The method also contains a metadata-processing branch for inputs containing `metadata`.

## WebSocket interface

Registered path:

```text
/triplestore
```

`TriplestoreWebSocket` parses the incoming JSON and delegates to:

```python
self.triplestore_mgr.do_job(_input)
```

It returns:

```json
{
  "status": "success",
  "content": { ...original input... }
}
```

when storage succeeds, or a failure status otherwise.

This pass-through response is useful in a chained Airflow workflow because subsequent activities can continue to see the graph descriptors that were stored.

## GraphDB initialization

The Docker deployment initializes the `workflows` and `data` repositories from source-controlled repository configurations under:

```text
graphdb/repositories/
```

Runtime GraphDB state is deliberately not committed to Git.

## Error handling

RDF upload and deletion use `requests` with a 30-second timeout and `raise_for_status()`. SPARQL errors are propagated from `SPARQLWrapper`.

## Tests

Relevant tests are:

```text
tests/unit/test_store_manager.py
tests/integration/test_graphdb_http_contract.py
```

The integration test uses a local HTTP test server to validate the RDF4J request contract without requiring a running GraphDB instance.
