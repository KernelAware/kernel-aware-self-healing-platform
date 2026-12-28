from typing import Any, Literal, TypedDict

class InvestigationState(TypedDict, total=False):
    """
    Shared state passed between LangGraph investigation nodes.

    Each node reads the existing state and returns updates
    to the fields it is responsible for.
    """

    # Original anomaly event
    event: dict[str, Any]
    event_id: str
    system_id: int
    investigation_id: str

    # Evidence collected from infrastructure
    metrics: dict[str, Any]
    logs: list[dict[str, Any]]
    processes: list[dict[str, Any]]
    services: list[dict[str, Any]]
    network: list[dict[str, Any]]

    # Consolidated investigation evidence
    evidence: list[dict[str, Any]]

    # AI investigation findings
    summary: str
    root_cause: str | None
    confidence: float

    # Proposed remediation recommendations
    recommendations: list[dict[str, Any]]

    # Investigation limitations and errors
    limitations: list[str]
    errors: list[str]

    # Workflow status
    status: Literal[
        "pending",
        "collecting_evidence",
        "investigating",
        "completed",
        "failed",
        "needs_more_data",
    ]

    # Complete validated investigation result
    result: dict[str, Any]

    # Evidence selection
    selected_evidence: list[dict[str, Any]]
    evidence_selection_summary: dict[str, Any]

    # Runbook sections retrieved by RAG. General knowledge, not evidence.
    retrieved_knowledge: list[dict[str, Any]]
