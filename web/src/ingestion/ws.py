import json
import uuid

from rdflib import Graph, URIRef, Literal, RDF, RDFS, DCAT, DCTERMS
from rdflib.namespace import Namespace
from slugify import slugify

from api.api import WebSocketComponent, Ingestion, service_registry, ComponentInput, DataCollection
from api.asyncapi import AsyncAPIMessage, AsyncAPIWebSocket
from api.dcat import DCATCatalog
from namespaces import FLOW


INGESTION_REQUEST_SCHEMA = {
    "type": "object",
    "required": ["title", "description", "distributions", "store"],
    "properties": {
        "title": {"type": "string", "description": "Title assigned to the generated DCAT catalog."},
        "description": {"type": "string", "description": "Description assigned to the generated DCAT catalog."},
        "distributions": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "required": ["id", "mimetype", "accessURL"],
                "properties": {
                    "id": {"type": "string", "description": "Logical identifier propagated to downstream activities."},
                    "mimetype": {"type": "string", "description": "Media type of the remote distribution."},
                    "accessURL": {"type": "string", "format": "uri", "description": "URL from which ELEA downloads the distribution."},
                },
                "additionalProperties": False,
            },
        },
        "store": {
            "type": "boolean",
            "description": "Reserved workflow flag. The current ingestion implementation always materializes the acquired distributions locally.",
        },
    },
    "additionalProperties": False,
}

DATA_COLLECTION_SCHEMA = {
    "type": "object",
    "required": ["data"],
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
        }
    },
    "additionalProperties": False,
}

INGESTION_RESPONSE_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "required": ["status", "content"],
            "properties": {
                "status": {"const": "success"},
                "content": DATA_COLLECTION_SCHEMA,
            },
            "additionalProperties": False,
        },
        {
            "type": "object",
            "required": ["status", "content"],
            "properties": {
                "status": {"const": "error"},
                "content": {"type": "string"},
            },
            "additionalProperties": False,
        },
    ]
}


@service_registry.register_web_socket(
    path='ingestion',
    asyncapi=AsyncAPIWebSocket(
        title="Ingestion service",
        description=(
            "Acquires the configured dataset distributions, exposes the local copies "
            "through ELEA, and returns a DataCollection for downstream activities."
        ),
        tags=("Ingestion", "Workflow execution"),
        receive_operation_id="receiveIngestionRequest",
        send_operation_id="sendIngestionResponse",
        request=AsyncAPIMessage(
            name="IngestionRequest",
            title="Ingestion request",
            summary="Dataset acquisition configuration sent by an Airflow task.",
            payload=INGESTION_REQUEST_SCHEMA,
            examples=(
                {
                    "payload": {
                        "title": "Example dataset",
                        "description": "Input data for the workflow",
                        "distributions": [
                            {
                                "id": "source-1",
                                "mimetype": "text/csv",
                                "accessURL": "https://example.org/data.csv",
                            }
                        ],
                        "store": True,
                    }
                },
            ),
        ),
        response=AsyncAPIMessage(
            name="IngestionResponse",
            title="Ingestion response",
            summary="DataCollection returned after acquisition.",
            payload=INGESTION_RESPONSE_SCHEMA,
            examples=(
                {
                    "payload": {
                        "status": "success",
                        "content": {
                            "data": [
                                {
                                    "id": "source-1",
                                    "filename": "3bcf2b3f-4ae0-4c24-9a37-5e9d0a6a7e68",
                                    "uri": "http://localhost:8080/ingestion/3bcf2b3f-4ae0-4c24-9a37-5e9d0a6a7e68.csv",
                                }
                            ]
                        },
                    }
                },
            ),
        ),
    ),
    ingestion=service_registry.get_provider(Ingestion),
)
class IngestionWebSocket(WebSocketComponent):

    def __init__(self, ingestion: Ingestion):
        self.ingestion = ingestion

    def execute(self, message: bytes, *args, **kwargs) -> str:
        whow_data = Namespace("https://w3id.org/whow/data/")
        _input = json.loads(message)

        title = _input['title']
        description = _input['description']
        distros = _input['distributions']
        store = _input['store']

        catalog_id = str(uuid.uuid4())
        catalog_res = URIRef(f'{whow_data}catalog/{catalog_id}')

        g = Graph()
        g.add((catalog_res, RDF.type, DCAT.Catalog))
        g.add((catalog_res, DCTERMS.title, Literal(title)))
        g.add((catalog_res, DCTERMS.description, Literal(description)))

        counter = 0
        uri_refs = []

        print(distros)
        for distro in distros:
            distro_id = distro['id']
            mime_type = distro['mimetype']

            mime_type_res = FLOW[slugify(mime_type)]
            distro_res = URIRef(distro['accessURL'])

            dataset_id = str(uuid.uuid4())
            dataset_res = URIRef(f'{whow_data}dataset/{dataset_id}')

            g.add((dataset_res, RDF.type, DCAT.Dataset))
            g.add((dataset_res, DCTERMS.title, Literal(f'{dataset_id} - dataset {counter}')))
            g.add((dataset_res, DCTERMS.description, Literal(f'{title} - dataset {counter}')))
            g.add((catalog_res, DCAT.dataset, dataset_res))

            distribution_id = str(uuid.uuid4())
            distribution_res = URIRef(f'{whow_data}distribution/{distribution_id}')
            uri_refs.append(distribution_res)

            g.add((distribution_res, RDF.type, DCAT.Distribution))
            g.add((distribution_res, DCAT.accessURL, distro_res))
            g.add((distribution_res, DCAT.mediaType, mime_type_res))
            g.add((distribution_res, DCTERMS.identifier, Literal(distro_id)))
            g.add((mime_type_res, RDF.type, DCTERMS.MediaType))
            g.add((mime_type_res, RDFS.label, Literal(mime_type)))
            g.add((dataset_res, DCAT.distribution, distribution_res))

            counter += 1

        if len(g) == 0:
            return '{"status": "error", "content": "No dataset found."}'

        self.ingestion.ingest(DCATCatalog.from_rdf(catalog_res, g))
        data_collection: DataCollection = self.ingestion.create_data_collection(uri_refs)
        out_message = {'status': 'success', 'content': json.loads(data_collection.serialize())}
        return json.dumps(out_message)

    def do_job(self, input: ComponentInput):
        return None
