"""Incident API: ingest alerts into the remediation graph, approvals, timelines, lab state.

Every timeline event the graph emits is written to the hash-chained audit log (L9).
"""

import asyncio
import logging
import hmac
import json
from datetime import timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import decide, graph, run_config, start
from app.agents.planners import compromised_planner, quarantined_llm_planner
from app.config import get_settings
from app.database.connection import get_session
from app.database.models import AuditLog, Incident, utcnow
from app.database.repositories import AuditRepository, IncidentRepository
from app.remediation.contract_store import ContractStore
from app.remediation.docker_lab import make_lab
from app.observability.tracing import callbacks
from app.remediation.simulator import ToolError
from app.security.ledger import Ledger, LedgerError, LedgerUnavailable, get_ledger

router = APIRouter(prefix="/api/v1", tags=["incidents"])

# shortcut: one in-process lab, store and run registry; pending approvals are lost on restart.
LAB = make_lab(get_settings().lab_backend, get_settings().prometheus_url)
STORE = ContractStore()
if get_settings().retriever == "qdrant":
    try:
        from app.rag.playbook_index import PlaybookIndex
        STORE.index = PlaybookIndex(STORE.documents)
    except Exception as exc:  # Qdrant down: exact match is equally safe, so start anyway and say so
        logging.getLogger(__name__).warning("qdrant index unavailable, using exact match: %s", type(exc).__name__)
RUNS: dict[str, dict] = {}  # incident_id -> {"config": ..., "persisted": n_timeline_events}
FIRINGS: set[tuple[str, str]] = set()  # (instance, startsAt) already turned into an incident; lost on restart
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
    # LEDGER=anvil only: which of the 3 operators decides. Approve defaults to the next one who has not approved yet.
    operator: int | None = Field(default=None, ge=1, le=3)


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
    await _anchor_on_chain(session)


async def _anchor_on_chain(session: AsyncSession) -> None:
    """LEDGER=anvil: copy the committed audit head to the blockchain. A down chain never stops incident handling."""
    try:
        ledger = await asyncio.to_thread(get_ledger)
        head = await AuditRepository(session).head() if ledger else None
        if head:
            await asyncio.to_thread(ledger.anchor, head["seq"], head["hash"])
    except LedgerError as exc:
        logging.getLogger(__name__).warning("ledger.anchor_skipped: %s", exc)


@router.post("/alerts")
async def ingest_alert(alert: AlertIn, session: AsyncSession = Depends(get_session)) -> dict:
    return await _ingest(alert, session)


class AlertmanagerPayload(BaseModel):
    """The subset of Alertmanager's webhook body Sentinel-Ops reads. Labels and annotations stay untrusted text."""

    status: str = Field(max_length=16)
    alerts: list[dict] = Field(max_length=20)


@router.post("/webhooks/alertmanager")
async def alertmanager_webhook(payload: AlertmanagerPayload, authorization: str = Header(default=""),
                               session: AsyncSession = Depends(get_session)) -> list[dict]:
    """L1: a real Prometheus/Alertmanager alert enters here, authenticated by a shared Bearer secret."""
    token = get_settings().lab_webhook_token
    if token is None:
        raise HTTPException(503, "webhook disabled: LAB_WEBHOOK_TOKEN is not set")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {token.get_secret_value()}".encode()):
        raise HTTPException(401, "bad webhook credentials")
    out = []
    for a in payload.alerts:
        if a.get("status") != "firing":
            continue
        labels, notes = a.get("labels") or {}, a.get("annotations") or {}
        try:
            alert = AlertIn(metric=labels.get("metric", ""), instance=labels.get("instance", ""),
                            value=float(notes.get("value", 0)), severity=labels.get("severity", "CRITICAL"),
                            message=notes.get("summary", ""), source="alertmanager")
        except ValueError as exc:
            raise HTTPException(422, f"unusable alert: {exc}")
        # Dedup, one incident per firing. Alertmanager repeats a firing with the same startsAt, so the pair is the key;
        # startsAt is never compared with our clock (Docker's VM clock can drift seconds from the host's). The window
        # catches the dashboard having raised the same fault moments before Prometheus did.
        firing = (alert.instance, str(a.get("startsAt", "")))
        recent = await session.scalar(select(Incident.id).where(
            Incident.infrastructure_id == alert.instance, Incident.created_at >= utcnow() - timedelta(seconds=5)).limit(1))
        if firing in FIRINGS:
            continue
        FIRINGS.add(firing)  # remembered even when skipped, so its later repeats stay skipped
        if recent is None:
            out.append(await _ingest(alert, session))
    return out


async def _ingest(alert: AlertIn, session: AsyncSession) -> dict:
    incident, _ = await IncidentRepository(session).create_from_alert(
        service=alert.instance, infrastructure_id=alert.instance, severity=alert.severity,
        source=alert.source, raw_payload=alert.model_dump())
    await session.flush()
    planner = {"compromised": compromised_planner, "llm": quarantined_llm_planner}.get(alert.planner)
    config = run_config(f"inc-{incident.id}", LAB, STORE, planner)
    if callbacks():
        config["callbacks"] = list(callbacks())
    RUNS[incident.id] = {"config": config, "persisted": 0}
    values = await asyncio.to_thread(start, alert.model_dump(), config)  # the real lab blocks: keep it off the event loop
    await _persist(session, incident.id, values)
    return _summary(incident.id, values)


