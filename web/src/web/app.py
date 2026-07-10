from websockets.legacy.server import WebSocketServerProtocol

from api.api import service_registry, ComponentConfiguration, WebApp, ComponentInput, ServiceRegistry, WebSocketApp, \
    WebSocketComponent
from flask import Flask, Blueprint
import threading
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
        self.app.secret_key = "change-this-secret-key"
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
            path = websocket.request.path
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