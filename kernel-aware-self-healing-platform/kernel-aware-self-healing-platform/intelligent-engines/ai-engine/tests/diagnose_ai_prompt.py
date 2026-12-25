
from app.clients.prometheus_client import PrometheusClient
from app.orchestration.graph import create_investigation_graph
from app.tools.log_tools import collect_logs
from app.agents.prompts import build_investigation_prompt


event = {
    "event_id": "diagnostic-memory-001",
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


def limited_log_collector(**kwargs):
    kwargs["limit"] = 20
    return collect_logs(**kwargs)


class PromptInspector:
    def investigate(self, event, evidence):
        prompt = build_investigation_prompt(
            event=event,
            evidence=evidence,
        )

        print("\n========== PROMPT DIAGNOSTICS ==========")
        print(f"Evidence entries: {len(evidence)}")
        print(f"Prompt characters: {len(prompt)}")
        print(f"Prompt UTF-8 bytes: {len(prompt.encode('utf-8'))}")

        for source in sorted({item["source"] for item in evidence}):
            count = sum(
                1 for item in evidence
                if item["source"] == source
            )
            print(f"{source}: {count}")

        print("\nFirst evidence entry:")
        print(evidence[0] if evidence else "No evidence")

        print("\nLast evidence entry:")
        print(evidence[-1] if evidence else "No evidence")

        print("========================================\n")

        raise RuntimeError("Diagnostic complete; LLM was not called.")


graph = create_investigation_graph(
    investigator=PromptInspector(),
    prometheus_client=PrometheusClient(),
    log_collector=limited_log_collector,
)

try:
    graph.invoke({
        "event": event,
        "evidence": [],
    })
except RuntimeError as exc:
    print(exc)