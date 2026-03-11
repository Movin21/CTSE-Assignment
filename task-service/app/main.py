"""Task-Service – CRUD for tasks with auth verification and resource-worker trigger."""

import os
import uuid
import logging

import httpx
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

from app.middleware import InternalSecretMiddleware

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8000")
RESOURCE_WORKER_URL = os.getenv("RESOURCE_WORKER_URL", "http://resource-worker:8000")
INTERNAL_SECRET = os.getenv("INTERNAL_SECRET", "super-secret-key")
AUDIT_LOG_URL = os.getenv("AUDIT_LOG_URL", "http://audit-log:8000")

logger = logging.getLogger("task-service")

app = FastAPI(
    title="Task-Service",
    version="1.0.0",
    description="Manages tasks – verifies tokens via Auth-Service and triggers Resource-Worker.",
)
app.add_middleware(InternalSecretMiddleware)

INTERNAL_HEADERS = {"X-Internal-Secret": INTERNAL_SECRET}

# ── In-memory store ──────────────────────────────────────────────────
tasks_db: dict[str, dict] = {}


# ── Models ───────────────────────────────────────────────────────────
class TaskCreate(BaseModel):
    title: str
    description: str = ""


class Task(BaseModel):
    id: str
    title: str
    description: str
    status: str


# ── Helpers ──────────────────────────────────────────────────────────
async def _verify_token(token: str) -> str:
    """Call Auth-Service to verify the JWT and return the subject."""
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(
            f"{AUTH_SERVICE_URL}/auth/verify",
            json={"token": token},
            headers=INTERNAL_HEADERS,
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="Auth-Service unavailable")
    data = resp.json()
    if not data.get("valid"):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return data["sub"]


async def _notify_resource_worker(task: dict):
    """Fire-and-forget notification to Resource-Worker."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                f"{RESOURCE_WORKER_URL}/resources/allocate",
                json={"task_id": task["id"], "title": task["title"]},
                headers=INTERNAL_HEADERS,
            )
    except httpx.HTTPError as exc:
        logger.warning("Resource-Worker notification failed: %s", exc)


async def _send_audit_event(action: str, actor: str, detail: str):
    """Fire-and-forget audit log."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                f"{AUDIT_LOG_URL}/audit/log",
                json={"action": action, "actor": actor, "detail": detail},
                headers=INTERNAL_HEADERS,
            )
    except httpx.HTTPError as exc:
        logger.warning("Audit-Log notification failed: %s", exc)


# ── Routes ───────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "task-service"}


@app.post("/tasks", response_model=Task, status_code=201, tags=["Tasks"])
async def create_task(
    body: TaskCreate,
    authorization: str = Header(..., description="Bearer <JWT>"),
):
    token = authorization.removeprefix("Bearer ").strip()
    actor = await _verify_token(token)

    task_id = str(uuid.uuid4())
    task = {"id": task_id, "title": body.title, "description": body.description, "status": "pending"}
    tasks_db[task_id] = task

    await _notify_resource_worker(task)
    await _send_audit_event("task.created", actor, f"Task {task_id} created")

    return task


@app.get("/tasks", response_model=list[Task], tags=["Tasks"])
async def list_tasks():
    return list(tasks_db.values())


@app.get("/tasks/{task_id}", response_model=Task, tags=["Tasks"])
async def get_task(task_id: str):
    task = tasks_db.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return task
