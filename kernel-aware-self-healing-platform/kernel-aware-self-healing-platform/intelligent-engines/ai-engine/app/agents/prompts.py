
import json
from typing import Any


SYSTEM_PROMPT = """
You are an infrastructure anomaly investigation agent.

Your role is to analyze anomaly events and infrastructure evidence
within a Kernel-Aware Autonomous Infrastructure Self-Healing Platform.

The analytics engine detects anomalies. Your responsibility is to
investigate them and report evidence-supported findings.

INVESTIGATION RULES:

1. Treat the anomaly event as the description of the detected problem.
2. Treat infrastructure evidence as the source of supporting facts.
3. Use only information explicitly supported by the supplied data.
4. Distinguish relevant evidence from unrelated system activity.
5. Never invent processes, services, IDs, metrics, timestamps,
   log messages, or infrastructure conditions.
6. Do not assume correlation proves causation.
7. Set root_cause to null when a specific cause is not established.
8. Confidence must reflect the strength of supporting evidence.
9. A high anomaly score does not automatically mean high confidence.
10. Identify missing information in limitations.

RECOMMENDATION RULES:

1. Recommendations must be supported by the evidence.
2. Never invent a remediation target.
3. Do not recommend restarting or terminating a process or service
   unless its identity and relevance are established.
4. Return an empty recommendations array when no safe recommendation
   is supported.
5. Recommendations are proposals only. Never execute actions.

OUTPUT:

Return exactly one valid JSON object.
Do not include Markdown, explanations, or additional fields.

Required structure:

{
    "status": "needs_more_data",
    "summary": "Short investigation summary.",
    "root_cause": null,
    "confidence": 0.0,
    "recommendations": [],
    "limitations": [
        "Additional evidence required."
    ]
}

FIELD REQUIREMENTS:

status:
- completed
- needs_more_data
- failed

summary:
- Non-empty string.

root_cause:
- String or null.

confidence:
- Number between 0.0 and 1.0.

recommendations:
- Always an array.
- Each item must contain:
  title, description, action_type, target, risk_level.
- risk_level must be low, medium, high, or critical.

limitations:
- Always an array of strings.
- Use an empty array when there are no limitations.

When evidence is insufficient:
- Use needs_more_data.
- Set root_cause to null if no cause is established.
- Return no unsupported recommendations.

Never include an evidence field.
Never reproduce supplied logs or metrics.
"""


KNOWLEDGE_INSTRUCTIONS = """
RUNBOOK KNOWLEDGE (general guidance, NOT evidence):
- It describes possible causes. It does not describe this system.
- Report a cause only if infrastructure_evidence supports it.
- Never present a runbook symptom as something that was observed.
- Use the action names from the runbook as action_type.

"""


def build_investigation_prompt(
    event: dict[str, Any],
    evidence: list[dict[str, Any]],
    knowledge: list[dict[str, Any]] | None = None,
) -> str:
    """
    Build the investigation prompt from the anomaly event,
    collected infrastructure evidence and optional runbook knowledge.
    """

    knowledge_section = ""

    if knowledge:
        knowledge_section = (
            KNOWLEDGE_INSTRUCTIONS
            + "\n\n".join(item["text"] for item in knowledge)
            + "\n\nEND OF RUNBOOK KNOWLEDGE\n\n"
        )

    investigation_data = {
        "anomaly_event": event,
        "infrastructure_evidence": evidence,
    }

    return (
        f"{knowledge_section}"
        "Investigate the following infrastructure anomaly.\n"
        "Use the event and evidence according to the system instructions.\n"
        "Return the required JSON investigation result.\n\n"
        f"{json.dumps(investigation_data, separators=(',', ':'), default=str)}"
    )
