import logging
from contextlib import asynccontextmanager

from fastapi.staticfiles import StaticFiles
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.audit import router as audit_router
from app.api.health import router as health_router
from app.api.incidents import router as incidents_router
from app.config import FRONTEND_DIR, get_settings
from app.database.connection import get_session
from app.database.repositories import AuditRepository, IncidentRepository
from app.observability.logging import RequestIdMiddleware, configure_logging
# Keyword-matching playbook store; replaced by Qdrant retrieval in Phase 2
from app.rag.mock_store import MockVectorDB

logger = logging.getLogger("sentinel.ingest")


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(get_settings().log_level)
    yield


app = FastAPI(title="Sentinel-Ops Gateway", description="Log Ingestion Gateway with Integrated RAG & Observability Control Center", lifespan=lifespan)
app.add_middleware(RequestIdMiddleware)
app.include_router(health_router)
app.include_router(audit_router)
app.include_router(incidents_router)
class NoCacheStaticFiles(StaticFiles):
    """The UI must never run a stale cached script after an update; browsers revalidate with the ETag."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/ui", NoCacheStaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
# Initialize our simulated vector database
vector_store = MockVectorDB()
received_logs = []

def console(text: str) -> None:
    """Terminal output must never fail a request, e.g. emoji on a non-UTF-8 Windows stdout."""
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"))

class SystemLog(BaseModel):
    timestamp: str
    service_name: str
    severity: str  # INFO, WARNING, CRITICAL
    message: str
    infrastructure_id: str

@app.get("/")
def read_root():
    return {
        "status": "Online",
        "service": "Sentinel-Ops Cloud Gateway (RAG Active)",
        "total_ingested_logs": len(received_logs),
        "dashboard_url": "/ui/"
    }

@app.post("/ingest")
async def ingest_log(log: SystemLog, session: AsyncSession = Depends(get_session)):
    log_data = log.model_dump()

    # 0. Persist the raw alert and open an incident before anything else, so no alert is lost.
    try:
        incident, alert = await IncidentRepository(session).create_from_alert(
            service=log.service_name,
            infrastructure_id=log.infrastructure_id,
            severity=log.severity,
            source="ingest",
            raw_payload=log_data,
        )
        await AuditRepository(session).append(
            actor="system:ingest",
            action="incident.created",
            incident_id=incident.id,
            details={"alert_id": alert.id, "severity": log.severity},
        )
        await session.commit()
    # asyncpg raises raw OSError (refused, timeout) on connect; SQLAlchemy does not wrap those.
    except (SQLAlchemyError, OSError) as exc:
        await session.rollback()
        logger.error("alert.persist_failed", extra={"error": type(exc).__name__, "service_name": log.service_name})
        raise HTTPException(status_code=503, detail="Incident store unavailable; alert not accepted.")

    logger.info("incident.created", extra={"incident_id": incident.id, "alert_id": alert.id, "severity": log.severity})
    log_data["incident_id"] = incident.id
    log_data["alert_id"] = alert.id

    # 1. Automated RAG Pipeline: Query the Vector DB using the error message
    playbook = vector_store.search(log.message)
    
    # 2. Enrich log telemetry data for the LLMOps Dashboard tracking
    log_data["playbook_topic"] = playbook["topic"] if playbook else "Triage Needed"
    log_data["solution"] = playbook["solution"] if playbook else "No active mitigation playbook found in knowledge store."
    
    # Calculate simulated token counts, execution costs, and trace latency
    simulated_tokens = len(log.message.split()) * 13
    simulated_cost = round(simulated_tokens * 0.000015, 5)
    simulated_latency = len(log.message) * 4 + 110 
    
    log_data["tokens"] = simulated_tokens
    log_data["cost"] = simulated_cost
    log_data["latency_ms"] = simulated_latency

    received_logs.append(log_data)
    
    # 3. Terminal Visual Styling
    color = "\033[94m" # Blue for INFO
    if log.severity == "WARNING":
        color = "\033[93m" # Yellow
    elif log.severity == "CRITICAL":
        color = "\033[91m" # Red
    reset = "\033[0m"
    
    console(f"\n⚡ {color}[INGESTED - {log.severity}]{reset} From: {log.service_name} | Node: {log.infrastructure_id}")
    console(f"   Message: {log.message}")
    if playbook:
        console(f"   ✅ {color}MATCH FOUND:{reset} Playbook Topic: '{playbook['topic']}'")
    else:
        console("   ❌ No direct matching mitigation playbook found.")
    console("-" * 65)
    
    return {
        "status": "success",
        "incident_id": incident.id,
        "alert_id": alert.id,
        "mitigation_found": playbook is not None,
        "playbook_topic": log_data["playbook_topic"]
    }

@app.get("/logs")
def get_all_logs():
    return {"logs": received_logs}


@app.get("/dashboard")
def show_dashboard():
    """The control centre lives at /ui (frontend/); this keeps old links working."""
    return RedirectResponse("/ui/")
