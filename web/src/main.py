import websockets
from starlette.websockets import WebSocket

from api.api import service_registry, Mapper, WebApp, WebSocketApp
import importlib
import pkgutil

from web.app import WebSocketAppImpl


def load_services(package_name: str):
    package = importlib.import_module(package_name)

    for module_info in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package_name}.{module_info.name}")


SERVICES = ['store_manager', 'workflow_manager', 'triplifier', 'ingestion', 'web']
if __name__ == "__main__":
    print(Mapper.__bases__)
    for service in SERVICES:
        load_services(service)
    #mapper = service_registry.get(Mapper)
    #print(mapper)

    websocket_app : WebSocketApp = service_registry.get(WebSocketApp)
    websocket_app.do_job(None)

    app : WebApp = service_registry.get(WebApp)
    app.do_job(None)

