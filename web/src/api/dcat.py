from abc import ABC, abstractmethod
from typing import List
from rdflib import URIRef, Graph, Literal
from rdflib.namespace  import DCAT, DCTERMS, RDF, Namespace, DefinedNamespace
import uuid


class WHOWFlow(DefinedNamespace):
    hasFirstActivity: URIRef
    hasLastActivity: URIRef
    hasActivity: URIRef
    hasBoundService: URIRef
    isBoundServiceOf: URIRef

    hasNextActivity: URIRef
    hasPreviousActivity: URIRef

    Plan: URIRef
    Activity: URIRef
    Service: URIRef

    ingestion: URIRef
    preprocessing: URIRef
    triplification: URIRef
    linking: URIRef
    reasoning: URIRef
    storage: URIRef

    text_csv: URIRef
    text_tsv: URIRef
    application_vnd_ms_excel: URIRef
    application_json: URIRef
    application_xml: URIRef

    _NS = Namespace("https://w3id.org/whow/onto/flow/")


class MediaTypeRegistry(object):
    REGISTRY = {
        WHOWFlow.text_csv: '.csv',
        WHOWFlow.text_tsv: '.tsv',
        WHOWFlow.application_vnd_ms_excel: '.xlsx',
        WHOWFlow.application_json: '.json',
        WHOWFlow.application_xml: '.xml',
    }

    @classmethod
    def extension(cls, mediatype: URIRef):
        if mediatype in cls.REGISTRY:
            return cls.REGISTRY[mediatype]
        else:
            return None

class DCATObject(ABC):

    def __init__(self, _id: URIRef, **kwargs):

        self._id = _id
        self._values = kwargs

    @property
    def identifier(self):
        return self._id

    def values(self, predicate: URIRef):

        key = str(predicate)
        return self._values[key] if key in self._values else None

    def to_rdf(self):

        g = Graph()
        for pred, objs in self._values.items():
            for obj in objs:
                if isinstance(obj, DCATObject):
                    g += obj.to_rdf()
                    g.add((self.identifier, pred, obj.identifier))
                else:
                    try:
                        g.add((self.identifier, pred, obj))
                    except Exception as e:
                        print(f'Object {obj} with type {type(obj)}')
                        raise e

        return g


class DCATCatalog(DCATObject):

    def __init__(self, descriptions: List[Literal], titles: List[Literal], _id: URIRef = None, **kwargs):

        _id = _id if _id else URIRef('https://w3id.org/whow/data/catalog/' + str(uuid.uuid4()))
        super().__init__(_id, **kwargs)
        self._values[DCTERMS.description] = descriptions
        self._values[DCTERMS.title] = titles

    @property
    def datasets(self):
        return self._values[DCAT.dataset] if self._values[DCAT.dataset] else None

    @staticmethod
    def from_rdf(catalog_iri: URIRef, dcat_graph: Graph):

        descriptions = [description for description in dcat_graph.objects(catalog_iri, DCTERMS.description)]
        titles = [title for title in dcat_graph.objects(catalog_iri, DCTERMS.title)]

        pobjs = dcat_graph.predicate_objects(catalog_iri)

        params = dict()

        for pobj in pobjs:
            p = pobj[0]
            obj = pobj[1]

            if p not in params:
                params[p] = []

            if p == DCAT.dataset:
                obj = DCATDataset.from_rdf(obj, dcat_graph)

            params[p].append(obj)

        return DCATCatalog(descriptions, titles, catalog_iri, **params)

    def to_rdf(self):

        g = super().to_rdf()
        g.add((self._id, RDF.type, DCAT.Catalog))

        return g


class DCATDataset(DCATObject):

    def __init__(self, descriptions: List[Literal], titles: List[Literal], _id: URIRef = None, **kwargs):
        _id = _id if _id else URIRef('https://w3id.org/whow/data/dataset/' + str(uuid.uuid4()))
        super().__init__(_id, **kwargs)
        self._values[DCTERMS.description] = descriptions
        self._values[DCTERMS.title] = titles

    @property
    def descriptions(self):
        return self._values[DCTERMS.description]

    @property
    def titles(self):
        return self._values[DCTERMS.title]

    @property
    def distributions(self):
        return self._values[DCAT.distribution] if self._values[DCAT.distribution] else None

    @staticmethod
    def from_rdf(dataset_iri: URIRef, dcat_graph: Graph):

        descriptions = [description for description in dcat_graph.objects(dataset_iri, DCTERMS.description)]
        titles = [title for title in dcat_graph.objects(dataset_iri, DCTERMS.title)]

        pobjs = dcat_graph.predicate_objects(dataset_iri)

        params = dict()

        for pobj in pobjs:
            p = pobj[0]
            obj = pobj[1]

            if p not in params:
                params[p] = []

            if p == DCAT.distribution:
                obj = DCATDistribution.from_rdf(obj, dcat_graph)

            params[p].append(obj)

        return DCATDataset(descriptions, titles, dataset_iri, **params)

    def to_rdf(self):

        g = super().to_rdf()
        g.add((self._id, RDF.type, DCAT.Dataset))

        return g


class DCATDistribution(DCATObject):

    def __init__(self, access_urls: List[URIRef], _id: URIRef = None, **kwargs):
        _id = _id if _id else URIRef('https://w3id.org/whow/data/distribution/' + str(uuid.uuid4()))
        super().__init__(_id, **kwargs)
        self._values[DCAT.accessURL] = access_urls

    @property
    def access_urls(self) -> List[URIRef]:
        return self._values[DCAT.accessURL]

    @access_urls.setter
    def access_urls(self, access_urls: URIRef):
        self._values[DCAT.accessURL] = access_urls

    @staticmethod
    def from_rdf(distribution_iri: URIRef, dcat_graph: Graph):

        access_urls = [access_url for access_url in dcat_graph.objects(distribution_iri, DCAT.accessURL)]

        pobjs = dcat_graph.predicate_objects(distribution_iri)

        params = dict()

        for pobj in pobjs:
            p = pobj[0]
            obj = pobj[1]

            if p not in params:
                params[p] = []

            params[p].append(obj)

        return DCATDistribution(access_urls, distribution_iri, **params)

    def to_rdf(self):

        g = super().to_rdf()
        g.add((self._id, RDF.type, DCAT.Distribution))

        return g


class DCATDistributionCollection():

    def __init__(self, _id: str, title: str, description: str, distributions: List[DCATDistribution]):
        self.__id = _id
        self.__title = title
        self.__description = description
        self.__distributions = distributions

    @property
    def identifier(self) -> str:
        return self.__id

    @property
    def title(self) -> str:
        return self.__title

    @property
    def description(self) -> str:
        return self.__description

    @property
    def distributions(self) -> List[DCATDistribution]:
        return self.__distributions

    def add_distribution(self, distribution: DCATDistribution) -> None:
        self.__distributions.append(distribution)