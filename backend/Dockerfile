# Contexto: backend/. Em execução, `content/` e `data/` são montados em /app.
# Estágios: `prod` (uso real) e `dev` (recarga automática e testes).

FROM ghcr.io/astral-sh/uv:0.14.0 AS uv

FROM python:3.14.9-slim-trixie AS base
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --uid 1000 --create-home app
WORKDIR /app/backend

# O ambiente fica em /opt/venv para o código montado no desenvolvimento não o esconder.
FROM base AS deps
COPY --from=uv /uv /bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

FROM deps AS dev
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen
COPY . .
ENV UV_CACHE_DIR=/tmp/uv-cache
USER app
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-max-size 65536 --reload --reload-dir app"]

FROM base AS prod
COPY --from=deps /opt/venv /opt/venv
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
USER app
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --start-interval=1s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
# Migra e passa o lugar ao uvicorn: um único processo (o tempo real vive na memória dele).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-max-size 65536"]
