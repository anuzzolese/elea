import os
import uuid
import logging
import urllib.request
import json

from rdflib import Graph, Dataset
from pyrml import PyRML
from api.api import Mapper, service_registry, DataCollection, DataSource, ComponentInput, ComponentInputBuilder, MissingKeyInDictionary, Reference
from typing import List, Dict

from triplifier.config import MappingConfiguration


class MapperConfiguration():
    INSTANCE = None

    def __init__(self):
        with open('./triplifier/conf/props.json') as f:
            self.__js = json.load(f)

    def get_property(self, prop_name):
        return self.__js[prop_name]

    @classmethod
    def get_instance(cls):
        if not cls.INSTANCE:
            cls.INSTANCE = MapperConfiguration()

        return cls.INSTANCE


class MapperInput(DataCollection):

    def __init__(self, data_sources: List[DataSource], mapping_confs: List[MappingConfiguration]):
        super().__init__(str(uuid.uuid4()), data_sources)
        self.__mapping_confs = mapping_confs

    @property
    def mapping_confs(self) -> MappingConfiguration:
        return self.__mapping_confs

    @staticmethod
    def from_dict(dict: Dict) -> ComponentInput:

        input: DataCollection = ComponentInputBuilder.build(DataCollection, dict)

        logging.info(f'Input contains {dict}')
        if 'graphs' in dict:
            mapping_confs = [MappingConfInput.from_dict(conf) for conf in dict['graphs']]
        else:
            raise MissingKeyInDictionary('graphs')

        return MapperInput(input.data_sources, mapping_confs)


class MappingConfInput(ComponentInput):

    def __init__(self, rml: List[Reference], graph_id: str):
        self.__rml = rml
        self.__graph_id = graph_id

    @property
    def rmls(self) -> List[Reference]:
        return self.__rml

    @property
    def graph_id(self) -> str:
        return self.__graph_id

    @staticmethod
    def from_dict(d: Dict) -> ComponentInput:

        lf = lambda rml_refs: [Reference(rml_ref['uri']) for rml_ref in rml_refs if 'uri' in rml_ref]
        if 'rmls' and 'id' in d:
            return MappingConfInput(lf(d['rmls']), d['id'])
        else:
            return None

@service_registry.register(
    configuration=MapperConfiguration,
)
class PYRMLMapper(Mapper):
    def __init__(
        self,
        configuration: MapperConfiguration
    ):
        self._rml_folder = configuration.get_property('rml.folder')
        self._graphs_folder = configuration.get_property('graphs.folder')
        self._http_endpoint = configuration.get_property('http.endpoint')
        self.__base_uri = "https://w3id.org/whow/rml/"

        logging.info("pyRML engine is active!")

    def do_job(self, input: MapperInput, *args, **kwargs):
        graphs = []

        os.makedirs(self._graphs_folder, exist_ok=True)
        os.makedirs(self._rml_folder, exist_ok=True)

        data = input.data_sources
        mapping_confs = input.mapping_confs

        template_vars = {
            in_data.identifier: in_data.reference.uri
            for in_data in data
        }

        print(f"RML maps: {mapping_confs}")
        print(f"Template vars: {template_vars}")

        for mapping_conf in mapping_confs:
            graph_id = mapping_conf.graph_id
            g = Dataset()

            for rml_map in mapping_conf.rmls:
                rml_map_file = os.path.join(
                    self._rml_folder,
                    f"{uuid.uuid4()}.ttl"
                )

                try:
                    logging.info(f"RML MAP URI {rml_map.uri}")
                    urllib.request.urlretrieve(rml_map.uri, rml_map_file)

                    rml_mapper = PyRML.get_mapper()
                    out_g: Dataset = rml_mapper.convert(
                        rml_map_file,
                        template_vars=template_vars
                    )
                    for gid in out_g.graphs():
                        g += gid

                finally:
                    PyRML.delete_mapper()

                    if os.path.exists(rml_map_file):
                        os.remove(rml_map_file)

            endpoint = (
                self._http_endpoint
                if self._http_endpoint.endswith("/")
                else self._http_endpoint + "/"
            )

            graph_path = os.path.join(self._graphs_folder, f"{graph_id}.nt")
            g.serialize(destination=graph_path, format="nt")

            graphs.append({
                "id": graph_id,
                "uri": f"{endpoint}{graph_id}.nt"
            })

            logging.info(f"Saved graph as {graph_id}.nt")

        return {"graphs": graphs}

    def get_rml(self, mapping_id: str):
        d = Dataset(store="Oxigraph")
        d.open("mappings")

        g = d.get_graph(f"{self.__base_uri}{mapping_id}")

        if not g:
            return f"No RML exists with ID {mapping_id}", 404

        return g

    def save_rml(self, mapping_id: str, mapping_graph: Graph) -> bool:
        d = Dataset(store="Oxigraph")
        d.open("mappings")

        graph_uri = f"{self.__base_uri}{mapping_id}"

        if graph_uri not in d.contexts():
            g = d.add_graph(graph_uri)
            g += mapping_graph
            d.close()
            return True

        d.close()
        return False

    def delete_rml(self, mapping_id: str) -> None:
        d = Dataset(store="Oxigraph")
        d.open("mappings")
        d.remove_context(f"{self.__base_uri}{mapping_id}")
        d.close()

    def get_graph(self, graph_id: str):
        f = os.path.join(self._graphs_folder, graph_id)

        if os.path.exists(f):
            return os.path.abspath(f)
        else:
            return None