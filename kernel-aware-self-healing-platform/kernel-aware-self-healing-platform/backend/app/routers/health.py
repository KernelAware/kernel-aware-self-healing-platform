import os
from concurrent.futures import ThreadPoolExecutor

import requests
from fastapi import APIRouter
from system_config import SYSTEM_ID


router = APIRouter()

ENGINE_URLS = {
    "decision": os.environ.get("DECISION_ENGINE_URL", "http://localhost:8002").rstrip("/"),
    "healing": os.environ.get("HEALING_ENGINE_URL", "http://localhost:8004").rstrip("/"),
}
ENGINE_TIMEOUT_SECONDS = 2


def _engine_status(url: str) -> str:
    try:
        response = requests.get(f"{url}/health", timeout=ENGINE_TIMEOUT_SECONDS)
    except requests.Timeout:
        # The process may be up but busy, for example running a healing action.
        return "unresponsive"
    except requests.RequestException:
        return "offline"
    return "online" if response.ok else "unhealthy"


@router.get("/health")
def health():
    # Liveness must stay responsive when the external database is slow or down.
    return {"status": "healthy"}


@router.get("/system-config")
def system_config():
    """Expose the backend's runtime system identity to the static Dashboard."""
    return {"system_id": SYSTEM_ID}


@router.get("/engines/health")
def engines_health():
    """Report whether the engines the Dashboard cannot reach directly are up."""
    with ThreadPoolExecutor(max_workers=len(ENGINE_URLS)) as pool:
        return dict(zip(ENGINE_URLS, pool.map(_engine_status, ENGINE_URLS.values())))
