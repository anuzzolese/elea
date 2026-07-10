import os
import urllib

from rdflib import Graph, URIRef
from SPARQLWrapper import SPARQLWrapper, JSON, TURTLE
import requests

from api.api import service_registry, ComponentConfiguration, ComponentInput, TripleStoreManager


@service_registry.register(configuration=ComponentConfiguration, conf_path='./store_manager/conf/props.json')
class GraphDBManager(TripleStoreManager):

    def __init__(self, configuration: ComponentConfiguration):
        self.__endpoint = configuration.get_property('store.url')
        self.__repository_id = configuration.get_property('store.repository')
        self.__graph_folder = configuration.get_property('graph.folder')
        if not os.path.exists(self.__graph_folder):
            os.makedirs(self.__graph_folder)

    @property
    def endpoint(self):
        return self.__endpoint

    @property
    def repository_id(self):
        return self.__repository_id

    def do_job(self, input: ComponentInput):
        if 'graphs' in input:
            files = []
            for graph in input['graphs']:
                graph_id = graph['id']
                uri: str = graph['uri']
                pos = uri.rfind('/')
                filename = uri[pos + 1:]

                g = Graph()

                print(f'Downloading {uri}')
                g.parse(uri, format='nt')

                self.upload_graph_to_graphdb(g,
                                             repository='data')

            for f in files:
                os.remove(f)

        if 'metadata' in input:
            files = []
            for graph in input['metadata']:
                uri: str = graph['uri']
                pos = uri.rfind('/')
                filename = uri[pos + 1:]

                f = os.path.join(self._graph_folder, f'{filename}.nt')

                opener = urllib.request.build_opener()
                opener.addheaders = [('Accept', 'application/n-triples')]
                urllib.request.install_opener(opener)

                urllib.request.urlretrieve(uri, f)

                print(f'Downloaded {uri} to {f}')
                files.append(f)

            self.load_graphs('metadata')

            for f in files:
                os.remove(f)

        return True

    def execute_query(self, sparql_query: str, _format: str = JSON) -> "QueryResult.ConvertResult":
        endpoint = f'{self.endpoint}/repositories/{self.repository_id}'

        wrapper = SPARQLWrapper(endpoint)
        wrapper.setReturnFormat(_format)
        wrapper.setQuery(sparql_query)

        return wrapper.queryAndConvert()

    def upload_graph_to_graphdb(self, graph: Graph, context_graph: str | None = None, repository: str | None = None) -> None:
        """Upload an rdflib graph to GraphDB as Turtle."""

        if not repository:
            repository = self.repository_id
        url = f'{self.endpoint}/repositories/{repository}/statements'
        params = {}

        if context_graph:
            params["context"] = f"<{context_graph}>"

        ttl = graph.serialize(format="turtle")

        response = requests.post(
            url,
            params=params,
            data=ttl.encode("utf-8"),
            headers={"Content-Type": "text/turtle"},
            timeout=30,
        )
        response.raise_for_status()

    def query_graphdb_workflow(self, workflow_id: str):
        endpoint = f'{self.endpoint}/repositories/{self.repository_id}'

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

        wrapper = SPARQLWrapper(endpoint)
        wrapper.setReturnFormat(JSON)
        wrapper.setQuery(query)

        data = wrapper.queryAndConvert()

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

        wrapper.setQuery(query)
        data = wrapper.queryAndConvert()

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

    def query_graphdb_workflow_activities(self, workflow_id: str):
        endpoint = f'{self.endpoint}/repositories/{self.repository_id}'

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

        wrapper = SPARQLWrapper(endpoint)
        wrapper.setReturnFormat(JSON)
        wrapper.setQuery(query)

        data = wrapper.queryAndConvert()

        activities = []

        for row in data["results"]["bindings"]:
            activities.append({
                "uri": row["activity"]["value"],
                "service": row.get("service", {}).get("value", "")
            })

        return activities

    def __construct_configuration_graph(self, config_uri: URIRef) -> Graph:
        query = f"""
        PREFIX flow: <https://w3id.org/whow/onto/flow/>

        CONSTRUCT {{
          ?s ?p ?o .
        }}
        WHERE {{
          BIND(<{config_uri}> AS ?config)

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
            ?part flow:hasSetting ?s .
            ?s ?p ?o .
          }}
        }}
        """

        sparql = SPARQLWrapper(f'{self.endpoint}/repositories/{self.repository_id}')
        sparql.setQuery(query)
        sparql.setReturnFormat(TURTLE)

        ttl = sparql.query().convert()

        graph = Graph()
        graph.parse(data=ttl, format="turtle")

        return graph

    def __delete_configuration_graph(self, config_uri: URIRef) -> Graph:
        query = f"""
        PREFIX flow: <https://w3id.org/whow/onto/flow/>

        DELETE {{
          ?s ?p ?o .
        }}
        WHERE {{
          BIND(<{config_uri}> AS ?config)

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
            ?part flow:hasSetting+ ?s .
            ?s ?p ?o .
          }}
        }}
        """

        sparql = SPARQLWrapper(f'{self.endpoint}/repositories/{self.repository_id}')
        sparql.method = 'POST'
        ret = sparql.setQuery(query)

        return ret

    def get_workflow_configuration(self, config_uri: str) -> Graph:
        return self.__construct_configuration_graph(self.repository_id, URIRef(config_uri))

    def delete_configuration(self, config_uri: str) -> bool:
        return self.__delete_configuration_graph(self.repository_id, URIRef(config_uri))