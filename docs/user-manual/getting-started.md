# Getting started

## Before you begin

You need:

- the URL of the ELEA web application;
- an ELEA username and password created by an administrator;
- access to any external datasets and RML mappings required by the workflow you intend to run;
- access to Apache Airflow if you want to inspect executions directly.

For the default Docker Compose deployment described in the README, the principal browser URLs are:

| Service | Default URL |
|---|---|
| ELEA web interface | `http://localhost:8080/` |
| Apache Airflow | `http://localhost:8081/` |
| GraphDB Workbench | `http://localhost:7200/` |
| Swagger / REST API | `http://localhost:8080/docs` |
| AsyncAPI document | `http://localhost:8080/asyncapi.json` |

Your deployment may use different host names or ports.

## Sign in

1. Open the ELEA web URL.
2. ELEA redirects you to the **Login** page.
3. Enter your username and password.
4. Select **Sign in**.
5. After successful authentication, ELEA opens the workflow catalogue.

ELEA currently has no self-service account creation or password-reset workflow. If you do not have an account or cannot use your credentials, contact the ELEA administrator.

## The workflow catalogue

After login, the **Workflows** page is the main starting point. It lists the workflow definitions currently stored in ELEA and provides two principal actions:

- **Open** — inspect the workflow and its available executable configurations;
- **+ New workflow** — create a new semantic workflow plan.

A workflow card may show its identifier, name, description, number of steps, status, last-run metadata, owner metadata, and DAG information when those values are available.

## Browser interface versus execution services

The browser interface runs on the REST/web port. Workflow activities are executed separately over WebSockets, usually by an Airflow worker.

In the default Docker Compose network, the built-in execution endpoints are:

```text
ws://web:8765/ingestion
ws://web:8765/mapping
ws://web:8765/triplestore
```

These addresses are intended for services running inside the Compose network, including the Airflow worker. If ELEA is deployed differently, use the endpoints provided by your administrator.

## Where to go next

If you need to define a new processing plan, continue with [Working with workflows](workflows.md).

If the workflow already exists and you only need to prepare an executable setup, continue with [Workflow configurations](configurations.md).
