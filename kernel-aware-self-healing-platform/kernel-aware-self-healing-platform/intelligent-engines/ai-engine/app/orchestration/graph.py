from app.tools.log_tools import collect_logs as fetch_logs

from datetime import datetime, timedelta, timezone
from typing import Any

from langgraph.graph import END, StateGraph
from pydantic import ValidationError

from app.agents.investigator import (
    Investigator,
    InvestigatorError,
)
from app.clients.prometheus_client import (
    PrometheusClient,
    PrometheusClientError,
)
from app.orchestration.state import InvestigationState
from app.schemas.events import AnomalyEvent

from app.services.evidence_selector import select_evidence


def initialize_investigation(
    state: InvestigationState,
) -> dict[str, Any]:
    """Validate the incoming anomaly event."""

    try:
        event = AnomalyEvent.model_validate(state.get("event"))

    except ValidationError as exc:
        raise ValueError(
            f"Invalid anomaly event: {exc}"
        ) from exc

    evidence = state.get("evidence", [])

    if not isinstance(evidence, list):
        raise ValueError("Evidence must be a list.")

    return {
        "event": event.model_dump(mode="json"),
        "event_id": event.event_id,
        "system_id": event.system_id,
        "evidence": evidence,
        "metrics": {},
        "logs": [],
        "selected_evidence": [],
        "evidence_selection_summary": {},
        "retrieved_knowledge": [],
        "errors": [],
        "limitations": [],
        "status": "investigating",
    }


