import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = Path(__file__).resolve().parents[1]
for path in (BACKEND_ROOT.parent, BACKEND_ROOT / "app"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from database.connection import Base, get_db
from models.users import User
from routers import alerts, incidents, platform_settings
from schemas.platform_settings import NotificationSettings
from services.authentication import create_access_token
from services.platform_settings import effective_healing_action, notification_block_reason

NOW = datetime(2026, 1, 1, 23, 30, tzinfo=timezone.utc)


@pytest.fixture
def env(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    make_session = sessionmaker(bind=engine, expire_on_commit=False)
    session = make_session()
    headers = {}
    for role in ("administrator", "operator", "viewer"):
        user = User(operator_name=role, operator_role=role, email=f"{role}@example.com", operator_key_hash="x")
        session.add(user)
        session.commit()
        headers[role] = {"Authorization": f"Bearer {create_access_token(user)}"}

    app = FastAPI()
    app.include_router(platform_settings.router)
    app.include_router(incidents.router)
    app.dependency_overrides[get_db] = lambda: session
    sent = []

    class Response:
        def raise_for_status(self): pass
        def json(self): return {"status": "SUCCESS"}

    monkeypatch.setattr(incidents, "get_incident", lambda _id: {"system_id": 3, "category": "service", "target": "nginx"})
    monkeypatch.setattr(incidents.requests, "post", lambda url, json, timeout: sent.append(json) or Response())
    monkeypatch.setattr(alerts, "SessionLocal", make_session)
    yield TestClient(app), headers, sent
    session.close()
    engine.dispose()


def save(client, headers, section, **values):
    return client.put(f"/settings/{section}", json=values, headers=headers["administrator"])


def heal(client, action="restart-service"):
    return client.post("/incidents/INC-1/approve-execute", json={"action": action})


def test_only_administrators_change_settings(env):
    client, headers, _ = env
    assert client.get("/settings").status_code == 401
    assert client.get("/settings", headers=headers["viewer"]).json()["healing"]["enabled"] is True
    for role in ("operator", "viewer"):
        assert client.put("/settings/healing", json={"enabled": False}, headers=headers[role]).status_code == 403
    assert client.get("/settings/audit", headers=headers["viewer"]).status_code == 403


def test_changes_are_saved_and_audited_once(env):
    client, headers, _ = env
    for _ in range(2):
        assert save(client, headers, "healing", enabled=False).status_code == 200
    assert client.get("/settings", headers=headers["viewer"]).json()["healing"]["enabled"] is False
    audit = client.get("/settings/audit", headers=headers["operator"]).json()
    assert len(audit) == 1
    assert audit[0]["user_name"] == "administrator"
    assert audit[0]["detail"] == {"enabled": {"from": True, "to": False}}


@pytest.mark.parametrize("section,values", [
    ("healing", {"cooldown_minutes": -1}),
    ("healing", {"allowed_actions": ["format-disk"]}),
    ("healing", {"typo": 1}),
    ("display", {"cpu": {"warning": 90, "critical": 80}}),
    ("notifications", {"quiet_hours": {"timezone": "Mars/Base"}}),
    ("notifications", {"quiet_hours": {"enabled": True, "start": "10:00", "end": "10:00"}}),
    ("notifications", {"maintenance_windows": [
        {"name": "x", "starts_at": "2026-01-02T00:00:00Z", "ends_at": "2026-01-01T00:00:00Z"}]}),
])
def test_invalid_settings_are_rejected(env, section, values):
    client, headers, _ = env
    assert save(client, headers, section, **values).status_code == 422


def test_healing_switch_and_allowed_actions_block_execution(env):
    client, headers, sent = env
    assert heal(client).status_code == 200
    save(client, headers, "healing", allowed_actions=["start-service"])
    assert heal(client).status_code == 403
    save(client, headers, "healing", enabled=False)
    assert heal(client, "start-service").status_code == 403
    assert len(sent) == 1


def test_cooldown_applies_to_the_same_action_and_target(env):
    client, headers, sent = env
    save(client, headers, "healing", cooldown_minutes=10)
    assert heal(client).status_code == 200
    assert heal(client).status_code == 429
    assert heal(client, "stop-service").status_code == 200
    assert len(sent) == 2


def test_process_actions_are_checked_as_kill_process():
    assert effective_healing_action("restart-service", "process") == "kill-process"
    assert effective_healing_action("RUN-COMMAND", "process") == "run-command"
    # The engine does not recognise the underscore spelling, so it would kill the process.
    assert effective_healing_action("run_command", "process") == "kill-process"
    assert effective_healing_action("restart_service", "service") == "restart-service"


def blocked(severity="Warning", now=NOW, **values):
    return notification_block_reason(NotificationSettings.model_validate(values), severity, now)


def test_notification_rules():
    assert blocked() is None
    assert blocked(enabled=False)
    assert blocked("Warning", min_severity="high")
    assert blocked("High", min_severity="high") is None
    assert blocked("Mystery", min_severity="critical") is None


def test_quiet_hours_cross_midnight_and_use_the_timezone():
    quiet = {"enabled": True, "start": "22:00", "end": "07:00"}
    assert blocked(quiet_hours=quiet)
    assert blocked("Critical", quiet_hours=quiet) is None
    assert blocked("Critical", quiet_hours={**quiet, "allow_critical": False})
    assert blocked(quiet_hours=quiet, now=NOW.replace(hour=7, minute=0)) is None
    # 03:30 UTC is 09:00 in Colombo.
    assert blocked(quiet_hours={**quiet, "timezone": "Asia/Colombo"}, now=NOW.replace(hour=3)) is None


def test_maintenance_window_blocks_even_critical():
    window = {"name": "Patch", "starts_at": NOW.isoformat(), "ends_at": (NOW + timedelta(hours=1)).isoformat()}
    assert blocked("Critical", maintenance_windows=[window])
    assert blocked("Critical", maintenance_windows=[window], now=NOW + timedelta(hours=1)) is None


def test_senders_respect_settings_and_one_failure_does_not_stop_the_rest(env, monkeypatch):
    client, headers, _ = env
    calls = []

    def failing(_incident):
        raise RuntimeError("SMTP down")

    monkeypatch.setattr(alerts, "send_incident_detected_emails", failing)
    failing.__name__ = "emails"
    for name in ("slack", "teams", "jira", "servicenow"):
        def send(_incident, name=name):
            calls.append(name)
        monkeypatch.setattr(alerts, f"send_incident_detected_{name}", send)

    alerts._send_incident_notifications({"id": "1", "severity": "High"})
    assert calls == ["slack", "teams", "jira", "servicenow"]
    save(client, headers, "notifications", enabled=False)
    alerts._send_incident_notifications({"id": "2", "severity": "Critical"})
    assert len(calls) == 4


def test_test_email_goes_only_to_the_caller(env, monkeypatch):
    client, headers, _ = env
    sent = []
    monkeypatch.setattr(platform_settings, "send_email", lambda to, subject, body: sent.append(to))
    assert client.post("/settings/email/test", headers=headers["operator"]).status_code == 403
    assert client.post("/settings/email/test", headers=headers["administrator"]).status_code == 200
    assert sent == ["administrator@example.com"]
