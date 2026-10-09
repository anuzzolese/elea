# Architecture diagrams

This section provides a consistent set of diagrams for the current modular ELEA architecture. The diagrams are written in [Mermaid](https://mermaid.js.org/) so that they render directly on GitHub and remain editable together with the source code.

The diagrams intentionally describe only the current modular implementation.

## Diagram set

| Diagram | Main question | Audience |
|---|---|---|
| [System architecture](system-architecture.md) | What are the main ELEA subsystems and how do they interact? | All readers |
| [Python component architecture](component-architecture.md) | How is the modular Python application assembled? | Developers |
| [Docker deployment](deployment.md) | Which containers run in the development deployment and how are they connected? | Developers / operators |
| [Semantic workflow model](semantic-workflow-model.md) | How are workflows and configurations represented in RDF? | Semantic Web / workflow developers |
| [Workflow execution sequence](execution-sequence.md) | What happens from user execution to ingestion, mapping, and storage? | Users / developers |
| [Interface surfaces](interface-surfaces.md) | Which interfaces are HTML, REST/OpenAPI, WebSocket/AsyncAPI, and RDF/SPARQL? | Integrators / developers |

## Conventions

Across the diagrams:

- **Workflow GraphDB** means the `workflows` repository.
- **Data GraphDB** means the `data` repository.
- **Workflow Manager** means `WorkflowManagerImpl` and its REST views.
- **WebSocket application** means the dispatcher implemented by `WebSocketAppImpl`.
- **Mapping** and **triplification** refer to the same current processing component (`PYRMLMapper`).
- **Semantic service identifiers** such as `flow:ingestion` are distinct from their concrete WebSocket endpoints.

The diagrams are architectural views rather than deployment guarantees. Configuration values and optional services may differ in another deployment.
