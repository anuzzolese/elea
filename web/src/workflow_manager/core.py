from dataclasses import dataclass, asdict
from typing import Any, List

import shortuuid
from SPARQLWrapper import TURTLE
from dependency_injector.wiring import inject, Provide
from rdflib import Graph, URIRef, Literal, Namespace, XSD
from rdflib.namespace import DCTERMS, RDF, DCAT, RDFS
import re

from slugify import slugify

from api.api import WorkflowManager, ComponentConfiguration, service_registry, TripleStoreManager, ServiceRegistry, \
    ComponentInput
from store_mgr import TriplestoreManager
from namespaces import EX, FLOW
import requests


# ----------------------------
# Data models
# ----------------------------

@dataclass
class Distribution:
    data_file_id: str
    data_file_type: str
    access_url: str


@dataclass
class GraphMapping:
    graph_id: str
    rml_descriptors: list[str]


@dataclass
class MetadatingConfig:
    graph_id: str
    dataset_id: str
    distribution_id: str
    config_file: str


@dataclass
class WorkflowConfiguration:
    workflow_id: str
    config_id: str
    name: str
    description: str
    ingestion: dict[str, Any] | None
    preprocessing: dict[str, Any] | None
    triplification: dict[str, Any] | None
    metadating: dict[str, Any] | None
    validation: dict[str, Any] | None
    storing: dict[str, Any] | None

    def as_rdf(self) -> Graph:
        g = Graph()

        # Namespaces
        g.bind("flow", FLOW)
        g.bind("dct", DCTERMS)
        g.bind("rdfs", RDFS)
        g.bind("ex", EX)
        g.bind("dcat", DCAT)

        # Main configuration URI
        config_uri = URIRef(f"{EX}workflow/{self.workflow_id}/config/{self.config_id}")

        # Link to workflow (Plan)
        workflow_uri = URIRef(f"{EX}workflow/{self.workflow_id}")

        # --- Core triples ---
        g.add((config_uri, RDF.type, FLOW.WorkflowConfiguration))
        g.add((config_uri, DCTERMS.identifier, Literal(self.config_id)))
        g.add((config_uri, RDFS.label, Literal(self.name)))

        if self.description:
            g.add((config_uri, DCTERMS.description, Literal(self.description)))

        g.add((workflow_uri, FLOW.hasConfiguration, config_uri))

        # --- Ingestion ---
        if self.ingestion:
            ingestion_node = URIRef(f"{config_uri}/ingestion")

            g.add((config_uri, FLOW.hasPart, ingestion_node))
            g.add((ingestion_node, RDF.type, FLOW.ActivityConfiguration))

            ingestion_endpoint = URIRef(f"{ingestion_node}_endpoint")
            g.add((ingestion_node, FLOW.hasSetting, ingestion_endpoint))
            g.add((ingestion_endpoint, RDF.type, FLOW.Setting))
            g.add((ingestion_endpoint, FLOW.hasParameter, FLOW.endpoint))
            g.add((ingestion_endpoint, FLOW.hasValue, Literal(self.ingestion["endpoint"])))

            dataset_node = URIRef(f"{ingestion_node}_dataset")
            g.add((ingestion_node, FLOW.hasSetting, dataset_node))
            g.add((dataset_node, RDF.type, FLOW.Setting))
            # g.add((config_uri, FLOW.hasPart, dataset_node))
            # g.add((dataset_node, RDF.type, FLOW.ActivityConfiguration))

            g.add((dataset_node, DCTERMS.title, Literal(self.ingestion["dataset_title"])))
            if self.ingestion.get("dataset_description"):
                g.add((dataset_node, DCTERMS.description,
                       Literal(self.ingestion["dataset_description"])))

            for d in self.ingestion.get("distributions", []):
                dist_node = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}")
                # g.add((config_uri, FLOW.hasPart, dist_node))
                g.add((ingestion_node, FLOW.hasSetting, dist_node))

                g.add((dist_node, RDF.type, FLOW.Setting))

                dist_id_node = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}_id")
                g.add((dist_node, FLOW.hasSetting, dist_id_node))
                g.add((dist_id_node, RDF.type, FLOW.Setting))
                g.add((dist_id_node, FLOW.hasParameter, DCTERMS.identifier))
                g.add((dist_id_node, FLOW.hasValue, Literal(d["data_file_id"])))

                dist_format_node = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}_format")
                g.add((dist_node, FLOW.hasSetting, dist_format_node))
                g.add((dist_format_node, RDF.type, FLOW.Setting))
                g.add((dist_format_node, FLOW.hasParameter, DCTERMS.format))
                g.add((dist_format_node, FLOW.hasValue, Literal(d["data_file_type"])))

                dist_format_access_url = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}_access_url")
                g.add((dist_node, FLOW.hasSetting, dist_format_access_url))
                g.add((dist_format_access_url, RDF.type, FLOW.Setting))
                g.add((dist_format_access_url, FLOW.hasParameter, DCAT.accessURL))
                g.add((dist_format_access_url, FLOW.hasValue, Literal(d["access_url"])))

        # --- Preprocessing ---
        if self.preprocessing:
            node = URIRef(f"{config_uri}/preprocessing")

            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))

            node_setting = URIRef(f"{node}_endpoint")

            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))

            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.preprocessing["endpoint"])))

        # --- Triplification ---
        if self.triplification:

            node = URIRef(f"{config_uri}/triplification")

            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))

            node_setting = URIRef(f"{node}_endpoint")

            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))

            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.triplification["endpoint"])))

            for gm in self.triplification.get("graph_mappings", []):

                node_gm = URIRef(f"{node}_graph_{gm['graph_id']}")

                g.add((node, FLOW.hasSetting, node_gm))
                g.add((node_gm, RDF.type, FLOW.Setting))

                node_gm_setting = URIRef(f"{node_gm}_id")

                g.add((node_gm_setting, RDF.type, FLOW.Setting))
                g.add((node_gm, FLOW.hasSetting, node_gm_setting))

                g.add((node_gm_setting, FLOW.hasParameter, DCTERMS.identifier))
                g.add((node_gm_setting, FLOW.hasValue, Literal(gm["graph_id"])))

                rmls = 0
                for rml in gm.get("rml_descriptors", []):
                    rmls += 1
                    node_rml_setting = URIRef(f"{node_gm}_rml_{rmls}")

                    g.add((node_rml_setting, RDF.type, FLOW.Setting))
                    g.add((node_gm, FLOW.hasSetting, node_rml_setting))

                    g.add((node_rml_setting, FLOW.hasParameter, FLOW.hasRML))
                    g.add((node_rml_setting, FLOW.hasValue, URIRef(rml)))

        # --- Metadating ---
        if self.metadating:

            node = URIRef(f"{config_uri}/metadating")

            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))

            node_setting = URIRef(f"{node}_endpoint")

            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))

            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.metadating["endpoint"])))

            for mc in self.metadating.get("configs", []):
                meta_node = URIRef(f"{node}_{mc['graph_id']}")
                g.add((node, FLOW.hasSetting, meta_node))
                g.add((meta_node, RDF.type, FLOW.Setting))

                meta_node_graph = URIRef(f"{meta_node}_graph")
                g.add((meta_node_graph, RDF.type, FLOW.Setting))
                g.add((meta_node, FLOW.hasSetting, meta_node_graph))
                g.add((meta_node_graph, FLOW.hasParameter, FLOW.graph))
                g.add((meta_node_graph, FLOW.hasValue, Literal(mc["graph_id"])))

                meta_node_dataset = URIRef(f"{meta_node}_dataset")
                g.add((meta_node_dataset, RDF.type, FLOW.Setting))
                g.add((meta_node, FLOW.hasSetting, meta_node_dataset))
                g.add((meta_node_dataset, FLOW.hasParameter, FLOW.dataset))
                g.add((meta_node_dataset, FLOW.hasValue, Literal(mc["dataset_id"])))

                meta_node_distribution = URIRef(f"{meta_node}_distribution")
                g.add((meta_node_distribution, RDF.type, FLOW.Setting))
                g.add((meta_node, FLOW.hasSetting, meta_node_distribution))
                g.add((meta_node_distribution, FLOW.hasParameter, FLOW.distribution))
                g.add((meta_node_distribution, FLOW.hasValue, Literal(mc["distribution_id"])))

                meta_node_config_file = URIRef(f"{meta_node}_config_file")
                g.add((meta_node_config_file, RDF.type, FLOW.Setting))
                g.add((meta_node, FLOW.hasSetting, meta_node_config_file))
                g.add((meta_node_config_file, FLOW.hasParameter, FLOW.configFile))
                g.add((meta_node_config_file, FLOW.hasValue, Literal(mc["config_file"])))

        # --- Validation ---
        if self.validation:
            node = URIRef(f"{config_uri}/validation")

            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))

            node_setting = URIRef(f"{node}_endpoint")

            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))

            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.validation["endpoint"])))

        # --- Storing ---
        if self.storing:
            node = URIRef(f"{config_uri}/storing")
            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))

            node_setting = URIRef(f"{node}_endpoint")

            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))

            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.storing["endpoint"])))

        return g

    def as_json(self) -> Graph:

        g: Graph = self.as_rdf()

        def setting_values(node: URIRef, parameter: URIRef) -> list[str]:
            values = []

            for setting in g.objects(node, FLOW.hasSetting):
                if (setting, FLOW.hasParameter, parameter) in self.g:
                    for value in self.g.objects(setting, FLOW.hasValue):
                        values.append(str(value))

            return values

        def first_setting_value(node: URIRef, parameter: URIRef) -> str | None:
            values = setting_values(node, parameter)
            return values[0] if values else None

        def find_part_containing(config_uri: URIRef, text: str) -> URIRef | None:
            for part in g.objects(config_uri, FLOW.hasPart):
                if text in str(part):
                    return part
            return None



        config_uri = URIRef(f"{EX}workflow/{self.workflow_id}/config/{self.config_id}")

        result = {
            "bound_services": {}
        }

        # INGESTION

        ingestion = URIRef(f"{config_uri}/ingestion")
        if ingestion:
            dataset = URIRef(f"{config_uri}/ingestion_dataset")

            distributions = []
            for part in g.objects(config_uri, FLOW.hasSetting):
                if "ingestion_dist_" not in str(part):
                    continue

                distributions.append({
                    "id": first_setting_value(part, DCTERMS.identifier),
                    "mimetype": first_setting_value(part, DCTERMS.format),
                    "accessURL": first_setting_value(part, DCAT.accessURL),
                })

            result["bound_services"][str(FLOW.ingestion)] = {
                "endpoint": first_setting_value(ingestion, FLOW.endpoint),
                "data": {
                    "title": str(g.value(dataset, DCTERMS.title) or ""),
                    "description": str(g.value(dataset, DCTERMS.description) or ""),
                    "distributions": distributions,
                    "store": True,
                }
            }

        # PREPROCESSING
        preprocessing = find_part_containing(config_uri, "/preprocessing")
        if preprocessing:
            distribution_ids = []

            if ingestion:
                for part in g.objects(config_uri, FLOW.hasPart):
                    if "ingestion_dist_" not in str(part):
                        continue
                    dist_id = first_setting_value(part, DCTERMS.identifier)
                    if dist_id:
                        distribution_ids.append(dist_id)

            result["bound_services"][str(FLOW.preprocessing)] = {
                "endpoint": first_setting_value(preprocessing, FLOW.endpoint),
                "data": {
                    "ids": distribution_ids
                }
            }

        # MAPPING / TRIPLIFICATION
        #triplification = find_part_containing(config_uri, "/triplification")
        triplification: URIRef = URIRef(f'{config_uri}/triplification')
        if triplification:
            graphs = []

            for graph_node in g.objects(triplification, FLOW.hasSetting):

                graph_id = first_setting_value(graph_node, DCTERMS.identifier)

                rmls = []
                for rml_uri in setting_values(graph_node, FLOW.hasRML):
                    rmls.append({"uri": rml_uri})

                graphs.append({
                    "id": graph_id,
                    "rmls": rmls,
                })

            result["bound_services"][str(FLOW.mapping)] = {
                "endpoint": first_setting_value(triplification, FLOW.endpoint),
                "data": {
                    "graphs": graphs
                }
            }

        # METADATING
        metadating = find_part_containing(config_uri, "/metadating")
        if metadating:
            meta = []

            for meta_node in g.objects(metadating, FLOW.hasPart):
                meta.append({
                    "id": first_setting_value(meta_node, FLOW.graph),
                    "dataset_id": first_setting_value(meta_node, FLOW.dataset),
                    "distribution_id": first_setting_value(meta_node, FLOW.distribution),
                    "configuration": first_setting_value(meta_node, FLOW.configFile),
                })

            result["bound_services"][str(FLOW.metadating)] = {
                "endpoint": first_setting_value(metadating, FLOW.endpoint),
                "data": {
                    "meta": meta
                }
            }

        # VALIDATION
        validation = find_part_containing(config_uri, "/validation")
        if validation:
            result["bound_services"][str(FLOW.validation)] = {
                "endpoint": first_setting_value(validation, FLOW.endpoint)
            }

        # STORING
        storing = find_part_containing(config_uri, "/storing")
        if storing:
            result["bound_services"][str(FLOW.storing)] = {
                "endpoint": first_setting_value(storing, FLOW.endpoint)
            }

        return result

    @staticmethod
    def from_form(workflow_id: str, form) -> "WorkflowConfiguration":

        """
        Parse the POSTed form and return:
        - WorkflowConfiguration object
        - list of validation errors
        """

        errors: list[str] = []

        config_id = WorkflowConfiguration.__required(form, "id", "Configuration ID", errors)
        name = WorkflowConfiguration.__required(form, "name", "Configuration name", errors)
        description = WorkflowConfiguration.__optional(form, "description")

        # Optional sections: present only if the workflow includes them
        ingestion = None
        preprocessing = None
        triplification = None
        metadating = None
        validation = None
        storing = None

        # Ingestion
        if "ingestion-endpoint" in form:
            ingestion_endpoint = WorkflowConfiguration.__required(form, "ingestion-endpoint", "Ingestion endpoint", errors)
            dataset_title = WorkflowConfiguration.__required(form, "ingestion-dataset-title", "Dataset title", errors)
            dataset_description = WorkflowConfiguration.__optional(form, "ingestion-dataset-description")
            distributions = WorkflowConfiguration.__build_distributions(form)

            if not distributions:
                errors.append("At least one ingestion distribution is required.")

            for i, d in enumerate(distributions, start=1):
                if not d.data_file_id:
                    errors.append(f"Distribution #{i}: Data file ID is required.")
                if not d.data_file_type:
                    errors.append(f"Distribution #{i}: Data file type is required.")
                if not d.access_url:
                    errors.append(f"Distribution #{i}: Access URL is required.")

            ingestion = {
                "endpoint": ingestion_endpoint,
                "dataset_title": dataset_title,
                "dataset_description": dataset_description,
                "distributions": [asdict(d) for d in distributions],
            }

        # Preprocessing
        if "preprocessing-endpoint" in form:
            preprocessing_endpoint = WorkflowConfiguration.__required(
                form, "preprocessing-endpoint", "Preprocessing endpoint", errors
            )
            preprocessing = {
                "endpoint": preprocessing_endpoint,
            }

        # Triplification
        if "triplification-endpoint" in form:
            triplification_endpoint = WorkflowConfiguration.__required(
                form, "triplification-endpoint", "Triplification endpoint", errors
            )
            graph_mappings = WorkflowConfiguration.__build_graph_mappings(form)

            if not graph_mappings:
                errors.append("At least one graph mapping is required for triplification.")

            for i, gm in enumerate(graph_mappings, start=1):
                if not gm.graph_id:
                    errors.append(f"Graph mapping #{i}: Graph ID is required.")
                if not gm.rml_descriptors:
                    errors.append(f"Graph mapping #{i}: At least one RML descriptor is required.")

            triplification = {
                "endpoint": triplification_endpoint,
                "graph_mappings": [asdict(gm) for gm in graph_mappings],
            }

        # Metadating
        if "metadating-endpoint" in form:
            metadating_endpoint = WorkflowConfiguration.__required(
                form, "metadating-endpoint", "Metadating endpoint", errors
            )
            meta_configs = WorkflowConfiguration.__build_metadating_configs(form)

            if not meta_configs:
                errors.append("At least one metadating configuration is required.")

            for i, mc in enumerate(meta_configs, start=1):
                if not mc.graph_id:
                    errors.append(f"Metadating config #{i}: Graph ID is required.")
                if not mc.dataset_id:
                    errors.append(f"Metadating config #{i}: Dataset ID is required.")
                if not mc.distribution_id:
                    errors.append(f"Metadating config #{i}: Distribution ID is required.")
                if not mc.config_file:
                    errors.append(f"Metadating config #{i}: INI configuration file is required.")

            metadating = {
                "endpoint": metadating_endpoint,
                "configs": [asdict(mc) for mc in meta_configs],
            }

        # Validation
        if "validation-endpoint" in form:
            validation_endpoint = WorkflowConfiguration.__required(form, "validation-endpoint", "Validation endpoint", errors)
            validation = {
                "endpoint": validation_endpoint,
            }

        # Storing
        # Note: in the uploaded template the "Data storage" block also uses name="validation-endpoint",
        # which collides with the real validation field. That should be fixed in the HTML.
        # Here we support a corrected field name: storing-endpoint
        if "storing-endpoint" in form:
            storing_endpoint = WorkflowConfiguration.__required(form, "storing-endpoint", "Storage endpoint", errors)
            storing = {
                "endpoint": storing_endpoint,
            }

        return WorkflowConfiguration(
            workflow_id=workflow_id,
            config_id=config_id,
            name=name,
            description=description,
            ingestion=ingestion,
            preprocessing=preprocessing,
            triplification=triplification,
            metadating=metadating,
            validation=validation,
            storing=storing,
        )

    # ----------------------------
    # Helpers
    # ----------------------------

    @staticmethod
    def __clean(value: str | None) -> str:
        return (value or "").strip()

    @staticmethod
    def __required(form, field_name: str, label: str, errors: list[str]) -> str:
        value = WorkflowConfiguration.__clean(form.get(field_name))
        if not value:
            errors.append(f"{label} is required.")
        return value

    @staticmethod
    def __optional(form, field_name: str) -> str:
        return WorkflowConfiguration.__clean(form.get(field_name))

    @staticmethod
    def __build_distributions(form) -> list[Distribution]:
        ids = form.getlist("ingestion-data-file-id[]")
        types = form.getlist("ingestion-data-file-type[]")
        urls = form.getlist("ingestion-data-file-url[]")

        max_len = max(len(ids), len(types), len(urls))
        distributions: list[Distribution] = []

        for i in range(max_len):
            data_file_id = WorkflowConfiguration.__clean(ids[i]) if i < len(ids) else ""
            data_file_type = WorkflowConfiguration.__clean(types[i]) if i < len(types) else ""
            access_url = WorkflowConfiguration.__clean(urls[i]) if i < len(urls) else ""

            # Skip fully empty rows
            if not any([data_file_id, data_file_type, access_url]):
                continue

            distributions.append(
                Distribution(
                    data_file_id=data_file_id,
                    data_file_type=data_file_type,
                    access_url=access_url,
                )
            )

        return distributions

    @staticmethod
    def __build_graph_mappings(form) -> list[GraphMapping]:
        graph_ids = form.getlist("triplification-graph-id[]")

        # Fields are named like:
        # triplification-rml[0][]
        # triplification-rml[1][]
        rml_pattern = re.compile(r"^triplification-rml\[(\d+)\]\[\]$")
        rml_by_index: dict[int, list[str]] = {}

        for key in form.keys():
            match = rml_pattern.match(key)
            if not match:
                continue
            idx = int(match.group(1))
            rml_by_index[idx] = [WorkflowConfiguration.__clean(v) for v in form.getlist(key) if WorkflowConfiguration.__clean(v)]

        graph_mappings: list[GraphMapping] = []

        for idx, graph_id in enumerate(graph_ids):
            graph_id = WorkflowConfiguration.__clean(graph_id)
            rmls = rml_by_index.get(idx, [])

            # Skip fully empty rows
            if not graph_id and not rmls:
                continue

            graph_mappings.append(
                GraphMapping(
                    graph_id=graph_id,
                    rml_descriptors=rmls,
                )
            )

        return graph_mappings

    @staticmethod
    def __build_metadating_configs(form) -> list[MetadatingConfig]:
        graph_ids = form.getlist("metadating-graph-id[]")
        dataset_ids = form.getlist("metadating-dataset-id[]")
        distribution_ids = form.getlist("metadating-distribution-id[]")
        config_files = form.getlist("metadating-config[]")

        max_len = max(
            len(graph_ids),
            len(dataset_ids),
            len(distribution_ids),
            len(config_files),
            default=0,
        )

        configs: list[MetadatingConfig] = []

        for i in range(max_len):
            graph_id = WorkflowConfiguration.__clean(graph_ids[i]) if i < len(graph_ids) else ""
            dataset_id = WorkflowConfiguration.__clean(dataset_ids[i]) if i < len(dataset_ids) else ""
            distribution_id = WorkflowConfiguration.__clean(distribution_ids[i]) if i < len(distribution_ids) else ""
            config_file = WorkflowConfiguration.__clean(config_files[i]) if i < len(config_files) else ""

            if not any([graph_id, dataset_id, distribution_id, config_file]):
                continue

            configs.append(
                MetadatingConfig(
                    graph_id=graph_id,
                    dataset_id=dataset_id,
                    distribution_id=distribution_id,
                    config_file=config_file,
                )
            )

        return configs


