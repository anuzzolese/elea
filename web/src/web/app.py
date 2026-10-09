from websockets.legacy.server import WebSocketServerProtocol

from api.api import service_registry, ComponentConfiguration, WebApp, ComponentInput, ServiceRegistry, WebSocketApp, \
    WebSocketComponent
from api.openapi import swagger_ui_html
from flask import Flask, Blueprint, jsonify, Response
import threading
import os
import websockets
import asyncio

@service_registry.register(configuration=ComponentConfiguration,
                           conf_path='./web/conf/props.json',
                           registry=service_registry)
class RESTApp(WebApp):

    def __init__(self,
                 configuration: ComponentConfiguration,
                 registry: ServiceRegistry):

        self.configuration = configuration
        self.registry = registry

        self.host = configuration.get_property('RESTApp.host')
        self.port = configuration.get_property('RESTApp.port')

        self.app = Flask(__name__)
        secret_key = os.getenv("ELEA_FLASK_SECRET_KEY")
        if not secret_key:
            raise RuntimeError(
                "ELEA_FLASK_SECRET_KEY is required. Copy .env.example to .env "
                "and configure a random secret before starting ELEA."
            )
        self.app.secret_key = secret_key
        self._thread = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return self.app

        self.__register_routes()

        print(f"Webserver running at http://{self.host}:{self.port}")

        self._thread = threading.Thread(
            target=lambda: self.app.run(
                host=self.host,
                port=self.port,
                use_reloader=False,
            ),
            #daemon=True,
        )
        self._thread.start()

        return self.app


    def do_job(self, input: ComponentInput):
        return self.start()


    def __register_routes(self):
        blueprints = {}
        for route in self.registry.get_routes():
            provider = self.registry.get_view(route.endpoint)

            def make_view(provider):
                def view_func(**kwargs):
                    return provider().dispatch_request(**kwargs)
                return view_func

            view_func = make_view(provider)
            view_func.__name__ = route.endpoint

            print(f'Registering route {route.template_folder} for {route.import_name}')

            if route.blueprint_name:
                if route.blueprint_name not in blueprints:
                    blueprints[route.blueprint_name] = Blueprint(
                        route.blueprint_name,
                        route.import_name,
                        template_folder=route.template_folder,
                        static_folder=route.static_folder
                    )
                    print(f'Blueprint {blueprints[route.blueprint_name].template_folder} registered')

                blueprints[route.blueprint_name].add_url_rule(
                    route.rule,
                    endpoint=route.endpoint,
                    view_func=view_func,
                    methods=route.methods
                )
            else:
                self.app.add_url_rule(
                    route.rule,
                    endpoint=route.endpoint,
                    view_func=view_func,
                    methods=route.methods,
                )

            self.app.add_url_rule(
                route.rule,
                endpoint=route.endpoint,
                view_func=view_func,
                methods=route.methods,
            )
        for bp in blueprints.values():
            self.app.register_blueprint(bp)

        self.__register_openapi_routes()
        self.__register_asyncapi_routes()

    def __register_openapi_routes(self):
        """Expose the live OpenAPI document and Swagger UI."""

        def openapi_spec():
            return jsonify(
                self.registry.openapi_document(
                    title="ELEA REST API",
                    version=os.getenv("ELEA_API_VERSION", "development"),
                    description=(
                        "HTTP API exposed by the modular ELEA components. "
                        "Browser-only HTML/form routes are intentionally omitted "
                        "unless they also expose a machine-readable representation."
                    ),
                )
            )

        def openapi_docs():
            return Response(
                swagger_ui_html(
                    spec_url="/openapi.json",
                    title="ELEA REST API documentation",
                ),
                mimetype="text/html",
            )

        self.app.add_url_rule(
            "/openapi.json",
            endpoint="openapi_spec",
            view_func=openapi_spec,
            methods=["GET"],
        )
        self.app.add_url_rule(
            "/docs",
            endpoint="openapi_docs",
            view_func=openapi_docs,
            methods=["GET"],
        )

    def __register_asyncapi_routes(self):
        """Expose the live AsyncAPI document for WebSocket integrations."""

        def asyncapi_spec():
            return jsonify(
                self.registry.asyncapi_document(
                    title="ELEA WebSocket API",
                    version=os.getenv("ELEA_API_VERSION", "development"),
                    description=(
                        "WebSocket request/response contracts used by Airflow to "
                        "execute modular ELEA workflow components."
                    ),
                    server_host=os.getenv("ELEA_ASYNCAPI_SERVER_HOST", "localhost:8765"),
                    server_protocol=os.getenv("ELEA_ASYNCAPI_SERVER_PROTOCOL", "ws"),
                )
            )

        self.app.add_url_rule(
            "/asyncapi.json",
            endpoint="asyncapi_spec",
            view_func=asyncapi_spec,
            methods=["GET"],
        )


@service_registry.register(configuration=ComponentConfiguration,
                           conf_path='./web/conf/props_ws.json',
                           registry=service_registry)
class WebSocketAppImpl(WebSocketApp):

    def __init__(self,
                 configuration: ComponentConfiguration,
                 registry: ServiceRegistry):

        self.configuration = configuration
        self.registry = registry

        self.host = configuration.get_property('websocket.host')
        self.port = configuration.get_property('websocket.port')

        self._loop = None
        self._thread = None


    async def manage(self, websocket: WebSocketServerProtocol, path: str):
        service: WebSocketComponent = self.registry.get_websocket(path)

        if service:
            try:
                message = await websocket.recv()

                out_message = service.execute(message)

                await websocket.send(out_message)
            except Exception as e:
                print('ERROR in websocket server handling {e}')
                raise e

        else:
            print('A path is registered, but service is None.')


    def do_job(self, input: ComponentInput):
        self.start(self.host, self.port)

    async def _serve(self, host, port):

        async def handler(websocket):
            # websockets 11.x exposes the handshake path as ``websocket.path``.
            # Newer releases expose it through ``websocket.request.path``.
            path = getattr(websocket, "path", None)
            if path is None and getattr(websocket, "request", None) is not None:
                path = websocket.request.path
            if path is None:
                raise RuntimeError("Unable to determine WebSocket request path.")
            await self.manage(websocket, path)

        async with websockets.serve(
                handler,
                host,
                port,
                ping_timeout=None,
        ):
            await asyncio.Future()

    def _run(self, host, port):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        self._loop.run_until_complete(
            self._serve(host, port)
        )

    def start(self, host, port):
        print(f"Starting websocket server at ws://{host}:{port}")
        self._thread = threading.Thread(
            target=self._run,
            args=(host, port),
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)