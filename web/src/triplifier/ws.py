import json
import logging

from api.api import WebSocketComponent, Mapper, service_registry, ComponentInput
from api.asyncapi import AsyncAPIMessage, AsyncAPIWebSocket
from triplifier.core import MapperInput


MAPPING_REQUEST_SCHEMA = {
    "type": "object",
    "required": ["data", "graphs"],
    "properties": {
        "data": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "filename", "uri"],
                "properties": {
                    "id": {"type": "string"},
                    "filename": {"type": "string"},
                    "uri": {"type": "string", "format": "uri"},
                },
                "additionalProperties": False,
            },
        },
        "graphs": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "rmls"],
                "properties": {
                    "id": {"type": "string", "description": "Identifier assigned to the generated RDF graph."},
                    "rmls": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "required": ["uri"],
                            "properties": {
                                "uri": {"type": "string", "format": "uri", "description": "RML mapping document."}
                            },
                            "additionalProperties": False,
                        },
                    },
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}

GENERATED_GRAPH_COLLECTION_SCHEMA = {
    "type": "object",
    "required": ["graphs"],
    "properties": {
        "graphs": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "uri"],
                "properties": {
                    "id": {"type": "string"},
                    "uri": {"type": "string", "format": "uri"},
                },
                "additionalProperties": False,
            },
        }
    },
    "additionalProperties": False,
}

MAPPING_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["status", "content"],
    "properties": {
        "status": {"const": "success"},
        "content": GENERATED_GRAPH_COLLECTION_SCHEMA,
    },
    "additionalProperties": False,
}


@service_registry.register_web_socket(
    path='mapping',
    asyncapi=AsyncAPIWebSocket(
        title="Triplification service",
        description=(
            "Applies one or more RML mappings to a DataCollection and returns "
            "references to the generated N-Triples graphs."
        ),
        tags=("Triplification", "Workflow execution"),
        receive_operation_id="receiveMappingRequest",
        send_operation_id="sendMappingResponse",
        request=AsyncAPIMessage(
            name="MappingRequest",
            title="Mapping request",
            summary="DataCollection plus RML graph configurations sent by Airflow.",
            payload=MAPPING_REQUEST_SCHEMA,
            examples=(
                {
                    "payload": {
                        "data": [
                            {
                                "id": "source-1",
                                "filename": "source.csv",
                                "uri": "http://localhost:8080/ingestion/source.csv",
                            }
                        ],
                        "graphs": [
                            {
                                "id": "knowledge-graph",
                                "rmls": [{"uri": "https://example.org/mapping.ttl"}],
                            }
                        ],
                    }
                },
            ),
        ),
        response=AsyncAPIMessage(
            name="MappingResponse",
            title="Mapping response",
            summary="References to RDF graphs produced by PyRML.",
            payload=MAPPING_RESPONSE_SCHEMA,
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
    mapper=service_registry.get_provider(Mapper),
)
class MapperWebSocket(WebSocketComponent):

    def __init__(self, mapper: Mapper):
        self.mapper = mapper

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
