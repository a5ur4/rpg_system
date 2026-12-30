#!/usr/bin/env bash
# `docker compose` com o que o contêiner não descobre sozinho: o endereço na rede local
# e o seu usuário (dono dos arquivos de data/). Ex.: scripts/docker.sh up -d --build
# Portas: PORTA_API (8000) e PORTA_WEB (3000). Com SO_REDE_LOCAL=sim (ambiente ou `.env`),
# elas ficam só no IP da rede local e em 127.0.0.1.
set -euo pipefail
cd "$(dirname "$0")/.."

ENDERECO_LAN=$(scripts/endereco-lan.sh)
CRIPTA_UID=$(id -u)
CRIPTA_GID=$(id -g)
export ENDERECO_LAN CRIPTA_UID CRIPTA_GID
mkdir -p data

# Onde está o comando do compose (up, down…), depois das opções que vêm antes dele.
argumentos=("$@")
posicao=0
com_arquivo=0
while ((posicao < ${#argumentos[@]})); do
  case ${argumentos[posicao]} in
    -f | --file)
      com_arquivo=1
      posicao=$((posicao + 2))
      ;;
    -p | --project-name | --profile | --env-file | --project-directory | --parallel | --progress | --ansi)
      posicao=$((posicao + 2))
      ;;
    -f?* | --file=*)
      com_arquivo=1
      posicao=$((posicao + 1))
      ;;
    -*) posicao=$((posicao + 1)) ;;
    *) break ;;
  esac
done

# Só na rede local: um arquivo a mais do compose troca as portas publicadas. Os comandos da
# primeira lista não publicam porta e funcionam sem rede (`down` não pode depender do Wi-Fi);
# qualquer outro passa pela opção e, sem IP ou com valor errado, para aqui, antes de tudo.
ip_rede=""
case ${argumentos[posicao]:-} in
  "" | build | down | stop | kill | rm | ps | logs | exec | top | port | pull | push | images | \
    pause | unpause | cp | events | stats | ls | version) ;;
  *) ip_rede=$(scripts/rede-local.sh) ;;
esac
if [[ -n $ip_rede ]]; then
  export CRIPTA_IP_REDE=$ip_rede
  arquivos=()
  # Sem `-f`, o compose acharia os arquivos sozinho; com um, é preciso dizer todos.
  if ((!com_arquivo)); then
    padrao=compose.yaml
    for extra in compose.override.yaml compose.override.yml; do
      [[ ! -f $extra ]] || padrao+=":$extra"
    done
    IFS=: read -ra nomes <<<"${COMPOSE_FILE:-$padrao}"
    for nome in "${nomes[@]}"; do
      arquivos+=(-f "$nome")
    done
  fi
  # Por último, para ter a palavra final sobre as portas.
  set -- "${@:1:posicao}" "${arquivos[@]}" -f compose.rede-local.yaml "${@:posicao+1}"
fi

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
[[ -z $ip_rede ]] || echo "Só na rede local: portas publicadas em $ip_rede e em 127.0.0.1." >&2
exec docker compose "$@"
