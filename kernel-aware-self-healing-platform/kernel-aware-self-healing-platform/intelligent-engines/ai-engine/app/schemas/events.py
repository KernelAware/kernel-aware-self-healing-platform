from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class AnomalyEvent(BaseModel):
    """An anomaly event received from the Intelligent Analytics Engine."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=100)

    event_type: Literal["infrastructure_anomaly"]

    system_id: int = Field(gt=0)

    detected_at: datetime

    category: str = Field(min_length=1, max_length=50)

    target: str = Field(min_length=1, max_length=255)

    metric: str = Field(min_length=1, max_length=150)

    observed_value: float

    # Assumes the Analytics Engine normalizes anomaly scores to [0, 1].
    anomaly_score: float = Field(ge=0.0, le=1.0)

    severity: Literal["low", "medium", "high", "critical"]

    metadata: dict = Field(default_factory=dict)
