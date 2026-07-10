import json
from rdflib import Graph, URIRef, Literal, RDF, RDFS, DCAT, DCTERMS
from rdflib.namespace import Namespace

from api.api import WebSocketComponent, service_registry, ComponentInput, TripleStoreManager
import logging



@service_registry.register_web_socket(path='triplestore',
                                      triplestore_mgr=service_registry.get_provider(TripleStoreManager),)
class TriplestoreWebSocket(WebSocketComponent):

    def __init__(self, triplestore_mgr: TripleStoreManager):
        self.triplestore_mgr = triplestore_mgr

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
        logging.info(f'Triplestore WS received {_input}')

        out = self.triplestore_mgr.do_job(_input)

        if out:
            ret = {"status": "success", "content": _input}
        else:
            ret = {"status": "failure", "content": _input}

        return json.dumps(ret)

    def do_job(self, input: ComponentInput):
        return None