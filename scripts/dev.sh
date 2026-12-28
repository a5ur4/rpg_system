#!/usr/bin/env bash
# Sobe o backend e o frontend para a rede local. Ctrl+C encerra os dois.
# Portas: PORTA_API (8000) e PORTA_WEB (3000).
set -euo pipefail
cd "$(dirname "$0")/.."

PORTA_API=${PORTA_API:-8000}
PORTA_WEB=${PORTA_WEB:-3000}
export NEXT_PUBLIC_API_PORT="$PORTA_API"
ENDERECO_LAN=$(scripts/endereco-lan.sh)
export ENDERECO_LAN PORTA_WEB

(cd backend && uv sync --frozen && uv run alembic upgrade head)
(cd frontend && pnpm install --frozen-lockfile)

# Cada servidor no seu grupo de processos, para encerrar também os filhos.
set -m
grupos=()
encerrar() {
  for grupo in "${grupos[@]}"; do
    kill -- "-$grupo" 2>/dev/null || true
  done
}
trap encerrar EXIT
trap 'exit 130' INT TERM

(cd backend && exec uv run uvicorn app.main:app --host 0.0.0.0 --port "$PORTA_API" --ws-max-size 65536 --reload) </dev/null &
grupos+=($!)
(cd frontend && exec pnpm dev --hostname 0.0.0.0 --port "$PORTA_WEB") </dev/null &
grupos+=($!)

echo "Neste computador: http://localhost:$PORTA_WEB"
echo "Nos celulares:    http://${ENDERECO_LAN:-IP-DO-COMPUTADOR}:$PORTA_WEB"

# Se um dos dois cair, encerra o outro.
wait -n
