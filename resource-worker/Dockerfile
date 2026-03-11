# ── Stage 1: Build ────────────────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 2: Runtime ─────────────────────────────────────────────────
FROM python:3.12-slim

LABEL maintainer="ctse-team" service="resource-worker"

RUN addgroup --system appgrp && adduser --system --ingroup appgrp appuser

WORKDIR /app

COPY --from=builder /install /usr/local
COPY ./app ./app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
