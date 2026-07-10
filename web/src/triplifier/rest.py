import os.path

from api.api import service_registry, Mapper
from flask import abort, send_file
from flask.views import MethodView

@service_registry.register_view(
    rule="/mapper/<graph_id>",
    endpoint="mapper_get",
    methods=["GET"],
    blueprint_name="mapper",
    import_name=__name__,
    template_folder="./triplifier/templates",
    mapper=service_registry.get_provider(Mapper),
)
class MapperView(MethodView):

    def __init__(self, mapper: Mapper):
        self.mapper = mapper

    def get(self, graph_id):

        f = self.mapper.get_graph(graph_id)
        if f:
            return send_file(f)
        else:
            abort(404)