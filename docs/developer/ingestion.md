# Ingestion component

The ingestion component acquires external dataset distributions, stores them locally, publishes local retrieval URLs, and produces `DataCollection` objects for subsequent workflow activities.

Source files:

```text
web/src/ingestion/core.py
web/src/ingestion/rest.py
web/src/ingestion/ws.py
web/src/ingestion/conf/props.json
```

## Implementation

`SimpleIngestion` implements the `Ingestion` interface and is registered as a singleton.

Its configuration provides:

| Property | Purpose |
|---|---|
| `data.folder` | Local directory for downloaded dataset files |
| `meta.folder` | Local directory for serialized `DataCollection` metadata |
| `data.catalogue.graph_path` | Turtle file containing the local DCAT catalogue |
| `ingestion.public_base_url` | Base URL used when rewriting distribution access URLs |

The base URL can be overridden through `ELEA_INGESTION_PUBLIC_BASE_URL` in Docker.

## DCAT input model

The ingestion implementation uses the DCAT helper classes in `api/dcat.py`:

```text
DCATCatalog
    └── DCATDataset
           └── DCATDistribution
```

The WebSocket adapter constructs this RDF/DCAT structure from the workflow execution message.

## Ingestion flow

```mermaid
flowchart LR
    WS[Ingestion WebSocket] --> DCAT[DCATCatalog]
    DCAT --> ING[SimpleIngestion.ingest]
    ING --> DL[Download external distributions]
    DL --> FILES[ingestion/data]
    ING --> CAT[Local DCAT Turtle catalogue]
    CAT --> COLLECTION[create_data_collection]
    COLLECTION --> META[ingestion/meta]
    COLLECTION --> NEXT[Next Airflow activity]
```

### `ingest(catalog)`

The method:

1. loads the existing local catalogue graph if present;
2. adds the incoming catalog RDF;
3. processes every dataset and distribution;
4. serializes the updated catalogue as Turtle.

### Distribution acquisition

For each distribution, `SimpleIngestion`:

1. obtains the first `dcat:accessURL`;
2. inspects `dcat:mediaType` when available;
3. downloads the resource with `requests.get()`;
4. creates a UUID-based local filename, using `MediaTypeRegistry` to infer an extension for known media types;
5. writes the downloaded bytes to `data.folder`;
6. replaces the distribution's access URL with an ELEA-local URL;
7. adds the modified distribution RDF to the catalogue graph.

Known media-type mappings include CSV, TSV, Excel, JSON, and XML identifiers from the flow namespace.

## `DataCollection`

After ingestion, `create_data_collection()` converts selected DCAT distributions into ELEA `DataSource` objects.

A serialized collection has the form:

```json
{
  "data": [
    {
      "id": "source-id",
      "filename": "logical-name",
      "uri": "http://.../ingestion/local-file"
    }
  ]
}
```

The collection is serialized under `ingestion/meta/` using its generated collection ID.

This representation becomes the main transport object passed to the triplification component.

## WebSocket interface

Registered path:

```text
/ingestion
```

`IngestionWebSocket.execute()` expects JSON conceptually shaped as:

```json
{
  "title": "Dataset catalogue title",
  "description": "Description",
  "distributions": [
    {
      "id": "source-1",
      "mimetype": "text/csv",
      "accessURL": "https://example.org/data.csv"
    }
  ],
  "store": true
}
```

The adapter constructs a temporary DCAT graph, invokes ingestion, creates a `DataCollection`, and returns:

```json
{
  "status": "success",
  "content": {
    "data": [
      {
        "id": "source-1",
        "filename": "...",
        "uri": "http://.../ingestion/..."
      }
    ]
  }
}
```

The `store` field is currently part of the message contract but ingestion always persists the acquired local files and metadata in the current implementation.

## REST interface

Registered operation:

```text
GET /ingestion/{dataset_id}
```

The REST view resolves the identifier through `SimpleIngestion.get_dataset()` and returns the local file using Flask `send_file()`. A missing dataset returns HTTP 404.

This endpoint is included in the generated OpenAPI specification.

## Local state

Runtime files are stored under:

```text
web/src/ingestion/data/
web/src/ingestion/meta/
```

They are runtime state and are excluded from version control except for `.gitkeep` placeholders.

## Extension points

Possible ingestion extensions should preferably preserve the `Ingestion` interface while changing implementation behavior, for example:

- authenticated source downloads;
- streaming or chunked downloads;
- checksum validation;
- richer media-type detection;
- persistent catalogue storage in GraphDB rather than a local Turtle file;
- configurable retention/deletion policies.
