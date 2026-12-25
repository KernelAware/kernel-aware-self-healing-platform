
from datetime import datetime, timezone

from app.agents.investigator import Investigator
from app.clients.prometheus_client import PrometheusClient
from app.orchestration.graph import create_investigation_graph
from app.schemas.investigation import (
    InvestigationEvidence,
    InvestigationResult,
)
from app.tools.log_tools import collect_logs


class FakeInvestigator:
    """Validates that real collected evidence reaches the graph."""

    def investigate(self, event, evidence):
        validated_evidence = [
            InvestigationEvidence.model_validate(item)
            for item in evidence
        ]

        sources = {item.source for item in validated_evidence}

        print("\nEvidence received by investigation stage:")
        print(f"Total evidence: {len(validated_evidence)}")
        print(f"Evidence sources: {sorted(sources)}")

        return InvestigationResult(
            investigation_id="integration-test-001",
            event_id=event["event_id"],
            system_id=event["system_id"],
            investigated_at=datetime.now(timezone.utc),
            status="needs_more_data",
            summary="Integration test completed. Real monitoring evidence was received.",
            root_cause=None,
            confidence=0.0,
            evidence=validated_evidence,
            recommendations=[],
            limitations=[],
        )


def main():
    event = {
        "event_id": "integration-test-memory-001",
        "event_type": "infrastructure_anomaly",
        "system_id": 3,
        "detected_at": "2026-12-25T12:39:30+05:30",
        "category": "memory",
        "target": "system",
        "metric": "system_memory_usage_percent",
        "observed_value": 61.4,
        "anomaly_score": 0.75,
        "severity": "high",
        "metadata": {"test": True},
    }

    graph = create_investigation_graph(
        investigator=FakeInvestigator(),
        prometheus_client=PrometheusClient(),
        log_collector=collect_logs,
    )

    print("Starting real Prometheus + Loki integration test...")

    result = graph.invoke({
        "event": event,
        "evidence": [],
    })

    print("\n========== INTEGRATION TEST RESULT ==========")
    print(f"Status: {result.get('status')}")
    print(f"Investigation ID: {result.get('investigation_id')}")

    metrics = result.get("metrics", {})
    logs = result.get("logs", [])
    evidence = result.get("evidence", [])

    print(f"\nMetric groups collected: {len(metrics)}")
    print(f"Log entries collected: {len(logs)}")
    print(f"Total evidence entries: {len(evidence)}")

    print("\nEvidence sources:")
    for source in sorted({item["source"] for item in evidence}):
        count = sum(1 for item in evidence if item["source"] == source)
        print(f"- {source}: {count}")

    print("\nErrors:")
    for error in result.get("errors", []):
        print(f"- {error}")

    print("\nLimitations:")
    for limitation in result.get("limitations", []):
        print(f"- {limitation}")

    print("\n=============================================")

    sources = {item["source"] for item in evidence}

    assert "prometheus" in sources, "No Prometheus evidence collected."
    assert "loki" in sources, "No Loki evidence collected."

    print("\nSUCCESS: Real Prometheus and Loki evidence reached the graph.")


if __name__ == "__main__":
    main()
