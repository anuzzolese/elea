# WebSocket component API

ELEA uses WebSockets as the execution interface between Airflow tasks and modular workflow components. The WebSocket API is separate from the HTTP/REST API: REST is used for management and resource retrieval, while WebSockets are used to execute workflow activities and pass activity output to the next task.

The machine-readable contract is published as **AsyncAPI 3.0**:

- live JSON: `GET /asyncapi.json` on the ELEA REST server;
- static JSON: [`asyncapi.json`](asyncapi.json);
- static YAML: [`asyncapi.yaml`](asyncapi.yaml).

The source of truth is the `asyncapi=` metadata attached to each `@service_registry.register_web_socket(...)` declaration.

The schemas describe and test the public contract; they are **not currently used as automatic runtime JSON validators**. Component implementations still parse their input directly.

## Runtime model

A workflow activity follows a simple request/response pattern:

```text
Airflow WHOWOperator
       |
       | WebSocket JSON request
       v
ELEA WebSocket component
       |
       | JSON response
       v
Airflow XCom
       |
       v
next workflow activity
```

For each activity, `WHOWOperator`:

1. resolves the endpoint from the workflow configuration's `bound_services` map;
2. merges static activity configuration with the previous task's XCom output when both exist;
3. opens a WebSocket connection;
4. sends exactly one JSON message;
5. waits for exactly one JSON response;
6. closes the connection;
7. if `status == "success"`, returns `content` to XCom for the next task.

The current protocol is therefore **one request and one response per WebSocket connection**. It is not a long-lived event stream.

## Server

The default development server is:

```text
ws://localhost:8765
```

The advertised server in generated AsyncAPI files can be changed with:

```bash
export ELEA_ASYNCAPI_SERVER_HOST=elea.example.org:8765
export ELEA_ASYNCAPI_SERVER_PROTOCOL=wss
```

These variables affect the generated/documented endpoint. Runtime WebSocket binding continues to use the component configuration in `web/src/web/conf/props_ws.json` and its `ELEA_*` overrides.

## Common response envelope

The three current workflow services respond with a JSON object containing:

```json
{
  "status": "success",
  "content": {}
}
```

`content` is activity-specific and is the value propagated through Airflow XCom.

The triplestore component can also return:

```json
{
  "status": "failure",
  "content": {}
}
```

The ingestion component contains an error envelope for application-level acquisition failures. The mapping component currently propagates Python exceptions instead of converting them to a structured error response; in that case the WebSocket exchange fails rather than returning a normal `status` envelope.

## Ingestion channel

**Endpoint**

```text
ws://<host>:8765/ingestion
```

**Purpose**

Acquire one or more dataset distributions, persist local copies, update the DCAT catalogue, and return a `DataCollection` that downstream components can consume.

### Request

```json
{
  "title": "Example dataset",
  "description": "Input data for the workflow",
  "distributions": [
    {
      "id": "source-1",
      "mimetype": "text/csv",
      "accessURL": "https://example.org/data.csv"
    }
  ],
  "store": true
}
```

Fields:

| Field | Required | Meaning |
|---|---:|---|
| `title` | yes | Title used in the generated DCAT catalogue. |
| `description` | yes | Description used in the generated DCAT catalogue. |
| `distributions` | yes | Remote distributions to acquire. |
| `distributions[].id` | yes | Logical identifier propagated to later workflow activities. |
| `distributions[].mimetype` | yes | Media type of the remote resource. |
| `distributions[].accessURL` | yes | URL from which the resource is downloaded. |
| `store` | yes | Reserved workflow flag. The current implementation materializes the distributions locally. |

### Successful response

```json
{
  "status": "success",
  "content": {
    "data": [
      {
        "id": "source-1",
        "filename": "source.csv",
        "uri": "http://localhost:8080/ingestion/source.csv"
      }
    ]
  }
}
```

The `content` object is a serialized `DataCollection`. Each `DataSource` contains:

- `id`: the logical input identifier;
- `filename`: local resource name;
- `uri`: HTTP URI from which the ingested local copy can be retrieved.

