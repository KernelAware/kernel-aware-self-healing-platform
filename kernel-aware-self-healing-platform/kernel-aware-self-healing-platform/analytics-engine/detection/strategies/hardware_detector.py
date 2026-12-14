import logging
import math

from detection.strategies.base_detector import DetectionStrategy
from detection.threshold import check_threshold, is_supported_operator
from detection.duration import (
    check_duration,
    clear_duration,
    duration_snapshot,
)
from load_data.system_metrics.metrics_loader import (
    get_hardware_metrics,
    HARDWARE_METRICS_MAP,
)
from incident_management.manager import manage_incidents


logger = logging.getLogger(__name__)

HARDWARE_SENSOR_LABELS = {
    "hardware_fan_speed_rpm": "fan",
    "hardware_disk_temperature_celsius": "device",
    "hardware_disk_power_on_hours": "device",
}


def _extract_rule_target(rule: dict, rule_details: dict) -> tuple[str, str | None]:
    """Return configured (target_type, fallback_target) from the saved rule."""
    targets = rule.get("targets") or []
    first_target = (
        targets[0]
        if targets and isinstance(targets[0], dict)
        else {}
    )

    target_type = (
        first_target.get("target_type")
        or rule_details.get("target_type")
        or "Host"
    )
    fallback_target = (
        first_target.get("target")
        or rule_details.get("target")
        or None
    )

    return target_type, fallback_target


