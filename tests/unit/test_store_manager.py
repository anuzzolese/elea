from unittest.mock import Mock, patch

from rdflib import Graph, Literal, URIRef

from store_manager.core import GraphDBManager


class FakeConfiguration:
    def __init__(self, graph_folder):
        self.values = {
            "store.url": "http://graphdb.example",
            "store.repository": "workflows",
            "graph.folder": str(graph_folder),
        }

    def get_property(self, name):
        return self.values[name]


def test_graphdb_manager_exposes_configured_endpoint_and_repository(tmp_path):
    manager = GraphDBManager(FakeConfiguration(tmp_path / "graphs"))

    assert manager.endpoint == "http://graphdb.example"
    assert manager.repository_id == "workflows"
    assert (tmp_path / "graphs").is_dir()


def test_execute_query_configures_sparqlwrapper_and_returns_converted_result(tmp_path):
    manager = GraphDBManager(FakeConfiguration(tmp_path / "graphs"))
    converted = {"results": {"bindings": []}}

    with patch("store_manager.core.SPARQLWrapper") as wrapper_cls:
        wrapper = wrapper_cls.return_value
        wrapper.queryAndConvert.return_value = converted

        result = manager.execute_query("SELECT * WHERE { ?s ?p ?o }")

    wrapper_cls.assert_called_once_with("http://graphdb.example/repositories/workflows")
    wrapper.setQuery.assert_called_once_with("SELECT * WHERE { ?s ?p ?o }")
    wrapper.queryAndConvert.assert_called_once_with()
    assert result == converted


def test_upload_graph_posts_turtle_to_selected_repository(tmp_path):
    manager = GraphDBManager(FakeConfiguration(tmp_path / "graphs"))
    graph = Graph()
    graph.add((URIRef("https://example.org/s"), URIRef("https://example.org/p"), Literal("o")))

    with patch("store_manager.core.requests.post") as post:
        response = Mock()
        post.return_value = response

        manager.upload_graph_to_graphdb(
            graph,
            context_graph="https://example.org/graph",
            repository="data",
        )

    args, kwargs = post.call_args
    assert args[0] == "http://graphdb.example/repositories/data/statements"
    assert kwargs["params"] == {"context": "<https://example.org/graph>"}
    assert kwargs["headers"] == {"Content-Type": "text/turtle"}
    assert kwargs["timeout"] == 30
    assert isinstance(kwargs["data"], bytes)
    response.raise_for_status.assert_called_once_with()


def test_delete_graph_deletes_selected_named_graph(tmp_path):
    manager = GraphDBManager(FakeConfiguration(tmp_path / "graphs"))

    with patch("store_manager.core.requests.delete") as delete:
        response = Mock()
        delete.return_value = response

        manager.delete_graph("https://example.org/graph/config-1")

    delete.assert_called_once_with(
        "http://graphdb.example/repositories/workflows/statements",
        params={"context": "<https://example.org/graph/config-1>"},
        timeout=30,
    )
    response.raise_for_status.assert_called_once_with()
