
from app.agents.prompts import (
    SYSTEM_PROMPT,
    build_investigation_prompt,
)
from app.clients.ollama_client import OllamaClient

from diagnose_ai_prompt import event, limited_log_collector
from app.clients.prometheus_client import PrometheusClient
from app.orchestration.graph import create_investigation_graph


class DiagnosticComplete(Exception):
    """Stops the graph after capturing the Ollama response."""


class CaptureInvestigator:

    def investigate(self, event, evidence):

        # Use ALL collected evidence this time.
        selected_evidence = [
            item for item in evidence
            if item.get("source") == "prometheus"
        ]

        selected_evidence = [
            item for item in evidence
            if item.get("source") == "loki"
        ]

        print("\n========== ALL INVESTIGATION EVIDENCE ==========")

        for index, item in enumerate(evidence, start=1):
            print(f"\nEvidence {index}")
            print(f"Source: {item.get('source')}")
            print(f"Description: {item.get('description')}")

        print("\n================================================")

        prompt = build_investigation_prompt(
            event,
            selected_evidence,
        )

        client = OllamaClient()

        print("\n========== EVIDENCE DIAGNOSTICS ==========")
        print(f"Total evidence entries: {len(evidence)}")

        for source in ["prometheus", "loki"]:
            count = sum(
                1 for item in evidence
                if item.get("source") == source
            )
            print(f"{source}: {count}")

        print(f"Prompt length: {len(prompt)} characters")
        print("==========================================")

        print("\nSending complete evidence to Ollama...")

        response = client.chat([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ])

        print("\n========== RAW OLLAMA RESPONSE ==========")
        print(response)
        print("=========================================")

        # Stop before LangGraph expects an InvestigationResult.
        raise DiagnosticComplete()


graph = create_investigation_graph(
    investigator=CaptureInvestigator(),
    prometheus_client=PrometheusClient(),
    log_collector=limited_log_collector,
)

try:
    graph.invoke({
        "event": event,
        "evidence": [],
    })

except DiagnosticComplete:
    print("\nDiagnostic completed successfully.")
