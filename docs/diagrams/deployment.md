# Docker development deployment

This diagram reflects the current `docker-compose.yml` development deployment. Ports shown on the left are host-facing mappings.

```mermaid
flowchart LR
    BROWSER[Browser / developer]

    subgraph DOCKER[Docker Compose network]
        WEB[ELEA web<br/>REST :8000<br/>WebSocket :8765]
        MYSQL[(MySQL<br/>ELEA users)]
        GDB[(GraphDB :7200)]
        GINIT[graphdb-init]

        AFWEB[Airflow webserver :8080]
        AFSCHED[Airflow scheduler]
        AFWORK[Airflow worker]
        AFTRIG[Airflow triggerer]
        PG[(PostgreSQL<br/>Airflow metadata)]
        REDIS[(Redis<br/>Celery broker)]

        PMA[phpMyAdmin :80]
    end

    BROWSER -->|localhost:8080| WEB
    BROWSER -->|localhost:8765| WEB
    BROWSER -->|localhost:7200| GDB
    BROWSER -->|localhost:8081| AFWEB
    BROWSER -->|localhost:9090| PMA
    BROWSER -->|localhost:3306| MYSQL

    WEB --> MYSQL
    WEB --> GDB
    WEB -->|Airflow REST API| AFWEB

    GINIT -->|create workflows + data repositories| GDB

    AFWEB --> PG
    AFSCHED --> PG
    AFWORK --> PG
    AFTRIG --> PG
    AFWORK --> REDIS
    AFSCHED --> REDIS
    AFWORK -->|workflow activity WebSockets| WEB

    PMA --> MYSQL
```

## Host-facing services

| Service | Host URL / port | Purpose |
|---|---|---|
| ELEA web / REST | `http://localhost:8080` | User interface and REST API |
| ELEA WebSocket server | `ws://localhost:8765` | Component execution endpoint |
| GraphDB | `http://localhost:7200` | RDF repositories and workbench |
| Airflow | `http://localhost:8081` | Workflow execution monitoring |
| phpMyAdmin | `http://localhost:9090` | Development database administration |
| MySQL | `localhost:3306` | ELEA authentication database |

Inside the Compose network ELEA uses service names such as `graphdb`, `airflow-webserver`, and `web`; therefore internal URLs differ from browser-facing URLs.

See the [README quick start](../../README.md#quick-start-with-docker-compose) for startup instructions.
