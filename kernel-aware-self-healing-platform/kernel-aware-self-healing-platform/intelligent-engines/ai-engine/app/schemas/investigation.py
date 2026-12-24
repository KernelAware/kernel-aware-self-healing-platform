from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class InvestigationEvidence(BaseModel):
    """Supporting evidence collected during an investigation."""

    model_config = ConfigDict(extra="forbid")

    source: Literal[
        "prometheus",
        "loki",
        "process",
        "service",
        "network",
        "other",
    ]

    description: str = Field(min_length=1)
    metric_name: str | None = None
    observed_value: float | None = None
    timestamp: datetime | None = None


class RemediationRecommendation(BaseModel):
    """A proposed remediation action, not an execution instruction."""

    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)
    action_type: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=255)
    risk_level: Literal["low", "medium", "high", "critical"]


class InvestigationResult(BaseModel):
    """Structured investigation report produced by the AI Engine."""

    model_config = ConfigDict(extra="forbid")
    investigation_id: str = Field(min_length=1, max_length=100)
    event_id: str = Field(min_length=1, max_length=100)
    system_id: int = Field(gt=0)
    investigated_at: datetime
    status: Literal["completed", "failed", "needs_more_data"]
    summary: str = Field(min_length=1)
    root_cause: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)

    evidence: list[InvestigationEvidence] = Field(
        default_factory=list
    )

    recommendations: list[RemediationRecommendation] = Field(
        default_factory=list
    )
    
    limitations: list[str] = Field(default_factory=list)
