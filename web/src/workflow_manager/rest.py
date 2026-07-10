from dependency_injector.wiring import inject
from flask import render_template, request, flash, redirect, url_for, Response, abort
from flask.views import MethodView
from rdflib import Graph, Dataset

from api.api import service_registry, WorkflowManager, login_required, TripleStoreManager, RDF_MIME_TYPES
from api.namespaces import EX

from app import triplestore_mgr, workflows
from workflow_manager.core import Workflow, Activity, WorkflowConfiguration, WorkflowConfigurationBuilder


@service_registry.register_view(
        rule="/workflows",
        endpoint="workflows",
        methods=["GET"],
        blueprint_name="workflow_manager",
        import_name=__name__,
        template_folder="./workflow_manager/templates",
        workflow_mgr=service_registry.get_provider(WorkflowManager),
    )
class Workflows(MethodView):

    def __init__(self, workflow_mgr):
        self.workflow_mgr : WorkflowManager = workflow_mgr

    @login_required
    def get(self):
        mime_types = [ctype for ctype in request.accept_mimetypes.values()]

        if len(mime_types) == 0:
            mime_types = ['text/turtle']

        #if any(item.startswith('text/html') for item in mime_types):
        if request.accept_mimetypes.best_match(["text/html"]):
            flows = self.workflow_mgr.workflows()
            return render_template("./workflows/workflow-list.html",
                                   workflows=flows)

        # RDF requested
        best = request.accept_mimetypes.best_match(
            list(RDF_MIME_TYPES.keys())
        )
        if best:
            workflows_graph: Graph = self.workflow_mgr.workflows_dump()

            return Response(
                workflows_graph.serialize(format=RDF_MIME_TYPES[best]),
                mimetype=best,
                status=200,
            )

        return Response(status=406)


@service_registry.register_view(
        rule="/workflow",
        endpoint="workflow",
        methods=["GET", "POST"],
        blueprint_name="workflow_manager",
        import_name=__name__,
        template_folder="./workflow_manager/templates",
        workflow_mgr=service_registry.get_provider(WorkflowManager),
        triplestore_mgr=service_registry.get_provider(TripleStoreManager),
    )
class WorkflowWeb(MethodView):

    def __init__(self, workflow_mgr: WorkflowManager, triplestore_mgr: TripleStoreManager):
        self.workflow_mgr : WorkflowManager = workflow_mgr
        self.triplestore_mgr : TripleStoreManager = triplestore_mgr

    @login_required
    def get(self):

        return render_template("workflows/workflow-mgr.html", form_data=None)

    @login_required
    def post(self):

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

        g, workflow_uri = workflow.as_graph()
        print(g.serialize(format='ttl'), flush=True)
        triplestore_mgr.upload_graph_to_graphdb(g, 'workflows')
        flash("Workflow created successfully.", "success")
        return redirect(url_for("workflows"))


@service_registry.register_view(
    rule="/workflows/<workflow_id>",
    endpoint="workflow_detail",
    methods=["GET", "DELETE"],
    blueprint_name="workflow_manager",
    import_name=__name__,
    template_folder="./workflow_manager/templates",
    triplestore_mgr=service_registry.get_provider(TripleStoreManager),
    workflow_mgr=service_registry.get_provider(WorkflowManager),
)
class WorkflowDetailWeb(MethodView):

    def __init__(self, triplestore_mgr: TripleStoreManager, workflow_mgr: WorkflowManager):
        self.triplestore_mgr = triplestore_mgr
        self.workflow_mgr = workflow_mgr

    def get(self, workflow_id):
        workflow = self.workflow_mgr.get_workflow(workflow_id)

        return render_template(
            "workflows/workflow.html",
            workflow=workflow,
        )

    def delete(self, workflow_id):
        return None


@service_registry.register_view(
    rule="/workflow/<workflow_id>/configuration/create",
    endpoint="workflow_configuration_create",
    methods=["GET", "POST"],
    blueprint_name="workflow_manager",
    import_name=__name__,
    template_folder="./workflow_manager/templates",
    triplestore_mgr=service_registry.get_provider(TripleStoreManager),
    workflow_mgr=service_registry.get_provider(WorkflowManager),
)
class WorkflowConfigurationCreateWeb(MethodView):

    def __init__(self, triplestore_mgr: TripleStoreManager, workflow_mgr: WorkflowManager):
        self.triplestore_mgr = triplestore_mgr
        self.workflow_mgr = workflow_mgr

    def post(self, workflow_id):
        workflow_config = WorkflowConfiguration.from_form(
            workflow_id,
            request.form,
        )

        graph_uri = f"{EX}{workflow_config.workflow_id}_{workflow_config.config_id}"

        print(f'Workflow config {workflow_config.as_rdf().serialize(format='turtle')}')

        self.triplestore_mgr.upload_graph_to_graphdb(
            workflow_config.as_rdf(),
            #"workflows"
            context_graph=graph_uri
        )

        return redirect(url_for("workflow_detail", workflow_id=workflow_id))

    def get(self, workflow_id):
        workflow = self.workflow_mgr.workflow_configurations(
            workflow_id,
        )

        activities = self.workflow_mgr.workflow_activities(
            workflow_id,
        )

        return render_template(
            'workflows/workflow_configuration_form.html',
            mode='create',
            workflow=workflow,
            activities=activities,
            form_data=None
        )


