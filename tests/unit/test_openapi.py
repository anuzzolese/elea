import pytest
from flask.views import MethodView

from api.api import ServiceRegistry
from api.openapi import (
    OPENAPI_VERSION,
    OpenAPIOperation,
    OpenAPIParameter,
    OpenAPIResponse,
    flask_rule_to_openapi,
    swagger_ui_html,
    validate_openapi_document,
)


def test_flask_rule_conversion_infers_openapi_path_parameters():
    path, parameters = flask_rule_to_openapi("/items/<int:item_id>/files/<path:filename>")

    assert path == "/items/{item_id}/files/{filename}"
    assert [parameter.name for parameter in parameters] == ["item_id", "filename"]
    assert parameters[0].schema == {"type": "integer"}
    assert parameters[1].schema == {"type": "string"}
    assert all(parameter.required for parameter in parameters)


def test_registry_generates_openapi_only_for_annotated_operations():
    registry = ServiceRegistry()

    @registry.register_view(
        rule="/datasets/<dataset_id>",
        endpoint="dataset_get",
        methods=["GET"],
        blueprint_name="ingestion",
        openapi={
            "GET": OpenAPIOperation(
                summary="Retrieve dataset",
                parameters=(
                    OpenAPIParameter(
                        name="dataset_id",
                        location="path",
                        description="Dataset identifier",
                    ),
                ),
                responses={
                    "200": OpenAPIResponse(
                        description="Dataset",
                        content={
                            "application/octet-stream": {
                                "schema": {"type": "string", "format": "binary"}
                            }
                        },
                    ),
                    "404": OpenAPIResponse(description="Not found"),
                },
            )
        },
    )
    class DatasetView(MethodView):
        def get(self, dataset_id):
            return dataset_id

    @registry.register_view(
        rule="/browser-only",
        endpoint="browser_only",
        methods=["GET"],
    )
    class BrowserOnlyView(MethodView):
        def get(self):
            return "html"

    document = registry.openapi_document(title="ELEA", version="1.0.0")

    assert document["openapi"] == OPENAPI_VERSION
    assert document["info"] == {"title": "ELEA", "version": "1.0.0"}
    assert "/datasets/{dataset_id}" in document["paths"]
    assert "/browser-only" not in document["paths"]

    operation = document["paths"]["/datasets/{dataset_id}"]["get"]
    assert operation["summary"] == "Retrieve dataset"
    assert operation["operationId"] == "dataset_get_get"
    assert operation["tags"] == ["Ingestion"]
    assert operation["parameters"][0]["name"] == "dataset_id"
    assert operation["parameters"][0]["required"] is True
    assert "application/octet-stream" in operation["responses"]["200"]["content"]


def test_registry_rejects_metadata_for_unregistered_http_method():
    registry = ServiceRegistry()

    @registry.register_view(
        rule="/datasets",
        endpoint="datasets",
        methods=["GET"],
        openapi={
            "POST": OpenAPIOperation(
                summary="Create dataset",
                responses={"201": OpenAPIResponse(description="Created")},
            )
        },
    )
    class DatasetView(MethodView):
        def get(self):
            return []

    with pytest.raises(ValueError, match="POST"):
        registry.openapi_document()


def test_openapi_security_schemes_are_available_for_authenticated_routes():
    registry = ServiceRegistry()

    @registry.register_view(
        rule="/secure",
        endpoint="secure",
        methods=["GET"],
        openapi={
            "GET": OpenAPIOperation(
                summary="Secure operation",
                security=(
                    {"basicAuth": []},
                    {"sessionCookie": []},
                ),
                responses={"200": OpenAPIResponse(description="OK")},
            )
        },
    )
    class SecureView(MethodView):
        def get(self):
            return "ok"

    document = registry.openapi_document()

    security = document["paths"]["/secure"]["get"]["security"]
    assert security == [{"basicAuth": []}, {"sessionCookie": []}]
    assert document["components"]["securitySchemes"]["basicAuth"]["scheme"] == "basic"
    assert document["components"]["securitySchemes"]["sessionCookie"]["in"] == "cookie"


def test_swagger_ui_points_to_live_openapi_document():
    html = swagger_ui_html("/openapi.json")

    assert "swagger-ui" in html
    assert "/openapi.json" in html
    assert "SwaggerUIBundle" in html


def test_openapi_validation_rejects_duplicate_operation_ids():
    document = {
        "openapi": OPENAPI_VERSION,
        "info": {"title": "ELEA", "version": "test"},
        "paths": {
            "/one": {
                "get": {
                    "operationId": "duplicate",
                    "responses": {"200": {"description": "OK"}},
                }
            },
            "/two": {
                "get": {
                    "operationId": "duplicate",
                    "responses": {"200": {"description": "OK"}},
                }
            },
        },
    }

    with pytest.raises(ValueError, match="Duplicate OpenAPI operationId"):
        validate_openapi_document(document)


def test_openapi_validation_requires_path_parameter_declarations():
    document = {
        "openapi": OPENAPI_VERSION,
        "info": {"title": "ELEA", "version": "test"},
        "paths": {
            "/datasets/{dataset_id}": {
                "get": {
                    "operationId": "getDataset",
                    "responses": {"200": {"description": "OK"}},
                }
            }
        },
    }

    with pytest.raises(ValueError, match="dataset_id"):
        validate_openapi_document(document)
