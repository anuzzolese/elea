from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from rdflib import Graph, Namespace, URIRef, Literal
from rdflib.namespace import RDF, RDFS, XSD, DCTERMS
from SPARQLWrapper import SPARQLWrapper, JSON
import requests

from functools import wraps
import os
import mysql.connector
import time
import hashlib
from slugify import slugify
from store_mgr import TriplestoreManager
from helpers import WorkflowConfigurationBuilder, WorkflowConfiguration, WorkflowBuilder
from namespaces import EX, FLOW


GRAPHDB_URL = os.getenv("GRAPHDB_URL", "http://graphdb:7200")
GRAPHDB_REPOSITORY = os.getenv("GRAPHDB_REPOSITORY", "workflows")

db_config = {
    "host": os.getenv("DB_HOST", "ecmo-db"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "admin"),
    "database": os.getenv("DB_NAME", "ecmo_users")
}

triplestore_mgr = TriplestoreManager(GRAPHDB_URL)

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

def get_db_connection():
    print(db_config)
    for _ in range(10):
        try:
            return mysql.connector.connect(**db_config)
        except mysql.connector.Error:
            time.sleep(2)
    raise Exception("Database not available")


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return render_template("login_required.html"), 401
        return f(*args, **kwargs)
    return wrapper

@app.route("/", methods=["GET"])
def index():
    return redirect(url_for("login"))
    
@app.route("/ontoview", methods=["GET"])
@login_required
def ontoview():
    return render_template("onto-view.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        remember = request.form.get("remember")
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)    
        
        cursor.execute(
            f"SELECT id, username, password_hash, role_id FROM users WHERE username = '{username}'")
        user = cursor.fetchone()
        
        cursor.close()
        conn.close()
	    
        if user:
            encoded_pwd = hashlib.md5(password.encode()).hexdigest()
            if username == user['username'] and encoded_pwd == user['password_hash']:
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role_id"]
                return redirect(url_for("ontoview"))
            else:
                return f"login error: {encoded_pwd} - {user['password_hash']}"

        return render_template("login_failed.html"), 401

    return render_template("login.html")
    
@app.route("/lexicalisation_issue")
@login_required
def lexicalisation_issue():
    lexicalisation = request.args.get("lexicalisation", "")
    axiom = request.args.get("axiom", "")
    issue_id = request.args.get("id", "")

    return render_template(
        "lexicalisation-editor.html",
        lexicalisation=lexicalisation,
        axiom=axiom,
        issue_id=issue_id
    )
    
  
### TOOLKIT

class Activity():
    def __init__(self, name, description, service):
        self.__activity_name = name
        self.__activity_description = description
        self.__service = service
        
    @property
    def activity_name(self):
        return self.__activity_name
        
    @property
    def activity_description(self):
        return self.__activity_description
        
    @property
    def service(self):
        return self.__service

class Workflow():

    def __init__(self, workflow_id: str):
        self.__id = workflow_id
        self.__base_uri = str(EX)
        self.__activities = None
        
    @property
    def workflow_id(self):
        return self.__id
        
    @property
    def name(self):
        return self.__name
        
    @name.setter
    def name(self, name: str):
        self.__name = name
        
    @property
    def description(self):
        return self.__description
    
    @description.setter
    def description(self, description: str):
        self.__description = description
        
    @property
    def base_uri(self):
        return self.__base_uri
        
    @base_uri.setter
    def base_uri(self, base_uri: str):
        self.__base_uri = base_uri
        
    @property
    def graph_uri(self):
        return self.__graph_uri
        
    @graph_uri.setter
    def graph_uri(self, graph_uri: str):
        self.__graph_uri = graph_uri
        
    @property
    def dag_id(self):
        return self.__dag_id
        
    @dag_id.setter
    def dag_id(self, dag_id: str):
        self.__dag_id = dag_id
        
    @property
    def schedule(self):
        return self.__schedule
        
    @schedule.setter
    def schedule(self, schedule: str):
        self.__schedule = schedule
        
    @property
    def retries(self):
        return self.__retries
        
    @retries.setter
    def retries(self, retries: str):
        self.__retries = retries
        
    @property
    def activities(self):
        return self.__activities
        
    @activities.setter
    def activities(self, activities):
        self.__activities = activities


