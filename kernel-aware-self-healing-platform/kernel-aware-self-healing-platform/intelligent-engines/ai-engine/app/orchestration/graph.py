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
        "errors": [],
        "limitations": [],
        "status": "investigating",
    }


def create_investigation_graph(
    investigator: Investigator | None = None,
    prometheus_client: PrometheusClient | None = None,
):
    """
    Create and compile the LangGraph investigation workflow.
    """

    ai_investigator = investigator or Investigator()
    prometheus = prometheus_client or PrometheusClient()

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

    def investigate_anomaly(
        state: InvestigationState,
    ) -> dict[str, Any]:
        """Run the AI investigation and update shared state."""

        try:
            result = ai_investigator.investigate(
                event=state["event"],
                evidence=state.get("evidence", []),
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
                "evidence": result_data["evidence"],
                "recommendations": result_data["recommendations"],
                "limitations": limitations,
                "result": result_data,
                "status": result.status,
            }

        except InvestigatorError as exc:
            return {
                "status": "failed",
                "errors": state.get("errors", []) + [str(exc)],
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
        "investigate_anomaly",
    )

    workflow.add_edge(
        "investigate_anomaly",
        END,
    )

    return workflow.compile()