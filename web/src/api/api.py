from abc import ABC, abstractmethod
from dataclasses import dataclass
import os
import re

from SPARQLWrapper import JSON
from dependency_injector import containers, providers
from typing import Type, TypeVar, Dict, List
import uuid
import json

from functools import wraps

from dependency_injector.wiring import Provide
from flask import session, render_template, request, Response
from flask.views import MethodView
from rdflib import Graph, URIRef

from api.authentication import Authentication
from api.dcat import DCATCatalog
from api.openapi import OpenAPIOperation, build_openapi_document, validate_openapi_document
from api.asyncapi import AsyncAPIWebSocket, build_asyncapi_document, validate_asyncapi_document


class MissingKeyInDictionary(Exception):

    def __init__(self, key, message="The key {0} cannot be found in the dictionary provided."):
        self.key = key
        self.message = message.format(key)
        super().__init__(self.message)

@dataclass
class ComponentConfiguration:

    def __init__(self, conf_path: str):
        with open(conf_path) as f:
            self.__js = json.load(f)

    def get_property(self, prop_name):
        default_value = self.__js[prop_name]
        env_name = "ELEA_" + re.sub(r"[^A-Za-z0-9]+", "_", prop_name).upper()
        raw_value = os.getenv(env_name)

        if raw_value is None:
            return default_value

        if isinstance(default_value, bool):
            return raw_value.strip().lower() in {"1", "true", "yes", "on"}
        if isinstance(default_value, int):
            return int(raw_value)
        if isinstance(default_value, float):
            return float(raw_value)

        return raw_value


class Reference(object):

    def __init__(self, uri: str):
        self.__uri = uri

    @property
    def uri(self) -> str:
        return self.__uri

class DataSource(object):

    def __init__(self, _id: str, filename: str, reference: Reference):
        self.__id = _id
        self.__filename = filename
        self.__reference = reference

    @property
    def identifier(self) -> str:
        return self.__id

    @property
    def filename(self) -> str:
        return self.__filename

    @property
    def reference(self) -> Reference:
        return self.__reference

    @staticmethod
    def from_dict(dict: Dict):

        if 'id' in dict:
            _id = dict['id']
        else:
            raise MissingKeyInDictionary('id')

        if 'filename' in dict:
            filename = dict['filename']
        else:
            raise MissingKeyInDictionary('filename')

        if 'uri' in dict:
            uri = dict['uri']
        else:
            raise MissingKeyInDictionary('uri')

        return DataSource(_id, filename, Reference(uri))

@dataclass
class ComponentInput(ABC):
    @staticmethod
    @abstractmethod
    def from_dict(dict: Dict) -> 'ComponentInput':
        pass


class ComponentInputBuilder():

    @staticmethod
    def build(input: Type[ComponentInput], dict: Dict) -> ComponentInput:
        return input.from_dict(dict)

class Component(ABC):

    configuration_class = ComponentConfiguration

    def __init__(self, configuration: ComponentConfiguration):
        self.configuration = configuration

    @abstractmethod
    def do_job(self, input: ComponentInput):
        pass


class WebSocketComponent(Component):

    @abstractmethod
    def execute(self, message: bytes, *args, **kwargs) -> str:
        pass

class DataCollection(ComponentInput):

    def __init__(self, _id: str, data_sources: List[DataSource]):
        self.__data_sources = data_sources
        self._id = _id

    @property
    def identifier(self):
        return self._id

    @property
    def data_sources(self) -> List[DataSource]:
        return self.__data_sources

    @staticmethod
    def from_dict(dict: Dict) -> ComponentInput:

        if 'data' in dict:
            datasources = [DataSource.from_dict(data_src) for data_src in dict['data']]
        else:
            raise MissingKeyInDictionary('data')

        return DataCollection(str(uuid.uuid4()), datasources)

    def serialize(self, dest=None):

        data = [{'id': data_src.identifier, 'filename': data_src.filename, 'uri': data_src.reference.uri} for data_src
                in self.data_sources]

        if dest:
            with open(dest, "w") as f:
                json.dump({'data': data}, f, indent=4)
        else:
            return json.dumps({'data': data})

