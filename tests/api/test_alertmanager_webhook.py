from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app import main
from app.api import incidents

client = TestClient(main.app)
URL = "/api/v1/webhooks/alertmanager"
AUTH = {"Authorization": "Bearer test-webhook-token"}  # set in conftest
FIRING = {"status": "firing", "alerts": [{
    "status": "firing",
    "labels": {"alertname": "PostgresDiskAlmostFull", "instance": "lab-postgres", "metric": "disk_used_percent", "severity": "CRITICAL"},
    "annotations": {"summary": "disk_used_percent > 95% on lab-postgres", "value": "96.9"},
}]}


@pytest.fixture(autouse=True)
def fresh_firings():
    incidents.FIRINGS.clear()


def test_webhook_rejects_missing_or_wrong_token(db):
    assert client.post(URL, json=FIRING).status_code == 401
    assert client.post(URL, json=FIRING, headers={"Authorization": "Bearer nope"}).status_code == 401


def test_real_alert_opens_one_incident_and_duplicates_are_skipped(db):
    client.post("/api/v1/lab/reset")
    client.post("/api/v1/lab/chaos/fill_disk")
    first = client.post(URL, json=FIRING, headers=AUTH)
    assert first.status_code == 200
    [incident] = first.json()
    assert incident["playbook"] == "pg-disk-full" and incident["status"] == "WAITING_FOR_APPROVAL"
    assert client.post(URL, json=FIRING, headers=AUTH).json() == []  # Alertmanager repeating the same firing


def test_a_new_firing_after_a_fix_opens_a_new_incident(db, monkeypatch):
    client.post("/api/v1/lab/reset")
    client.post("/api/v1/lab/chaos/fill_disk")
    first = {"status": "firing", "alerts": [{**FIRING["alerts"][0], "startsAt": "2026-12-04T05:10:43.439557071Z"}]}
    assert len(client.post(URL, json=first, headers=AUTH).json()) == 1
    later = incidents.utcnow() + timedelta(seconds=10)  # past the 5 s window, on our clock only
    monkeypatch.setattr(incidents, "utcnow", lambda: later)
    assert client.post(URL, json=first, headers=AUTH).json() == []  # a repeat of the same firing, even much later
    refired = {"status": "firing", "alerts": [{**FIRING["alerts"][0], "startsAt": "2026-12-04T05:10:33.439557071Z"}]}
    assert len(client.post(URL, json=refired, headers=AUTH).json()) == 1  # new firing; an older-looking startsAt (VM clock drift) still counts


def test_a_firing_skipped_for_a_dashboard_incident_stays_skipped(db, monkeypatch):
    client.post("/api/v1/lab/reset")
    client.post("/api/v1/lab/chaos/fill_disk")
    client.post("/api/v1/alerts", json={"metric": "disk_used_percent", "instance": "lab-postgres", "value": 96})
    assert client.post(URL, json=FIRING, headers=AUTH).json() == []  # the dashboard raised it moments ago
    later = incidents.utcnow() + timedelta(seconds=10)
    monkeypatch.setattr(incidents, "utcnow", lambda: later)
    assert client.post(URL, json=FIRING, headers=AUTH).json() == []  # Alertmanager's repeat must not open a duplicate


def test_resolved_notifications_are_ignored(db):
    resolved = {"status": "resolved", "alerts": [{**FIRING["alerts"][0], "status": "resolved"}]}
    assert client.post(URL, json=resolved, headers=AUTH).json() == []


def test_nginx_down_alert_opens_the_nginx_playbook(db):
    client.post("/api/v1/lab/reset")
    client.post("/api/v1/lab/chaos/break_nginx_config")
    down = {"status": "firing", "alerts": [{
        "status": "firing",
        "labels": {"alertname": "NginxDown", "instance": "lab-nginx", "metric": "up", "severity": "CRITICAL"},
        "annotations": {"summary": "up == 0 on lab-nginx (nginx is down)", "value": "0"},
    }]}
    [incident] = client.post(URL, json=down, headers=AUTH).json()
    assert incident["playbook"] == "nginx-crash-loop"
