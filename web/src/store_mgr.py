from rdflib import Graph, Namespace, URIRef, Literal
from SPARQLWrapper import SPARQLWrapper, JSON, TURTLE
import requests

class TriplestoreManager():

    def __init__(self, endpoint: str):
        self.__endpoint = endpoint
        
    @property
    def endpoint(self):
        return self.__endpoint

    def upload_graph_to_graphdb(self, graph: Graph, repository_id: str, context_graph: str | None = None) -> None:
        """Upload an rdflib graph to GraphDB as Turtle."""
        #url = f"{GRAPHDB_URL.rstrip('/')}/repositories/{repository_id}/statements"
        url = f'{self.endpoint}/repositories/{repository_id}/statements'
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

    def query_graphdb_workflows(self, repository_id: str):
        endpoint = f'{self.endpoint}/repositories/{repository_id}'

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
    
        wrapper = SPARQLWrapper(endpoint)
        wrapper.setReturnFormat(JSON)
        wrapper.setQuery(query)
    
        data = wrapper.queryAndConvert()
    
        workflows = []

        for row in data["results"]["bindings"]:
            workflows.append({
                "uri": row["workflow"]["value"],
                "id": row.get("identifier", {}).get("value", ""),
                "name": row.get("name", {}).get("value", row["workflow"]["value"]),
                "description": row.get("description", {}).get("value", ""),
                "status": "configured",   # optional placeholder until you query real status metadata
                "steps_count": "—",       # optional placeholder
                "last_run": "—",          # optional placeholder
                "owner": "—",             # optional placeholder
                "dag_id": "—",            # optional placeholder
            })

        return workflows
        
        
    def query_graphdb_workflow(self, repository_id: str, workflow_id: str):
        endpoint = f'{self.endpoint}/repositories/{repository_id}'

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

        if workflow and len(configurations)>0:
            workflow.update({'configurations': configurations})

        return workflow
        
    def query_graphdb_workflow_activities(self, repository_id: str, workflow_id: str):
        endpoint = f'{self.endpoint}/repositories/{repository_id}'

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

    def __construct_configuration_graph(self, repository_id: str, config_uri: URIRef) -> Graph:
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

        sparql = SPARQLWrapper(f'{self.endpoint}/repositories/{repository_id}')
        sparql.setQuery(query)
        sparql.setReturnFormat(TURTLE)

        ttl = sparql.query().convert()

        graph = Graph()
        graph.parse(data=ttl, format="turtle")

        return graph

    def __delete_configuration_graph(self, repository_id: str, config_uri: URIRef) -> Graph:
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

        sparql = SPARQLWrapper(f'{self.endpoint}/repositories/{repository_id}')
        sparql.method = 'POST'
        ret = sparql.setQuery(query)


        return ret



    def get_workflow_configuration(self, repository_id: str, config_uri: str) -> Graph:
        return self.__construct_configuration_graph(repository_id, URIRef(config_uri))

    def delete_configuration(self, repository_id: str, config_uri: str) -> bool:
        return self.__delete_configuration_graph(repository_id, URIRef(config_uri))