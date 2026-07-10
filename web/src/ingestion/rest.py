import os.path

from api.api import service_registry, Ingestion
from flask import abort, send_file
from flask.views import MethodView

@service_registry.register_view(
    rule="/ingestion/<dataset_id>",
    endpoint="ingestion_get",
    methods=["GET"],
    blueprint_name="ingestion",
    import_name=__name__,
    template_folder="./ingestion/templates",
    ingestion=service_registry.get_provider(Ingestion),
)
class IngestionView(MethodView):

    def __init__(self, ingestion: Ingestion):
        self.ingestion = ingestion

    def get(self, dataset_id):

        f = self.ingestion.get_dataset(dataset_id)
        if f:
            return send_file(f)
        else:
            abort(404)