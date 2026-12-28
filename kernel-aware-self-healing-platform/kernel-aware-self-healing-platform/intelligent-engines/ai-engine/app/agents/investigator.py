import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.schemas.investigation import (
    InvestigationEvidence,
    InvestigationResult,
)

from pydantic import ValidationError

from app.agents.prompts import (
    SYSTEM_PROMPT,
    build_investigation_prompt,
)
from app.clients.ollama_client import (
    OllamaClient,
    OllamaClientError,
)
from app.schemas.events import AnomalyEvent


class InvestigatorError(Exception):
    """Raised when an investigation cannot be completed."""


class Investigator:
    """
    AI investigator responsible for analyzing infrastructure
    anomalies using Ollama and collected infrastructure evidence.
    """

    def __init__(self, ollama_client: OllamaClient | None = None):
        self.ollama_client = ollama_client or OllamaClient()

    @staticmethod
    def _parse_response(content: str) -> dict[str, Any]:
        """Parse the JSON returned by the LLM."""

        content = content.strip()

        # Handle JSON enclosed in Markdown code fences.
        if content.startswith("```"):
            lines = content.splitlines()

            if lines[-1].strip() == "```":
                content = "\n".join(lines[1:-1])

        try:
            result = json.loads(content)

        except json.JSONDecodeError as exc:
            raise InvestigatorError(
                "Ollama returned an invalid JSON response."
            ) from exc

        if not isinstance(result, dict):
            raise InvestigatorError(
                "Ollama response must be a JSON object."
            )

        return result

    def investigate(
            self,
            event: AnomalyEvent | dict[str, Any],
            evidence: list[dict[str, Any]],
            knowledge: list[dict[str, Any]] | None = None,
    ) -> InvestigationResult:
        """
        Investigate an anomaly and return a validated investigation result.

        Knowledge is general runbook text from RAG. It is sent to the LLM
        but never becomes part of the evidence in the result.
        """

        try:
            anomaly_event = AnomalyEvent.model_validate(event)

        except ValidationError as exc:
            raise InvestigatorError(
                f"Invalid anomaly event: {exc}"
            ) from exc

        event_data = anomaly_event.model_dump(mode="json")

        # Validate the original evidence before sending it to the LLM.
        try:
            validated_evidence = [
                InvestigationEvidence.model_validate(item).model_dump(mode="json")
                for item in evidence
            ]

        except ValidationError as exc:
            raise InvestigatorError(
                f"Invalid infrastructure evidence: {exc}"
            ) from exc

        prompt = build_investigation_prompt(
            event=event_data,
            evidence=validated_evidence,
            knowledge=knowledge,
        )

        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": prompt,
            },
        ]

        try:
            response = self.ollama_client.chat(messages)

        except OllamaClientError as exc:
            raise InvestigatorError(
                f"AI investigation request failed: {exc}"
            ) from exc

        content = response["message"]["content"]

        findings = self._parse_response(content)

        # Reject unexpected fields from the LLM.
        allowed_fields = {
            "status",
            "summary",
            "root_cause",
            "confidence",
            "recommendations",
            "limitations",
        }

        unexpected_fields = set(findings.keys()) - allowed_fields

        if unexpected_fields:
            raise InvestigatorError(
                f"Ollama returned unexpected fields: {unexpected_fields}"
            )

        # Enforce consistent findings when no root cause is identified.
        if not findings.get("root_cause"):

            findings["root_cause"] = None
            findings["status"] = "needs_more_data"
            findings["confidence"] = 0.0
            findings["recommendations"] = []

            limitations = findings.get("limitations", [])

            if isinstance(limitations, str):
                limitations = [limitations]

            if not isinstance(limitations, list):
                limitations = []

            limitations.append(
                "A specific root cause could not be established "
                "from the available infrastructure evidence."
            )

            findings["limitations"] = limitations

        # Python owns the original evidence and investigation metadata.
        result_data = {
            **findings,
            "evidence": validated_evidence,
            "investigation_id": str(uuid4()),
            "event_id": anomaly_event.event_id,
            "system_id": anomaly_event.system_id,
            "investigated_at": datetime.now(timezone.utc).isoformat(),
        }

        try:
            return InvestigationResult.model_validate(result_data)

        except ValidationError as exc:
            raise InvestigatorError(
                f"Invalid investigation result returned by Ollama: {exc}"
            ) from exc