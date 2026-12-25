
from app.agents.investigator import Investigator
from app.clients.prometheus_client import PrometheusClient
from app.orchestration.graph import create_investigation_graph
from app.tools.log_tools import collect_logs


def limited_log_collector(**kwargs):
    """Limit Loki evidence for the initial LLM integration test."""
    kwargs["limit"] = 20
    return collect_logs(**kwargs)


def main():
    event = {
        "event_id": "real-ai-test-memory-001",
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
        investigator=Investigator(),
        prometheus_client=PrometheusClient(),
        log_collector=limited_log_collector,
    )

    print("Starting real AI investigation...")
    print("LLM: qwen2.5:1.5b")
    print("Collecting Prometheus and Loki evidence...")

    result = graph.invoke({
        "event": event,
        "evidence": [],
    })

    print("\n========== AI INVESTIGATION RESULT ==========")

    print(f"Status: {result.get('status')}")
    print(f"Investigation ID: {result.get('investigation_id')}")

    print("\nSummary:")
    print(result.get("summary"))

    print("\nRoot cause:")
    print(result.get("root_cause"))

    print(f"\nConfidence: {result.get('confidence')}")

    print("\nRecommendations:")
    for recommendation in result.get("recommendations", []):
        print(recommendation)

    print("\n========== EVIDENCE SELECTION ==========")

    all_evidence = result.get("evidence", [])
    selected_evidence = result.get("selected_evidence", [])
    selection_summary = result.get("evidence_selection_summary", {})

    print("\nSelection statistics:")
    print(f"Total collected: {selection_summary.get('total_evidence')}")
    print(f"Selected: {selection_summary.get('selected_count')}")
    print(f"Excluded: {selection_summary.get('excluded_count')}")
    print(f"Minimum score: {selection_summary.get('minimum_score')}")

    print("\nSelected evidence:")
    for index, item in enumerate(selected_evidence, start=1):
        print(f"\n{index}. Source: {item.get('source')}")
        print(f"   Description: {item.get('description')}")

    print("\nSelection scoring details:")
    for index, detail in enumerate(
            selection_summary.get("selected_details", []),
            start=1,
    ):
        print(f"\n{index}. Source: {detail.get('source')}")
        print(f"   Score: {detail.get('score')}")
        print(f"   Reasons: {detail.get('reasons')}")

    print("\nComplete evidence collection:")
    print(f"Total evidence in graph state: {len(all_evidence)}")

    print("\n========================================")
    evidence = result.get("evidence", [])
    sources = sorted({item["source"] for item in evidence})

    for source in sources:
        count = sum(1 for item in evidence if item["source"] == source)
        print(f"- {source}: {count}")

    print("\nLimitations:")
    for limitation in result.get("limitations", []):
        print(f"- {limitation}")

    print("\nErrors:")
    for error in result.get("errors", []):
        print(f"- {error}")

    print("\n=============================================")


if __name__ == "__main__":
    main()