class Mapper(Component):

    @abstractmethod
    def get_graph(self, graph_id: str):
        pass

class Ingestion(Component):

    @abstractmethod
    def ingest(self, catalog: DCATCatalog):
        pass

    @abstractmethod
    def create_data_collection(self, distributions: List[URIRef]) -> DataCollection:
        pass

    @abstractmethod
    def get_dataset(self, dataset_id: str):
        pass

class TripleStoreManager(Component):

    @abstractmethod
    def execute_query(self, sparql_query: str, _format: str = JSON) -> "QueryResult.ConvertResult":
        pass

    @abstractmethod
    def upload_graph_to_graphdb(self, graph: Graph, context_graph: str | None = None) -> None:
        pass

    @abstractmethod
    def delete_graph(self, context_graph: str, repository: str | None = None) -> None:
        """Delete all statements from a named graph/context."""
        pass

class WebApp(Component):
    pass

class WebSocketApp(Component):
    pass


class WorkflowManager(Component):

    @abstractmethod
    def workflows_dump(self) -> Graph:
        pass

    @abstractmethod
    def workflows(self, store_mgr: TripleStoreManager = Provide[TripleStoreManager]) -> List:
        pass

    @abstractmethod
    def get_workflow(self, workflow_id: str) -> "Workflow":
        pass

    @abstractmethod
    def workflow_configurations(self,  workflow_id: str):
        pass

    @abstractmethod
    def workflow_activities(self, workflow_id: str):
        pass

    @abstractmethod
    def get_workflow_configuration(self, config_uri: str) -> Graph:
        pass

    @abstractmethod
    def execute_workflow(self, workflow_id: str, configuration_id: str):
        pass

@dataclass
class RouteDefinition:
    rule: str
    endpoint: str
    methods: list[str]
    blueprint_name: str | None = None
    import_name: str | None = None,
    template_folder: str | None = None
    static_folder: str | None = None
    openapi: dict[str, OpenAPIOperation] | None = None

ComponentType = TypeVar("ComponentType", bound="Component")
ConfigType = TypeVar("ConfigType", bound="ComponentConfiguration")

