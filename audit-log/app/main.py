"""Audit-Log – immutable append-only log of system events."""

import logging
from datetime import datetime, timezone

from fastapi import FastAPI
from pydantic import BaseModel

from app.middleware import InternalSecretMiddleware

logger = logging.getLogger("audit-log")

app = FastAPI(
    title="Audit-Log",
    version="1.0.0",
    description="Append-only audit trail for inter-service events.",
)
app.add_middleware(InternalSecretMiddleware)


# ── In-memory store ──────────────────────────────────────────────────
audit_entries: list[dict] = []


# ── Models ───────────────────────────────────────────────────────────
class AuditEntry(BaseModel):
    action: str
    actor: str
    detail: str


class AuditRecord(BaseModel):
    id: int
    action: str
    actor: str
    detail: str
    timestamp: str


# ── Routes ───────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "audit-log"}


@app.post("/audit/log", response_model=AuditRecord, status_code=201, tags=["Audit"])
async def create_entry(body: AuditEntry):
    record = {
        "id": len(audit_entries) + 1,
        "action": body.action,
        "actor": body.actor,
        "detail": body.detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    audit_entries.append(record)
    logger.info("Audit [%s] by %s: %s", body.action, body.actor, body.detail)
    return record


@app.get("/audit/logs", response_model=list[AuditRecord], tags=["Audit"])
async def list_entries():
    return audit_entries
