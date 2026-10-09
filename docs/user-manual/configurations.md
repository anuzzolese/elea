# Workflow configurations

A workflow configuration turns an abstract workflow into an executable setup. One workflow can have several configurations, for example for different datasets, RML mappings, environments, or processing endpoints.

## Open the configuration list

1. Open **Workflows**.
2. Select **Open** on the workflow you want to configure.
3. The **Workflow configurations** page lists all currently available configurations.
4. Select **+ New configuration** to create one, or **Open** to inspect an existing configuration.

## Configuration metadata

Every configuration contains:

| Field | Meaning |
|---|---|
| Configuration ID | Stable identifier unique within the workflow. |
| Name | Human-readable configuration name. |
| Description | Optional explanation of the configuration's purpose. |

Use separate configurations when the workflow is the same but execution parameters differ.

## Activity-specific panels

The configuration form is generated from the activities present in the workflow. You only see sections relevant to the selected workflow.

### Data ingestion

For an ingestion activity, configure:

**Endpoint** — the WebSocket service used by Airflow. In the default Compose deployment, use:

```text
ws://web:8765/ingestion
```

**Dataset title** and **Dataset description** — metadata for the dataset being ingested.

For each distribution, provide:

- **Data file ID** — a stable identifier used later by the mapping layer;
- **Data file type** — CSV, TSV, JSON, or XML;
- **Access URL** — a URL that the ELEA ingestion container can download.

Select **+ Add distribution** when a dataset has multiple source files.

The access URL must be reachable from the ELEA runtime, not only from your browser. A URL such as `localhost` may therefore refer to the wrong machine when ELEA is running in Docker.

### Pre-processing

A preprocessing activity currently asks for the WebSocket endpoint of a compatible preprocessing service.

The repository does not provide a built-in preprocessing WebSocket implementation. Use an endpoint supplied by the deployment administrator or by the external component provider.

### Triplification

For a triplification activity, configure the endpoint. In the default Compose deployment, use:

```text
ws://web:8765/mapping
```

Then define one or more **graph mappings**.

Each graph mapping contains:

- **Graph ID** — identifier for the RDF graph/output;
- one or more **RML descriptors** — URLs of RML mapping documents.

Select **+ Add graph mapping** to produce additional graphs, and **+ Add RML descriptor** if one graph requires multiple RML resources.

RML descriptor values must be URLs that the triplifier can retrieve. During execution ELEA downloads each RML document before invoking PyRML.

The identifiers used inside the RML template must correspond to the data-file identifiers supplied in the ingestion section when those identifiers are used as template variables.

### Metadating

A metadating configuration can contain:

- endpoint;
- graph ID;
- dataset ID;
- distribution ID;
- INI configuration file.

This panel may appear for workflows that already contain a metadating activity. A built-in metadating WebSocket component is not currently supplied by this repository.

### Validation

Validation currently requires the endpoint of a compatible validation service. A built-in validation WebSocket component is not currently supplied by this repository.

### Data storage

For the built-in storage component in the default Compose deployment, use:

```text
ws://web:8765/triplestore
```

The storage service receives the graph references produced by mapping and loads those RDF graphs through ELEA's configured `TripleStoreManager`, normally into the GraphDB `data` repository.

## Save a new configuration

After completing all sections, select **Save configuration**. ELEA stores the configuration as its own named RDF graph in the workflow repository.

The workflow page then lists the new configuration.

## Inspect a configuration

Select **Open** on a configuration card. The configuration details page is read-only and shows its metadata and activity-specific settings.

From this page you can:

- select **Edit configuration**;
- select **Run configuration**;
- return to the workflow configuration list.

## Edit a configuration

1. Open the configuration.
2. Select **Edit configuration**.
3. Modify the required values.
4. Select **Save changes**.

The configuration ID remains fixed while editing. If you need a logically separate execution setup, create a new configuration instead of repurposing an established identifier.

## Delete a configuration

1. Open the workflow's configuration list.
2. Select **Delete** for the configuration.
3. Review the confirmation page.
4. Select **Yes, delete configuration**.

Deletion removes the configuration's named RDF graph. It does **not** delete the workflow definition itself.

Do not delete a configuration if you still need it to reproduce or inspect an execution setup.
