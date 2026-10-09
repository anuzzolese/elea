from rdflib import Literal, URIRef
from rdflib.namespace import DCAT, DCTERMS, RDF, RDFS

from namespaces import EX, FLOW
from workflow_manager.core import WorkflowConfiguration, WorkflowConfigurationJSONConverter


def make_configuration():
    return WorkflowConfiguration(
        workflow_id="wf-1",
        config_id="conf-1",
        name="Example configuration",
        description="Configuration used by unit tests",
        ingestion={
            "endpoint": "ws://localhost:8765/ingestion",
            "dataset_title": "Input dataset",
            "dataset_description": "Input data",
            "distributions": [
                {
                    "data_file_id": "source-1",
                    "data_file_type": "text/csv",
                    "access_url": "https://example.org/data.csv",
                }
            ],
        },
        preprocessing=None,
        triplification={
            "endpoint": "ws://localhost:8765/mapping",
            "graph_mappings": [
                {
                    "graph_id": "knowledge-graph",
                    "rml_descriptors": ["https://example.org/mapping.ttl"],
                }
            ],
        },
        metadating=None,
        validation=None,
        storing={"endpoint": "ws://localhost:8765/triplestore"},
    )


def test_workflow_configuration_as_rdf_serializes_core_and_activity_settings():
    configuration = make_configuration()
    graph = configuration.as_rdf()

    config_uri = URIRef(f"{EX}workflow/wf-1/config/conf-1")
    workflow_uri = URIRef(f"{EX}workflow/wf-1")
    ingestion_uri = URIRef(f"{config_uri}/ingestion")
    triplification_uri = URIRef(f"{config_uri}/triplification")
    storing_uri = URIRef(f"{config_uri}/storing")

    assert (config_uri, RDF.type, FLOW.WorkflowConfiguration) in graph
    assert (config_uri, DCTERMS.identifier, Literal("conf-1")) in graph
    assert (config_uri, RDFS.label, Literal("Example configuration")) in graph
    assert (workflow_uri, FLOW.hasConfiguration, config_uri) in graph

    assert (config_uri, FLOW.hasPart, ingestion_uri) in graph
    assert (config_uri, FLOW.hasPart, triplification_uri) in graph
    assert (config_uri, FLOW.hasPart, storing_uri) in graph
    assert (
        URIRef(f"{ingestion_uri}_endpoint"),
        FLOW.hasValue,
        Literal("ws://localhost:8765/ingestion"),
    ) in graph


def test_configuration_json_converter_builds_airflow_bound_services_payload():
    configuration = make_configuration()
    graph = configuration.as_rdf()
    config_uri = URIRef(f"{EX}workflow/wf-1/config/conf-1")

    result = WorkflowConfigurationJSONConverter(graph).convert(config_uri)
    services = result["bound_services"]

    ingestion = services[str(FLOW.ingestion)]
    assert ingestion["endpoint"] == "ws://localhost:8765/ingestion"
    assert ingestion["data"]["title"] == "Input dataset"
    assert ingestion["data"]["description"] == "Input data"
    assert ingestion["data"]["store"] is True
    assert ingestion["data"]["distributions"] == [
        {
            "id": "source-1",
            "mimetype": "text/csv",
            "accessURL": "https://example.org/data.csv",
        }
    ]

    mapping = services[str(FLOW.mapping)]
    assert mapping["endpoint"] == "ws://localhost:8765/mapping"
    assert mapping["data"]["graphs"] == [
        {
            "id": "knowledge-graph",
            "rmls": [{"uri": "https://example.org/mapping.ttl"}],
        }
    ]

    storing = services[str(FLOW.storing)]
    assert storing["endpoint"] == "ws://localhost:8765/triplestore"


def test_configuration_json_converter_omits_unconfigured_mapping_service():
    configuration = make_configuration()
    configuration.triplification = None
    graph = configuration.as_rdf()
    config_uri = URIRef(f"{EX}workflow/wf-1/config/conf-1")

    services = WorkflowConfigurationJSONConverter(graph).convert(config_uri)["bound_services"]

    assert str(FLOW.mapping) not in services


def test_configuration_json_converter_passes_ingestion_ids_to_preprocessing():
    configuration = make_configuration()
    configuration.preprocessing = {"endpoint": "ws://localhost:8765/preprocessing"}
    graph = configuration.as_rdf()
    config_uri = URIRef(f"{EX}workflow/wf-1/config/conf-1")

    services = WorkflowConfigurationJSONConverter(graph).convert(config_uri)["bound_services"]

    assert services[str(FLOW.preprocessing)]["data"]["ids"] == ["source-1"]
