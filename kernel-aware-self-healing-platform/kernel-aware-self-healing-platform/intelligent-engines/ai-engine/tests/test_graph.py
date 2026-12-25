
from datetime import datetime, timezone

from app.orchestration.graph import create_investigation_graph
from app.schemas.investigation import (
    InvestigationEvidence,
    InvestigationResult,
)


class FakePrometheusClient:
    def query_metric_range(self, **kwargs):
        return []


class FakeLogCollector:
    def __init__(self, response):
        self.response = response
        self.called_with = None

    def __call__(self, **kwargs):
        self.called_with = kwargs
        return self.response


class FakeInvestigator:
    def __init__(self):
        self.received_evidence = []

    def investigate(self, event, evidence):
        self.received_evidence = evidence

        return InvestigationResult(
            investigation_id="test-investigation-001",
            event_id=event["event_id"],
            system_id=event["system_id"],
            investigated_at=datetime.now(timezone.utc),
            status="needs_more_data",
            summary="Test investigation completed.",
            root_cause=None,
            confidence=0.0,
            evidence=[
                InvestigationEvidence.model_validate(item)
                for item in evidence
            ],
            recommendations=[],
            limitations=[],
        )


def create_test_event():
    return {
        "event_id": "test-event-001",
        "event_type": "infrastructure_anomaly",
        "system_id": 3,
        "detected_at": "2026-12-25T10:00:00+00:00",
        "category": "cpu",
        "target": "system",
        "metric": "cpu_usage_percent",
        "observed_value": 95.0,
        "anomaly_score": 0.95,
        "severity": "critical",
        "metadata": {},
    }


def test_graph_collects_loki_logs():
    logs = [
        {
            "timestamp": "2026-12-25T10:00:30+00:00",
            "message": "CPU utilization increased significantly.",
            "severity": "error",
            "labels": {"system_id": "3"},
        }
    ]

    log_collector = FakeLogCollector({
        "status": "success",
        "logs": logs,
        "total_logs": 1,
        "error": None,
    })

    investigator = FakeInvestigator()

    graph = create_investigation_graph(
        investigator=investigator,
        prometheus_client=FakePrometheusClient(),
        log_collector=log_collector,
    )

    result = graph.invoke({
        "event": create_test_event(),
        "evidence": [],
    })

    assert len(result["logs"]) == 1
    assert result["logs"][0]["message"] == "CPU utilization increased significantly."

    loki_evidence = [
        item for item in result["evidence"]
        if item["source"] == "loki"
    ]

    assert len(loki_evidence) == 1
    assert "CPU utilization" in loki_evidence[0]["description"]

    assert any(
        item["source"] == "loki"
        for item in investigator.received_evidence
    )

    assert log_collector.called_with["system_id"] == 3
    assert log_collector.called_with["limit"] == 100


def test_graph_continues_when_loki_returns_no_logs():
    log_collector = FakeLogCollector({
        "status": "success",
        "logs": [],
        "total_logs": 0,
        "error": None,
    })

    investigator = FakeInvestigator()

    graph = create_investigation_graph(
        investigator=investigator,
        prometheus_client=FakePrometheusClient(),
        log_collector=log_collector,
    )

    result = graph.invoke({
        "event": create_test_event(),
        "evidence": [],
    })

    assert result["logs"] == []
    assert any(
        "No Loki logs" in item
        for item in result["limitations"]
    )
    assert result["investigation_id"] == "test-investigation-001"


def test_graph_continues_when_loki_collection_fails():
    log_collector = FakeLogCollector({
        "status": "error",
        "logs": [],
        "total_logs": 0,
        "error": "Loki server unavailable",
    })

    investigator = FakeInvestigator()

    graph = create_investigation_graph(
        investigator=investigator,
        prometheus_client=FakePrometheusClient(),
        log_collector=log_collector,
    )

    result = graph.invoke({
        "event": create_test_event(),
        "evidence": [],
    })

    assert result["logs"] == []
    assert "Loki server unavailable" in result["errors"]
    assert any(
        "Loki log collection failed" in item
        for item in result["limitations"]
    )

    assert result["investigation_id"] == "test-investigation-001"


def test_graph_selects_relevant_evidence_and_preserves_all_evidence():
    logs = [
        {
            "timestamp": "2026-12-25T10:00:30+00:00",
            "message": "CPU utilization increased significantly.",
            "severity": "warning",
            "labels": {"system_id": "3"},
        },
        {
            "timestamp": "2026-12-25T10:00:35+00:00",
            "message": "WhatsApp audio device unavailable.",
            "severity": "error",
            "labels": {"system_id": "3"},
        },
    ]

    log_collector = FakeLogCollector({
        "status": "success",
        "logs": logs,
        "total_logs": 2,
        "error": None,
    })

    investigator = FakeInvestigator()

    graph = create_investigation_graph(
        investigator=investigator,
        prometheus_client=FakePrometheusClient(),
        log_collector=log_collector,
    )

    result = graph.invoke({
        "event": create_test_event(),
        "evidence": [],
    })

    # Both logs must remain in the complete evidence collection.
    assert len(result["evidence"]) == 2

    # Only relevant evidence should reach the investigator.
    assert len(investigator.received_evidence) == 1

    selected_description = (
        investigator.received_evidence[0]["description"]
    )

    assert "CPU utilization" in selected_description
    assert "WhatsApp" not in selected_description

    # The graph must retain its evidence-selection information.
    assert result["evidence_selection_summary"]["total_evidence"] == 2
    assert result["evidence_selection_summary"]["selected_count"] == 1
    assert result["evidence_selection_summary"]["excluded_count"] == 1

    assert len(result["selected_evidence"]) == 1