def create_investigation_graph(
    investigator: Investigator | None = None,
    prometheus_client: PrometheusClient | None = None,
    log_collector=None,
    knowledge_retriever=None,
):
    """
    Create and compile the LangGraph investigation workflow.

    Pass app.rag.retriever.Retriever() as knowledge_retriever to enable
    RAG. Without it, the investigation runs without runbook knowledge.
    """

    ai_investigator = investigator or Investigator()
    prometheus = prometheus_client or PrometheusClient()
    loki_log_collector = log_collector or fetch_logs

    def collect_metrics(
            state: InvestigationState,
    ) -> dict[str, Any]:
        """Collect historical metrics around the anomaly detection time."""

        event = state["event"]
        system_id = state["system_id"]
        metric_name = event["metric"]

        metrics = dict(state.get("metrics", {}))
        evidence = list(state.get("evidence", []))
        errors = list(state.get("errors", []))
        limitations = list(state.get("limitations", []))

        try:
            detected_at = datetime.fromisoformat(
                event["detected_at"].replace("Z", "+00:00")
            )

            if detected_at.tzinfo is None:
                detected_at = detected_at.replace(tzinfo=timezone.utc)

            start_time = detected_at - timedelta(minutes=5)
            end_time = detected_at + timedelta(minutes=5)

            results = prometheus.query_metric_range(
                metric_name=metric_name,
                system_id=system_id,
                start=start_time.timestamp(),
                end=end_time.timestamp(),
                step="15s",
            )

            metrics[metric_name] = results

            collected_samples = 0

            for series in results:
                values = series.get("values", [])
                valid_samples = []

                for sample in values:
                    if not isinstance(sample, list) or len(sample) != 2:
                        continue

                    try:
                        timestamp = float(sample[0])
                        value = float(sample[1])
                    except (TypeError, ValueError):
                        continue

                    valid_samples.append((timestamp, value))

                if not valid_samples:
                    continue

                collected_samples += len(valid_samples)

                minimum = min(value for _, value in valid_samples)

                maximum_timestamp, maximum = max(
                    valid_samples,
                    key=lambda item: item[1],
                )

                average = sum(
                    value for _, value in valid_samples
                ) / len(valid_samples)

                evidence.append({
                    "source": "prometheus",
                    "description": (
                        f"Historical {metric_name} data for system "
                        f"{system_id}: minimum={minimum:.2f}, "
                        f"maximum={maximum:.2f}, "
                        f"average={average:.2f}, "
                        f"samples={len(valid_samples)}."
                    ),
                    "metric_name": metric_name,
                    "observed_value": maximum,
                    "timestamp": datetime.fromtimestamp(
                        maximum_timestamp,
                        tz=timezone.utc,
                    ).isoformat(),
                })

            if collected_samples == 0:
                limitations.append(
                    f"No historical Prometheus samples were available "
                    f"for {metric_name} on system {system_id} "
                    "within the investigation window."
                )

        except PrometheusClientError as exc:
            errors.append(str(exc))
            limitations.append(
                f"Historical metric collection failed for {metric_name}."
            )
            metrics[metric_name] = []

        except (ValueError, TypeError, KeyError) as exc:
            errors.append(
                f"Invalid anomaly timestamp or metric configuration: {exc}"
            )
            limitations.append(
                "Historical metric collection could not be completed."
            )

        return {
            "metrics": metrics,
            "evidence": evidence,
            "errors": errors,
            "limitations": limitations,
        }


    def collect_logs(
        state: InvestigationState,
    ) -> dict[str, Any]:
        """Collect historical logs around the anomaly detection time."""

        event = state["event"]
        system_id = state["system_id"]

        logs = []
        evidence = list(state.get("evidence", []))
        errors = list(state.get("errors", []))
        limitations = list(state.get("limitations", []))

        try:
            detected_at = datetime.fromisoformat(
                event["detected_at"].replace("Z", "+00:00")
            )

            if detected_at.tzinfo is None:
                detected_at = detected_at.replace(
                    tzinfo=timezone.utc
                )

            start_time = detected_at - timedelta(minutes=5)
            end_time = detected_at + timedelta(minutes=5)

            collection = loki_log_collector(
                system_id=system_id,
                start=start_time,
                end=end_time,
                limit=100,
            )

            if collection["status"] == "success":

                logs = collection["logs"]

                for log in logs:
                    evidence.append({
                        "source": "loki",
                        "description": (
                            f"Log severity: {log['severity']}. "
                            f"Message: {log['message']}"
                        ),
                        "timestamp": log["timestamp"],
                    })

                if not logs:
                    limitations.append(
                        f"No Loki logs were available for system "
                        f"{system_id} within the investigation window."
                    )

            else:
                error_message = collection.get(
                    "error",
                    "Unknown Loki collection error.",
                )

                errors.append(error_message)

                limitations.append(
                    "Loki log collection failed. "
                    "The investigation will continue without log evidence."
                )

        except (ValueError, TypeError, KeyError) as exc:
            errors.append(
                f"Invalid anomaly timestamp or log configuration: {exc}"
            )

            limitations.append(
                "Historical log collection could not be completed."
            )

        except Exception as exc:
            errors.append(f"Unexpected Loki collection error: {exc}")

            limitations.append(
                "Loki log collection encountered an unexpected error."
            )

        return {
            "logs": logs,
            "evidence": evidence,
            "errors": errors,
            "limitations": limitations,
        }

    def retrieve_knowledge(
        state: InvestigationState,
    ) -> dict[str, Any]:
        """Find runbook sections relevant to this anomaly."""

        if knowledge_retriever is None:
            return {"retrieved_knowledge": []}

        try:
            selection = select_evidence(
                event=state["event"],
                evidence=state.get("evidence", []),
            )

            return {
                "retrieved_knowledge": knowledge_retriever.retrieve(
                    event=state["event"],
                    evidence=selection["selected_evidence"],
                ),
            }

        # RAG is optional help, so no failure may stop the investigation.
        except Exception as exc:
            return {
                "retrieved_knowledge": [],
                "errors": state.get("errors", []) + [
                    f"Knowledge retrieval failed: {exc}"
                ],
                "limitations": state.get("limitations", []) + [
                    "Runbook knowledge was not available."
                ],
            }

    def investigate_anomaly(
            state: InvestigationState,
    ) -> dict[str, Any]:
        """Select relevant evidence and run the AI investigation."""

        # Preserve the complete collected evidence.
        all_evidence = state.get("evidence", [])

        # Select evidence relevant to this anomaly.
        selection = select_evidence(
            event=state["event"],
            evidence=all_evidence,
        )

        selected_evidence = selection["selected_evidence"]
        selection_summary = selection["selection_summary"]

        # Investigators without RAG support keep working when it is off.
        knowledge = state.get("retrieved_knowledge", [])
        rag_arguments = {"knowledge": knowledge} if knowledge else {}

        try:
            result = ai_investigator.investigate(
                event=state["event"],
                evidence=selected_evidence,
                **rag_arguments,
            )

            result_data = result.model_dump(mode="json")

            # Preserve limitations from evidence collection.
            limitations = list(dict.fromkeys(
                result.limitations + state.get("limitations", [])
            ))

            result_data["limitations"] = limitations

            return {
                "investigation_id": result.investigation_id,
                "summary": result.summary,
                "root_cause": result.root_cause,
                "confidence": result.confidence,
                "recommendations": result_data["recommendations"],
                "limitations": limitations,
                "result": result_data,
                "selected_evidence": selected_evidence,
                "evidence_selection_summary": selection_summary,
                "status": result.status,
            }

        except InvestigatorError as exc:
            return {
                "status": "failed",
                "errors": state.get("errors", []) + [str(exc)],
                "selected_evidence": selected_evidence,
                "evidence_selection_summary": selection_summary,
            }

    workflow = StateGraph(InvestigationState)

    workflow.add_node(
        "initialize_investigation",
        initialize_investigation,
    )

    workflow.add_node(
        "collect_metrics",
        collect_metrics,
    )

    workflow.add_node(
        "collect_logs",
        collect_logs,
    )

    workflow.add_node(
        "retrieve_knowledge",
        retrieve_knowledge,
    )

    workflow.add_node(
        "investigate_anomaly",
        investigate_anomaly,
    )

    workflow.set_entry_point("initialize_investigation")

    workflow.add_edge(
        "initialize_investigation",
        "collect_metrics",
    )

    workflow.add_edge(
        "collect_metrics",
        "collect_logs",
    )

    workflow.add_edge(
        "collect_logs",
        "retrieve_knowledge",
    )

    workflow.add_edge(
        "retrieve_knowledge",
        "investigate_anomaly",
    )

    workflow.add_edge(
        "investigate_anomaly",
        END,
    )

    return workflow.compile()