This object is normally passed directly to the mapping activity.

## Mapping / triplification channel

**Endpoint**

```text
ws://<host>:8765/mapping
```

**Purpose**

Apply RML mappings to the ingested `DataCollection` with PyRML and return references to the generated RDF graphs.

### Request

```json
{
  "data": [
    {
      "id": "source-1",
      "filename": "source.csv",
      "uri": "http://localhost:8080/ingestion/source.csv"
    }
  ],
  "graphs": [
    {
      "id": "knowledge-graph",
      "rmls": [
        {
          "uri": "https://example.org/mapping.ttl"
        }
      ]
    }
  ]
}
```

`data` normally comes from the preceding ingestion activity. `graphs` comes from the static workflow configuration and describes which graph(s) should be generated and which RML document(s) should be used.

### Successful response

```json
{
  "status": "success",
  "content": {
    "graphs": [
      {
        "id": "knowledge-graph",
        "uri": "http://localhost:8080/mapper/knowledge-graph.nt"
      }
    ]
  }
}
```

The resulting `content` is suitable as input to the triplestore activity.

## Triplestore channel

**Endpoint**

```text
ws://<host>:8765/triplestore
```

**Purpose**

Persist generated RDF graphs, and optionally metadata graphs, through the configured `TripleStoreManager`.

### Request with generated graphs

```json
{
  "graphs": [
    {
      "id": "knowledge-graph",
      "uri": "http://localhost:8080/mapper/knowledge-graph.nt"
    }
  ]
}
```

The current storage implementation downloads each URI as N-Triples and uploads the RDF graph to the GraphDB `data` repository.

A storage request may alternatively or additionally contain a `metadata` array of graph references.

### Response

```json
{
  "status": "success",
  "content": {
    "graphs": [
      {
        "id": "knowledge-graph",
        "uri": "http://localhost:8080/mapper/knowledge-graph.nt"
      }
    ]
  }
}
```

The `content` field currently echoes the received request payload.

## End-to-end message propagation

A typical three-step workflow exchanges data as follows:

```text
workflow configuration
        |
        v
/ingestion
  request: dataset distributions
  response.content: DataCollection
        |
        | XCom + mapping configuration
        v
/mapping
  request: DataCollection + RML graph configuration
  response.content: generated graph references
        |
        | XCom
        v
/triplestore
  request: generated graph references
  response: storage outcome
```

The important implementation rule is that `WHOWOperator` merges the previous activity's `content` with the current activity's static `data` configuration. New components should therefore use JSON objects whose keys do not unintentionally collide unless overriding previous output is intended.

## Trying a WebSocket operation manually

A generic WebSocket client can be used. For example, with `websocat`:

```bash
websocat ws://localhost:8765/ingestion
```

Then send one JSON request matching the ingestion schema. The server returns one response and the exchange completes.

For automated workflow execution, clients normally do not invoke these channels manually: Airflow's `WHOWOperator` performs the communication.

## Error handling and current limitations

The current WebSocket protocol has deliberately small semantics:

- one request / one response per connection;
- JSON messages only;
- no WebSocket-level authentication is currently defined;
- no correlation identifier is required because a connection handles a single request;
- mapping exceptions currently terminate the exchange instead of returning a structured error envelope;
- there is no protocol-level retry or idempotency key; retry behaviour belongs to workflow/Airflow execution;
- preprocessing, metadating, and validation may appear in the semantic workflow model, but this repository currently registers AsyncAPI contracts only for the concrete WebSocket implementations present: ingestion, mapping, and triplestore.

These constraints are reflected in the generated AsyncAPI contract rather than hidden from API consumers.

## Related documentation

- [AsyncAPI implementation and annotations](asyncapi.md)
- [Generated AsyncAPI YAML](asyncapi.yaml)
- [REST API guide](rest-api.md)
- [Airflow integration](developer/airflow-integration.md)
- [Service registry](developer/service-registry.md)
- [Ingestion implementation](developer/ingestion.md)
- [Triplification implementation](developer/triplification.md)
- [Store manager implementation](developer/store-manager.md)
