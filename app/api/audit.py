import asyncio
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.connection import get_session
from app.database.repositories import AuditRepository
from app.security.ledger import LedgerError, get_ledger

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("/verify")
async def verify_audit_chain(session: AsyncSession = Depends(get_session)) -> dict:
    """Recomputes the audit hash chain and checks it against the external anchors. ok=false names the first broken seq (P6)."""
    try:
        chain = await asyncio.to_thread(_ledger_status)
        verdict = await AuditRepository(session).verify(_anchors() + (chain["anchors"] if chain else []))
        if chain:
            verdict["ledger"] = {**{k: v for k, v in chain.items() if k != "anchors"}, "anchored": len(chain["anchors"])}
        return verdict
    except (SQLAlchemyError, OSError) as exc:
        logger.error("audit.verify_failed", extra={"error": type(exc).__name__})
        raise HTTPException(status_code=503, detail="Audit store unavailable.")


def _anchors() -> list[dict]:
    path = get_settings().audit_anchor_file
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def _ledger_status() -> dict | None:
    """Heads anchored on the blockchain (LEDGER=anvil), or why they could not be read. None when the ledger is off."""
    try:
        ledger = get_ledger()
        return {"contract": ledger.address, "anchors": ledger.anchors()} if ledger else None
    except LedgerError as exc:
        return {"error": str(exc), "anchors": []}


@router.post("/anchor")
async def anchor_audit_head(session: AsyncSession = Depends(get_session)) -> dict:
    """Records the current chain head outside the database, so later deletion of the newest rows is detectable.
    Run it on a schedule (or after each review session) and keep a copy of the file somewhere else too."""
    head = await AuditRepository(session).head()
    if head is None:
        raise HTTPException(status_code=409, detail="audit chain is empty; nothing to anchor")
    verdict = await AuditRepository(session).verify(_anchors())
    if not verdict["ok"]:
        raise HTTPException(status_code=409, detail=f"chain does not verify; refusing to anchor a broken chain: {verdict['reason']}")
    entry = {**head, "at": datetime.now(timezone.utc).isoformat()}
    with get_settings().audit_anchor_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    try:
        ledger = await asyncio.to_thread(get_ledger)
        if ledger:
            entry["ledger_tx"] = await asyncio.to_thread(ledger.anchor, head["seq"], head["hash"])  # None: already there
    except LedgerError as exc:
        entry["ledger_error"] = str(exc)
    return entry