@dataclass
class Activity():
    activity_name: str
    service: str
    activity_description: str | None


@dataclass
class Workflow():
    workflow_id: str
    name: str
    description: str
    base_uri: str | None
    graph_uri: str | None
    dag_id: str | None
    schedule: str | None
    retries: str | None
    activities: List[Activity] | None
    configurations: List[WorkflowConfiguration] | None

    def as_graph(self) -> tuple[Graph, URIRef]:

        """
        Build an RDF graph from the /workflows/create HTML form.
        Returns:
            - rdflib.Graph
            - workflow URI
        """
        if not self.workflow_id:
            raise ValueError("workflow_id is required")
        if not self.name:
            raise ValueError("workflow_name is required")

        base_uri = self.base_uri

        base_ns = Namespace(base_uri if base_uri.endswith(("/", "#")) else base_uri + "/")

        g = Graph()
        g.bind("flow", FLOW)
        g.bind("ex", base_ns)
        g.bind("rdfs", RDFS)
        g.bind("dct", DCTERMS)

        workflow_uri = base_ns[f"workflow/{slugify(self.workflow_id)}"]

        # Workflow as flow:Plan
        g.add((workflow_uri, RDF.type, FLOW.Plan))
        g.add((workflow_uri, RDFS.label, Literal(self.name)))
        g.add((workflow_uri, DCTERMS.identifier, Literal(self.workflow_id)))

        if self.description:
            g.add((workflow_uri, DCTERMS.description, Literal(self.description)))

        # App-level metadata
        if self.dag_id:
            g.add((workflow_uri, base_ns["meta/dagId"], Literal(self.dag_id)))
        if self.schedule:
            g.add((workflow_uri, base_ns["meta/schedule"], Literal(self.schedule)))
        if self.retries:
            try:
                g.add((workflow_uri, base_ns["meta/retries"], Literal(int(self.retries), datatype=XSD.integer)))
            except ValueError:
                g.add((workflow_uri, base_ns["meta/retries"], Literal(self.retries)))

        created_steps: list[URIRef] = []

        idx = 1
        for activity in self.activities:
            step_name = (activity.activity_name or "").strip()
            service_name = (activity.service or "").strip()
            step_desc = (activity.activity_description or "").strip()

            # Skip empty rows
            if not step_name and not service_name and not step_desc:
                continue

            step_slug = slugify(step_name) if step_name else f"step_{idx}"
            step_uri = base_ns[f"workflow/{slugify(self.workflow_id)}/step/{idx}_{step_slug}"]

            g.add((step_uri, RDF.type, FLOW.Activity))
            g.add((step_uri, DCTERMS.identifier, Literal(f"STEP-{idx:02d}")))

            if step_name:
                g.add((step_uri, RDFS.label, Literal(step_name)))
            if step_desc:
                g.add((step_uri, DCTERMS.description, Literal(step_desc)))

            # Link activity to plan
            g.add((workflow_uri, FLOW.hasActivity, step_uri))
            g.add((step_uri, FLOW.isActivityOf, workflow_uri))

            # Optional service
            if service_name:
                # service_uri = base_ns[f"service/{slugify(service_name)}"]
                service_uri = URIRef(service_name)
                g.add((service_uri, RDF.type, FLOW.Service))
                # g.add((service_uri, RDFS.label, Literal(service_name)))
                g.add((step_uri, FLOW.hasBoundService, service_uri))

            created_steps.append(step_uri)
            idx += 1

        # Sequence the workflow
        if created_steps:
            first_step = created_steps[0]
            last_step = created_steps[-1]

            g.add((workflow_uri, FLOW.hasFirstActivity, first_step))
            g.add((workflow_uri, FLOW.hasLastActivity, last_step))

            for current_step, next_step in zip(created_steps, created_steps[1:]):
                g.add((current_step, FLOW.hasNextActivity, next_step))
                # If you want the inverse explicitly as well:
                g.add((next_step, FLOW.hasPreviousActivity, current_step))

        return g, workflow_uri