def build_workflow_graph_from_form(workflow: Workflow) -> tuple[Graph, URIRef]:
    """
    Build an RDF graph from the /workflows/create HTML form.
    Returns:
        - rdflib.Graph
        - workflow URI
    """
    if not workflow.workflow_id:
        raise ValueError("workflow_id is required")
    if not workflow.name:
        raise ValueError("workflow_name is required")
        
    base_uri = workflow.base_uri

    base_ns = Namespace(base_uri if base_uri.endswith(("/", "#")) else base_uri + "/")

    g = Graph()
    g.bind("flow", FLOW)
    g.bind("ex", base_ns)
    g.bind("rdfs", RDFS)
    g.bind("dct", DCTERMS)

    workflow_uri = base_ns[f"workflow/{slugify(workflow.workflow_id)}"]

    # Workflow as flow:Plan
    g.add((workflow_uri, RDF.type, FLOW.Plan))
    g.add((workflow_uri, RDFS.label, Literal(workflow.name)))
    g.add((workflow_uri, DCTERMS.identifier, Literal(workflow.workflow_id)))

    if workflow.description:
      g.add((workflow_uri, DCTERMS.description, Literal(workflow.description)))

    # App-level metadata
    if workflow.dag_id:
        g.add((workflow_uri, base_ns["meta/dagId"], Literal(workflow.dag_id)))
    if workflow.schedule:
        g.add((workflow_uri, base_ns["meta/schedule"], Literal(workflow.schedule)))
    if workflow.retries:
        try:
            g.add((workflow_uri, base_ns["meta/retries"], Literal(int(workflow.retries), datatype=XSD.integer)))
        except ValueError:
            g.add((workflow_uri, base_ns["meta/retries"], Literal(workflow.retries)))

    created_steps: list[URIRef] = []
    
    idx = 1
    for activity in workflow.activities:
        step_name = (activity.activity_name or "").strip()
        service_name = (activity.service or "").strip()
        step_desc = (activity.activity_description or "").strip()

        # Skip empty rows
        if not step_name and not service_name and not step_desc:
            continue
            
        step_slug = slugify(step_name) if step_name else f"step_{idx}"
        step_uri = base_ns[f"workflow/{slugify(workflow.workflow_id)}/step/{idx}_{step_slug}"]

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
            #service_uri = base_ns[f"service/{slugify(service_name)}"]
            service_uri = URIRef(service_name)
            g.add((service_uri, RDF.type, FLOW.Service))
            #g.add((service_uri, RDFS.label, Literal(service_name)))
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


@app.route("/toolkit/workflows/create", methods=["GET", "POST"])
@login_required
def workflow_create():
    if request.method == "POST":
        workflow_name = request.form.get("workflow_name", "").strip()
        workflow_id = request.form.get("workflow_id", "").strip()
        description = request.form.get("description", "").strip()
        base_uri = request.form.get("base_uri", "").strip()
        dag_id = request.form.get("dag_id", "").strip()
        schedule = request.form.get("schedule", "@once").strip()
        retries = request.form.get("retries", "1").strip()
        
        workflow = Workflow(workflow_id)
        workflow.name = workflow_name
        workflow.description = description
        workflow.base_uri = base_uri if base_uri else workflow.base_uri
        workflow.dag_id = dag_id
        workflow.schedule = schedule
        workflow.retries = retries

        step_names = request.form.getlist("step_name[]")
        service_names = request.form.getlist("service_name[]")
        step_descriptions = request.form.getlist("step_description[]")
        
        activities = []
        
        for idx, (step_name, service_name, step_desc) in enumerate(
            zip(step_names, service_names, step_descriptions),
            start=1
        ):
            step_name = (step_name or "").strip()
            service_name = (service_name or "").strip()
            step_desc = (step_desc or "").strip()
            activities.append(Activity(step_name, step_desc, service_name))
            

        # Save workflow here

        workflow.activities = activities
        
        g, workflow_uri = build_workflow_graph_from_form(workflow)
        print(g.serialize(format='ttl'), flush=True)
        triplestore_mgr.upload_graph_to_graphdb(g, 'workflows')
        flash("Workflow created successfully.", "success")
        return redirect(url_for("workflows"))

    return render_template("toolkit/workflow-mgr.html", form_data=None)

@app.route("/toolkit/workflows")
@login_required
def workflows():
    flows = triplestore_mgr.query_graphdb_workflows('workflows')
    return render_template("toolkit/workflow-list.html", workflows=flows)
    
@app.route("/toolkit/workflow-delete")
def workflow_delete():
    return None


