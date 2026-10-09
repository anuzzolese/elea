"""Integration test for semantic configuration -> Airflow execution payload."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import pytest
from rdflib import URIRef

from namespaces import EX, FLOW
from workflow_manager.core import WorkflowConfiguration, WorkflowManagerImpl


class WorkflowManagerConfiguration:
    def __init__(self, airflow_endpoint):
        self.values = {
            "airflow.endpoint": airflow_endpoint,
            "airflow.user": "airflow",
            "airflow.pwd": "airflow",
        }

    def get_property(self, name):
        return self.values[name]


class RDFStoreStub:
    def __init__(self, ttl):
        self.ttl = ttl
        self.queries = []

    def execute_query(self, query, _format=None):
        self.queries.append((query, _format))
        return self.ttl


@pytest.fixture
def airflow_http_server():
    received = {"posts": [], "gets": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            received["posts"].append({"path": self.path, "payload": payload})
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"dag_run_id":"manual__test"}')

        def do_GET(self):
            received["gets"].append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"dag_runs":[{"state":"running"}]}')

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{server.server_port}", received
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


@pytest.mark.integration
def test_execute_workflow_converts_rdf_configuration_and_triggers_airflow(airflow_http_server):
    airflow_endpoint, received = airflow_http_server
    configuration = WorkflowConfiguration(
        workflow_id="wf:example/one",
        config_id="conf-1",
        name="Integration configuration",
        description="Integration test",
        ingestion=None,
        preprocessing=None,
        triplification={
            "endpoint": "ws://localhost:8765/mapping",
            "graph_mappings": [
                {
                    "graph_id": "kg",
                    "rml_descriptors": ["https://example.org/mapping.ttl"],
                }
            ],
        },
        metadating=None,
        validation=None,
        storing={"endpoint": "ws://localhost:8765/triplestore"},
    )
    store = RDFStoreStub(configuration.as_rdf().serialize(format="turtle"))
    manager = WorkflowManagerImpl(WorkflowManagerConfiguration(airflow_endpoint), store)

    state = manager.execute_workflow("wf:example/one", "conf-1")

    assert state == "running"
    assert len(received["posts"]) == 1
    assert received["posts"][0]["path"] == "/api/v1/dags/wf_example_one/dagRuns"

    bound_services = received["posts"][0]["payload"]["conf"]["bound_services"]
    assert bound_services[str(FLOW.mapping)]["endpoint"] == "ws://localhost:8765/mapping"
    assert bound_services[str(FLOW.storing)]["endpoint"] == "ws://localhost:8765/triplestore"
    assert len(received["gets"]) == 1
    assert store.queries