class WorkflowBuilder():

    def __init__(self, store_mgr: TriplestoreManager):
        self.__store_mgr = store_mgr

    @classmethod
    def build(cls, workflow_id: str, store_mgr: TriplestoreManager) -> Workflow:
        builder = cls(store_mgr)

        d = builder.__store_mgr.query_graphdb_workflow('workflows', workflow_id)

        configurations = d['configurations'] if 'configurations' in d else None
        return Workflow(d['id'], d['name'], d['description'], base_uri=None, graph_uri=None, dag_id=None,
                        schedule=d['schedule'], retries=d['retries'], activities=d['activities'],
                        configurations=configurations)


class WorkflowConfigurationBuilder():

    def __init__(self, workflow_id: str):
        self.workflow_id = workflow_id
        self._data = {}

    @classmethod
    def from_graph(
            cls,
            graph: Graph,
            workflow_id: str,
            config_id: str,
            base_uri: str = "https://example.org/resource/"
    ) -> "WorkflowConfiguration":

        builder = cls(workflow_id)

        config_uri = URIRef(f"{EX}workflow/{workflow_id}/config/{config_id}")

        name = str(graph.value(config_uri, RDFS.label) or "")
        description = str(graph.value(config_uri, DCTERMS.description) or "")

        def get_setting_value(activity_uri: URIRef, parameter_uri: URIRef) -> str | None:
            for setting in graph.objects(activity_uri, FLOW.hasSetting):
                param = graph.value(setting, FLOW.hasParameter)
                if param == parameter_uri:
                    value = graph.value(setting, FLOW.hasValue)
                    return str(value) if value is not None else None
            return None

        def activity_uri(name: str) -> URIRef:
            return URIRef(f"{config_uri}/{name}")

        # Ingestion
        ingestion_node = activity_uri("ingestion")
        ingestion = None

        if (config_uri, FLOW.hasPart, ingestion_node) in graph:
            dataset_node = URIRef(f"{ingestion_node}_dataset")

            distributions = {}
            for part in graph.objects(ingestion_node, FLOW.hasSetting):
                part_str = str(part)

                if "_dist_" not in part_str:
                    continue

                for distribution_data in graph.objects(part, FLOW.hasSetting):

                    print(f'Distribution: {distribution_data}')

                    data_file_id = get_setting_value(part, DCTERMS.identifier)
                    data_file_type = get_setting_value(part, DCTERMS.format)
                    access_url = get_setting_value(part, DCAT.accessURL)

                    if data_file_id is not None:
                        if data_file_id not in distributions:

                            distributions[data_file_id] = {
                                "data_file_id": data_file_id or "",
                                "data_file_type": data_file_type or "",
                                "access_url": access_url or "",
                            }

            print(f'Distributions: {distributions}')
            ingestion = {
                "endpoint": get_setting_value(ingestion_node, FLOW.endpoint) or "",
                "dataset_title": str(graph.value(dataset_node, DCTERMS.title) or ""),
                "dataset_description": str(graph.value(dataset_node, DCTERMS.description) or ""),
                "distributions": list(distributions.values()),
            }

        # Preprocessing
        preprocessing_node = activity_uri("preprocessing")
        preprocessing = None

        if (config_uri, FLOW.hasPart, preprocessing_node) in graph:
            preprocessing = {
                "endpoint": get_setting_value(preprocessing_node, FLOW.endpoint) or ""
            }

        # Triplification
        triplification_node = activity_uri("triplification")
        triplification = None

        if (config_uri, FLOW.hasPart, triplification_node) in graph:
            graph_mappings = []

            for gm_node in graph.objects(triplification_node, FLOW.hasSetting):
                graph_id = get_setting_value(gm_node, DCTERMS.identifier)

                rml_descriptors = []
                for setting in graph.objects(gm_node, FLOW.hasSetting):
                    param = graph.value(setting, FLOW.hasParameter)
                    if param == FLOW.hasRML:
                        value = graph.value(setting, FLOW.hasValue)
                        if value:
                            rml_descriptors.append(str(value))

                if len(rml_descriptors) > 0:
                    graph_mappings.append({
                        "graph_id": graph_id or "",
                        "rml_descriptors": rml_descriptors,
                    })

            triplification = {
                "endpoint": get_setting_value(triplification_node, FLOW.endpoint) or "",
                "graph_mappings": graph_mappings,
            }

        # Metadating
        metadating_node = activity_uri("metadating")
        metadating = None

        if (config_uri, FLOW.hasPart, metadating_node) in graph:
            configs = []

            for meta_node in graph.objects(metadating_node, FLOW.hasPart):
                configs.append({
                    "graph_id": get_setting_value(meta_node, FLOW.graph) or "",
                    "dataset_id": get_setting_value(meta_node, FLOW.dataset) or "",
                    "distribution_id": get_setting_value(meta_node, FLOW.distribution) or "",
                    "config_file": get_setting_value(meta_node, FLOW.configFile) or "",
                })

            metadating = {
                "endpoint": get_setting_value(metadating_node, FLOW.endpoint) or "",
                "configs": configs,
            }

        # Validation
        validation_node = activity_uri("validation")
        validation = None

        if (config_uri, FLOW.hasPart, validation_node) in graph:
            validation = {
                "endpoint": get_setting_value(validation_node, FLOW.endpoint) or ""
            }

        # Storing
        storing_node = activity_uri("storing")
        storing = None

        if (config_uri, FLOW.hasPart, storing_node) in graph:
            storing = {
                "endpoint": get_setting_value(storing_node, FLOW.endpoint) or ""
            }

        return WorkflowConfiguration(
            workflow_id=workflow_id,
            config_id=config_id,
            name=name,
            description=description,
            ingestion=ingestion,
            preprocessing=preprocessing,
            triplification=triplification,
            metadating=metadating,
            validation=validation,
            storing=storing,
        )

    @classmethod
    def from_form(cls, workflow_id: str, form) -> WorkflowConfiguration:

        builder = cls(workflow_id)

        """
        Parse the POSTed form and return:
        - WorkflowConfiguration object
        - list of validation errors
        """
        errors: list[str] = []

        config_id = builder.__required(form, "id", "Configuration ID", errors)
        name = builder.__required(form, "name", "Configuration name", errors)
        description = builder.__optional(form, "description")

        # Optional sections: present only if the workflow includes them
        ingestion = None
        preprocessing = None
        triplification = None
        metadating = None
        validation = None
        storing = None

        # Ingestion
        if "ingestion-endpoint" in form:
            ingestion_endpoint = builder.__required(form, "ingestion-endpoint", "Ingestion endpoint", errors)
            dataset_title = builder.__required(form, "ingestion-dataset-title", "Dataset title", errors)
            dataset_description = builder.__optional(form, "ingestion-dataset-description")
            distributions = builder.__build_distributions(form)

            if not distributions:
                errors.append("At least one ingestion distribution is required.")

            for i, d in enumerate(distributions, start=1):
                if not d.data_file_id:
                    errors.append(f"Distribution #{i}: Data file ID is required.")
                if not d.data_file_type:
                    errors.append(f"Distribution #{i}: Data file type is required.")
                if not d.access_url:
                    errors.append(f"Distribution #{i}: Access URL is required.")

            ingestion = {
                "endpoint": ingestion_endpoint,
                "dataset_title": dataset_title,
                "dataset_description": dataset_description,
                "distributions": [asdict(d) for d in distributions],
            }

        # Preprocessing
        if "preprocessing-endpoint" in form:
            preprocessing_endpoint = builder.__required(
                form, "preprocessing-endpoint", "Preprocessing endpoint", errors
            )
            preprocessing = {
                "endpoint": preprocessing_endpoint,
            }

        # Triplification
        if "triplification-endpoint" in form:
            triplification_endpoint = builder.__required(
                form, "triplification-endpoint", "Triplification endpoint", errors
            )
            graph_mappings = builder.__build_graph_mappings(form)

            if not graph_mappings:
                errors.append("At least one graph mapping is required for triplification.")

            for i, gm in enumerate(graph_mappings, start=1):
                if not gm.graph_id:
                    errors.append(f"Graph mapping #{i}: Graph ID is required.")
                if not gm.rml_descriptors:
                    errors.append(f"Graph mapping #{i}: At least one RML descriptor is required.")

            triplification = {
                "endpoint": triplification_endpoint,
                "graph_mappings": [asdict(gm) for gm in graph_mappings],
            }

        # Metadating
        if "metadating-endpoint" in form:
            metadating_endpoint = builder.__required(
                form, "metadating-endpoint", "Metadating endpoint", errors
            )
            meta_configs = builder.__build_metadating_configs(form)

            if not meta_configs:
                errors.append("At least one metadating configuration is required.")

            for i, mc in enumerate(meta_configs, start=1):
                if not mc.graph_id:
                    errors.append(f"Metadating config #{i}: Graph ID is required.")
                if not mc.dataset_id:
                    errors.append(f"Metadating config #{i}: Dataset ID is required.")
                if not mc.distribution_id:
                    errors.append(f"Metadating config #{i}: Distribution ID is required.")
                if not mc.config_file:
                    errors.append(f"Metadating config #{i}: INI configuration file is required.")

            metadating = {
                "endpoint": metadating_endpoint,
                "configs": [asdict(mc) for mc in meta_configs],
            }

        # Validation
        if "validation-endpoint" in form:
            validation_endpoint = builder.__required(form, "validation-endpoint", "Validation endpoint", errors)
            validation = {
                "endpoint": validation_endpoint,
            }

        # Storing
        # Note: in the uploaded template the "Data storage" block also uses name="validation-endpoint",
        # which collides with the real validation field. That should be fixed in the HTML.
        # Here we support a corrected field name: storing-endpoint
        if "storing-endpoint" in form:
            storing_endpoint = builder.__required(form, "storing-endpoint", "Storage endpoint", errors)
            storing = {
                "endpoint": storing_endpoint,
            }

        config = WorkflowConfiguration(
            workflow_id=workflow_id,
            config_id=config_id,
            name=name,
            description=description,
            ingestion=ingestion,
            preprocessing=preprocessing,
            triplification=triplification,
            metadating=metadating,
            validation=validation,
            storing=storing,
        )

        return config

    # ----------------------------
    # Helpers
    # ----------------------------

    def __clean(self, value: str | None) -> str:
        return (value or "").strip()

    def __required(self, form, field_name: str, label: str, errors: list[str]) -> str:
        value = self.__clean(form.get(field_name))
        if not value:
            errors.append(f"{label} is required.")
        return value

    def __optional(self, form, field_name: str) -> str:
        return self.__clean(form.get(field_name))

    def __build_distributions(self, form) -> list[Distribution]:
        ids = form.getlist("ingestion-data-file-id[]")
        types = form.getlist("ingestion-data-file-type[]")
        urls = form.getlist("ingestion-data-file-url[]")

        max_len = max(len(ids), len(types), len(urls))
        distributions: list[Distribution] = []

        for i in range(max_len):
            data_file_id = self.__clean(ids[i]) if i < len(ids) else ""
            data_file_type = self.__clean(types[i]) if i < len(types) else ""
            access_url = self.__clean(urls[i]) if i < len(urls) else ""

            # Skip fully empty rows
            if not any([data_file_id, data_file_type, access_url]):
                continue

            distributions.append(
                Distribution(
                    data_file_id=data_file_id,
                    data_file_type=data_file_type,
                    access_url=access_url,
                )
            )

        return distributions

    def __build_graph_mappings(self, form) -> list[GraphMapping]:
        graph_ids = form.getlist("triplification-graph-id[]")

        # Fields are named like:
        # triplification-rml[0][]
        # triplification-rml[1][]
        rml_pattern = re.compile(r"^triplification-rml\[(\d+)\]\[\]$")
        rml_by_index: dict[int, list[str]] = {}

        for key in form.keys():
            match = rml_pattern.match(key)
            if not match:
                continue
            idx = int(match.group(1))
            rml_by_index[idx] = [self.__clean(v) for v in form.getlist(key) if self.__clean(v)]

        graph_mappings: list[GraphMapping] = []

        for idx, graph_id in enumerate(graph_ids):
            graph_id = self.__clean(graph_id)
            rmls = rml_by_index.get(idx, [])

            # Skip fully empty rows
            if not graph_id and not rmls:
                continue

            graph_mappings.append(
                GraphMapping(
                    graph_id=graph_id,
                    rml_descriptors=rmls,
                )
            )

        return graph_mappings

    def __build_metadating_configs(self, form) -> list[MetadatingConfig]:
        graph_ids = form.getlist("metadating-graph-id[]")
        dataset_ids = form.getlist("metadating-dataset-id[]")
        distribution_ids = form.getlist("metadating-distribution-id[]")
        config_files = form.getlist("metadating-config[]")

        max_len = max(
            len(graph_ids),
            len(dataset_ids),
            len(distribution_ids),
            len(config_files),
            default=0,
        )

        configs: list[MetadatingConfig] = []

        for i in range(max_len):
            graph_id = self.__clean(graph_ids[i]) if i < len(graph_ids) else ""
            dataset_id = self.__clean(dataset_ids[i]) if i < len(dataset_ids) else ""
            distribution_id = self.__clean(distribution_ids[i]) if i < len(distribution_ids) else ""
            config_file = self.__clean(config_files[i]) if i < len(config_files) else ""

            if not any([graph_id, dataset_id, distribution_id, config_file]):
                continue

            configs.append(
                MetadatingConfig(
                    graph_id=graph_id,
                    dataset_id=dataset_id,
                    distribution_id=distribution_id,
                    config_file=config_file,
                )
            )

        return configs


