# Service registry

`ServiceRegistry`, defined in `web/src/api/api.py`, is the central assembly mechanism of the modular ELEA application. It combines dependency injection, service discovery, REST-route registration, WebSocket registration, and OpenAPI generation.

## Registry contents

Internally the registry maintains:

```text
_services     component-interface providers
_views        MethodView providers
_routes       RouteDefinition objects
_websockets   WebSocket adapter providers
```

It also owns a `dependency_injector.containers.DynamicContainer`.

## Registering a component

A component implementation is registered with:

```python
@service_registry.register(
    configuration=ComponentConfiguration,
    conf_path="./store_manager/conf/props.json",
)
class GraphDBManager(TripleStoreManager):
    ...
```

The decorator determines the service name from the single `Component` interface directly inherited by the implementation. For `GraphDBManager`, that interface is `TripleStoreManager`, so the provider is stored under that name.

The registry creates:

1. a configuration factory;
2. a singleton provider for the implementation;
3. a container attribute matching the interface name.

Dependencies can be injected by provider:

```python
@service_registry.register(
    configuration=ComponentConfiguration,
    conf_path="./workflow_manager/conf/props.json",
    store_mgr=service_registry.get_provider(TripleStoreManager),
)
class WorkflowManagerImpl(WorkflowManager):
    ...
```

This keeps `WorkflowManagerImpl` dependent on the interface, not on `GraphDBManager` directly.

## Resolving services

Use:

```python
service_registry.get(TripleStoreManager)
```

to obtain the singleton instance, or:

```python
service_registry.get_provider(TripleStoreManager)
```

to pass the dependency-injection provider to another registered object.

`get_services()` returns a copy of the registered service-provider mapping.

## Registering REST views

REST and browser routes use `register_view()`:

```python
@service_registry.register_view(
    rule="/ingestion/<dataset_id>",
    endpoint="ingestion_get",
    methods=["GET"],
    blueprint_name="ingestion",
    ingestion=service_registry.get_provider(Ingestion),
)
class IngestionView(MethodView):
    ...
```

Dependencies supplied as keyword arguments are injected into the view constructor.

The registry does not register the route with Flask immediately. Instead it stores a `RouteDefinition`. `RESTApp` later converts all route definitions into Flask routes after all components have been imported.

### `RouteDefinition`

The dataclass stores:

- `rule`;
- `endpoint`;
- `methods`;
- `blueprint_name`;
- `import_name`;
- `template_folder`;
- `static_folder`;
- per-method OpenAPI metadata.

## OpenAPI metadata

Machine-facing HTTP operations can attach `OpenAPIOperation` objects:

```python
openapi={
    "GET": OpenAPIOperation(
        summary="Retrieve an ingested dataset",
        tags=("Ingestion",),
        responses={...},
    )
}
```

Only routes that carry OpenAPI metadata are included in the generated contract. This intentionally keeps browser-only HTML/form routes out of the API specification.

`ServiceRegistry.openapi_document()` delegates to `api/openapi.py` and produces an OpenAPI 3.1 document.

The live application exposes it at:

```text
/openapi.json
```

and exposes Swagger UI at:

```text
/docs
```

## Registering WebSocket handlers

Workflow-executable endpoints use:

```python
@service_registry.register_web_socket(
    path="mapping",
    asyncapi=AsyncAPIWebSocket(...),
    mapper=service_registry.get_provider(Mapper),
)
class MapperWebSocket(WebSocketComponent):
    ...
```

The registered key does not include a leading slash. At request time, `WebSocketAppImpl` obtains the request path (for example `/mapping`) and resolves the provider through:

```python
service_registry.get_websocket(path)
```

The current registered workflow component paths are:

| Path | Adapter | Component |
|---|---|---|
| `/ingestion` | `IngestionWebSocket` | `Ingestion` |
| `/mapping` | `MapperWebSocket` | `Mapper` |
| `/triplestore` | `TriplestoreWebSocket` | `TripleStoreManager` |

## Configuration and environment overrides

`ComponentConfiguration` loads one JSON configuration file. `get_property()` first reads the default and then checks for an environment override.

Example:

```json
{
  "airflow.endpoint": "http://localhost:8081"
}
```

can be overridden with:

```bash
export ELEA_AIRFLOW_ENDPOINT=http://airflow-webserver:8080
```

This mechanism is what allows the same source-level defaults to work on a developer host and inside Docker Compose.

## Design constraints for new services

When extending the registry-based architecture:

- implementation classes should directly inherit exactly one `Component` interface;
- register interface dependencies as providers rather than importing concrete implementations;
- import packages in dependency order in `main.py`;
- keep workflow-execution protocols behind WebSocket adapters;
- attach OpenAPI metadata only to machine-facing REST operations;
- attach AsyncAPI metadata to public workflow-execution WebSocket components;
- add registry/contract tests for new registration behavior.

## Related tests

The registry and OpenAPI behavior are exercised primarily by:

```text
tests/unit/test_service_registry.py
tests/unit/test_openapi.py
tests/unit/test_asyncapi.py
tests/integration/test_asyncapi_contract.py
```


## AsyncAPI metadata for WebSockets

`register_web_socket()` accepts an optional `asyncapi=AsyncAPIWebSocket(...)` argument. The registry stores this metadata alongside the component provider and exposes it through `ServiceRegistry.asyncapi_document()`. This makes the same registry the source of truth for runtime dispatch and the generated AsyncAPI 3.0 contract. See [AsyncAPI annotation and generation](../asyncapi.md).
