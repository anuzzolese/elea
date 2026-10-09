# ELEA OpenAPI support

ELEA generates its HTTP API contract from metadata attached to routes registered through the modular `ServiceRegistry`. OpenAPI metadata therefore lives next to the Python route implementation and is the single source of truth for both the live and static documentation.

For the user/developer view of the HTTP API, including endpoint descriptions and `curl` examples, see [REST API](rest-api.md).

## Live documentation

When the modular REST application is running:

- `GET /openapi.json` returns the live OpenAPI 3.1 document;
- `GET /docs` opens Swagger UI backed by `/openapi.json`.

The API version defaults to `development`. Set `ELEA_API_VERSION` when generating the static contract for a specific release.

## Annotation model

OpenAPI metadata is attached per HTTP method because a single Flask `MethodView` may implement operations with different semantics.

```python
from api.openapi import OpenAPIOperation, OpenAPIParameter, OpenAPIResponse

@service_registry.register_view(
    rule="/resource/<resource_id>",
    endpoint="resource_get",
    methods=["GET"],
    openapi={
        "GET": OpenAPIOperation(
            summary="Retrieve a resource",
            operation_id="getResource",
            parameters=(
                OpenAPIParameter(
                    name="resource_id",
                    location="path",
                    description="Resource identifier.",
                ),
            ),
            responses={
                "200": OpenAPIResponse(description="Resource returned."),
                "404": OpenAPIResponse(description="Resource not found."),
            },
        )
    },
)
class ResourceView(MethodView):
    ...
```

Flask path parameters are converted automatically from forms such as `<resource_id>` or `<int:resource_id>` to OpenAPI `{resource_id}` parameters. Path parameters are automatically marked as required.

If a route has no `openapi` metadata, it is omitted from the generated contract. This is intentional for browser-only HTML/form routes.

## Metadata classes

`web/src/api/openapi.py` defines framework-independent metadata classes:

- `OpenAPIParameter` — path, query, header, or cookie parameters;
- `OpenAPIRequestBody` — request media types and schemas;
- `OpenAPIResponse` — response media types, schemas, and headers;
- `OpenAPIOperation` — summary, description, tags, parameters, responses, security, operation ID, and deprecation state.

The classes generate ordinary OpenAPI dictionaries and do not require ELEA components to depend on a Swagger-specific Flask extension.

## Stable operation IDs

Every published ELEA operation should set a stable `operation_id`. The current contract uses:

```text
listWorkflows
deleteWorkflowConfiguration
getIngestedDataset
getGeneratedGraph
```

Stable operation IDs are important because OpenAPI client generators commonly use them as generated method names.

## Security schemes

The generated document declares two authentication mechanisms:

- `basicAuth` — HTTP Basic authentication using an ELEA user account;
- `sessionCookie` — the Flask `session` cookie established through the web interface.

Operations explicitly select the schemes they support. Unprotected operations omit `security`.

## RDF media types

ELEA does not assume that all API resources are JSON. The workflow catalogue documents RDF representations explicitly, including:

```text
text/turtle
application/rdf+xml
application/ld+json
application/n-triples
```

The mapper output is documented as `application/n-triples`.

## Contract validation

`validate_openapi_document()` performs project-level structural checks whenever `ServiceRegistry.openapi_document()` generates a contract. It verifies:

- the expected OpenAPI version;
- unique `operationId` values;
- declarations for all required path parameters;
- non-empty response maps;
- response descriptions.

This is intentionally lightweight and complements, rather than replaces, full OpenAPI schema-validation tooling.

The integration test `tests/integration/test_openapi_contract.py` additionally freezes the currently supported machine-facing API surface and key media/security semantics.

## Static specification

Generate checked-in copies from the same registry metadata with:

```bash
python scripts/generate_openapi.py
```

This updates:

- `docs/openapi.json`;
- `docs/openapi.yaml`.

`PyYAML` is included in `requirements-dev.txt` for the generator.

Do not edit these files manually; changes should be made in the route annotations and regenerated.

## Current documented REST surface

The current OpenAPI contract covers:

- workflow catalogue retrieval, including RDF content negotiation;
- deletion of a workflow configuration stored as a named RDF graph;
- retrieval of datasets produced by the ingestion component;
- retrieval of RDF graphs produced by the triplification component.

Other `rest.py` routes are browser-oriented or intentionally omitted until their machine-facing behavior is explicitly designed and tested.
