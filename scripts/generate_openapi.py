#!/usr/bin/env python3
"""Generate static OpenAPI artefacts from ELEA's modular service registry.

Run from anywhere inside a fully installed ELEA development environment:

    python scripts/generate_openapi.py

The generated files are written to ``docs/openapi.json`` and
``docs/openapi.yaml``.  Route annotations in the component ``rest.py`` modules
remain the source of truth.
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

# Component configuration paths are currently relative to web/src.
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

    document = service_registry.openapi_document(
        title="ELEA REST API",
        version=os.getenv("ELEA_API_VERSION", "development"),
        description=(
            "HTTP API exposed by the modular ELEA components. Browser-only "
            "HTML/form routes are intentionally omitted unless they also expose "
            "a machine-readable representation."
        ),
    )

    DOCS_ROOT.mkdir(parents=True, exist_ok=True)

    json_path = DOCS_ROOT / "openapi.json"
    json_path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")

    yaml_path = DOCS_ROOT / "openapi.yaml"
    yaml_path.write_text(
        yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )

    print(f"Generated {json_path.relative_to(PROJECT_ROOT)}")
    print(f"Generated {yaml_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
