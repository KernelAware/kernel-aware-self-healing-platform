"""
Investigate the current state of this computer with the real AI engine.

Uses real Prometheus metrics, real Loki logs, RAG and the model in .env.
Nothing is executed: recommendations are only printed.

Run from the ai-engine folder:
    python -m tests.try_live memory
    python -m tests.try_live cpu --log "CPU3: Core temperature above threshold, cpu clock throttled"

--log adds one simulated log line to the real logs. It is not sent to Loki.
"""

import argparse
import time
from datetime import datetime, timezone

from app.agents.investigator import Investigator
from app.clients.ollama_client import OllamaClient
from app.clients.prometheus_client import PrometheusClient
from app.orchestration.graph import create_investigation_graph
from app.rag.retriever import Retriever
from app.tools.log_tools import collect_logs

METRICS = {
    "cpu": "cpu_usage_percent",
    "memory": "system_memory_usage_percent",
    "disk": "disk_usage_percent",
}
CONTEXT_TOKENS = 4096


class RecordingOllama(OllamaClient):
    """Remember how many prompt tokens were used."""

    prompt_tokens = 0

    def chat(self, messages):
        response = super().chat(messages)
        self.prompt_tokens = response.get("prompt_eval_count") or 0
        return response


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("category", choices=METRICS)
    parser.add_argument("--system", type=int, default=3)
    parser.add_argument("--log", help="simulated log message")
    options = parser.parse_args()

    metric = METRICS[options.category]
    prometheus = PrometheusClient()
    # Snap packages are read-only squashfs images that are always 100% full.
    series = [
        item for item in prometheus.query_metric(metric, options.system)
        if item["metric"].get("filesystem") != "squashfs"
    ]
    if not series:
        raise SystemExit(f"No {metric} data for system {options.system}. "
                         "Is the monitoring agent running?")

    # Disks have one series per mount point. Use the highest value.
    highest = max(series, key=lambda item: float(item["value"][1]))
    value = round(float(highest["value"][1]), 1)
    labels = highest["metric"]
    now = datetime.now(timezone.utc).isoformat()

    def collector(**kwargs):
        collection = collect_logs(**kwargs)
        if options.log:
            collection["logs"].insert(0, {
                "timestamp": now, "severity": "error", "message": options.log,
            })
        return collection

    ollama = RecordingOllama()
    started = time.time()
    result = create_investigation_graph(
        investigator=Investigator(ollama_client=ollama),
        prometheus_client=prometheus,
        log_collector=collector,
        knowledge_retriever=Retriever(),
    ).invoke({"evidence": [], "event": {
        "event_id": "live-test",
        "event_type": "infrastructure_anomaly",
        "system_id": options.system,
        "detected_at": now,
        "category": options.category,
        "target": labels.get("mountpoint") or "system",
        "metric": metric,
        "observed_value": value,
        "anomaly_score": 0.9,
        "severity": "high",
    }})

    print(f"\nMODEL     {ollama.model} ({time.time() - started:.1f}s, "
          f"{ollama.prompt_tokens}/{CONTEXT_TOKENS} prompt tokens)")
    print(f"ANOMALY   {metric} = {value}")
    print(f"LOGS      {len(result['logs'])} collected")
    print("RUNBOOKS ", [item["title"] for item in result["retrieved_knowledge"]])
    print(f"EVIDENCE  {len(result['selected_evidence'])} sent to the model")
    for item in result["selected_evidence"][:10]:
        print("   -", item["description"][:150])
    for field in ("status", "summary", "root_cause", "confidence",
                  "recommendations", "limitations", "errors"):
        print(f"{field.upper():<16}{result.get(field)}")


if __name__ == "__main__":
    main()
