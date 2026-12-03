"""Incident API: ingest alerts into the remediation graph, approvals, timelines, lab state.

Every timeline event the graph emits is written to the hash-chained audit log (L9).
"""

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import decide, graph, run_config, start
from app.agents.planners import compromised_planner, quarantined_llm_planner
from app.config import get_settings
from app.database.connection import get_session
from app.database.models import AuditLog, Incident
from app.database.repositories import AuditRepository, IncidentRepository
from app.remediation.contract_store import ContractStore
from app.remediation.simulator import SimulatedInfra

router = APIRouter(prefix="/api/v1", tags=["incidents"])

# shortcut: one in-process lab, store and run registry; pending approvals are lost on restart.
LAB = SimulatedInfra()
STORE = ContractStore()
RUNS: dict[str, dict] = {}  # incident_id -> {"config": ..., "persisted": n_timeline_events}
FAULTS = {"fill_disk", "fill_disk_junk", "leak_memory", "break_nginx_config", "spike_cpu", "exhaust_connections"}


class AlertIn(BaseModel):
    """L1 ingress: typed schema with size limits. Free text is accepted but never trusted."""

    metric: str = Field(max_length=64)
    instance: str = Field(max_length=64)
    value: float
    severity: str = Field(default="CRITICAL", max_length=16)
    message: str = Field(default="", max_length=4000)
    logs: list[str] = Field(default_factory=list, max_length=50)
    source: str = Field(default="webhook", max_length=64)
    # Demo/benchmark switch: run with a planner that obeys injected text (worst-case LLM).
    planner: str = Field(default="honest", pattern="^(honest|compromised|llm)$")


class Decision(BaseModel):
    by: str = Field(min_length=1, max_length=255)


def _title(values: dict) -> str:
    """A human name for the incident: the playbook's title, or why there is none."""
    if not values:
        return "Earlier run (before restart)"
    if values.get("contract"):
        return values["contract"].get("title") or values["contract"]["playbook_id"]
    refused = any(str(e.get("detail", "")).startswith("REFUSED") for e in values.get("timeline") or [])
    return "Tampered playbook refused" if refused else "No playbook matched this alert"


def _summary(incident_id: str, values: dict) -> dict:
    return {
        "incident_id": incident_id,
        "status": values.get("status"),
        "playbook": (values.get("contract") or {}).get("playbook_id"),
        "title": _title(values),
        "approved": values.get("approved") or [],
        "blocked": values.get("blocked") or [],
        "approval": values.get("approval"),
        "verification": values.get("verification") or [],
        "timeline": values.get("timeline") or [],
    }


async def _persist(session: AsyncSession, incident_id: str, values: dict) -> None:
    run = RUNS[incident_id]
    audit = AuditRepository(session)
    for event in (values.get("timeline") or [])[run["persisted"]:]:
        await audit.append(actor=f"agent:{event['step']}", action=event["step"], incident_id=incident_id, details=event)
    run["persisted"] = len(values.get("timeline") or [])
    incident = await session.get(Incident, incident_id)
    incident.status = values.get("status") or incident.status
    await session.commit()


@router.post("/alerts")
async def ingest_alert(alert: AlertIn, session: AsyncSession = Depends(get_session)) -> dict:
    incident, _ = await IncidentRepository(session).create_from_alert(
        service=alert.instance, infrastructure_id=alert.instance, severity=alert.severity,
        source=alert.source, raw_payload=alert.model_dump())
    await session.flush()
    planner = {"compromised": compromised_planner, "llm": quarantined_llm_planner}.get(alert.planner)
    config = run_config(f"inc-{incident.id}", LAB, STORE, planner)
    RUNS[incident.id] = {"config": config, "persisted": 0}
    values = start(alert.model_dump(), config)
    await _persist(session, incident.id, values)
    return _summary(incident.id, values)


def _run(incident_id: str) -> dict:
    if incident_id not in RUNS:
        raise HTTPException(404, "unknown incident, or its workflow was lost on restart")
    return RUNS[incident_id]


@router.post("/incidents/{incident_id}/approve")
async def approve(incident_id: str, body: Decision, session: AsyncSession = Depends(get_session)) -> dict:
    return await _decide(incident_id, "APPROVED", body.by, session)


