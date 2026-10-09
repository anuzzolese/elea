import json

from api.api import DataCollection, DataSource, Reference

# Register the modular providers in application startup order before importing
# WebSocket modules whose decorators resolve those providers.
import web.app  # noqa: F401
import triplifier.core  # noqa: F401
import ingestion.core  # noqa: F401

from ingestion.ws import IngestionWebSocket
from triplifier.ws import MapperWebSocket
from store_manager.ws import TriplestoreWebSocket


class FakeIngestion:
    def __init__(self):
        self.catalog = None
        self.distributions = None

    def ingest(self, catalog):
        self.catalog = catalog

    def create_data_collection(self, distributions):
        self.distributions = distributions
        return DataCollection(
            "dc-1",
            [DataSource("source-1", "source.csv", Reference("http://localhost:8080/ingestion/source.csv"))],
        )


class FakeMapper:
    def __init__(self):
        self.input = None

    def do_job(self, input):
        self.input = input
        return {
            "graphs": [
                {
                    "id": "knowledge-graph",
                    "uri": "http://localhost:8080/mapper/knowledge-graph.nt",
                }
            ]
        }


class FakeStoreManager:
    def __init__(self, result=True):
        self.input = None
        self.result = result

    def do_job(self, input):
        self.input = input
        return self.result


def test_ingestion_websocket_returns_data_collection_envelope():
    component = IngestionWebSocket(FakeIngestion())

    output = json.loads(
        component.execute(
            json.dumps(
                {
                    "title": "Example",
                    "description": "Example input",
                    "distributions": [
                        {
                            "id": "source-1",
                            "mimetype": "text/csv",
                            "accessURL": "https://example.org/source.csv",
                        }
                    ],
                    "store": True,
                }
            )
        )
    )

    assert output["status"] == "success"
    assert output["content"] == {
        "data": [
            {
                "id": "source-1",
                "filename": "source.csv",
                "uri": "http://localhost:8080/ingestion/source.csv",
            }
        ]
    }


def test_mapping_websocket_returns_generated_graph_references():
    mapper = FakeMapper()
    component = MapperWebSocket(mapper)

    output = json.loads(
        component.execute(
            json.dumps(
                {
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
            )
        )
    )

    assert output == {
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
    assert mapper.input.data_sources[0].identifier == "source-1"
    assert mapper.input.mapping_confs[0].graph_id == "knowledge-graph"


def test_triplestore_websocket_echoes_content_and_status():
    manager = FakeStoreManager(result=True)
    component = TriplestoreWebSocket(manager)
    request = {
        "graphs": [
            {
                "id": "knowledge-graph",
                "uri": "http://localhost:8080/mapper/knowledge-graph.nt",
            }
        ]
    }

    output = json.loads(component.execute(json.dumps(request)))

    assert manager.input == request
    assert output == {"status": "success", "content": request}
