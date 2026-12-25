from datetime import datetime, timedelta, timezone
from typing import Any

from app.clients.loki_client import (
    LokiClientError,
    loki_client,
)


def collect_logs(
    system_id: int,
    start: datetime,
    end: datetime,
    severity: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """
    Collect infrastructure logs from Loki.

    Returns structured log data and collection status.
    """

    try:
        logs = loki_client.query_logs(
            system_id=system_id,
            start=start,
            end=end,
            limit=limit,
            severity=severity,
        )

        return {
            "status": "success",
            "system_id": system_id,
            "total_logs": len(logs),
            "logs": logs,
            "error": None,
        }

    except (LokiClientError, ValueError) as error:
        return {
            "status": "failed",
            "system_id": system_id,
            "total_logs": 0,
            "logs": [],
            "error": str(error),
        }


def collect_recent_logs(
    system_id: int,
    minutes: int = 5,
    severity: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """
    Collect logs from the most recent time window.
    """

    if minutes <= 0:
        raise ValueError("minutes must be positive.")

    end = datetime.now(timezone.utc)
    start = end - timedelta(minutes=minutes)

    return collect_logs(
        system_id=system_id,
        start=start,
        end=end,
        severity=severity,
        limit=limit,
    )