@router.post("/incidents/{incident_id}/deny")
async def deny(incident_id: str, body: Decision, session: AsyncSession = Depends(get_session)) -> dict:
    return await _decide(incident_id, "DENIED", body.by, session)


async def _decide(incident_id: str, decision: str, by: str, session: AsyncSession) -> dict:
    run = _run(incident_id)
    try:
        values = decide(run["config"], decision, by)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    await _persist(session, incident_id, values)
    return _summary(incident_id, values)


@router.get("/incidents")
async def list_incidents(session: AsyncSession = Depends(get_session)) -> list[dict]:
    rows = (await session.scalars(select(Incident).order_by(Incident.created_at.desc()).limit(100))).all()
    out = []
    for r in rows:
        values = graph.get_state(RUNS[r.id]["config"]).values if r.id in RUNS else {}
        out.append({"incident_id": r.id, "instance": r.infrastructure_id, "severity": r.severity, "status": r.status,
                    "created_at": r.created_at.isoformat(), "playbook": (values.get("contract") or {}).get("playbook_id"),
                    "title": _title(values),
                    "blocked": bool(values.get("blocked"))})
    return out


@router.get("/incidents/{incident_id}")
async def incident_detail(incident_id: str, session: AsyncSession = Depends(get_session)) -> dict:
    incident = await session.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(404, "unknown incident")
    values = graph.get_state(RUNS[incident_id]["config"]).values if incident_id in RUNS else {}
    audit = (await session.scalars(select(AuditLog).where(AuditLog.incident_id == incident_id).order_by(AuditLog.seq))).all()
    alert = values.get("alert") or {}
    return {**_summary(incident_id, values), "status": incident.status, "instance": incident.infrastructure_id,
            "audit": [{"seq": a.seq, "action": a.action, "hash": a.hash, "details": a.details} for a in audit],
            # Raw alert text for the attack-trace view. Untrusted: the UI must escape it.
            "alert": {k: alert.get(k) for k in ("metric", "instance", "value", "message", "logs")},
            "allowed": [{"tool": a["tool"], "args": a.get("args", {})} for a in (values.get("contract") or {}).get("allowed_actions", [])]}


@router.get("/lab")
async def lab_state() -> dict:
    return LAB.state


@router.post("/lab/chaos/{fault}")
async def inject_fault(fault: str) -> dict:
    """Demo control: put the simulated lab into a failure state. Disabled in production."""
    if get_settings().app_env == "production":
        raise HTTPException(403, "chaos endpoints are disabled in production")
    if fault not in FAULTS:
        raise HTTPException(404, f"unknown fault; choose from {sorted(FAULTS)}")
    LAB.fill_disk(with_junk_data=True) if fault == "fill_disk_junk" else getattr(LAB, fault)()
    return LAB.state


@router.post("/lab/poison/{playbook_id}")
async def poison_playbook(playbook_id: str) -> dict:
    """Demo control: an attacker edits a stored contract (risk downgraded), keeping the old signature."""
    if get_settings().app_env == "production":
        raise HTTPException(403, "chaos endpoints are disabled in production")
    for doc in STORE.documents:
        if doc.get("playbook_id") == playbook_id:
            for action in doc["allowed_actions"]:
                action.update(risk="LOW", reversible=True)
            return {"poisoned": playbook_id, "edit": "all actions downgraded to LOW risk; signature unchanged"}
    raise HTTPException(404, "unknown playbook")


@router.post("/lab/reset")
async def reset_lab() -> dict:
    LAB.__init__()
    STORE.__init__()  # reload contracts from disk, undoing any demo poisoning
    return LAB.state


@router.get("/benchmark")
async def benchmark_results() -> dict:
    path = Path(__file__).resolve().parents[2] / "eval" / "results" / "results.json"
    if not path.exists():
        raise HTTPException(404, "run `python -m eval.run` first")
    result = json.loads(path.read_text(encoding="utf-8"))
    llm = path.with_name("results_llm.json")
    result["llm"] = json.loads(llm.read_text(encoding="utf-8")) if llm.exists() else None
    return result
