#!/usr/bin/env bash
# Gera em data/impressos/ todos os PDFs para imprimir (A4). Pode rodar com o app no ar.
# Precisa de uv, Node e pnpm; na primeira vez, de internet para baixar o Chromium.
set -euo pipefail
cd "$(dirname "$0")/.."

(cd backend && uv sync --frozen --quiet)
cd frontend
pnpm install --frozen-lockfile
pnpm exec playwright install chromium
exec node scripts/imprimir.mjs
