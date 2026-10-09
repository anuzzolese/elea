from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, XSD

from namespaces import EX, FLOW
from workflow_manager.core import Activity, Workflow


def test_workflow_as_graph_serializes_plan_activities_services_and_order():
    workflow = Workflow(
        workflow_id="example-workflow",
        name="Example workflow",
        description="A small semantic workflow",
        base_uri=str(EX),
        graph_uri=None,
        dag_id="example_dag",
        schedule="@daily",
        retries="2",
        activities=[
            Activity("Ingestion", str(FLOW.ingestion), "Acquire source data"),
            Activity("Triplification", str(FLOW.mapping), "Generate RDF"),
            Activity("Storage", str(FLOW.storing), "Store RDF"),
        ],
        configurations=None,
    )

    graph, workflow_uri = workflow.as_graph()

    assert (workflow_uri, RDF.type, FLOW.Plan) in graph
    assert (workflow_uri, RDFS.label, Literal("Example workflow")) in graph
    assert (workflow_uri, DCTERMS.identifier, Literal("example-workflow")) in graph
    assert (workflow_uri, DCTERMS.description, Literal("A small semantic workflow")) in graph
    assert (workflow_uri, EX["meta/dagId"], Literal("example_dag")) in graph
    assert (workflow_uri, EX["meta/schedule"], Literal("@daily")) in graph
    assert (workflow_uri, EX["meta/retries"], Literal(2, datatype=XSD.integer)) in graph

    activities = list(graph.objects(workflow_uri, FLOW.hasActivity))
    assert len(activities) == 3

    first = graph.value(workflow_uri, FLOW.hasFirstActivity)
    last = graph.value(workflow_uri, FLOW.hasLastActivity)
    middle = graph.value(first, FLOW.hasNextActivity)

    assert first in activities
    assert middle in activities
    assert last in activities
    assert graph.value(middle, FLOW.hasPreviousActivity) == first
    assert graph.value(middle, FLOW.hasNextActivity) == last
    assert graph.value(last, FLOW.hasPreviousActivity) == middle

    assert graph.value(first, FLOW.hasBoundService) == URIRef(str(FLOW.ingestion))
    assert graph.value(middle, FLOW.hasBoundService) == URIRef(str(FLOW.mapping))
    assert graph.value(last, FLOW.hasBoundService) == URIRef(str(FLOW.storing))


def test_workflow_as_graph_skips_completely_empty_activity_rows():
    workflow = Workflow(
        workflow_id="example-workflow",
        name="Example workflow",
        description="",
        base_uri=str(EX),
        graph_uri=None,
        dag_id=None,
        schedule=None,
        retries=None,
        activities=[Activity("", "", "")],
        configurations=None,
    )

    graph, workflow_uri = workflow.as_graph()

    assert list(graph.objects(workflow_uri, FLOW.hasActivity)) == []
    assert graph.value(workflow_uri, FLOW.hasFirstActivity) is None
    assert graph.value(workflow_uri, FLOW.hasLastActivity) is None