@app.route("/workflows/<workflow_id>/configurations")
def workflow_configurations(workflow_id):
    workflow = {
        "id": workflow_id,
        "name": "CSV to RDF pipeline",
        "description": "Transforms source data into RDF using a FLOW-compliant workflow definition.",
        "uri": f"https://w3id.org/whow/data/workflow/{workflow_id}",
        "status": "configured",
        "steps_count": 5
    }

    configurations = [
        {
            "id": "cfg-001",
            "name": "Demo dataset configuration",
            "description": "Configuration for the main demo dataset and validation profile.",
            "creator": "andrea",
            "updated_at": "2026-03-24",
            "dag_id": "csv_rdf_pipeline_demo",
            "executions_count": 3,
            "status": "ready"
        },
        {
            "id": "cfg-002",
            "name": "Production ingestion configuration",
            "description": "Configuration for the production ingestion endpoint and RML mappings.",
            "creator": "andrea",
            "updated_at": "2026-03-23",
            "dag_id": "csv_rdf_pipeline_prod",
            "executions_count": 8,
            "status": "ready"
        }
    ]

    return render_template(
        "workflow_configurations.html",
        workflow=workflow,
        configurations=configurations
    )    

@app.route("/toolkit/workflows/<workflow_id>")
@login_required
def workflow_detail(workflow_id):

    workflow: Workflow = WorkflowBuilder.build(workflow_id, triplestore_mgr)
    #workflow = triplestore_mgr.query_graphdb_workflow('workflows', workflow_id)
    #activities = triplestore_mgr.query_graphdb_workflow_activities('workflows', workflow_id)
    
    return render_template("toolkit/workflow.html", workflow=workflow)
    
@app.route("/toolkit/workflows/<workflow_id>/configurations/create", methods=["GET", "POST"])
@login_required
def workflow_configuration_create(workflow_id):
    
    workflow = triplestore_mgr.query_graphdb_workflow('workflows', workflow_id)
    activities = triplestore_mgr.query_graphdb_workflow_activities('workflows', workflow_id)

    if request.method == "POST":
    
        workflow_config: WorkflowConfiguration = WorkflowConfigurationBuilder.from_form(workflow_id, request.form)
        
        triplestore_mgr.upload_graph_to_graphdb(workflow_config.as_rdf(), 'workflows', f'{EX}{workflow_config.workflow_id}_{workflow_config.config_id}')

        print(f'Workflow config {workflow_config}', flush=True)

        # Save configuration here

        return redirect(url_for("workflow_detail", workflow_id=workflow_id))

    return render_template(
        #"toolkit/workflow_configuration_form.html.html",
        'toolkit/workflow_configuration_form.html',
        mode='create',
        workflow=workflow,
        activities=activities,
        form_data=None
    )
    
@app.route("/toolkit/workflows/<workflow_id>/configurations/<config_id>", methods=["GET", "DELETE"])
@login_required
def workflow_configuration_detail(workflow_id, config_id, mode='view'):

    print(f'REQUEST {request.method}', flush=True)
    config_uri: str = f'{EX}workflow/{workflow_id}/config/{config_id}'
    if request.method == "DELETE":
        print('DELETE', flush=True)
        triplestore_mgr.delete_configuration('workflows', config_uri)
        return redirect(url_for("workflow_detail", workflow_id=workflow_id))
    if request.method == "GET":
        _mode = request.args.get('mode')
        mode = _mode.lower() if _mode else mode
        workflow = triplestore_mgr.query_graphdb_workflow('workflows', workflow_id)
        activities = triplestore_mgr.query_graphdb_workflow_activities('workflows', workflow_id)

        config_graph: Graph = triplestore_mgr.get_workflow_configuration('workflows', config_uri)
        workflow_config: WorkflowConfiguration = WorkflowConfigurationBuilder.from_graph(config_graph, workflow_id, config_id)
        #return redirect(url_for("workflow_configurations", workflow_id=workflow_id))
        return render_template(
            'toolkit/workflow_configuration_form.html',
            mode=mode,
            configuration=workflow_config,
            workflow=workflow,
            activities=activities,
            form_data=None
        )
    
    return f"Configuration detail view for {workflow_id} / {config_id}"
    
@app.route(
    "/toolkit/workflows/<workflow_id>/configurations/<config_id>/delete",
    methods=["GET"]
)
def workflow_configuration_delete_confirm(workflow_id, config_id):
    config_uri: str = f'{EX}workflow/{workflow_id}/config/{config_id}'
    workflow: Workflow = triplestore_mgr.query_graphdb_workflow('workflows', workflow_id)
    configuration: WorkflowConfiguration = WorkflowConfigurationBuilder.from_graph(triplestore_mgr.get_workflow_configuration('workflows', config_uri), workflow_id, config_id)

    return render_template(
        "toolkit/workflow_configuration_delete_confirm.html",
        workflow=workflow,
        configuration=configuration,
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=os.getenv("WEB_PORT", "6000"))