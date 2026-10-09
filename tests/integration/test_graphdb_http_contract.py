"""Integration tests for the GraphDB HTTP boundary.

These tests use a local HTTP server to exercise ELEA's real requests-based
GraphDB upload/delete code without requiring a GraphDB installation.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from urllib.parse import parse_qs, urlparse

import pytest
from rdflib import Graph, Literal, URIRef

from store_manager.core import GraphDBManager


class FakeConfiguration:
    def __init__(self, endpoint, graph_folder):
        self.values = {
            "store.url": endpoint,
            "store.repository": "workflows",
            "graph.folder": str(graph_folder),
        }

    def get_property(self, name):
        return self.values[name]


@pytest.fixture
def graphdb_http_server():
    requests_seen = []

    class Handler(BaseHTTPRequestHandler):
        def _record(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length else b""
            parsed = urlparse(self.path)
            requests_seen.append(
                {
                    "method": self.command,
                    "path": parsed.path,
                    "query": parse_qs(parsed.query),
                    "body": body,
                    "content_type": self.headers.get("Content-Type"),
                }
            )
            self.send_response(204)
            self.end_headers()

        def do_POST(self):
            self._record()

        def do_DELETE(self):
            self._record()

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{server.server_port}", requests_seen
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


@pytest.mark.integration
def test_named_graph_upload_and_delete_use_same_graphdb_context(tmp_path, graphdb_http_server):
    endpoint, requests_seen = graphdb_http_server
    manager = GraphDBManager(FakeConfiguration(endpoint, tmp_path / "graphs"))
    context = "https://example.org/resource/workflow/wf/config/c1"

    graph = Graph()
    graph.add(
        (
            URIRef("https://example.org/resource/config"),
            URIRef("https://example.org/property/value"),
            Literal("example"),
        )
    )

    manager.upload_graph_to_graphdb(graph, context_graph=context)
    manager.delete_graph(context)

    assert [request["method"] for request in requests_seen] == ["POST", "DELETE"]
    assert all(
        request["path"] == "/repositories/workflows/statements"
        for request in requests_seen
    )
    assert requests_seen[0]["query"]["context"] == [f"<{context}>"]
    assert requests_seen[1]["query"]["context"] == [f"<{context}>"]
    assert requests_seen[0]["content_type"] == "text/turtle"
    assert requests_seen[0]["body"]