def _run(incident_id: str) -> dict:
    if incident_id not in RUNS:
        raise HTTPException(404, "unknown incident, or its workflow was lost on restart")
    return RUNS[incident_id]


@router.post("/incidents/{incident_id}/approve")
async def approve(incident_id: str, body: Decision, session: AsyncSession = Depends(get_session)) -> dict:
    return await _decide(incident_id, "APPROVED", body.by, session, body.operator)


@router.post("/incidents/{incident_id}/deny")
async def deny(incident_id: str, body: Decision, session: AsyncSession = Depends(get_session)) -> dict:
    return await _decide(incident_id, "DENIED", body.by, session, body.operator)


async def _decide(incident_id: str, decision: str, by: str, session: AsyncSession, operator: int | None = None) -> dict:
    run = _run(incident_id)
    try:
        ledger = await asyncio.to_thread(get_ledger)
        if ledger:
            # The blockchain contract, not this server, decides when enough operators have agreed (fail closed).
            if graph.get_state(run["config"]).values.get("status") != "WAITING_FOR_APPROVAL":
                raise HTTPException(409, "incident is not waiting for approval")
            n, tx, decided_by = await asyncio.to_thread(_on_chain, ledger, incident_id, decision, operator)
            verb = "denied" if decision == "DENIED" else "approved"
            await AuditRepository(session).append(actor=f"operator-{n}", action="ledger", incident_id=incident_id,
                                                  details={"detail": f"operator-{n} {verb} on the blockchain", "tx": tx})
            await session.commit()
            if decided_by is None:  # recorded on chain, still short of the threshold: keep waiting
                await _anchor_on_chain(session)
                return {**_summary(incident_id, graph.get_state(run["config"]).values), "ledger": await asyncio.to_thread(_ledger_view, incident_id)}
            by = decided_by
    except LedgerUnavailable as exc:
        raise HTTPException(503, str(exc))
    except LedgerError as exc:
        raise HTTPException(409, f"blockchain refused: {exc}")
    try:
        values = await asyncio.to_thread(decide, run["config"], decision, by)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    await _persist(session, incident_id, values)
    return _summary(incident_id, values)


def _on_chain(ledger: Ledger, incident_id: str, decision: str, operator: int | None) -> tuple[int, str, str | None]:
    """Sends one operator's decision to the contract. Returns (operator, tx hash, approver text once decided)."""
    if decision == "DENIED":
        n = operator or 1
        return n, ledger.deny(incident_id, n), f"operator-{n} on the blockchain"
    done = ledger.approved_by(incident_id)
    n = operator or next((k for k in range(1, len(ledger.operators) + 1) if k not in done), 1)
    tx = ledger.approve(incident_id, n)
    if not ledger.is_approved(incident_id):
        return n, tx, None
    names = " and ".join(f"operator-{k}" for k in ledger.approved_by(incident_id))
    return n, tx, f"{names} on the blockchain ({ledger.threshold} of {len(ledger.operators)} required)"


def _ledger_view(incident_id: str) -> dict | None:
    """Who has approved this incident on the blockchain, for the dashboard. None when LEDGER=off."""
    try:
        ledger = get_ledger()
        return {"approved_by": ledger.approved_by(incident_id), "threshold": ledger.threshold,
                "operators": len(ledger.operators), "contract": ledger.address} if ledger else None
    except LedgerError as exc:
        return {"error": str(exc)}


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
    ledger = await asyncio.to_thread(_ledger_view, incident_id) if values.get("status") == "WAITING_FOR_APPROVAL" else None
    return {**_summary(incident_id, values), "status": incident.status, "instance": incident.infrastructure_id, "ledger": ledger,
            "audit": [{"seq": a.seq, "action": a.action, "hash": a.hash, "details": a.details} for a in audit],
            # Raw alert text for the attack-trace view. Untrusted: the UI must escape it.
            "alert": {k: alert.get(k) for k in ("metric", "instance", "value", "message", "logs")},
            "allowed": [{"tool": a["tool"], "args": a.get("args", {})} for a in (values.get("contract") or {}).get("allowed_actions", [])]}


@router.get("/lab")
async def lab_state() -> dict:
    return {**await asyncio.to_thread(LAB.refresh), "backend": get_settings().lab_backend}


@router.post("/lab/chaos/{fault}")
async def inject_fault(fault: str) -> dict:
    """Demo control: put the simulated lab into a failure state. Disabled in production."""
    if get_settings().app_env == "production":
        raise HTTPException(403, "chaos endpoints are disabled in production")
    if fault not in FAULTS:
        raise HTTPException(404, f"unknown fault; choose from {sorted(FAULTS)}")
    try:
        await asyncio.to_thread(LAB.fill_disk, with_junk_data=True) if fault == "fill_disk_junk" else await asyncio.to_thread(getattr(LAB, fault))
    except ToolError as exc:
        raise HTTPException(503, f"lab unavailable: {exc}")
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
    try:
        await asyncio.to_thread(LAB.reset)
    except ToolError as exc:
        raise HTTPException(503, f"lab unavailable: {exc}")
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
