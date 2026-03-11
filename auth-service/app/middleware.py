import os

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

INTERNAL_SECRET = os.getenv("INTERNAL_SECRET", "super-secret-key")

# Paths that bypass the internal-secret check (e.g. health, docs)
PUBLIC_PATHS: set[str] = {"/health", "/docs", "/openapi.json", "/redoc"}


class InternalSecretMiddleware(BaseHTTPMiddleware):
    """Reject requests that lack a valid X-Internal-Secret header."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        secret = request.headers.get("X-Internal-Secret")
        if secret != INTERNAL_SECRET:
            return JSONResponse(
                status_code=403,
                content={"detail": "Forbidden – invalid or missing X-Internal-Secret"},
            )
        return await call_next(request)