@service_registry.register(
    configuration=ComponentConfiguration,
    conf_path='./workflow_manager/conf/props.json',
    store_mgr=service_registry.get_provider(TripleStoreManager))
class WorkflowManagerImpl(WorkflowManager):

    def __init__(self, configuration: ComponentConfiguration, store_mgr: TripleStoreManager):
        self._configuration = configuration
        self.store_mgr = store_mgr

    def workflows_dump(self) -> Graph:
        sparql = '''PREFIX flow: <https://w3id.org/whow/onto/flow/>
                    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
                    PREFIX dct:  <http://purl.org/dc/terms/>
                    
                    CONSTRUCT {
                        ?workflow a flow:Plan ;
                            flow:hasFirstActivity ?first ;
                            flow:hasActivity ?activity ;
                            dct:identifier ?id .
                        ?activity flow:hasNextActivity ?next ;
        	                      flow:hasBoundService ?service .
        	            ?next ?p ?o
                    }
                    WHERE {
                        ?workflow a flow:Plan ;
                            flow:hasFirstActivity ?first ;
                            flow:hasActivity ?activity ;
                            dct:identifier ?id .
                        OPTIONAL {
                            ?activity flow:hasNextActivity ?next ;
        		                      flow:hasBoundService ?service .
        		            ?next ?p ?o
                        }
                    }
                '''
        ttl = self.store_mgr.execute_query(sparql, TURTLE)
        graph = Graph()
        graph.parse(data=ttl, format="turtle")

        return graph


    def workflows(self) -> List:

        query = f"""
            PREFIX flow: <https://w3id.org/whow/onto/flow/>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            PREFIX dct:  <http://purl.org/dc/terms/>

            SELECT ?workflow ?name ?description ?identifier
            WHERE {{
                ?workflow a flow:Plan .

                OPTIONAL {{ ?workflow rdfs:label ?name }}
                OPTIONAL {{ ?workflow dct:description ?description }}
                OPTIONAL {{ ?workflow dct:identifier ?identifier }}
            }}
            ORDER BY LCASE(STR(COALESCE(?name, ?identifier, STR(?workflow))))
            """

        print(f'Store manager: {self.store_mgr}')
        data = self.store_mgr.execute_query(query)

        workflows = []

        for row in data["results"]["bindings"]:
            workflows.append({
                "uri": row["workflow"]["value"],
                "id": row.get("identifier", {}).get("value", ""),
                "name": row.get("name", {}).get("value", row["workflow"]["value"]),
                "description": row.get("description", {}).get("value", ""),
                "status": "configured",  # optional placeholder until you query real status metadata
                "steps_count": "—",  # optional placeholder
                "last_run": "—",  # optional placeholder
                "owner": "—",  # optional placeholder
                "dag_id": "—",  # optional placeholder
            })

        return workflows

    def get_workflow(self, workflow_id: str) -> Workflow:
        query = f"""
                    PREFIX flow: <https://w3id.org/whow/onto/flow/>
                    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
                    PREFIX dct:  <http://purl.org/dc/terms/>
                    PREFIX meta: <https://w3id.org/workflow/meta/>

                    SELECT ?workflow ?name ?description ?identifier ?schedule ?retries (COUNT(?activity) as ?activities)
                    WHERE {{
                        ?workflow a flow:Plan ;
                            dct:identifier '{workflow_id}'

                        OPTIONAL {{ ?workflow rdfs:label ?name }}
                        OPTIONAL {{ ?workflow dct:description ?description }}
                        OPTIONAL {{ ?workflow meta:schedule ?schedule}}
                        OPTIONAL {{ ?workflow meta:retries ?retries}}
                        OPTIONAL {{ ?workflow flow:hasActivity ?activity}}
                    }}
                    GROUP BY ?workflow ?name ?description ?identifier ?schedule ?retries
                    """
        result_set = self.store_mgr.execute_query(query)

        workflow_dict = None
        for row in result_set["results"]["bindings"]:
            workflow_dict = {
                "uri": row["workflow"]["value"],
                "id": workflow_id,
                "name": row.get("name", {}).get("value", row["workflow"]["value"]),
                "description": row.get("description", {}).get("value", ""),
                "schedule": row.get("schedule", {}).get("value", ""),
                "retries": row.get("retries", {}).get("value", ""),
                "activities": row.get("activities", {}).get("value", "")
            }

        query = f"""
                PREFIX flow: <https://w3id.org/whow/onto/flow/>
                PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
                PREFIX dct:  <http://purl.org/dc/terms/>
                PREFIX meta: <https://w3id.org/workflow/meta/>

                SELECT ?configuration ?conf_name ?conf_descr ?conf_id
                WHERE {{
                    ?workflow a flow:Plan ;
                        dct:identifier '{workflow_id}' ;
                        flow:hasConfiguration ?configuration . 
                    ?configuration rdfs:label ?conf_name ;
                                   dct:description ?conf_descr ;
                                   dct:identifier ?conf_id
                }}
                """
        result_set = self.store_mgr.execute_query(query)

        configurations = []
        for row in result_set["results"]["bindings"]:
            config = {
                "uri": row["configuration"]["value"],
                "id": row.get("conf_id", {}).get("value", ""),
                "name": row.get("conf_name", {}).get("value", ""),
                "description": row.get("conf_descr", {}).get("value", "")
            }
            configurations.append(config)

        if workflow_dict and len(configurations) > 0:
            workflow_dict.update({'configurations': configurations})

        configurations = workflow_dict['configurations'] if 'configurations' in workflow_dict else None
        return Workflow(workflow_dict['id'], workflow_dict['name'], workflow_dict['description'], base_uri=None, graph_uri=None, dag_id=None,
                        schedule=workflow_dict['schedule'], retries=workflow_dict['retries'], activities=workflow_dict['activities'],
                        configurations=configurations)

    def workflow_configurations(self,  workflow_id: str):

        query = f"""
            PREFIX flow: <https://w3id.org/whow/onto/flow/>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            PREFIX dct:  <http://purl.org/dc/terms/>
            PREFIX meta: <https://w3id.org/workflow/meta/>

            SELECT ?workflow ?name ?description ?identifier ?schedule ?retries (COUNT(?activity) as ?activities)
            WHERE {{
                ?workflow a flow:Plan ;
                    dct:identifier '{workflow_id}'

                OPTIONAL {{ ?workflow rdfs:label ?name }}
                OPTIONAL {{ ?workflow dct:description ?description }}
                OPTIONAL {{ ?workflow meta:schedule ?schedule}}
                OPTIONAL {{ ?workflow meta:retries ?retries}}
                OPTIONAL {{ ?workflow flow:hasActivity ?activity}}
            }}
            GROUP BY ?workflow ?name ?description ?identifier ?schedule ?retries
            """

        data = self.store_mgr.execute_query(query)

        workflow = None

        for row in data["results"]["bindings"]:
            workflow = {
                "uri": row["workflow"]["value"],
                "id": workflow_id,
                "name": row.get("name", {}).get("value", row["workflow"]["value"]),
                "description": row.get("description", {}).get("value", ""),
                "schedule": row.get("schedule", {}).get("value", ""),
                "retries": row.get("retries", {}).get("value", ""),
                "activities": row.get("activities", {}).get("value", "")
            }

        query = f"""
            PREFIX flow: <https://w3id.org/whow/onto/flow/>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            PREFIX dct:  <http://purl.org/dc/terms/>
            PREFIX meta: <https://w3id.org/workflow/meta/>

            SELECT ?configuration ?conf_name ?conf_descr ?conf_id
            WHERE {{
                ?workflow a flow:Plan ;
                    dct:identifier '{workflow_id}' ;
                    flow:hasConfiguration ?configuration . 
                ?configuration rdfs:label ?conf_name ;
                               dct:description ?conf_descr ;
                               dct:identifier ?conf_id
            }}
            """

        data = self.store_mgr.execute_query(query)

        configurations = []
        for row in data["results"]["bindings"]:
            config = {
                "uri": row["configuration"]["value"],
                "id": row.get("conf_id", {}).get("value", ""),
                "name": row.get("conf_name", {}).get("value", ""),
                "description": row.get("conf_descr", {}).get("value", "")
            }
            configurations.append(config)

        if workflow and len(configurations) > 0:
            workflow.update({'configurations': configurations})

        return workflow

    def workflow_activities(self, workflow_id: str):

        query = f"""
            PREFIX flow: <https://w3id.org/whow/onto/flow/>
            PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
            PREFIX dct:  <http://purl.org/dc/terms/>
            PREFIX meta: <https://w3id.org/workflow/meta/>

            SELECT ?workflow ?activity ?service
            WHERE {{
                ?workflow a flow:Plan ;
                    dct:identifier '{workflow_id}'

                OPTIONAL {{ ?workflow flow:hasActivity ?activity . ?activity flow:hasBoundService ?service}}
            }}
            """

        data = self.store_mgr.execute_query(query)

        activities = []

        for row in data["results"]["bindings"]:
            activities.append({
                "uri": row["activity"]["value"],
                "service": row.get("service", {}).get("value", "")
            })

        return activities

    def get_workflow_configuration(self, configuration_uri: str) -> Graph:
        return self.__construct_configuration_graph(URIRef(configuration_uri))

    def __construct_configuration_graph(self, configuration_uri: URIRef) -> Graph:
        query = f"""
        PREFIX flow: <https://w3id.org/whow/onto/flow/>

        CONSTRUCT {{
          ?s ?p ?o .
        }}
        WHERE {{
          BIND(<{configuration_uri}> AS ?config)

          {{
            ?config ?p ?o .
            BIND(?config AS ?s)
          }}
          UNION
          {{
            ?config flow:hasPart* ?s .
            ?s ?p ?o .
          }}
          UNION
          {{
            ?config flow:hasPart* ?part .
            ?part flow:hasSetting* ?s .
            ?s ?p ?o .
          }}
        }}
        """

        ttl = self.store_mgr.execute_query(query, TURTLE)

        graph = Graph()
        graph.parse(data=ttl, format="turtle")

        return graph


    def execute_workflow(self, workflow_id: str, configuration_id: str):

        configuration_uri = URIRef(f"{EX}workflow/{workflow_id}/config/{configuration_id}")
        workflow_graph: Graph = self.get_workflow_configuration(configuration_uri)

        configuration_json: dict = WorkflowConfigurationJSONConverter(workflow_graph).convert(configuration_uri)

        airflow_dag_id = workflow_id.replace(':', '_').replace('/', '_')

        headers = {'Content-type': 'application/json'}

        print(f'Configuration json: {configuration_json}')

        payload = {
            "conf": configuration_json
        }

        airflow_endpoint : str = self._configuration.get_property('airflow.endpoint')
        airflow_user: str = self._configuration.get_property('airflow.user')
        airflow_pwd: str = self._configuration.get_property('airflow.pwd')
        r = requests.post(url=f'{airflow_endpoint}/api/v1/dags/{airflow_dag_id}/dagRuns',
                          json=payload, headers=headers, auth=(airflow_user, airflow_pwd))
        print(f'Airflow responded {r} for workflow {airflow_endpoint}/api/v1/dags/{airflow_dag_id}/dagRuns')

        r = requests.get(url=f'{airflow_endpoint}/api/v1/dags/{airflow_dag_id}/dagRuns',
                         auth=(airflow_user, airflow_pwd), params={'order_by': '-start_date'})
        data = r.json()

        dag_runs = data['dag_runs']
        if len(dag_runs) > 0:
            dag_run = dag_runs[0]
            state = dag_run['state']
        else:
            state = 'no status'

        return state


        if os.path.exists(config_path):
            with open(config_path, 'r') as f:
                json_obj = json.load(f)
                logging.info(json_obj)
                config_json = {
                    'conf': json_obj
                }

                headers = {'Content-type': 'application/json'}
                r = requests.post(url=f'{self._airflow_endpoint}/api/v1/dags/{airflow_dag_id}/dagRuns',
                                  json=config_json, headers=headers, auth=(self._airflow_user, self._airflow_pwd))
                logging.info(f'Airflow responded {r}')

                return self.dag_status(dag_id)

        else:
            return None


    def do_job(self, input: ComponentInput):
        self.execute_workflow()


