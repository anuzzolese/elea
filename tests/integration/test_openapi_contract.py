"""Integration checks for ELEA's generated REST contract."""

import importlib
import pytest
import pkgutil

from api.api import service_registry
from api.openapi import validate_openapi_document


SERVICES = ["web", "store_manager", "workflow_manager", "triplifier", "ingestion"]

pytestmark = pytest.mark.integration


def _load_services(package_name: str) -> None:
    package = importlib.import_module(package_name)
    for module_info in sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name):
        importlib.import_module(f"{package_name}.{module_info.name}")


def test_generated_contract_contains_the_supported_machine_api():
    for service in SERVICES:
        _load_services(service)

    document = service_registry.openapi_document(version="test")
    validate_openapi_document(document)

    assert set(document["paths"]) == {
        "/workflows",
        "/workflow/{workflow_id}/configuration/{configuration_id}",
        "/mapper/{graph_id}",
        "/ingestion/{dataset_id}",
    }

    operation_ids = {
        operation["operationId"]
        for path_item in document["paths"].values()
        for operation in path_item.values()
    }
    assert operation_ids == {
        "listWorkflows",
        "deleteWorkflowConfiguration",
        "getGeneratedGraph",
        "getIngestedDataset",
    }

    workflow_get = document["paths"]["/workflows"]["get"]
    assert workflow_get["security"] == [{"basicAuth": []}, {"sessionCookie": []}]
    assert "text/turtle" in workflow_get["responses"]["200"]["content"]
    assert "application/ld+json" in workflow_get["responses"]["200"]["content"]

    delete_operation = document["paths"][
        "/workflow/{workflow_id}/configuration/{configuration_id}"
    ]["delete"]
    schema = delete_operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert set(schema["required"]) == {"message", "workflow_id", "configuration_id"}
