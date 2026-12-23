#!/usr/bin/env bash
# Imprime o endereço deste computador na rede local, ou uma linha vazia se não achar.
# Vale, nesta ordem: ENDERECO_LAN do ambiente, o do `.env`, o IP do Wi-Fi, o do cabo.
# Tailscale, Docker e VPNs ficam de fora: não têm placa de rede física.
set -euo pipefail
cd "$(dirname "$0")/.."

endereco=${ENDERECO_LAN:-}
if [[ -z $endereco && -f .env ]]; then
  endereco=$(sed -n 's/^ENDERECO_LAN=//p' .env | tail -n 1 | tr -d "\"' \r")
fi

for marca in wireless device; do
  for interface in /sys/class/net/*; do
    [[ -z $endereco && -e $interface/$marca ]] || continue
    endereco=$(ip -4 -o addr show dev "${interface##*/}" scope global 2>/dev/null |
      awk 'NR == 1 { sub("/.*", "", $4); print $4 }')
  done
done

echo "$endereco"
