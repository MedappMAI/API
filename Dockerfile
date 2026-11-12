# syntax=docker/dockerfile:1

# ---------- build stage: install dependencies ----------
FROM ghcr.io/astral-sh/uv:0.11.26-python3.13-trixie-slim@sha256:d8a45a30929a5bfedd8b09d630538ca1ab30041154d2a6cb2e4fee3cffd3ea4c AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    # venv lives outside /app so mounting code into /app (dev) doesn't hide it
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /app

# Only dependencies; the project code is imported from /app/src via PYTHONPATH
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev

# ---------- runtime stage ----------
FROM python:3.13-slim-trixie@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90

RUN groupadd --system app && useradd --system --gid app --home /app app \
    && mkdir -p /data && chown app:app /data

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app src /app/src

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    MEDAPP_HOST=0.0.0.0 \
    MEDAPP_PORT=8000 \
    MEDAPP_DEBUG=false \
    MEDAPP_DB_PATH=/data/interactions.db

USER app
WORKDIR /app
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/openapi.json', timeout=2)" || exit 1

CMD ["uvicorn", "medapp.main:app", "--host", "0.0.0.0", "--port", "8000"]
