#!/usr/bin/env python3
"""Generate static AsyncAPI artefacts from ELEA's WebSocket registrations.

Run from a fully installed ELEA development environment:

    python scripts/generate_asyncapi.py

The generated files are written to ``docs/asyncapi.json`` and
``docs/asyncapi.yaml``.  Metadata attached to ``register_web_socket`` calls is
the source of truth.
"""

from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import pkgutil
import sys

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "web" / "src"
DOCS_ROOT = PROJECT_ROOT / "docs"

if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

os.chdir(SRC_ROOT)

from api.api import service_registry  # noqa: E402


SERVICES = ["web", "store_manager", "workflow_manager", "triplifier", "ingestion"]


def load_services(package_name: str) -> None:
    package = importlib.import_module(package_name)
    modules = sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name)
    for module_info in modules:
        importlib.import_module(f"{package_name}.{module_info.name}")


def main() -> None:
    for service in SERVICES:
        load_services(service)

    document = service_registry.asyncapi_document(
        title="ELEA WebSocket API",
        version=os.getenv("ELEA_API_VERSION", "development"),
        description=(
            "WebSocket request/response contracts used by Airflow to execute "
            "modular ELEA workflow components."
        ),
        server_host=os.getenv("ELEA_ASYNCAPI_SERVER_HOST", "localhost:8765"),
        server_protocol=os.getenv("ELEA_ASYNCAPI_SERVER_PROTOCOL", "ws"),
    )

    DOCS_ROOT.mkdir(parents=True, exist_ok=True)

    json_path = DOCS_ROOT / "asyncapi.json"
    json_path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    yaml_path = DOCS_ROOT / "asyncapi.yaml"
    yaml_path.write_text(
        yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    print(f"Generated {json_path.relative_to(PROJECT_ROOT)}")
    print(f"Generated {yaml_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
