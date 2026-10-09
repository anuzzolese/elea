import importlib
import pkgutil

from api.api import service_registry, WebApp, WebSocketApp


def load_services(package_name: str):
    """Import all modules in a modular ELEA service package."""
    package = importlib.import_module(package_name)

    modules = sorted(pkgutil.iter_modules(package.__path__), key=lambda item: item.name)
    for module_info in modules:
        importlib.import_module(f"{package_name}.{module_info.name}")


# Dependency order matters during registration: the web providers are needed by
# ingestion, and the store manager is needed by the workflow manager.
SERVICES = ["web", "store_manager", "workflow_manager", "triplifier", "ingestion"]


if __name__ == "__main__":
    for service in SERVICES:
        load_services(service)

    websocket_app: WebSocketApp = service_registry.get(WebSocketApp)
    websocket_app.do_job(None)

    app: WebApp = service_registry.get(WebApp)
    app.do_job(None)
