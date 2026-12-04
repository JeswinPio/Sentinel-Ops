from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)
URL = "/api/v1/webhooks/alertmanager"
AUTH = {"Authorization": "Bearer test-webhook-token"}  # set in conftest
FIRING = {"status": "firing", "alerts": [{
    "status": "firing",
    "labels": {"alertname": "PostgresDiskAlmostFull", "instance": "lab-postgres", "metric": "disk_used_percent", "severity": "CRITICAL"},
    "annotations": {"summary": "disk_used_percent > 95% on lab-postgres", "value": "96.9"},
}]}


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


def test_a_new_firing_after_a_fix_opens_a_new_incident(db):
    client.post("/api/v1/lab/reset")
    client.post("/api/v1/lab/chaos/fill_disk")
    assert len(client.post(URL, json=FIRING, headers=AUTH).json()) == 1
    later = (datetime.now(timezone.utc) + timedelta(seconds=8)).strftime("%Y-%m-%dT%H:%M:%S.%f123Z")  # nanoseconds, as sent
    refired = {"status": "firing", "alerts": [{**FIRING["alerts"][0], "startsAt": later}]}
    assert len(client.post(URL, json=refired, headers=AUTH).json()) == 1


def test_resolved_notifications_are_ignored(db):
    resolved = {"status": "resolved", "alerts": [{**FIRING["alerts"][0], "status": "resolved"}]}
    assert client.post(URL, json=resolved, headers=AUTH).json() == []
