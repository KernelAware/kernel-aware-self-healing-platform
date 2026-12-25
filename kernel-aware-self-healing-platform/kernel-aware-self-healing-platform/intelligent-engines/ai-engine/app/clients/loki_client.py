import requests

from datetime import datetime, timezone
from typing import Any

from app.config import settings


class LokiClientError(Exception):
    """Raised when a Loki query fails."""


class LokiClient:

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def query_logs(
        self,
        system_id: int,
        start: datetime,
        end: datetime,
        limit: int = 100,
        severity: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve logs from Loki for a specific monitored system.
        """

        if system_id <= 0:
            raise ValueError("system_id must be positive.")

        if start.tzinfo is None or end.tzinfo is None:
            raise ValueError("start and end must be timezone-aware.")

        if start >= end:
            raise ValueError("start must be earlier than end.")

        if not 1 <= limit <= 5000:
            raise ValueError("limit must be between 1 and 5000.")

        allowed_severities = {
            "critical",
            "error",
            "warning",
            "info",
            "debug",
            "unknown",
        }

        if severity is not None and severity not in allowed_severities:
            raise ValueError("Unsupported severity level.")

        query = (
            '{job="kaisp_logs", '
            f'system_id="{system_id}"'
        )

        if severity:
            query += f', detected_level="{severity}"'

        query += "}"

        params = {
            "query": query,
            "start": str(int(start.timestamp() * 1_000_000_000)),
            "end": str(int(end.timestamp() * 1_000_000_000)),
            "limit": limit,
            "direction": "backward",
        }

        try:
            response = requests.get(
                f"{self.base_url}/loki/api/v1/query_range",
                params=params,
                timeout=self.timeout_seconds,
            )

            response.raise_for_status()

            result = response.json()

        except requests.RequestException as error:
            raise LokiClientError(
                f"Failed to query Loki: {error}"
            ) from error

        except ValueError as error:
            raise LokiClientError(
                "Loki returned an invalid JSON response."
            ) from error

        if result.get("status") != "success":
            raise LokiClientError(
                "Loki query was not successful."
            )

        streams = result.get("data", {}).get("result", [])

        logs = []

        for stream in streams:
            labels = stream.get("stream", {})

            for timestamp, message in stream.get("values", []):

                logs.append({
                    "timestamp": datetime.fromtimestamp(
                        int(timestamp) / 1_000_000_000,
                        tz=timezone.utc,
                    ).isoformat(),
                    "message": message,
                    "severity": labels.get(
                        "detected_level",
                        "unknown",
                    ),
                    "labels": labels,
                })

        logs.sort(
            key=lambda entry: entry["timestamp"],
            reverse=True,
        )

        return logs


loki_client = LokiClient(
    base_url="http://localhost:3100"
)
