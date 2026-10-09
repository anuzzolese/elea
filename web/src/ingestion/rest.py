from api.api import service_registry, Ingestion
from api.openapi import OpenAPIOperation, OpenAPIParameter, OpenAPIResponse
from flask import abort, send_file
from flask.views import MethodView


@service_registry.register_view(
    rule="/ingestion/<dataset_id>",
    endpoint="ingestion_get",
    methods=["GET"],
    blueprint_name="ingestion",
    import_name=__name__,
    template_folder="./ingestion/templates",
    openapi={
        "GET": OpenAPIOperation(
            summary="Retrieve an ingested dataset",
            operation_id="getIngestedDataset",
            description=(
                "Returns a dataset file previously acquired by the ingestion "
                "component. The identifier is the local dataset identifier "
                "assigned during ingestion."
            ),
            tags=("Ingestion",),
            parameters=(
                OpenAPIParameter(
                    name="dataset_id",
                    location="path",
                    description="Identifier of the ingested dataset file.",
                    schema={"type": "string"},
                ),
            ),
            responses={
                "200": OpenAPIResponse(
                    description="Dataset file.",
                    content={
                        "application/octet-stream": {
                            "schema": {"type": "string", "format": "binary"}
                        }
                    },
                ),
                "404": OpenAPIResponse(description="Dataset not found."),
            },
        )
    },
    ingestion=service_registry.get_provider(Ingestion),
)
class IngestionView(MethodView):

    def __init__(self, ingestion: Ingestion):
        self.ingestion = ingestion

    def get(self, dataset_id):
        f = self.ingestion.get_dataset(dataset_id)
        if f:
            return send_file(f)
        abort(404)
