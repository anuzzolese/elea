from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, RDF

from api.dcat import (
    DCATCatalog,
    DCATDataset,
    DCATDistribution,
    MediaTypeRegistry,
    WHOWFlow,
)


def test_media_type_registry_returns_expected_extensions():
    assert MediaTypeRegistry.extension(WHOWFlow.text_csv) == ".csv"
    assert MediaTypeRegistry.extension(WHOWFlow.application_json) == ".json"
    assert MediaTypeRegistry.extension(URIRef("https://example.org/unknown")) is None


def test_dcat_catalog_serializes_nested_dataset_and_distribution():
    distribution_uri = URIRef("https://example.org/distribution/source")
    distribution = DCATDistribution(
        access_urls=[URIRef("https://example.org/data.csv")],
        _id=distribution_uri,
        **{DCAT.mediaType: [WHOWFlow.text_csv]},
    )

    dataset_uri = URIRef("https://example.org/dataset/example")
    dataset = DCATDataset(
        descriptions=[Literal("Dataset description")],
        titles=[Literal("Dataset title")],
        _id=dataset_uri,
        **{DCAT.distribution: [distribution]},
    )

    catalog_uri = URIRef("https://example.org/catalog/example")
    catalog = DCATCatalog(
        descriptions=[Literal("Catalog description")],
        titles=[Literal("Catalog title")],
        _id=catalog_uri,
        **{DCAT.dataset: [dataset]},
    )

    graph = catalog.to_rdf()

    assert (catalog_uri, RDF.type, DCAT.Catalog) in graph
    assert (catalog_uri, DCAT.dataset, dataset_uri) in graph
    assert (dataset_uri, RDF.type, DCAT.Dataset) in graph
    assert (dataset_uri, DCAT.distribution, distribution_uri) in graph
    assert (distribution_uri, RDF.type, DCAT.Distribution) in graph
    assert (
        distribution_uri,
        DCAT.accessURL,
        URIRef("https://example.org/data.csv"),
    ) in graph


def test_dcat_round_trip_preserves_nested_resources():
    graph = Graph()
    catalog_uri = URIRef("https://example.org/catalog/c1")
    dataset_uri = URIRef("https://example.org/dataset/d1")
    distribution_uri = URIRef("https://example.org/distribution/x1")

    graph.add((catalog_uri, RDF.type, DCAT.Catalog))
    graph.add((catalog_uri, DCTERMS.title, Literal("Example catalog")))
    graph.add((catalog_uri, DCTERMS.description, Literal("Catalog description")))
    graph.add((catalog_uri, DCAT.dataset, dataset_uri))

    graph.add((dataset_uri, RDF.type, DCAT.Dataset))
    graph.add((dataset_uri, DCTERMS.title, Literal("Example dataset")))
    graph.add((dataset_uri, DCTERMS.description, Literal("Dataset description")))
    graph.add((dataset_uri, DCAT.distribution, distribution_uri))

    graph.add((distribution_uri, RDF.type, DCAT.Distribution))
    graph.add((distribution_uri, DCAT.accessURL, URIRef("https://example.org/data.csv")))

    catalog = DCATCatalog.from_rdf(catalog_uri, graph)

    assert catalog.identifier == catalog_uri
    assert len(catalog.datasets) == 1
    dataset = catalog.datasets[0]
    assert dataset.identifier == dataset_uri
    assert len(dataset.distributions) == 1
    distribution = dataset.distributions[0]
    assert distribution.identifier == distribution_uri
    assert distribution.access_urls == [URIRef("https://example.org/data.csv")]
