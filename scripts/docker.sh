#!/usr/bin/env bash
# `docker compose` com o que o contêiner não descobre sozinho: o endereço na rede local
# e o seu usuário (dono dos arquivos de data/). Ex.: scripts/docker.sh up -d --build
# Portas: PORTA_API (8000) e PORTA_WEB (3000).
set -euo pipefail
cd "$(dirname "$0")/.."

ENDERECO_LAN=$(scripts/endereco-lan.sh)
CRIPTA_UID=$(id -u)
CRIPTA_GID=$(id -g)
export ENDERECO_LAN CRIPTA_UID CRIPTA_GID
mkdir -p data

echo "Nos celulares: http://${ENDERECO_LAN:-IP-DO-COMPUTADOR}:${PORTA_WEB:-3000}" >&2
exec docker compose "$@"
