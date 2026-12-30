#!/usr/bin/env bash
# A opção SO_REDE_LOCAL (do ambiente ou, sem ele, do `.env`): publicar o site e a API só no
# endereço da rede local e em 127.0.0.1. Ligada, imprime esse endereço; desligada, uma linha
# vazia. Sai com erro se o valor não é reconhecido ou se não há um IPv4 da rede: quem chama
# para aí, para nunca publicar em todas as interfaces sem querer.
# `--opcao`: só confere o valor (imprime `sim` ou vazio), sem procurar o endereço.
set -euo pipefail
cd "$(dirname "$0")/.."

falhar() {
  echo "✗ $*" >&2
  exit 1
}

valor=${SO_REDE_LOCAL:-}
if [[ -z $valor && -f .env ]]; then
  # Também com espaços, `export` ou comentário na linha: ignorada, a opção ficaria desligada.
  valor=$(sed -nE 's/^[[:space:]]*(export[[:space:]]+)?SO_REDE_LOCAL[[:space:]]*[=:]//p' .env |
    tail -n 1 | sed 's/[[:space:]]#.*//' | tr -d "\"' \t\r")
fi

case ${valor,,} in
  sim) ;;
  "" | nao | não)
    echo
    exit 0
    ;;
  *) falhar "SO_REDE_LOCAL='$valor' não vale. Use sim (ligada) ou nao (desligada, o padrão)." ;;
esac
if [[ ${1:-} == --opcao ]]; then
  echo sim
  exit 0
fi

endereco=$(scripts/endereco-lan.sh)
[[ -n $endereco ]] ||
  falhar "SO_REDE_LOCAL=sim, mas não achei o endereço deste computador na rede. Conecte no Wi-Fi e rode de novo. Nada subiu."
# 0.0.0.0 seria todas as interfaces, e um nome (ENDERECO_LAN) o Docker não sabe publicar.
numero='(25[0-5]|2[0-4][0-9]|1[0-9][0-9]|[1-9]?[0-9])'
[[ $endereco =~ ^$numero(\.$numero){3}$ && ! $endereco =~ ^(0|127)\. ]] ||
  falhar "SO_REDE_LOCAL=sim precisa do IP deste computador na rede, e ENDERECO_LAN é '$endereco'. Ponha o IP ou deixe ENDERECO_LAN vazio. Nada subiu."
echo "$endereco"
