import pytest
from datetime import datetime, timezone

from app.services.evidence_selector import select_evidence


def test_memory_anomaly_selects_relevant_evidence():

    event = {
        "category": "memory",
        "metric": "system_memory_usage_percent",
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    evidence = [
        {
            "source": "prometheus",
            "metric_name": "system_memory_usage_percent",
            "description": "Historical memory usage data.",
            "timestamp": "2026-12-25T07:12:30+00:00",
        },
        {
            "source": "loki",
            "description": (
                "Log severity: error. "
                "Message: Out of memory: Killed process 1234."
            ),
            "timestamp": "2026-12-25T07:12:00+00:00",
        },
        {
            "source": "loki",
            "description": (
                "Log severity: error. "
                "Message: WhatsApp ALSA audio configuration failed."
            ),
            "timestamp": "2026-12-25T07:12:20+00:00",
        },
    ]

    result = select_evidence(event, evidence)

    selected = result["selected_evidence"]

    assert len(selected) == 2

    assert selected[0]["source"] == "prometheus"

    assert "Out of memory" in selected[1]["description"]

    assert result["selection_summary"]["excluded_count"] == 1


@pytest.mark.parametrize(
    "category,metric,description",
    [
        (
            "cpu",
            "system_cpu_usage_percent",
            "CPU utilization increased significantly.",
        ),
        (
            "disk",
            "system_disk_usage_percent",
            "Disk storage usage increased.",
        ),
        (
            "network",
            "system_network_usage",
            "Network connection latency increased.",
        ),
    ],
)
def test_selects_category_relevant_logs(
    category,
    metric,
    description,
):
    event = {
        "category": category,
        "metric": metric,
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    evidence = [
        {
            "source": "loki",
            "description": description,
            "timestamp": "2026-12-25T07:12:00+00:00",
        }
    ]

    result = select_evidence(event, evidence)

    assert len(result["selected_evidence"]) == 1


def test_rejects_unrelated_error_log_near_anomaly():
    event = {
        "category": "memory",
        "metric": "system_memory_usage_percent",
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    evidence = [
        {
            "source": "loki",
            "description": (
                "Log severity: error. "
                "Message: WhatsApp ALSA audio configuration failed."
            ),
            "timestamp": "2026-12-25T07:12:20+00:00",
        }
    ]

    result = select_evidence(event, evidence)

    assert len(result["selected_evidence"]) == 0
    assert result["selection_summary"]["excluded_count"] == 1


def test_selects_relevant_evidence_without_timestamp():
    event = {
        "category": "memory",
        "metric": "system_memory_usage_percent",
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    evidence = [
        {
            "source": "loki",
            "description": (
                "Log severity: error. "
                "Message: Memory allocation failure detected."
            ),
        }
    ]

    result = select_evidence(event, evidence)

    assert len(result["selected_evidence"]) == 1

    selected = result["selected_evidence"][0]

    assert selected["source"] == "loki"
    assert "Temporally close to anomaly" not in (
        result["selection_summary"]["selected_details"][0]["reasons"]
    )


def test_returns_no_evidence_when_nothing_is_relevant():
    event = {
        "category": "memory",
        "metric": "system_memory_usage_percent",
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    evidence = [
        {
            "source": "loki",
            "description": "Systemd completed a routine service operation.",
            "timestamp": "2026-12-25T07:12:20+00:00",
        },
        {
            "source": "loki",
            "description": "NetworkManager dispatcher started.",
            "timestamp": "2026-12-25T07:12:25+00:00",
        },
    ]

    result = select_evidence(event, evidence)

    assert result["selected_evidence"] == []
    assert result["selection_summary"]["selected_count"] == 0
    assert result["selection_summary"]["excluded_count"] == 2


def test_handles_empty_evidence_list():
    event = {
        "category": "memory",
        "metric": "system_memory_usage_percent",
        "target": "system-3",
        "detected_at": "2026-12-25T07:12:30+00:00",
    }

    result = select_evidence(event, [])

    assert result["selected_evidence"] == []
    assert result["selection_summary"]["total_evidence"] == 0
    assert result["selection_summary"]["selected_count"] == 0
    assert result["selection_summary"]["excluded_count"] == 0