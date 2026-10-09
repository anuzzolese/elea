import os
import uuid
import logging
import json
import requests

from rdflib import URIRef, Graph
from rdflib.namespace import DCAT, DCTERMS
from api.api import ComponentConfiguration, service_registry, DataCollection, DataSource, ComponentInput, \
    ComponentInputBuilder, \
    Reference, Ingestion, WebApp
from api.dcat import DCATCatalog, DCATDataset, DCATDistribution, MediaTypeRegistry
from typing import List


@service_registry.register(
    configuration=ComponentConfiguration,
    conf_path='./ingestion/conf/props.json',
    webapp=service_registry.get_provider(WebApp),
)
class SimpleIngestion(Ingestion):
    def __init__(
        self,
        configuration: ComponentConfiguration,
        webapp: WebApp,
    ):
        self._configuration = configuration
        self._data_folder = configuration.get_property('data.folder')
        self._meta_folder = configuration.get_property('meta.folder')
        self._data_catalogue_graph_path = configuration.get_property('data.catalogue.graph_path')
        self._public_base_url = configuration.get_property('ingestion.public_base_url').rstrip('/')

        self.webapp = webapp

        if not os.path.exists(self._meta_folder):
            os.makedirs(self._meta_folder)

        logging.info("pyRML engine is active!")

    def ingest(self, catalog: DCATCatalog):

        data_catalogue_graph: Graph = Graph()
        if os.path.exists(self._data_catalogue_graph_path):
            data_catalogue_graph.parse(self._data_catalogue_graph_path, format="turtle")

        data_catalogue_graph += catalog.to_rdf()

        for dataset in catalog.datasets:
            self.__ingest_dataset(dataset, data_catalogue_graph)

        data_catalogue_graph.serialize(destination=self._data_catalogue_graph_path, format='turtle')

    def get_dataset(self, dataset_id: str):
        f = os.path.join(self._data_folder, dataset_id)

        if os.path.exists(f):
            return os.path.abspath(f)
        else:
            return None

    def __ingest_dataset(self, dataset: DCATDataset, data_catalogue_graph: Graph):

        data_catalogue_graph += dataset.to_rdf()
        for distribution in dataset.distributions:
            self.__ingest_distribution(distribution, data_catalogue_graph)


    def __ingest_distribution(self, distribution: DCATDistribution, data_catalogue_graph: Graph):



        if not os.path.exists(self._data_folder):
            os.makedirs(self._data_folder)

        access_url = distribution.access_urls[0]

        mediatypes = distribution.values(DCAT.mediaType)
        if mediatypes:
            mediatype = mediatypes[0]
        else:
            mediatype = None

        response = requests.get(access_url)

        _id = str(uuid.uuid4())
        file_extension = MediaTypeRegistry.extension(mediatype) if mediatype else None
        file_id = _id + file_extension if file_extension else _id

        file_path = os.path.join(self._data_folder, file_id)
        open(file_path, "wb").write(response.content)

        distribution.access_urls = [URIRef(f'{self._public_base_url}/ingestion/{file_id}')]
        #distribution.access_urls = [URIRef(f'{self._http_endpoint}{file_id}')]

        data_catalogue_graph += distribution.to_rdf()



    def do_job(self, input: ComponentInput):
        return None

    def create_data_collection(self, distributions: List[URIRef]) -> DataCollection:

        data_catalogue_graph: Graph = Graph()
        data_catalogue_graph.parse(self._data_catalogue_graph_path, format="turtle")
        # whow_dc = Namespace("https://w3id.org/whow/onto/dc/")
        # whow_data = Namespace("https://w3id.org/whow/data/")

        # catalogue_id = str(uuid.uuid4())
        # self._data_catalogue_graph.add((URIRef(whow_data + catalogue_id), RDF.type, whow_dc.DataCollection))

        data_sources = []
        for distribution in distributions:

            print(f'Looking for distribution {distribution}')
            url = data_catalogue_graph.value(distribution, DCAT.accessURL, None)

            if url:
                dcterms_identifier = data_catalogue_graph.value(distribution, DCTERMS.identifier, None)
                _id = dcterms_identifier if dcterms_identifier else str(uuid.uuid4())
                file_name = str(uuid.uuid4())
                ds = DataSource(_id, file_name, Reference(str(url)))
                data_sources.append(ds)

        print(f'DataSources {data_sources}')
        dcid = str(uuid.uuid4())
        data_collection: DataCollection = DataCollection(dcid, data_sources)
        data_collection.serialize(os.path.join(self._meta_folder, dcid))

        return data_collection

    def get_data_collection(self, dcid: str) -> DataCollection:
        with open(os.path.join(self._meta_folder, dcid)) as json_file:
            data = json.load(json_file)

            return DataCollection.from_dict(data)

    def delete_data_collection(self, dcid: str) -> None:
        os.remove(os.path.join(self._meta_folder, dcid))

