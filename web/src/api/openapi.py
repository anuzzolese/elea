"""OpenAPI metadata and specification generation for ELEA REST routes.

The modular ELEA architecture already centralises route registration in
``ServiceRegistry``.  This module adds a small, framework-independent metadata
layer so REST components can document their HTTP operations next to the route
registration that exposes them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Mapping


OPENAPI_VERSION = "3.1.0"


@dataclass(frozen=True)
class OpenAPIParameter:
    """Description of an OpenAPI operation parameter."""

    name: str
    location: str
    schema: Mapping[str, Any] = field(default_factory=lambda: {"type": "string"})
    description: str | None = None
    required: bool | None = None

    def as_dict(self) -> dict[str, Any]:
        parameter: dict[str, Any] = {
            "name": self.name,
            "in": self.location,
            "schema": dict(self.schema),
        }

        if self.description:
            parameter["description"] = self.description

        # Path parameters are required by the OpenAPI specification.
        required = self.required
        if self.location == "path":
            required = True
        if required is not None:
            parameter["required"] = required

        return parameter


@dataclass(frozen=True)
class OpenAPIRequestBody:
    """Description of an OpenAPI request body."""

    content: Mapping[str, Any]
    description: str | None = None
    required: bool = False

    def as_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "content": dict(self.content),
            "required": self.required,
        }
        if self.description:
            body["description"] = self.description
        return body


@dataclass(frozen=True)
class OpenAPIResponse:
    """Description of an OpenAPI response."""

    description: str
    content: Mapping[str, Any] | None = None
    headers: Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        response: dict[str, Any] = {"description": self.description}
        if self.content:
            response["content"] = dict(self.content)
        if self.headers:
            response["headers"] = dict(self.headers)
        return response


@dataclass(frozen=True)
class OpenAPIOperation:
    """OpenAPI metadata attached to one HTTP method of an ELEA route."""

    summary: str
    description: str | None = None
    tags: tuple[str, ...] = ()
    parameters: tuple[OpenAPIParameter, ...] = ()
    request_body: OpenAPIRequestBody | None = None
    responses: Mapping[str, OpenAPIResponse] = field(default_factory=dict)
    security: tuple[Mapping[str, list[str]], ...] = ()
    operation_id: str | None = None
    deprecated: bool = False

    def as_dict(
        self,
        *,
        default_operation_id: str,
        inferred_parameters: tuple[OpenAPIParameter, ...] = (),
        default_tag: str | None = None,
    ) -> dict[str, Any]:
        operation: dict[str, Any] = {
            "summary": self.summary,
            "operationId": self.operation_id or default_operation_id,
            "responses": {
                str(status): response.as_dict()
                for status, response in self.responses.items()
            } or {"200": {"description": "Successful response"}},
        }

        if self.description:
            operation["description"] = self.description

        tags = list(self.tags)
        if not tags and default_tag:
            tags.append(default_tag)
        if tags:
            operation["tags"] = tags

        explicit = {(parameter.location, parameter.name) for parameter in self.parameters}
        parameters = list(self.parameters)
        parameters.extend(
            parameter
            for parameter in inferred_parameters
            if (parameter.location, parameter.name) not in explicit
        )
        if parameters:
            operation["parameters"] = [parameter.as_dict() for parameter in parameters]

        if self.request_body:
            operation["requestBody"] = self.request_body.as_dict()

        if self.security:
            operation["security"] = [dict(item) for item in self.security]

        if self.deprecated:
            operation["deprecated"] = True

        return operation


_FLASK_PARAMETER_RE = re.compile(r"<(?:(?P<converter>[^:<>]+):)?(?P<name>[^<>]+)>")


def flask_rule_to_openapi(rule: str) -> tuple[str, tuple[OpenAPIParameter, ...]]:
    """Convert a Flask route rule to an OpenAPI path and infer path parameters."""

    inferred: list[OpenAPIParameter] = []

    def replace(match: re.Match[str]) -> str:
        converter = match.group("converter")
        name = match.group("name")

        schema: dict[str, Any] = {"type": "string"}
        if converter in {"int", "integer"}:
            schema = {"type": "integer"}
        elif converter == "float":
            schema = {"type": "number", "format": "float"}
        elif converter == "uuid":
            schema = {"type": "string", "format": "uuid"}
        elif converter == "path":
            schema = {"type": "string"}

        inferred.append(
            OpenAPIParameter(
                name=name,
                location="path",
                schema=schema,
                required=True,
            )
        )
        return "{" + name + "}"

    return _FLASK_PARAMETER_RE.sub(replace, rule), tuple(inferred)


def normalise_tag(value: str | None) -> str | None:
    if not value:
        return None
    return value.replace("_", " ").strip().title()


def build_openapi_document(
    routes,
    *,
    title: str = "ELEA REST API",
    version: str = "0.1.0",
    description: str | None = None,
) -> dict[str, Any]:
    """Build an OpenAPI 3.1 document from registered ELEA routes."""

    paths: dict[str, dict[str, Any]] = {}
    tags: set[str] = set()

    for route in routes:
        if not route.openapi:
            continue

        path, inferred_parameters = flask_rule_to_openapi(route.rule)
        path_item = paths.setdefault(path, {})
        default_tag = normalise_tag(route.blueprint_name)

        for method, metadata in route.openapi.items():
            method_lower = method.lower()
            if method_lower not in {m.lower() for m in route.methods}:
                raise ValueError(
                    f"OpenAPI metadata declares {method.upper()} for route "
                    f"{route.rule}, but that method is not registered."
                )

            operation = metadata.as_dict(
                default_operation_id=f"{route.endpoint}_{method_lower}",
                inferred_parameters=inferred_parameters,
                default_tag=default_tag,
            )
            path_item[method_lower] = operation
            tags.update(operation.get("tags", []))

    info: dict[str, Any] = {"title": title, "version": version}
    if description:
        info["description"] = description

    document: dict[str, Any] = {
        "openapi": OPENAPI_VERSION,
        "info": info,
        "paths": paths,
        "components": {
            "securitySchemes": {
                "basicAuth": {
                    "type": "http",
                    "scheme": "basic",
                    "description": (
                        "HTTP Basic authentication using an ELEA user account. "
                        "Primarily intended for programmatic REST clients."
                    ),
                },
                "sessionCookie": {
                    "type": "apiKey",
                    "in": "cookie",
                    "name": "session",
                    "description": (
                        "Flask session cookie created after authentication through "
                        "the ELEA web interface."
                    ),
                },
            }
        },
    }

    if tags:
        document["tags"] = [{"name": tag} for tag in sorted(tags)]

    return document


def validate_openapi_document(document: Mapping[str, Any]) -> None:
    """Validate structural invariants relied upon by ELEA's generated contract.

    This intentionally performs a small set of project-level checks rather than
    replacing a full OpenAPI schema validator. It catches the mistakes most
    likely to be introduced when annotating ELEA routes: duplicate operation
    identifiers, missing path-parameter declarations, and malformed responses.
    """

    if document.get("openapi") != OPENAPI_VERSION:
        raise ValueError(f"Expected OpenAPI {OPENAPI_VERSION} document.")

    paths = document.get("paths")
    if not isinstance(paths, Mapping):
        raise ValueError("OpenAPI document must contain a paths mapping.")

    operation_ids: set[str] = set()
    path_parameter_re = re.compile(r"\{([^{}]+)\}")

    for path, path_item in paths.items():
        if not isinstance(path_item, Mapping):
            raise ValueError(f"Path item {path!r} must be a mapping.")

        expected_path_parameters = set(path_parameter_re.findall(path))

        for method, operation in path_item.items():
            if method.lower() not in {"get", "put", "post", "delete", "patch", "head", "options", "trace"}:
                continue
            if not isinstance(operation, Mapping):
                raise ValueError(f"Operation {method.upper()} {path} must be a mapping.")

            operation_id = operation.get("operationId")
            if not operation_id:
                raise ValueError(f"Operation {method.upper()} {path} has no operationId.")
            if operation_id in operation_ids:
                raise ValueError(f"Duplicate OpenAPI operationId: {operation_id}")
            operation_ids.add(str(operation_id))

            declared_path_parameters = {
                parameter.get("name")
                for parameter in operation.get("parameters", [])
                if isinstance(parameter, Mapping)
                and parameter.get("in") == "path"
                and parameter.get("required") is True
            }
            missing = expected_path_parameters - declared_path_parameters
            if missing:
                raise ValueError(
                    f"Operation {method.upper()} {path} is missing required path "
                    f"parameter declarations: {sorted(missing)}"
                )

            responses = operation.get("responses")
            if not isinstance(responses, Mapping) or not responses:
                raise ValueError(f"Operation {method.upper()} {path} has no responses.")
            for status, response in responses.items():
                if not isinstance(response, Mapping) or not response.get("description"):
                    raise ValueError(
                        f"Response {status} for {method.upper()} {path} needs a description."
                    )


def swagger_ui_html(spec_url: str = "/openapi.json", title: str = "ELEA API documentation") -> str:
    """Return a small Swagger UI page backed by the live ELEA specification."""

    return f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{title}</title>
  <link rel=\"stylesheet\" href=\"https://unpkg.com/swagger-ui-dist/swagger-ui.css\" />
</head>
<body>
  <div id=\"swagger-ui\"></div>
  <script src=\"https://unpkg.com/swagger-ui-dist/swagger-ui-bundle.js\"></script>
  <script>
    window.onload = () => {{
      SwaggerUIBundle({{
        url: {spec_url!r},
        dom_id: '#swagger-ui',
        deepLinking: true,
        displayRequestDuration: true,
        persistAuthorization: true
      }});
    }};
  </script>
</body>
</html>
"""
