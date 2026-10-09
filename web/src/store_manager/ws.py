import json
import logging

from api.api import WebSocketComponent, service_registry, ComponentInput, TripleStoreManager
from api.asyncapi import AsyncAPIMessage, AsyncAPIWebSocket


GRAPH_REFERENCE_SCHEMA = {
    "type": "object",
    "required": ["uri"],
    "properties": {
        "id": {"type": "string"},
        "uri": {"type": "string", "format": "uri"},
    },
    "additionalProperties": False,
}

STORAGE_REQUEST_SCHEMA = {
    "type": "object",
    "properties": {
        "graphs": {
            "type": "array",
            "description": "Generated RDF graphs to load into the GraphDB data repository.",
            "items": GRAPH_REFERENCE_SCHEMA,
        },
        "metadata": {
            "type": "array",
            "description": "Additional RDF metadata graphs to persist.",
            "items": GRAPH_REFERENCE_SCHEMA,
        },
    },
    "anyOf": [
        {"required": ["graphs"]},
        {"required": ["metadata"]},
    ],
    "additionalProperties": False,
}

STORAGE_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["status", "content"],
    "properties": {
        "status": {"type": "string", "enum": ["success", "failure"]},
        "content": STORAGE_REQUEST_SCHEMA,
    },
    "additionalProperties": False,
}


@service_registry.register_web_socket(
    path='triplestore',
    asyncapi=AsyncAPIWebSocket(
        title="Triplestore service",
        description=(
            "Persists generated RDF graphs (and, when supplied, RDF metadata) "
            "through the configured TripleStoreManager."
        ),
        tags=("Storage", "Workflow execution"),
        receive_operation_id="receiveTriplestoreRequest",
        send_operation_id="sendTriplestoreResponse",
        request=AsyncAPIMessage(
            name="TriplestoreRequest",
            title="Triplestore request",
            summary="Graph references passed from the preceding workflow activity.",
            payload=STORAGE_REQUEST_SCHEMA,
            examples=(
                {
                    "payload": {
                        "graphs": [
                            {
                                "id": "knowledge-graph",
                                "uri": "http://localhost:8080/mapper/knowledge-graph.nt",
                            }
                        ]
                    }
                },
            ),
        ),
        response=AsyncAPIMessage(
            name="TriplestoreResponse",
            title="Triplestore response",
            summary="Storage outcome; the content echoes the received graph references.",
            payload=STORAGE_RESPONSE_SCHEMA,
            examples=(
                {
                    "payload": {
                        "status": "success",
                        "content": {
                            "graphs": [
                                {
                                    "id": "knowledge-graph",
                                    "uri": "http://localhost:8080/mapper/knowledge-graph.nt",
                                }
                            ]
                        },
                    }
                },
            ),
        ),
    ),
    triplestore_mgr=service_registry.get_provider(TripleStoreManager),
)
class TriplestoreWebSocket(WebSocketComponent):

    def __init__(self, triplestore_mgr: TripleStoreManager):
        self.triplestore_mgr = triplestore_mgr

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