class WorkflowConfigurationJSONConverter:

    def __init__(self, graph: Graph):
        self.g = graph

    def setting_values(self, node: URIRef, parameter: URIRef) -> list[str]:
        values = []

        for setting in self.g.objects(node, FLOW.hasSetting):
            if (setting, FLOW.hasParameter, parameter) in self.g:
                for value in self.g.objects(setting, FLOW.hasValue):
                    values.append(str(value))

        return values

    def first_setting_value(self, node: URIRef, parameter: URIRef) -> str | None:
        values = self.setting_values(node, parameter)
        return values[0] if values else None

    def find_part_containing(self, config_uri: URIRef, text: str) -> URIRef | None:
        for part in self.g.objects(config_uri, FLOW.hasPart):
            if text in str(part):
                return part
        return None

    def convert(self, config_uri: str | URIRef) -> dict:
        config_uri: URIRef = URIRef(config_uri)

        result = {
            "bound_services": {}
        }

        # INGESTION
        ingestion = self.find_part_containing(config_uri, "/ingestion")
        print(f"WF 2 Json {ingestion} - {config_uri}")
        if ingestion:
            dataset = URIRef(f'{ingestion}_dataset')

            distributions = []
            for part in self.g.objects(ingestion, FLOW.hasSetting):
                if "ingestion_dist_" not in str(part):
                    continue

                distributions.append({
                    "id": self.first_setting_value(part, DCTERMS.identifier),
                    "mimetype": self.first_setting_value(part, DCTERMS.format),
                    "accessURL": self.first_setting_value(part, DCAT.accessURL),
                })

            result["bound_services"][str(FLOW.ingestion)] = {
                "endpoint": self.first_setting_value(ingestion, FLOW.endpoint),
                "data": {
                    "title": str(self.g.value(dataset, DCTERMS.title) or ""),
                    "description": str(self.g.value(dataset, DCTERMS.description) or ""),
                    "distributions": distributions,
                    "store": True,
                }
            }

        # PREPROCESSING
        preprocessing = self.find_part_containing(config_uri, "/preprocessing")
        if preprocessing:
            distribution_ids = []

            if ingestion:
                for part in self.g.objects(config_uri, FLOW.hasPart):
                    if "ingestion_dist_" not in str(part):
                        continue
                    dist_id = self.first_setting_value(part, DCTERMS.identifier)
                    if dist_id:
                        distribution_ids.append(dist_id)

            result["bound_services"][str(FLOW.preprocessing)] = {
                "endpoint": self.first_setting_value(preprocessing, FLOW.endpoint),
                "data": {
                    "ids": distribution_ids
                }
            }

        # MAPPING / TRIPLIFICATION
        triplification = URIRef(f"{config_uri}/triplification")
        if triplification:
            graphs = []

            for graph_node in self.g.objects(triplification, FLOW.hasSetting):
                graph_id = self.first_setting_value(graph_node, DCTERMS.identifier)

                if graph_id:
                    rmls = []
                    for rml_uri in self.setting_values(graph_node, FLOW.hasRML):
                        rmls.append({"uri": rml_uri})


                    graphs.append({
                        "id": graph_id,
                        "rmls": rmls,
                    })

            result["bound_services"][str(FLOW.mapping)] = {
                "endpoint": self.first_setting_value(triplification, FLOW.endpoint),
                "data": {
                    "graphs": graphs
                }
            }

        # METADATING
        metadating = self.find_part_containing(config_uri, "/metadating")
        if metadating:
            meta = []

            for meta_node in self.g.objects(metadating, FLOW.hasPart):
                meta.append({
                    "id": self.first_setting_value(meta_node, FLOW.graph),
                    "dataset_id": self.first_setting_value(meta_node, FLOW.dataset),
                    "distribution_id": self.first_setting_value(meta_node, FLOW.distribution),
                    "configuration": self.first_setting_value(meta_node, FLOW.configFile),
                })

            result["bound_services"][str(FLOW.metadating)] = {
                "endpoint": self.first_setting_value(metadating, FLOW.endpoint),
                "data": {
                    "meta": meta
                }
            }

        # VALIDATION
        validation = self.find_part_containing(config_uri, "/validation")
        if validation:
            result["bound_services"][str(FLOW.validation)] = {
                "endpoint": self.first_setting_value(validation, FLOW.endpoint)
            }

        # STORING
        storing = self.find_part_containing(config_uri, "/storing")
        if storing:
            result["bound_services"][str(FLOW.storing)] = {
                "endpoint": self.first_setting_value(storing, FLOW.endpoint)
            }

        return result