# ELEA User Manual

This manual explains how to use ELEA through its web interface. It is intended for users who create semantic workflows, prepare executable configurations, run them through Apache Airflow, and inspect the resulting data-processing execution.

The manual assumes that ELEA has already been deployed and that an administrator has created a user account for you. Deployment, component internals, REST/OpenAPI, and WebSocket/AsyncAPI are documented separately in the project README and developer documentation.

## Typical user journey

```mermaid
flowchart LR
    A[Sign in] --> B[Open workflow catalogue]
    B --> C[Create or open a workflow]
    C --> D[Create an executable configuration]
    D --> E[Review or edit configuration]
    E --> F[Run configuration]
    F --> G[Inspect execution in Airflow]
    G --> H[Inspect generated RDF / GraphDB]
```

## Manual contents

1. [Getting started](getting-started.md) — sign in, navigate ELEA, and understand the main services.
2. [Working with workflows](workflows.md) — browse and create semantic workflow plans.
3. [Workflow configurations](configurations.md) — configure ingestion, mapping, storage, and optional processing activities.
4. [Executing workflows](execution.md) — run a configuration and inspect its Airflow DAG run.
5. [Outputs and supporting services](outputs-and-services.md) — locate downloaded data, generated RDF, GraphDB data, Swagger, and AsyncAPI resources.
6. [Troubleshooting](troubleshooting.md) — common user-visible problems and what to check.

## Concepts used in the interface

**Workflow** means the abstract semantic processing plan. In RDF it is represented as a `flow:Plan` containing ordered activities.

**Activity** means one step of the workflow, such as data ingestion, triplification, validation, or storage. An activity can be bound to a concrete execution service.

**Workflow configuration** means one executable setup of a workflow. The same workflow can have multiple configurations for different datasets, mappings, environments, or endpoints.

**Execution** means one Airflow DAG run created from a workflow configuration.

## Current user-interface scope

The current ELEA web interface supports creating workflows, opening existing workflows, creating/editing/deleting workflow configurations, and running configurations. Workflow deletion is not currently exposed as a supported browser operation.

The built-in WebSocket execution components provided by this repository are:

- ingestion: `/ingestion`;
- triplification/mapping: `/mapping`;
- RDF storage: `/triplestore`.

A workflow may also refer to preprocessing, metadating, or validation services, but those require compatible services to be deployed and reachable at the endpoint entered in the configuration.


For a visual view of what happens during execution, see the [workflow execution sequence](../diagrams/execution-sequence.md).
