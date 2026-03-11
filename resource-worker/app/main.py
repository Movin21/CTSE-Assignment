"""Resource-Worker – allocates resources when tasks are created."""

import logging

from fastapi import FastAPI
from pydantic import BaseModel

from app.middleware import InternalSecretMiddleware

logger = logging.getLogger("resource-worker")

app = FastAPI(
    title="Resource-Worker",
    version="1.0.0",
    description="Processes resource allocation triggered by Task-Service.",
)
app.add_middleware(InternalSecretMiddleware)


# ── In-memory ledger ─────────────────────────────────────────────────
allocations: list[dict] = []


# ── Models ───────────────────────────────────────────────────────────
class AllocateRequest(BaseModel):
    task_id: str
    title: str


class Allocation(BaseModel):
    task_id: str
    title: str
    status: str


# ── Routes ───────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "resource-worker"}


@app.post("/resources/allocate", response_model=Allocation, status_code=201, tags=["Resources"])
async def allocate_resource(body: AllocateRequest):
    """Called by Task-Service when a new task is created."""
    allocation = {"task_id": body.task_id, "title": body.title, "status": "allocated"}
    allocations.append(allocation)
    logger.info("Allocated resources for task %s", body.task_id)
    return allocation


@app.get("/resources", response_model=list[Allocation], tags=["Resources"])
async def list_allocations():
    return allocations
