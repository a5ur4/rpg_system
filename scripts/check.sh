#!/usr/bin/env bash
# Roda todas as verificações. Para na primeira falha.
set -euo pipefail
cd "$(dirname "$0")/.."

cd backend
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run pyright # tipos de app/; o Node dele vem do uv.lock
uv run pytest -q # inclui subir as migrações do zero e `alembic check`
uv run python -m app.content.validate

cd ../frontend
pnpm install --frozen-lockfile
pnpm gen:types --check
pnpm gen:guia --check
pnpm gen:mapa --check
pnpm lint
pnpm typecheck
pnpm test
pnpm build

echo "Tudo certo."
