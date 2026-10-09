# AsyncAPI annotation and generation

ELEA generates an **AsyncAPI 3.0** description of its workflow-execution WebSocket interface directly from metadata registered with the modular `ServiceRegistry`.

The goal is the same as for ELEA's OpenAPI support: keep the executable registration and the API contract close together so that documentation does not become a separate handwritten source of truth.

## Source of truth

A WebSocket implementation is registered with:

```python
@service_registry.register_web_socket(
    path="example",
    asyncapi=AsyncAPIWebSocket(
        title="Example service",
        request=AsyncAPIMessage(
            name="ExampleRequest",
            title="Example request",
            payload={
                "type": "object",
                "required": ["value"],
                "properties": {
                    "value": {"type": "string"}
                },
            },
        ),
        response=AsyncAPIMessage(
            name="ExampleResponse",
            title="Example response",
            payload={
                "type": "object",
                "required": ["status", "content"],
                "properties": {
                    "status": {"const": "success"},
                    "content": {"type": "object"},
                },
            },
        ),
    ),
    dependency=service_registry.get_provider(SomeInterface),
)
class ExampleWebSocket(WebSocketComponent):
    ...
```

The Python metadata classes are defined in:

```text
web/src/api/asyncapi.py
```

`ServiceRegistry.register_web_socket()` stores the metadata together with the component provider. `ServiceRegistry.asyncapi_document()` converts the registered metadata into the machine-readable contract.

## Generated contract

The application exposes the live document at:

```text
GET /asyncapi.json
```

With the default Docker mapping this is normally:

```text
http://localhost:8080/asyncapi.json
```

Static files are also checked into `docs/`:

```text
docs/asyncapi.json
docs/asyncapi.yaml
```

Regenerate them after changing a WebSocket path or message schema:

```bash
python scripts/generate_asyncapi.py
```

The same development dependencies used for OpenAPI generation are sufficient; YAML output uses PyYAML.

## Version and advertised server

The generated API version is controlled by:

```bash
ELEA_API_VERSION
```

The advertised WebSocket server defaults to:

```text
localhost:8765
```

and can be customized during generation/runtime documentation with:

```bash
ELEA_ASYNCAPI_SERVER_HOST=elea.example.org:8765
ELEA_ASYNCAPI_SERVER_PROTOCOL=wss
```

These variables describe the public endpoint in AsyncAPI. They do not replace the WebSocket application's runtime bind configuration.

## AsyncAPI model used by ELEA

For each registered service, ELEA generates one channel with two message definitions:

```text
channel
├── request
└── response
```

and two operations from the perspective of the **ELEA application**:

```text
receive request
send response
```

For example:

```yaml
channels:
  ingestion:
    address: /ingestion
    messages:
      request:
        $ref: '#/components/messages/IngestionRequest'
      response:
        $ref: '#/components/messages/IngestionResponse'

operations:
  receiveIngestionRequest:
    action: receive
    channel:
      $ref: '#/channels/ingestion'
    messages:
      - $ref: '#/channels/ingestion/messages/request'

  sendIngestionResponse:
    action: send
    channel:
      $ref: '#/channels/ingestion'
    messages:
      - $ref: '#/channels/ingestion/messages/response'
```

This orientation matters: `receive` and `send` are described from ELEA's perspective, not Airflow's.

## Current channels

| Channel | Request | Response | Purpose |
|---|---|---|---|
| `/ingestion` | `IngestionRequest` | `IngestionResponse` | Acquire distributions and produce a `DataCollection`. |
| `/mapping` | `MappingRequest` | `MappingResponse` | Apply RML mappings and produce RDF graph references. |
| `/triplestore` | `TriplestoreRequest` | `TriplestoreResponse` | Persist RDF graph references through the store manager. |

For payload examples and execution semantics, see [WebSocket component API](websocket-api.md).

## Project-level validation

`validate_asyncapi_document()` performs ELEA-specific structural checks whenever the registry produces a document. Among other things, it verifies that:

- the expected AsyncAPI version is used;
- channels and operations are mappings;
- operation actions are `send` or `receive`;
- every operation references a channel;
- every channel has an absolute WebSocket path;
- every channel declares both a request and a response message;
- message references point to known component messages.

These checks are intentionally lightweight. They protect ELEA's generation model and complement, rather than replace, external AsyncAPI tooling.

## Tests

The AsyncAPI layer is covered by:

```text
tests/unit/test_asyncapi.py
tests/integration/test_asyncapi_contract.py
tests/unit/test_websocket_components.py
```

The unit tests validate the metadata generator and concrete WebSocket response envelopes. The integration test loads the modular components and freezes the expected public WebSocket contract.

## Adding a new WebSocket component

When adding a new workflow-executable component:

1. implement a `WebSocketComponent`;
2. register it with `@service_registry.register_web_socket(...)`;
3. add `AsyncAPIWebSocket` metadata;
4. define the request and response payload schemas from the **actual runtime JSON**;
5. give the receive/send operations stable identifiers;
6. add component-level tests for the request/response envelope;
7. update the AsyncAPI integration test if the new channel is part of the supported public contract;
8. regenerate `docs/asyncapi.json` and `docs/asyncapi.yaml`.

Do not document a hypothetical payload that the component does not actually accept or return. In particular, remember that Airflow can merge previous XCom output with static workflow configuration before sending the request.

## OpenAPI vs AsyncAPI

ELEA uses both specifications for different interfaces:

```text
OpenAPI  -> HTTP/REST management and retrieval operations
AsyncAPI -> WebSocket workflow-execution component contracts
```

The RDF/semantic model is documented separately because it represents the declarative workflow and configuration layer rather than a transport protocol.
