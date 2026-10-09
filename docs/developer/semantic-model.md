# Semantic model used by the Python implementation

ELEA uses RDF as the canonical representation of workflow structure, execution configuration, and dataset metadata. This document describes the parts of that model that are directly created or consumed by the current Python code.

It is an **implementation-oriented description**, not a complete specification of the underlying ontology.

## Namespaces

The current code primarily uses:

```text
flow:  https://w3id.org/whow/onto/flow/
ex:    https://example.org/resource/
dct:   http://purl.org/dc/terms/
rdfs:  http://www.w3.org/2000/01/rdf-schema#
dcat:  http://www.w3.org/ns/dcat#
```

`FLOW` and `EX` are exposed through `namespaces.py` for workflow code. DCAT/DCTERMS/RDF/RDFS come from `rdflib.namespace`.

## Workflow definition

A workflow is represented as:

```text
flow:Plan
```

with descriptive metadata and ordered activities.

### Plan metadata

The Python serializer uses:

- `rdf:type flow:Plan`;
- `rdfs:label`;
- `dct:identifier`;
- `dct:description` when available.

Application-level scheduling/retry metadata is also serialized when supplied.

### Activities

Each workflow step is:

```text
flow:Activity
```

and is linked to the plan with:

```text
flow:hasActivity
flow:isActivityOf
```

Activity identity/description uses:

```text
dct:identifier
rdfs:label
dct:description
```

### Ordering

The serializer writes:

```text
flow:hasFirstActivity
flow:hasLastActivity
flow:hasNextActivity
flow:hasPreviousActivity
```

Airflow primarily consumes `flow:hasFirstActivity` and follows `flow:hasNextActivity` recursively.

### Service binding

An executable activity is bound through:

```text
flow:hasBoundService
```

The bound resource is also typed as:

```text
flow:Service
```

The service URI is important because it becomes the key used in the `bound_services` JSON passed to Airflow.

## Workflow configuration

A workflow execution configuration is represented as:

```text
flow:WorkflowConfiguration
```

and linked from the workflow through:

```text
flow:hasConfiguration
```

The configuration root also uses:

```text
dct:identifier
rdfs:label
dct:description
```

Its URI follows the current application convention:

```text
https://example.org/resource/workflow/{workflow_id}/config/{config_id}
```

That same URI is used as the GraphDB named-graph identifier.

## Activity configuration

Configured workflow stages are represented as:

```text
flow:ActivityConfiguration
```

and connected to the root configuration with:

```text
flow:hasPart
```

Current URI suffix conventions include:

```text
/ingestion
/preprocessing
/triplification
/metadating
/validation
/storing
```

These suffixes are also used by `WorkflowConfigurationJSONConverter` when finding the relevant configuration parts.

## Setting pattern

ELEA uses `flow:Setting` as a generic semantic configuration pattern.

A simple setting follows:

```text
ActivityConfiguration
    flow:hasSetting
        ↓
    flow:Setting
        ├── flow:hasParameter → Parameter URI
        └── flow:hasValue     → Value
```

Settings can themselves contain nested `flow:hasSetting` resources. This is used for structures such as distributions, graph mappings, and metadating configuration.

## Endpoint settings

Component endpoints are represented with:

```text
flow:hasParameter flow:endpoint
flow:hasValue     "ws://..."
```

The RDF-to-Airflow converter reads these values to populate each `bound_services` entry.

## Ingestion configuration

The ingestion configuration combines the generic setting model with DCAT/Dublin Core terms.

At execution-conversion time the important values are:

- dataset title: `dct:title`;
- dataset description: `dct:description`;
- distribution ID: `dct:identifier`;
- distribution media type/format: `dct:format`;
- distribution access URL: `dcat:accessURL`.

Conceptually:

```mermaid
flowchart TB
    C[WorkflowConfiguration] -->|hasPart| I[Ingestion ActivityConfiguration]
    I -->|hasSetting| EP[Endpoint Setting]
    EP -->|hasParameter| EPP[flow:endpoint]
    EP -->|hasValue| EPV[WebSocket endpoint]

    I -->|hasSetting| D[Distribution Setting]
    D --> ID[Identifier Setting]
    D --> FMT[Format Setting]
    D --> URL[Access URL Setting]
```

## Triplification configuration

A triplification part contains graph-mapping settings. Each mapping carries:

- output graph identifier through `dct:identifier`;
- one or more RML descriptor URIs through `flow:hasRML`.

The converter produces:

```json
{
  "graphs": [
    {
      "id": "graph-id",
      "rmls": [
        {"uri": "https://example.org/mapping.ttl"}
      ]
    }
  ]
}
```

and binds it under semantic service `flow:mapping`.

## DCAT runtime model

The ingestion component creates runtime metadata using:

```text
dcat:Catalog
dcat:Dataset
dcat:Distribution
```

Relationships include:

```text
dcat:dataset
dcat:distribution
dcat:accessURL
dcat:mediaType
```

The ingestion adapter also uses `dct:identifier`, `dct:title`, and `dct:description`.

After acquisition, the original external `dcat:accessURL` is rewritten in the local catalogue to an ELEA retrieval endpoint.

## Semantic services and runtime endpoints

A key design distinction is that a **semantic service identifier** is not the same thing as a concrete network endpoint.

Example:

```text
semantic service:  https://w3id.org/whow/onto/flow/ingestion
runtime endpoint:  ws://web:8765/ingestion
```

The workflow activity stores the semantic binding. The workflow configuration stores the concrete endpoint. Airflow joins the two through the `bound_services` map.

This allows the workflow model to remain independent of a particular deployment endpoint.

## GraphDB storage strategy

ELEA currently uses:

- default/configured `workflows` repository for workflow semantics;
- named graphs for individual workflow configurations;
- `data` repository for generated RDF datasets.

Using the configuration URI as its named-graph context makes configuration lifecycle operations straightforward:

```text
create/update → POST statements with context=<configuration URI>
delete        → DELETE statements with context=<configuration URI>
```

## Round-trip invariants

The test suite protects several important semantic invariants:

```text
Workflow Python object
        ↓ as_graph()
RDF workflow graph
```

and:

```text
WorkflowConfiguration
        ↓ as_rdf()
RDF configuration
        ↓ WorkflowConfigurationJSONConverter
Airflow execution payload
```

When evolving the ontology usage in code, update these tests before changing URI conventions or structural predicates, because the Airflow and WebSocket layers depend on the resulting execution representation.
