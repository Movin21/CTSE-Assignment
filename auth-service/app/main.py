"""Auth-Service – issues and verifies JWT tokens."""

import os
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from jose import JWTError, jwt

from app.middleware import InternalSecretMiddleware

JWT_SECRET = os.getenv("JWT_SECRET", "jwt-dev-secret")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_MINUTES = int(os.getenv("JWT_EXPIRY_MINUTES", "30"))

app = FastAPI(
    title="Auth-Service",
    version="1.0.0",
    description="Handles authentication – issues and verifies JWT tokens.",
)
app.add_middleware(InternalSecretMiddleware)


# ── Models ───────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class VerifyRequest(BaseModel):
    token: str


class VerifyResponse(BaseModel):
    valid: bool
    sub: str | None = None


# ── Helpers ──────────────────────────────────────────────────────────
DEMO_USERS: dict[str, str] = {
    "admin": "admin123",
    "user1": "password1",
}


def _create_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRY_MINUTES)
    return jwt.encode({"sub": subject, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ── Routes ───────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok", "service": "auth-service"}


@app.post("/auth/login", response_model=TokenResponse, tags=["Auth"])
async def login(body: LoginRequest):
    stored = DEMO_USERS.get(body.username)
    if stored is None or stored != body.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = _create_token(body.username)
    return TokenResponse(access_token=token)


@app.post("/auth/verify", response_model=VerifyResponse, tags=["Auth"])
async def verify_token(body: VerifyRequest):
    try:
        payload = jwt.decode(body.token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return VerifyResponse(valid=True, sub=payload.get("sub"))
    except JWTError:
        return VerifyResponse(valid=False)