@service_registry.register_view(
    rule="/workflow/<workflow_id>/configuration/<configuration_id>",
    endpoint="workflow_configuration_detail",
    methods=["GET", "DELETE"],
    blueprint_name="workflow_manager",
    import_name=__name__,
    template_folder="./workflow_manager/templates",
    triplestore_mgr=service_registry.get_provider(TripleStoreManager),
    workflow_mgr=service_registry.get_provider(WorkflowManager),
)
class WorkflowConfigurationWeb(MethodView):

    def __init__(self, triplestore_mgr: TripleStoreManager, workflow_mgr: WorkflowManager):
        self.triplestore_mgr = triplestore_mgr
        self.workflow_mgr = workflow_mgr

    def post(self, workflow_id):
        workflow_config = WorkflowConfiguration.from_form(
            workflow_id,
            request.form,
        )

        graph_uri = f"{EX}{workflow_config.workflow_id}_{workflow_config.config_id}"

        self.triplestore_mgr.upload_graph_to_graphdb(
            workflow_config.as_rdf(),
            #"workflows",
            context_graph=graph_uri,
        )

        return redirect(url_for("workflow_detail", workflow_id=workflow_id))

    def get(self, workflow_id, configuration_id, mode='view'):
        _mode = request.args.get('mode')
        mode = _mode.lower() if _mode else mode
        workflow = self.workflow_mgr.workflow_configurations(
            workflow_id,
        )

        activities = self.workflow_mgr.workflow_activities(
            workflow_id,
        )

        configuration_graph: Graph = self.workflow_mgr.get_workflow_configuration(
            f'{EX}workflow/{workflow_id}/config/{configuration_id}',
        )

        configuration: WorkflowConfiguration = WorkflowConfigurationBuilder.from_graph(configuration_graph, workflow_id, configuration_id)

        return render_template(
            "workflows/workflow_configuration_form.html",
            mode=mode,
            workflow=workflow,
            activities=activities,
            configuration=configuration,
            form_data=None,
        )

    def delete(self, workflow_id, configuration_id):
        self.triplestore_mgr.delete_workflow_configuration(
            workflow_id,
            configuration_id,
        )

        return {
            "message": "Configuration deleted",
            "workflow_id": workflow_id,
            "configuration_id": configuration_id,
        }, 200


@service_registry.register_view(
    rule="/workflow/<workflow_id>/configuration/<configuration_id>/delete",
    endpoint="workflow_configuration_delete_confirm",
    methods=["GET"],
    blueprint_name="workflow_manager",
    import_name=__name__,
    template_folder="./workflow_manager/templates",
    triplestore_mgr=service_registry.get_provider(TripleStoreManager),
)
class WorkflowConfiguratioDeleteConfirm(MethodView):

    def __init__(self, triplestore_mgr: TripleStoreManager):
        self.triplestore_mgr = triplestore_mgr

    def get(self, workflow_id, configuration_id):
        config_uri: str = f'{EX}workflow/{workflow_id}/config/{configuration_id}'
        workflow: Workflow = triplestore_mgr.query_graphdb_workflow('workflows', workflow_id)
        configuration: WorkflowConfiguration = WorkflowConfigurationBuilder.from_graph(triplestore_mgr.get_workflow_configuration('workflows', config_uri), workflow_id, configuration_id)

        return render_template(
            "workflows/workflow_configuration_delete_confirm.html",
            workflow=workflow,
            configuration=configuration,
        )



@service_registry.register_view(
    rule="/workflow/<workflow_id>/configuration/<configuration_id>/execute",
    endpoint="workflow_configuration_execute",
    methods=["GET"],
    blueprint_name="workflow_manager",
    import_name=__name__,
    template_folder="./workflow_manager/templates",
    workflow_mgr=service_registry.get_provider(WorkflowManager),
)
class WorkflowConfiguratioExecute(MethodView):

    def __init__(self, workflow_mgr: WorkflowManager):
        self.workflow_mgr = workflow_mgr

    def get(self, workflow_id, configuration_id):

        print("Workflow execution started.")
        ret = self.workflow_mgr.execute_workflow(workflow_id, configuration_id)

        if ret:
            #return Response(response=f'{{"status": {ret}}}', status='200 Success', mimetype='application/json')
            return redirect(f"{self.workflow_mgr._configuration.get_property('airflow.endpoint')}/dags/{workflow_id}/grid")
        else:
            abort(404)