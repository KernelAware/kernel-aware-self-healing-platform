import re
from typing import Any

import requests

class PrometheusClientError(Exception):
    """Raised when communication with Prometheus fails."""


class PrometheusClient:
    """Client for retrieving system-specific infrastructure metrics."""

    def __init__(
        self,
        base_url: str = "http://localhost:9090",
        timeout: float = 10.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    @staticmethod
    def _validate_system_id(system_id: int) -> None:
        if not isinstance(system_id, int) or isinstance(system_id, bool):
            raise ValueError("system_id must be an integer.")

        if system_id <= 0:
            raise ValueError("system_id must be positive.")

    @staticmethod
    def _validate_metric_name(metric_name: str) -> None:
        if not re.fullmatch(r"[a-zA-Z_:][a-zA-Z0-9_:]*", metric_name):
            raise ValueError("Invalid Prometheus metric name.")

    def _request(
        self,
        endpoint: str,
        params: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            response = requests.get(
                f"{self.base_url}/api/v1/{endpoint}",
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()

        except requests.exceptions.Timeout as exc:
            raise PrometheusClientError(
                "Prometheus request timed out."
            ) from exc

        except requests.exceptions.ConnectionError as exc:
            raise PrometheusClientError(
                f"Cannot connect to Prometheus at {self.base_url}."
            ) from exc

        except requests.exceptions.RequestException as exc:
            raise PrometheusClientError(
                f"Prometheus request failed: {exc}"
            ) from exc

        try:
            result = response.json()
        except ValueError as exc:
            raise PrometheusClientError(
                "Prometheus returned invalid JSON."
            ) from exc

        if result.get("status") != "success":
            raise PrometheusClientError(
                f"Prometheus query failed: {result.get('error', 'Unknown error')}"
            )

        return result.get("data", {})

    def query_metric(
        self,
        metric_name: str,
        system_id: int,
    ) -> list[dict[str, Any]]:
        """Retrieve the latest metric value for one monitored system."""

        self._validate_system_id(system_id)
        self._validate_metric_name(metric_name)

        query = f'{metric_name}{{system_id="{system_id}"}}'

        data = self._request(
            endpoint="query",
            params={"query": query},
        )

        return data.get("result", [])

    def query_metric_range(
        self,
        metric_name: str,
        system_id: int,
        start: float,
        end: float,
        step: str = "15s",
    ) -> list[dict[str, Any]]:
        """Retrieve metric history for one monitored system."""

        self._validate_system_id(system_id)
        self._validate_metric_name(metric_name)

        if start >= end:
            raise ValueError("start must be earlier than end.")

        query = f'{metric_name}{{system_id="{system_id}"}}'

        data = self._request(
            endpoint="query_range",
            params={
                "query": query,
                "start": start,
                "end": end,
                "step": step,
            },
        )

        return data.get("result", [])