def _resolve_series_target(
    metric_name: str,
    labels: dict,
    fallback_target: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Resolve the incident target and optional sensor label for one series.

    CPU hardware metrics remain system-level without invented sensor labels.
    Multi-series fan and disk metrics qualify the target with their actual
    Prometheus `fan` or `device` label when present so each sensor maintains
    an independent duration timer and incident lifecycle.
    """
    base_target = (
        labels.get("hostname")
        or labels.get("instance")
        or fallback_target
        or "host"
    )

    sensor_label_name = HARDWARE_SENSOR_LABELS.get(metric_name)
    raw_sensor_value = (
        labels.get(sensor_label_name)
        if sensor_label_name
        else None
    )
    sensor_value = (
        str(raw_sensor_value).strip()
        if raw_sensor_value not in (None, "")
        else None
    )

    if sensor_label_name and sensor_value:
        return f"{base_target} ({sensor_value})", sensor_label_name, sensor_value

    return str(base_target), None, None


class HardwareDetector(DetectionStrategy):

    def detect(self, rule):

        if not isinstance(rule, dict):
            logger.error("[HARDWARE] Invalid rule structure")
            return None

        rule_details = rule.get("rule")

        if not isinstance(rule_details, dict):
            logger.error("[HARDWARE] Missing rule details")
            return None

        if str(rule_details.get("status") or "").upper() != "ENABLED":
            return None

        system_id = rule_details.get("system_id")
        rule_id = rule_details.get("id")

        if system_id is None or rule_id is None:
            logger.error("[HARDWARE] Missing system_id or rule_id")
            return None

        target_type, fallback_target = _extract_rule_target(rule, rule_details)

        raw_metrics = rule.get("metrics")

        if not isinstance(raw_metrics, list):
            if raw_metrics is not None:
                logger.warning(
                    "[HARDWARE] Rule %s has malformed metrics list",
                    rule_id,
                )
            return None

        for metric in raw_metrics:

            if not isinstance(metric, dict):
                logger.warning(
                    "[HARDWARE] Rule %s has malformed metric entry",
                    rule_id,
                )
                continue

            metric_name = metric.get("metric")
            raw_operator = metric.get("operator")
            operator = (
                " ".join(str(raw_operator).split())
                if raw_operator is not None
                else None
            )
            threshold = metric.get("threshold")
            raw_duration = metric.get("duration_seconds")
            duration_seconds = 0 if raw_duration is None else raw_duration

            if metric_name not in HARDWARE_METRICS_MAP:
                logger.warning(
                    "[HARDWARE] Rule %s references unsupported hardware metric %s",
                    rule_id,
                    metric_name,
                )
                continue

            if not operator or threshold is None:
                logger.warning(
                    "[HARDWARE] Rule %s has incomplete metric configuration",
                    rule_id,
                )
                continue

            if not is_supported_operator(operator):
                logger.warning(
                    "[HARDWARE] Rule %s has unsupported operator %s",
                    rule_id,
                    operator,
                )
                continue

            try:
                threshold = float(threshold)
                duration_seconds = int(duration_seconds)

                if not math.isfinite(threshold) or duration_seconds < 0:
                    raise ValueError("Invalid threshold or duration")

            except (TypeError, ValueError):
                logger.exception(
                    "[HARDWARE] Invalid configuration for rule %s",
                    rule_id,
                )
                continue

            # Fetch the actual hardware metric values from Prometheus.
            try:
                results = get_hardware_metrics(
                    system_id=system_id,
                    metric_name=metric_name,
                )

            except Exception:
                logger.exception(
                    "[HARDWARE] Failed to fetch metric %s for system %s",
                    metric_name,
                    system_id,
                )
                continue

            if not isinstance(results, list):
                logger.warning(
                    "[HARDWARE] Malformed Prometheus results for %s",
                    metric_name,
                )
                continue

            for result in results:

                if not isinstance(result, dict):
                    logger.warning(
                        "[HARDWARE] Malformed Prometheus sample for %s",
                        metric_name,
                    )
                    continue

                raw_labels = result.get("metric")
                labels = raw_labels if isinstance(raw_labels, dict) else {}
                value_data = result.get("value")

                if not isinstance(value_data, (list, tuple)) or len(value_data) < 2:
                    logger.warning(
                        "[HARDWARE] Invalid Prometheus result for %s",
                        metric_name,
                    )
                    continue

                try:
                    if isinstance(value_data[1], bool):
                        raise ValueError("Metric value must be numeric")

                    current_value = float(value_data[1])

                    if not math.isfinite(current_value):
                        raise ValueError("Metric value is not finite")

                except (TypeError, ValueError):
                    logger.warning(
                        "[HARDWARE] Invalid value for metric %s",
                        metric_name,
                    )
                    continue

                target, sensor_label_name, sensor_value = _resolve_series_target(
                    metric_name,
                    labels,
                    fallback_target=fallback_target,
                )

                # Each rule, target (and sensor label when present), and metric
                # gets an independent Redis duration timer.
                identity = {
                    "category": "hardware",
                    "system_id": system_id,
                    "rule_id": rule_id,
                    "target": target,
                    "metric": metric_name,
                    "operator": operator,
                    "threshold": threshold,
                    "duration_seconds": duration_seconds,
                }
                if sensor_label_name and sensor_value:
                    identity[sensor_label_name] = sensor_value

                try:
                    threshold_match = check_threshold(
                        current_value,
                        operator,
                        threshold,
                    )

                except Exception:
                    logger.exception(
                        "[HARDWARE] Threshold evaluation failed for rule %s",
                        rule_id,
                    )
                    continue

                # Condition is no longer violated: clear this sensor's timer
                # and resolve any existing incident for this exact identity.
                if not threshold_match:

                    timer_cleared = clear_duration(identity)

                    if timer_cleared:
                        incident_metadata = {
                            "rule_id": rule_id,
                            "system_id": system_id,
                            "monitor_type": "hardware",
                            "incident_type": "hardware",
                            "severity": rule_details.get("severity"),
                            "priority": rule_details.get("priority"),
                            "target_type": target_type,
                            "target": target,
                            "pid": None,
                            "metric": metric_name,
                            "violated_metric": metric,
                            "value": current_value,
                        }

                        try:
                            manage_incidents(
                                incident_metadata,
                                condition_violated=False,
                            )

                        except Exception:
                            logger.exception(
                                "[HARDWARE] Failed to resolve incident "
                                "for rule %s",
                                rule_id,
                            )

                    logger.info(
                        "[HARDWARE] Rule %s: %s (%s) = %s; condition not violated",
                        rule_id,
                        metric_name,
                        target,
                        current_value,
                    )

                    continue

                # Condition is violated: check whether it has persisted.
                try:
                    duration_match = check_duration(
                        identity,
                        duration_seconds=duration_seconds,
                    )

                except Exception:
                    logger.exception(
                        "[HARDWARE] Duration evaluation failed for rule %s",
                        rule_id,
                    )
                    continue

                try:
                    snapshot = duration_snapshot(
                        identity,
                        duration_seconds,
                    )

                except Exception:
                    logger.exception(
                        "[HARDWARE] Duration snapshot failed for rule %s",
                        rule_id,
                    )
                    snapshot = None

                logger.info(
                    "[HARDWARE] Rule %s: %s (%s) = %s; "
                    "threshold violated; duration_match=%s; snapshot=%s",
                    rule_id,
                    metric_name,
                    target,
                    current_value,
                    duration_match,
                    snapshot,
                )

                if not duration_match:
                    continue

                incident = {
                    "rule_id": rule_id,
                    "system_id": system_id,
                    "monitor_type": "hardware",
                    "incident_type": "hardware",
                    "severity": rule_details.get("severity"),
                    "priority": rule_details.get("priority"),
                    "target_type": target_type,
                    "target": target,
                    "pid": None,
                    "actions": rule.get("actions", []),
                    "violated_metric": metric,
                    "metric": metric_name,
                    "value": current_value,
                }

                try:
                    manage_incidents(
                        incident,
                        condition_violated=True,
                    )

                except Exception:
                    logger.exception(
                        "[HARDWARE] Failed to manage incident for rule %s",
                        rule_id,
                    )

        return None
