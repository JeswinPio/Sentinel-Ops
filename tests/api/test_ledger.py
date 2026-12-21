"""LEDGER=anvil end to end: 2-of-3 blockchain approval and on-chain audit anchors. Needs the lab's Anvil (port 8545)."""

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app import main
from app.config import get_settings
from app.database.models import AuditLog
from tests.api.test_incidents_api import DISK

URL = "http://127.0.0.1:8545"
try:
    httpx.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []}, timeout=1)
except httpx.HTTPError:
    pytest.skip("Anvil is not running (docker compose -f lab/docker-compose.yml up -d)", allow_module_level=True)

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def ledger_on(db, monkeypatch, tmp_path):
    monkeypatch.setenv("LEDGER", "anvil")
    monkeypatch.setenv("LEDGER_ADDRESS_FILE", str(tmp_path / "contract.txt"))  # a fresh contract per test
    get_settings.cache_clear()
    client.post("/api/v1/lab/reset")
    yield
    get_settings.cache_clear()


def _waiting() -> str:
    client.post("/api/v1/lab/chaos/fill_disk")
    body = client.post("/api/v1/alerts", json=DISK).json()
    assert body["status"] == "WAITING_FOR_APPROVAL"
    return body["incident_id"]


def test_fix_runs_only_after_two_different_operators_approve_on_chain():
    inc = _waiting()
    first = client.post(f"/api/v1/incidents/{inc}/approve", json={"by": "a", "operator": 1}).json()
    assert first["status"] == "WAITING_FOR_APPROVAL" and first["ledger"]["approved_by"] == [1]

    again = client.post(f"/api/v1/incidents/{inc}/approve", json={"by": "a", "operator": 1})
    assert again.status_code == 409 and "already approved" in again.json()["detail"]
    assert client.get("/api/v1/lab").json()["lab-postgres"]["disk_used_percent"] >= 80  # nothing ran yet

    done = client.post(f"/api/v1/incidents/{inc}/approve", json={"by": "b"}).json()  # defaults to the next operator
    assert done["status"] == "RESOLVED"
    assert any("operator-1 and operator-2 on the blockchain" in e["detail"] for e in done["timeline"])


def test_one_operator_deny_stops_the_fix():
    inc = _waiting()
    client.post(f"/api/v1/incidents/{inc}/approve", json={"by": "a", "operator": 1})
    assert client.post(f"/api/v1/incidents/{inc}/deny", json={"by": "c", "operator": 3}).json()["status"] == "DENIED"


def test_chain_anchor_catches_deleted_rows_even_without_the_anchor_file(db):
    _waiting()
    body = client.get("/api/v1/audit/verify").json()
    assert body["ok"] is True and body["ledger"]["anchored"] >= 1
    get_settings().audit_anchor_file.unlink(missing_ok=True)  # the attacker removes the local copy too
    with db.begin() as conn:
        last = conn.execute(select(func.max(AuditLog.seq))).scalar()
        conn.execute(delete(AuditLog).where(AuditLog.seq == last))
    body = client.get("/api/v1/audit/verify").json()
    assert body["ok"] is False and "deleted" in body["reason"]
