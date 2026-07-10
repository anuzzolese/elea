from dataclasses import dataclass, asdict
from typing import Any

@dataclass
class WorkflowConfiguration:
    workflow_id: str
    config_id: str
    name: str
    description: str
    ingestion: dict[str, Any] | None
    preprocessing: dict[str, Any] | None
    triplification: dict[str, Any] | None
    metadating: dict[str, Any] | None
    validation: dict[str, Any] | None
    storing: dict[str, Any] | None