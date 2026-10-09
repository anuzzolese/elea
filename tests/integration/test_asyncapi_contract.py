"""Integration checks for ELEA's generated WebSocket contract."""

import importlib
import pytest
import pkgutil

from api.api import service_registry
from api.asyncapi import validate_asyncapi_document


SERVICES = ["web", "store_manager", "workflow_manager", "triplifier", "ingestion"]

pytestmark = pytest.mark.integration


def _load_services(package_name: str) -> None:
    package = importlib.import_module(package_name)
    for module_info in sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name):
        importlib.import_module(f"{package_name}.{module_info.name}")


def test_generated_asyncapi_contract_contains_workflow_websocket_services():
    for service in SERVICES:
        _load_services(service)

    document = service_registry.asyncapi_document(version="test")
    validate_asyncapi_document(document)

    assert set(document["channels"]) == {"ingestion", "mapping", "triplestore"}
    assert {channel["address"] for channel in document["channels"].values()} == {
        "/ingestion",
        "/mapping",
        "/triplestore",
    }

    assert set(document["operations"]) == {
        "receiveIngestionRequest",
        "sendIngestionResponse",
        "receiveMappingRequest",
        "sendMappingResponse",
        "receiveTriplestoreRequest",
        "sendTriplestoreResponse",
    }

    assert set(document["components"]["messages"]) == {
        "IngestionRequest",
        "IngestionResponse",
        "MappingRequest",
        "MappingResponse",
        "TriplestoreRequest",
        "TriplestoreResponse",
    }

    ingestion_payload = document["components"]["messages"]["IngestionRequest"]["payload"]
    assert set(ingestion_payload["required"]) == {"title", "description", "distributions", "store"}

    mapping_payload = document["components"]["messages"]["MappingRequest"]["payload"]
    assert set(mapping_payload["required"]) == {"data", "graphs"}

    storage_payload = document["components"]["messages"]["TriplestoreRequest"]["payload"]
    assert storage_payload["anyOf"] == [{"required": ["graphs"]}, {"required": ["metadata"]}]


def test_checked_in_asyncapi_json_matches_registry_contract():
    import json
    from pathlib import Path

    for service in SERVICES:
        _load_services(service)

    expected = service_registry.asyncapi_document(
        title="ELEA WebSocket API",
        version="development",
        description=(
            "WebSocket request/response contracts used by Airflow to execute "
            "modular ELEA workflow components."
        ),
        server_host="localhost:8765",
        server_protocol="ws",
    )

    project_root = Path(__file__).resolve().parents[2]
    checked_in = json.loads((project_root / "docs" / "asyncapi.json").read_text(encoding="utf-8"))

    assert checked_in == expected
