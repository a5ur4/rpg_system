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

# Guarda uma cópia de data/ em backups/: sempre que a imagem vai ser reconstruída (é a hora
# em que uma atualização põe as fichas em risco) e, sem isso, antes de o banco mudar de versão.
case " $* " in
  *" --build "* | *" build "*)
    python3 scripts/copiar_dados.py --sempre
    ;;
  *" up "* | *" run "* | *" create "* | *" start "* | *" restart "*)
    python3 scripts/copiar_dados.py
    ;;
esac

# `down` leva junto o portão do link externo (perfil `externo`), se estiver no ar.
case " $* " in
  *" down "*) set -- --profile externo "$@" ;;
esac

echo "Nos celulares: http://${ENDERECO_LAN:-IP-DO-COMPUTADOR}:${PORTA_WEB:-3000}" >&2
exec docker compose "$@"
