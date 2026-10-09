# ELEA REST API

ELEA exposes a deliberately small machine-facing HTTP API alongside its browser-oriented web interface. The REST contract is generated from annotations attached to modular routes registered through `ServiceRegistry`.

For interactive documentation, run ELEA and open:

```text
http://localhost:8080/docs
```

The live OpenAPI 3.1 document is available at:

```text
http://localhost:8080/openapi.json
```

The checked-in static copies are `docs/openapi.yaml` and `docs/openapi.json`.

## API boundary

Not every Flask route is part of the REST API. HTML pages, form submissions, confirmation screens, and browser redirects are intentionally excluded unless they also expose a stable machine-oriented representation.

The current public REST surface is:

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| `GET` | `/workflows` | Basic Auth or session | Retrieve the workflow catalogue as RDF or HTML |
| `DELETE` | `/workflow/{workflow_id}/configuration/{configuration_id}` | Basic Auth or session | Delete a workflow configuration named graph |
| `GET` | `/ingestion/{dataset_id}` | None | Retrieve a locally ingested dataset file |
| `GET` | `/mapper/{graph_id}` | None | Retrieve a generated RDF graph in N-Triples |

The OpenAPI operation IDs are stable and suitable for generated clients:

```text
listWorkflows
deleteWorkflowConfiguration
getIngestedDataset
getGeneratedGraph
```

## Authentication

Protected operations accept either of two authentication mechanisms.

### HTTP Basic authentication

Programmatic clients can provide an ELEA username and password with HTTP Basic authentication:

```bash
curl -u USERNAME:PASSWORD \
  -H 'Accept: text/turtle' \
  http://localhost:8080/workflows
```

### Web session

Users authenticated through the ELEA browser login can access protected routes using the Flask `session` cookie established by the web interface.

New ELEA passwords use Werkzeug's `scrypt` password hashing. Existing legacy MD5 development hashes are accepted only for migration and are transparently upgraded after a successful login. Programmatic clients should treat Basic Authentication credentials as secrets and use TLS in any non-local deployment.

## Workflow catalogue

### `GET /workflows`

Returns the registered workflow definitions. The representation is selected through HTTP content negotiation.

Supported values include:

```text
text/turtle
application/rdf+xml
application/ld+json
application/n-triples
text/html
```

Example requesting Turtle:

```bash
curl -u USERNAME:PASSWORD \
  -H 'Accept: text/turtle' \
  http://localhost:8080/workflows
```

Example requesting JSON-LD:

```bash
curl -u USERNAME:PASSWORD \
  -H 'Accept: application/ld+json' \
  http://localhost:8080/workflows
```

If no RDF media type can be negotiated, the endpoint returns `406 Not Acceptable`.

## Delete a workflow configuration

### `DELETE /workflow/{workflow_id}/configuration/{configuration_id}`

Deletes the GraphDB named graph used to store the selected workflow configuration.

Example:

```bash
curl -u USERNAME:PASSWORD \
  -X DELETE \
  http://localhost:8080/workflow/example-workflow/configuration/configuration-1
```

A successful response is JSON:

```json
{
  "message": "Configuration deleted",
  "workflow_id": "example-workflow",
  "configuration_id": "configuration-1"
}
```

The operation is idempotent at the named-graph deletion level: deleting an already empty/nonexistent graph does not require the API to reconstruct the deleted resource.

## Retrieve an ingested dataset

### `GET /ingestion/{dataset_id}`

Returns a file previously acquired by the ingestion component.

Example:

```bash
curl -OJ http://localhost:8080/ingestion/DATASET_ID
```

Successful responses are documented as `application/octet-stream`. A missing local dataset produces `404 Not Found`.

The identifier is ELEA's local dataset identifier created during ingestion; it is not necessarily the original remote dataset identifier.

## Retrieve a generated RDF graph

### `GET /mapper/{graph_id}`

Returns an RDF graph produced by the triplification component and persisted locally by the mapper.

Example:

```bash
curl http://localhost:8080/mapper/GRAPH_ID \
  -H 'Accept: application/n-triples'
```

The documented representation is:

```text
application/n-triples
```

A missing graph produces `404 Not Found`.

## Error behaviour

The current API uses standard HTTP status codes but does not yet implement a single JSON error-envelope format across all components.

The documented cases are:

| Status | Meaning |
|---|---|
| `200` | Operation completed successfully |
| `401` | Authentication required or invalid credentials |
| `404` | Requested local dataset/graph is not available |
| `406` | Requested workflow representation cannot be negotiated |

Protected routes may currently return either plain text or HTML for `401` responses, depending on whether the request supplied invalid Basic credentials or was redirected through the browser authentication path. API-wide structured error responses are a possible future improvement.

## Swagger UI

Swagger UI is served by ELEA itself at:

```text
/docs
```

It reads the live specification from `/openapi.json` and supports interactive requests through **Try it out**. For protected endpoints, use the **Authorize** control and provide HTTP Basic credentials, or use an existing browser session.

The Swagger frontend assets are currently loaded from a public CDN. Consequently, the REST service can run locally while the browser still needs network access to render Swagger UI. The OpenAPI JSON endpoint itself does not depend on those CDN assets.

## Static OpenAPI files

After changing REST annotations, regenerate the static specification with:

```bash
python scripts/generate_openapi.py
```

Set an explicit API/release version when required:

```bash
ELEA_API_VERSION=1.0.0 python scripts/generate_openapi.py
```

The command updates:

```text
docs/openapi.json
docs/openapi.yaml
```

The route annotations remain the source of truth. Do not edit the generated JSON/YAML files manually.

## Adding a new REST operation

New machine-facing operations should be annotated in the component's `rest.py` module using `OpenAPIOperation`, `OpenAPIParameter`, `OpenAPIRequestBody`, and `OpenAPIResponse` as appropriate.

A new operation should define at least:

1. a concise summary;
2. a stable `operation_id`;
3. a component tag;
4. explicit parameters that need semantic descriptions;
5. request-body media types and schemas, when applicable;
6. successful and relevant error responses;
7. authentication requirements, when applicable.

Flask path variables are inferred automatically, but explicit parameter metadata is recommended when a domain-specific description improves the contract.

The generated document is structurally validated by ELEA before it is returned or written to disk. The validation checks unique operation IDs, required path parameters, and response descriptions. The test suite also verifies the complete current machine-facing API contract.

For implementation details of the annotation mechanism, see [OpenAPI support](openapi.md) and [Service registry](developer/service-registry.md).
