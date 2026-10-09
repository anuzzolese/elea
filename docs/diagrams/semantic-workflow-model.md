# Semantic workflow and configuration model

This diagram summarizes the RDF structures created and consumed by the current Python implementation. It is deliberately implementation-oriented rather than a complete ontology diagram.

```mermaid
flowchart LR
    PLAN[flow:Plan]
    ACT1[flow:Activity]
    ACT2[flow:Activity]
    SVC1[flow:Service]
    SVC2[flow:Service]

    CONF[flow:WorkflowConfiguration]
    ACONF[flow:ActivityConfiguration]
    SET[flow:Setting]
    PARAM[Parameter URI]
    VALUE[Literal or resource value]

    DATASET[dcat:Dataset]
    DIST[dcat:Distribution]

    PLAN -->|flow:hasFirstActivity| ACT1
    PLAN -->|flow:hasActivity| ACT1
    PLAN -->|flow:hasActivity| ACT2
    ACT1 -->|flow:hasNextActivity| ACT2
    ACT2 -->|flow:hasPreviousActivity| ACT1
    ACT1 -->|flow:hasBoundService| SVC1
    ACT2 -->|flow:hasBoundService| SVC2

    PLAN -->|flow:hasConfiguration| CONF
    CONF -->|flow:hasPart| ACONF
    ACONF -->|flow:hasSetting| SET
    SET -->|flow:hasParameter| PARAM
    SET -->|flow:hasValue| VALUE

    ACONF -. ingestion settings may describe .-> DATASET
    DATASET -->|dcat:distribution| DIST
    DIST -->|dcat:accessURL| VALUE
```

## Key distinctions

A `flow:Service` URI is a **semantic identifier** used to bind an activity. The concrete endpoint used at runtime is carried in configuration settings, for example a WebSocket URL for the ingestion component.

A workflow configuration is stored as RDF and its configuration URI is also used as the GraphDB named-graph identifier.

DCAT and Dublin Core Terms are used where dataset/distribution metadata is required, while the generic `flow:Setting` pattern represents executable configuration values.

See [Semantic model](../developer/semantic-model.md) for the property-level description.
