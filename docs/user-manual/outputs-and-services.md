# Outputs and supporting services

ELEA is a workflow environment rather than a single-page data viewer. Different parts of an execution can therefore be inspected through different services.

## GraphDB

The default deployment uses two GraphDB repositories:

- **`workflows`** — workflow definitions and workflow configurations;
- **`data`** — RDF data persisted by the storage component.

Open GraphDB Workbench at:

```text
http://localhost:7200/
```

Use the `workflows` repository when you want to inspect the semantic workflow/configuration model, and the `data` repository when you want to query stored execution output.

## Generated RDF before storage

The mapping component serializes generated graphs as N-Triples (`.nt`) files. These graphs are also exposed by the ELEA REST application through the mapper endpoint, for example:

```text
GET /mapper/{graph_id}
```

The exact graph identifier is defined in the **Graph ID** field of the triplification configuration.

The Swagger interface at `http://localhost:8080/docs` documents the current REST endpoints.

## Ingested data

Ingestion downloads source distributions into ELEA's runtime data directory and exposes the local copies through:

```text
GET /ingestion/{dataset_id}
```

These files are runtime artefacts and are intentionally excluded from source control.

## Apache Airflow

Use Airflow to inspect execution state and task logs:

```text
http://localhost:8081/
```

Airflow provides the execution-centric view: DAG runs, task states, retry information, task logs, and execution timing.

## Swagger / OpenAPI

For machine-facing HTTP operations and interactive API exploration, use:

```text
http://localhost:8080/docs
```

The raw OpenAPI document is available at:

```text
http://localhost:8080/openapi.json
```

## AsyncAPI

The WebSocket component protocol is described by ELEA's AsyncAPI document:

```text
http://localhost:8080/asyncapi.json
```

This is mainly useful to developers/integrators who need to implement new services compatible with the workflow execution protocol.

## phpMyAdmin and Flower

In the development Compose stack:

- phpMyAdmin (`http://localhost:9090/`) can be used by administrators to inspect the MySQL authentication database;
- Flower (`http://localhost:5555/`) can be used to inspect Celery worker activity.

These are operational/admin tools rather than normal ELEA user-interface pages.