class ServiceRegistry:
    def __init__(self):
        self.container = containers.DynamicContainer()
        self._services = {}
        self._views = {}
        self._routes: list[RouteDefinition] = []
        self._websockets = {}
        self._websocket_asyncapi: dict[str, AsyncAPIWebSocket] = {}

    def __get_service_name(self, cls: Type[ComponentType]) -> str:
        interfaces = [
            base
            for base in cls.__bases__
            if issubclass(base, Component)
            and base is not Component
        ]

        if len(interfaces) != 1:
            raise RuntimeError(
                f"{cls.__name__} must inherit from exactly one Component interface."
            )

        return interfaces[0].__name__

    def __getattr__(self, name: str):
        return getattr(self.container, name)

    def register(
        self,
        configuration: Type[ComponentConfiguration],
        **kwargs,
    ):
        def decorator(cls: Type[ComponentType]) -> Type[ComponentType]:
            name = self.__get_service_name(cls)

            config_kwargs = {
                k: v for k, v in kwargs.items()
                if k != "registry" and not isinstance(v, providers.Provider)
            }

            dependency_kwargs = {
                k: v for k, v in kwargs.items()
                if k == "registry" or isinstance(v, providers.Provider)
            }

            print(f'CXC {config_kwargs}')

            config_provider = providers.Factory(
                configuration,
                **config_kwargs,
            )

            service_provider = providers.Singleton(
                cls,
                configuration=config_provider,
                **dependency_kwargs,
            )

            setattr(self.container, name, service_provider)
            self._services[name] = service_provider

            return cls

        return decorator

    def register_view(
            self,
            rule: str,
            endpoint: str,
            methods: list[str],
            blueprint_name: str | None = None,
            import_name: str | None = None,
            template_folder: str | None = './web/templates',
            static_folder: str | None = './web/static',
            openapi: dict[str, OpenAPIOperation] | None = None,
            **dependencies,
    ):
        def decorator(cls: Type[MethodView]):
            view_provider = providers.Factory(cls,  **dependencies)

            print(f'Registering view {endpoint} with {rule}')
            setattr(self.container, endpoint, view_provider)
            self._views[endpoint] = view_provider

            self._routes.append(
                RouteDefinition(
                    rule=rule,
                    endpoint=endpoint,
                    methods=methods,
                    blueprint_name=blueprint_name,
                    import_name=import_name,
                    template_folder=template_folder,
                    static_folder=static_folder,
                    openapi=openapi,
                )
            )

            return cls

        return decorator

    def register_web_socket(
            self,
            path: str,
            asyncapi: AsyncAPIWebSocket | None = None,
            **dependencies,
    ):
        def decorator(cls: Type[WebSocketComponent]):
            ws_provider = providers.Factory(cls, **dependencies)

            print(f'Registering websocket {path}.')
            setattr(self.container, path, ws_provider)
            self._websockets[path] = ws_provider
            if asyncapi is not None:
                self._websocket_asyncapi[path] = asyncapi

            return cls

        return decorator

    def get(self, cls: Type[ComponentType]):
        print(f'Class name {cls.__name__}')
        return self._services[cls.__name__]()

    def get_provider(self, cls: Type[ComponentType]):
        return self._services[cls.__name__]

    def get_services(self):
        return dict(self._services)

    def get_routes(self) -> list[RouteDefinition]:
        return list(self._routes)

    def get_view(self, endpoint: str):
        return self._views[endpoint]

    def get_websocket(self, path: str):
        key = path.split("?", 1)[0].strip("/")
        provider = self._websockets.get(key)
        return provider() if provider is not None else None

    def get_websockets(self):
        return self._websockets

    def get_websocket_asyncapi(self) -> dict[str, AsyncAPIWebSocket]:
        return dict(self._websocket_asyncapi)

    def asyncapi_document(
            self,
            *,
            title: str = "ELEA WebSocket API",
            version: str = "development",
            description: str | None = None,
            server_host: str = "localhost:8765",
            server_protocol: str = "ws",
    ) -> dict:
        """Generate the AsyncAPI document for annotated WebSocket components."""
        document = build_asyncapi_document(
            self.get_websocket_asyncapi(),
            title=title,
            version=version,
            description=description,
            server_host=server_host,
            server_protocol=server_protocol,
        )
        validate_asyncapi_document(document)
        return document

    def openapi_document(
            self,
            *,
            title: str = "ELEA REST API",
            version: str = "development",
            description: str | None = None,
    ) -> dict:
        """Generate the OpenAPI document for routes carrying OpenAPI metadata."""
        document = build_openapi_document(
            self.get_routes(),
            title=title,
            version=version,
            description=description,
        )
        validate_openapi_document(document)
        return document


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        '''
        if "user_id" not in session:
            return render_template("shared/login_required.html"), 401
        return f(*args, **kwargs)
        '''
        # 1. Already authenticated through the web interface
        if "user_id" in session:
            return f(*args, **kwargs)

        # 2. Basic authentication
        auth = request.authorization

        if auth:
            user = Authentication().authenticate(auth.username, auth.password)
            if user:
                return f(*args, **kwargs)
            else:
                return Response(
                    content="Invalid username or password",
                    status=401,
                )

        return render_template("shared/login_required.html"), 401

    return wrapper

RDF_MIME_TYPES = {
        "application/rdf+xml": "xml",
        "text/turtle": "turtle",
        "application/ld+json": "json-ld",
        "application/n-triples": "nt",
    }


service_registry = ServiceRegistry()
