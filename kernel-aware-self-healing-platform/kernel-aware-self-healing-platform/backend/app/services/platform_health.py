"""Checks whether each part of the platform answers."""

import os
import socket
from concurrent.futures import ThreadPoolExecutor

import requests
from sqlalchemy import text

from database.connection import engine
from database.redis_connection import redis_client

_TIMEOUT = 2


def _http(url: str) -> None:
    requests.get(url, timeout=_TIMEOUT).raise_for_status()


def _database() -> None:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))


def _kafka() -> None:
    address = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:29092").split(",")[0]
    host, _, port = address.strip().rpartition(":")
    socket.create_connection((host, int(port)), timeout=_TIMEOUT).close()


def _url(variable: str, default: str, path: str) -> str:
    return os.getenv(variable, default).rstrip("/") + path


def _checks() -> dict:
    # The agent has no health route; its API schema is a cheap substitute.
    urls = {
        "Monitoring agent": _url("MONITORING_AGENT_URL", "http://localhost:8001", "/openapi.json"),
        "Decision engine": _url("DECISION_ENGINE_URL", "http://localhost:8002", "/health"),
        "Analytics engine": _url("ANALYTICS_ENGINE_URL", "http://localhost:8003", "/health"),
        "Healing engine": _url("HEALING_ENGINE_URL", "http://localhost:8004", "/health"),
        "Prometheus": _url("PROMETHEUS_URL", "http://localhost:9090", "/-/ready"),
        "Grafana": _url("GRAFANA_URL", "http://localhost:3000", "/api/health"),
        "Loki": _url("LOKI_URL", "http://localhost:3100", "/ready"),
    }
    return {
        "Database": _database,
        "Redis": redis_client.ping,
        "Kafka": _kafka,
        **{name: (lambda url=url: _http(url)) for name, url in urls.items()},
    }


def _run(check) -> dict:
    try:
        check()
        return {"online": True, "message": "Online"}
    except requests.HTTPError as error:
        return {"online": False, "message": f"Answers with HTTP {error.response.status_code}"}
    except Exception:
        # Connection errors can contain addresses and credentials; keep them out of the response.
        return {"online": False, "message": "Not reachable"}


def check_platform() -> list[dict]:
    checks = _checks()
    with ThreadPoolExecutor(max_workers=len(checks)) as pool:
        results = pool.map(_run, checks.values())
        return [{"name": name, **result} for name, result in zip(checks, results)]
