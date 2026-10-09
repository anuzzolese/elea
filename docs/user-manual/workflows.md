# Working with workflows

A workflow describes the abstract processing plan. It identifies the ordered activities to execute and the kind of service bound to each activity. Concrete dataset URLs, RML mappings, and execution endpoints belong to a **workflow configuration**, not to the workflow definition itself.

## Browse existing workflows

1. Sign in to ELEA.
2. Open the **Workflows** page.
3. Find the workflow you need.
4. Select **Open**.

The workflow page shows workflow metadata and the configurations currently associated with that workflow. From there you can create a new configuration or open an existing one.

## Create a workflow

From the workflow catalogue, select **+ New workflow**.

### Workflow definition fields

| Field | Meaning | Guidance |
|---|---|---|
| Workflow name | Human-readable name | Use a concise descriptive name. |
| Workflow identifier | Stable machine identifier | Prefer lowercase, stable identifiers without spaces. |
| Description | Purpose and scope | Explain what the workflow transforms or produces. |
| Base URI | Namespace used for the semantic workflow resource | Use a persistent project namespace when possible. |
| Schedule | Workflow scheduling metadata | Current choices include `@once`, `@daily`, `@weekly`, and `manual`. The current DAG factory is still manually triggered and does not apply this value as an Airflow schedule. |
| Retries | Retry metadata | Stored with the workflow; the current DAG factory uses its own task retry setting. |

The workflow identifier becomes part of the RDF workflow URI and is also used to derive the Airflow DAG identifier. Keep it stable after workflows start being used.

## Define workflow activities

The **Workflow activities** section defines the ordered processing steps.

For each activity enter:

- **Step name** — a user-facing activity name;
- **Bound service** — the semantic service type;
- **Step description** — the role of the activity in the processing pipeline.

The creation interface currently offers these service types:

| UI service | Semantic role | Typical use |
|---|---|---|
| Data ingestion | `flow:ingestion` | Acquire one or more source files. |
| Pre-processing | `flow:preprocessing` | Transform data before mapping. |
| Triplification | `flow:mapping` | Generate RDF with RML/PyRML. |
| Validation | `flow:validation` | Invoke a compatible validation service. |
| Storing | `flow:storing` | Store RDF graphs in a triplestore. |

Select **+ Add step** to add another activity. The order shown in the form is the workflow execution order.

A common ELEA pipeline is:

```text
Data ingestion → Triplification → Storing
```

## Save the workflow

After defining all activities, select **Create workflow**. ELEA serializes the workflow as RDF and stores it in the GraphDB `workflows` repository.

You are then returned to the workflow catalogue. Open the new workflow to create an executable configuration.

## What is not configured here

Do not place dataset URLs, RML mapping URLs, or concrete WebSocket endpoints in the abstract workflow definition. Those values can vary between executions and belong in the workflow configuration described in [Workflow configurations](configurations.md).

## Current limitation: deleting a workflow

Workflow deletion is not currently exposed as a supported browser action. Removing a workflow definition should therefore be treated as an administrative/developer operation until a dedicated deletion workflow is implemented and tested.
