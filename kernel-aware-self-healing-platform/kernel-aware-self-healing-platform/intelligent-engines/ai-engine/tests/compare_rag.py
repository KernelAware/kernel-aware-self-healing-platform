"""
Compare the real LLM with and without RAG. Needs Ollama, not Prometheus or Loki.

Run from the ai-engine folder:
    python -m app.rag.ingest
    python -m tests.compare_rag
"""

import time

from app.agents.investigator import Investigator
from app.clients.ollama_client import OllamaClient
from app.orchestration.graph import create_investigation_graph
from app.rag.retriever import Retriever

TIME = "2026-12-25T10:00:00+00:00"

# name, category, metric, value, log message
CASES = [
    ("memory, no cause known", "memory", "system_memory_usage_percent", 91.0,
     None),
    ("out of memory", "memory", "system_memory_usage_percent", 97.0,
     "Out of memory: Killed process 4121 (java) total-vm:8123456kB"),
    ("service crash loop", "service", "service_restart_events_total", 6.0,
     "nginx.service: Start request repeated too quickly. "
     "Failed with result 'exit-code'. service restart"),
]


class FixedPrometheus:
    """Return a flat series with the anomaly value."""

    def __init__(self, value):
        self.value = value

    def query_metric_range(self, start, **kwargs):
        return [{"values": [
            [start + i * 15, str(self.value)] for i in range(40)
        ]}]


class RecordingOllama(OllamaClient):
    """Remember how many prompt tokens were used."""

    def chat(self, messages):
        response = super().chat(messages)
        self.prompt_tokens = response.get("prompt_eval_count")
        return response


def main() -> None:
    retriever = Retriever()

    for name, category, metric, value, message in CASES:
        logs = [{"timestamp": TIME, "severity": "error", "message": message}]
        event = {
            "event_id": "compare-001",
            "event_type": "infrastructure_anomaly",
            "system_id": 3,
            "detected_at": TIME,
            "category": category,
            "target": "system",
            "metric": metric,
            "observed_value": value,
            "anomaly_score": 0.9,
            "severity": "high",
        }

        for label, selected in (("BASE", None), ("RAG ", retriever)):
            ollama = RecordingOllama()
            graph = create_investigation_graph(
                investigator=Investigator(ollama_client=ollama),
                prometheus_client=FixedPrometheus(value),
                log_collector=lambda **kwargs: {
                    "status": "success",
                    "logs": logs if message else [],
                },
                knowledge_retriever=selected,
            )

            started = time.time()
            result = graph.invoke({"event": event, "evidence": []})
            seconds = time.time() - started

            print(f"\n=== {name} | {label} | {seconds:.0f}s | "
                  f"{getattr(ollama, 'prompt_tokens', None)} prompt tokens")
            print("runbooks:  ", [
                item["title"] for item in result["retrieved_knowledge"]
            ])
            for field in ("status", "summary", "root_cause", "confidence",
                          "recommendations", "errors"):
                print(f"{field + ':':<17}{result.get(field)}")


if __name__ == "__main__":
    main()
