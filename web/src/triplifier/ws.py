import json
from rdflib import Graph, URIRef, Literal, RDF, RDFS, DCAT, DCTERMS
from rdflib.namespace import Namespace

from api.api import WebSocketComponent, Mapper, service_registry, ComponentInput
import logging

from triplifier.core import MapperInput


@service_registry.register_web_socket(path='mapping',
                                      mapper=service_registry.get_provider(Mapper),)
class MapperWebSocket(WebSocketComponent):

    def __init__(self, mapper: Mapper):
        self.mapper = mapper

    '''

    message = {

        'title': 'Some title for the catalog',
        'description': 'Some description for the catalog',
        'distributions': ['uri'*],
        'store': true|false

    }

    '''

    def execute(self, message: bytes, *args, **kwargs) -> str:

        _input = json.loads(message)

        try:
            out = self.mapper.do_job(MapperInput.from_dict(_input))

            ret = {"status": "success", "content": out}
        except Exception as e:
            logging.info(f'Error {e} occurred in mapper ws.')
            raise e

        return json.dumps(ret)

    def do_job(self, input: ComponentInput):
        return None