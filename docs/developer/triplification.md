# Triplification component

The triplification component transforms ingested data into RDF using RML mappings and PyRML.

Source files:

```text
web/src/triplifier/core.py
web/src/triplifier/rest.py
web/src/triplifier/ws.py
web/src/triplifier/conf/props.json
```

## Main implementation

`PYRMLMapper` implements the `Mapper` interface.

The current configuration contains:

| Property | Purpose |
|---|---|
| `rml.folder` | Temporary directory for downloaded RML mapping files |
| `graphs.folder` | Directory for generated N-Triples graphs |
| `http.endpoint` | Public base URL advertised for generated graph files |

Unlike the other core components, the triplifier currently defines `MapperConfiguration` directly in `core.py` and reads `triplifier/conf/props.json` without the generic `ComponentConfiguration` environment-override layer.

## Mapper input model

### `MapperInput`

`MapperInput` extends `DataCollection` by adding mapping configurations.

It therefore combines:

```text
input data sources
        +
RML mapping configuration
```

### `MappingConfInput`

A mapping configuration has:

- `graph_id` — identifier of the output graph;
- `rmls` — list of `Reference` objects pointing to RML documents.

The WebSocket input shape is conceptually:

```json
{
  "data": [
    {
      "id": "source-1",
      "filename": "...",
      "uri": "http://.../ingestion/file.csv"
    }
  ],
  "graphs": [
    {
      "id": "graph-1",
      "rmls": [
        {"uri": "https://example.org/mapping.ttl"}
      ]
    }
  ]
}
```

`MapperInput.from_dict()` first builds the inherited `DataCollection`, then builds one `MappingConfInput` for every item in `graphs`.

## Transformation flow

```mermaid
flowchart LR
    IN[DataCollection + graph mappings] --> VARS[Build template variables]
    VARS --> RML[Download RML mapping]
    RML --> PY[PyRML.convert]
    PY --> DS[rdflib Dataset]
    DS --> NT[Serialize N-Triples]
    NT --> OUT[Return graph ID + public URI]
```

### Template variables

The mapper builds a dictionary:

```python
{
    data_source.identifier: data_source.reference.uri
}
```

This is passed to PyRML as `template_vars`, allowing RML mappings to refer to the ingested sources by identifier.

### RML lifecycle

For each RML reference:

1. generate a temporary local filename;
2. download the RML document with `urllib.request.urlretrieve()`;
3. obtain a PyRML mapper;
4. run `convert(..., template_vars=...)`;
5. merge produced graphs into one `rdflib.Dataset`;
6. delete the PyRML mapper;
7. remove the temporary mapping file.

### Output graphs

For every configured graph ID, the merged dataset is serialized as:

```text
{graphs.folder}/{graph_id}.nt
```

The component returns:

```json
{
  "graphs": [
    {
      "id": "graph-1",
      "uri": "http://.../mapper/graph-1.nt"
    }
  ]
}
```

This output is suitable for the storage component, which dereferences the N-Triples URI and uploads the graph to GraphDB.

## WebSocket interface

Registered path:

```text
/mapping
```

`MapperWebSocket`:

1. parses the incoming JSON;
2. builds `MapperInput`;
3. invokes `PYRMLMapper.do_job()`;
4. returns the standard response envelope.

Example response:

```json
{
  "status": "success",
  "content": {
    "graphs": [
      {
        "id": "graph-1",
        "uri": "http://.../mapper/graph-1.nt"
      }
    ]
  }
}
```

## REST interface

Registered operation:

```text
GET /mapper/{graph_id}
```

`MapperView` resolves a local graph through `Mapper.get_graph()` and serves it with Flask `send_file()`.

Generated graphs use N-Triples syntax and the endpoint is included in OpenAPI as `application/n-triples`.

## RML persistence helpers

`PYRMLMapper` also contains helper methods:

- `get_rml(mapping_id)`;
- `save_rml(mapping_id, mapping_graph)`;
- `delete_rml(mapping_id)`.

These use an Oxigraph-backed `rdflib.Dataset` named `mappings`. They are not currently exposed through the registered REST/OpenAPI surface.

## Runtime state

Generated graphs and downloaded RML files are runtime artefacts. The generated graph area is excluded from source control.

## Related tests

The current unit suite validates the shared models and workflow conversion that feed the mapper. A natural next test layer for this component is a small deterministic RML fixture that transforms a tiny CSV/JSON source and compares the produced RDF graph with an expected graph.
