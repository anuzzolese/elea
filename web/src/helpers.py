from dataclasses import dataclass, asdict
from typing import Any, List
from rdflib import Graph, URIRef, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, DCAT, RDFS
import re

from store_mgr import TriplestoreManager
from namespaces import EX, FLOW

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
            #g.add((config_uri, FLOW.hasPart, dataset_node))
            #g.add((dataset_node, RDF.type, FLOW.ActivityConfiguration))
            

            g.add((dataset_node, DCTERMS.title, Literal(self.ingestion["dataset_title"])))
            if self.ingestion.get("dataset_description"):
                g.add((dataset_node, DCTERMS.description,
                       Literal(self.ingestion["dataset_description"])))
            
            for d in self.ingestion.get("distributions", []):
                dist_node = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}")
                #g.add((config_uri, FLOW.hasPart, dist_node))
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
                
                dist_format_access_url = URIRef(f"{ingestion_node}_dist_{d['data_file_id']}_format")
                g.add((dist_node, FLOW.hasSetting, dist_format_access_url))
                g.add((dist_format_access_url, RDF.type, FLOW.Setting))
                g.add((dist_format_access_url, FLOW.hasParameter, DCAT.accessURL))
                g.add((dist_format_access_url, FLOW.hasValue, Literal(d["data_file_type"])))
    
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
                    
                    g.add((node_gm_setting, FLOW.hasParameter, FLOW.hasRML))
                    g.add((node_gm_setting, FLOW.hasValue, URIRef(rml)))
    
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
            g.add((config_uri, FLOW.hasPart, node))
            g.add((node, RDF.type, FLOW.ActivityConfiguration))
            
            node_setting = URIRef(f"{node}_endpoint")
            
            g.add((node_setting, RDF.type, FLOW.Setting))
            g.add((node, FLOW.hasSetting, node_setting))
    
            g.add((node_setting, FLOW.hasParameter, FLOW.endpoint))
            g.add((node_setting, FLOW.hasValue, Literal(self.storing["endpoint"])))
        
    
        return g
    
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


class WorkflowBuilder():

    def __init__(self, store_mgr: TriplestoreManager):
        self.__store_mgr = store_mgr
        
    @classmethod
    def build(cls, workflow_id: str, store_mgr: TriplestoreManager) -> Workflow:
    
        builder = cls(store_mgr)
    
        d = builder.__store_mgr.query_graphdb_workflow('workflows', workflow_id)
        
        configurations = d['configurations'] if 'configurations' in d else None
        return Workflow(d['id'], d['name'], d['description'], base_uri=None, graph_uri=None, dag_id=None, schedule=d['schedule'], retries=d['retries'], activities=d['activities'], configurations=configurations)    
    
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

            distributions = []

            for part in graph.objects(config_uri, FLOW.hasPart):
                part_str = str(part)

                if "_dist_" not in part_str:
                    continue

                data_file_id = get_setting_value(part, DCTERMS.identifier)
                data_file_type = get_setting_value(part, DCTERMS.format)
                access_url = get_setting_value(part, DCAT.accessURL)

                distributions.append({
                    "data_file_id": data_file_id or "",
                    "data_file_type": data_file_type or "",
                    "access_url": access_url or "",
                })

            ingestion = {
                "endpoint": get_setting_value(ingestion_node, FLOW.endpoint) or "",
                "dataset_title": str(graph.value(dataset_node, DCTERMS.title) or ""),
                "dataset_description": str(graph.value(dataset_node, DCTERMS.description) or ""),
                "distributions": distributions,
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

            for gm_node in graph.objects(triplification_node, FLOW.hasPart):
                graph_id = get_setting_value(gm_node, DCTERMS.identifier)

                rml_descriptors = []
                for setting in graph.objects(gm_node, FLOW.hasSetting):
                    param = graph.value(setting, FLOW.hasParameter)
                    if param == FLOW.hasRML:
                        value = graph.value(setting, FLOW.hasValue)
                        if value:
                            rml_descriptors.append(str(value))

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