# Troubleshooting

This page focuses on problems that can be observed by an ELEA user. Infrastructure problems may require an administrator or developer.

## I cannot sign in

Check that:

- the username is correct;
- the password is correct;
- an administrator has actually created the ELEA user;
- the MySQL service is running.

ELEA currently has no self-service password reset. Contact the administrator if credentials need to be changed.

## I see “Authentication required”

Your browser session may not contain an authenticated ELEA user. Return to `/login` and sign in again.

## The workflow catalogue is empty

This usually means no workflow definitions are currently stored in the GraphDB `workflows` repository.

Create a workflow with **+ New workflow** or ask the administrator whether the expected workflow repository was initialized/populated.

## I cannot create or save a configuration

Check all required fields in every activity-specific panel. Common causes include:

- empty configuration ID or name;
- ingestion activity without at least one distribution;
- missing data-file ID/type/access URL;
- triplification activity without a graph mapping;
- graph mapping without an RML descriptor;
- missing WebSocket endpoint.

Also verify that the workflow includes the activity you are trying to configure; the form only renders panels associated with workflow activities.

## Ingestion fails

Common causes:

- the access URL is not reachable from the ELEA container;
- the remote server rejects the request;
- the URL points to `localhost`, but `localhost` inside Docker is not the host machine;
- the WebSocket endpoint is wrong.

For the built-in Compose ingestion service use:

```text
ws://web:8765/ingestion
```

Inspect the Airflow task log for the exact request/download failure.

## Mapping/triplification fails

Check that:

- the configured endpoint is correct (`ws://web:8765/mapping` in the default Compose stack);
- every RML descriptor is a retrievable URL;
- the RML document is valid for PyRML;
- RML template/source identifiers match the data-file identifiers passed by ingestion;
- the input source format is compatible with the mapping.

The Airflow task log and ELEA container log are the best diagnostic sources.

## Storage fails

For the built-in storage component, use:

```text
ws://web:8765/triplestore
```

Then check:

- GraphDB is running;
- the `data` repository exists;
- generated graph URLs are reachable by the storage component;
- GraphDB accepts the upload.

## Clicking Run does not reach Airflow

In the default Compose deployment ELEA redirects the browser to `http://localhost:8081`. If your deployment uses another public Airflow URL, the deployment administrator must configure `website.airflow.endpoint` appropriately.

If Airflow itself is unavailable, check the Compose service status or contact the administrator.

## A task remains queued or scheduled

This is normally an Airflow/Celery issue rather than an ELEA workflow-definition issue. Check that the Airflow scheduler and worker are healthy. Flower may also help administrators inspect worker state.

## A preprocessing, metadating, or validation step cannot connect

The repository does not currently provide built-in WebSocket implementations for these service types. The endpoint must point to an external compatible service that is reachable from the Airflow worker.

## I want to delete a workflow

Workflow deletion is not currently supported as a normal browser action. Configuration deletion is supported. Ask an administrator/developer if an entire workflow definition must be removed.

## I deleted a configuration accidentally

Configuration deletion removes its named RDF graph and is intended to be permanent. There is no browser-level undo. Restore from a backup or recreate the configuration if the values are known.

## Where should I report a reproducible software problem?

When reporting a problem, include:

- the workflow and configuration IDs;
- the affected activity;
- the Airflow task state;
- the relevant Airflow/ELEA error message;
- whether you are using the default Docker Compose deployment or another environment;
- the endpoints involved, with secrets removed.

Do not include passwords, private access tokens, or other credentials in issue reports.
