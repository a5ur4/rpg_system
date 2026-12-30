#!/usr/bin/env bash
# O dia do jogo num comando. Guia: docs/dia-do-jogo.md.
#
#   scripts/jogar.sh                sobe o jogo (Docker) e mostra endereço, QR code, senha e telão
#   scripts/jogar.sh --atualizar    antes de subir, constrói o app de novo com o código da pasta
#   scripts/jogar.sh --sem-docker   a reserva, se o Docker não subir (precisa de uv, Node e pnpm)
#   scripts/jogar.sh zerar          a mesa volta ao começo; fichas, jogadores e imagens ficam
#   scripts/jogar.sh parar          desliga o jogo e libera a suspensão do computador
#   scripts/jogar.sh restaurar      lista as cópias de backups/; com o nome de uma, volta a ela
#
# Com Docker, sobe o app que já está construído: atualizar, só com --atualizar (ou na primeira
# vez, quando não há o que subir). Antes de subir, copia data/ para backups/.
# Portas: PORTA_API (8000) e PORTA_WEB (3000). SO_REDE_LOCAL=sim, só com Docker: veja
# docs/instalacao.md.
set -euo pipefail
cd "$(dirname "$0")/.."

PORTA_API=${PORTA_API:-8000}
PORTA_WEB=${PORTA_WEB:-3000}
export PORTA_API PORTA_WEB
# Os testes apontam para uma pasta de mentira.
ENERGIA=${CRIPTA_ENERGIA:-/sys/class/power_supply}
ARQUIVO_PID=data/jogar.pid
REGISTROS=data/registros
INIBIDOR=""
SUSPENSAO=nao
SERVIDORES=()

passo() { echo "• $*" >&2; }
aviso() { echo "! $*" >&2; }
destaque() {
  echo >&2
  echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!" >&2
  printf '!!  %s\n' "$@" >&2
  echo "!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!" >&2
}
falhar() {
  echo "✗ $*" >&2
  exit 1
}

confirmar() { # pergunta, resposta se só der Enter (s ou n)
  local resposta
  printf '%s ' "$1" >&2
  read -r resposta || resposta=n
  [[ ${resposta:-$2} == [sS]* ]]
}

docker_no_ar() { command -v docker >/dev/null && docker info >/dev/null 2>&1; }

# O backend do jogo está rodando em contêiner?
no_docker() { docker_no_ar && [[ -n $(scripts/docker.sh ps -q --status running backend 2>/dev/null) ]]; }

# Roda `app.mesa_no_terminal` ao lado do servidor no ar, onde quer que ele esteja.
na_mesa() { # docker|local, argumentos
  local onde=$1
  shift
  if [[ $onde == docker ]]; then
    scripts/docker.sh exec -T backend python -m app.mesa_no_terminal "$@"
  else
    (cd backend && CRIPTA_API="http://127.0.0.1:$PORTA_API" uv run --no-sync python -m app.mesa_no_terminal "$@")
  fi
}

# --- o link das fichas -------------------------------------------------------------------

link_externo_ligado() {
  [[ -f data/externo/porta ]] && return 0
  python3 - <<'FIM'
import sys
from datetime import UTC, datetime

sys.path.insert(0, "scripts")
from pathlib import Path

from acesso_externo import ler_convite

convite = ler_convite(Path("data"))
valendo = bool(convite) and not convite.get("encerrado") and (
    datetime.fromisoformat(convite["expiraEm"]) > datetime.now(UTC)
)
sys.exit(0 if valendo else 1)
FIM
}

conferir_link_externo() {
  link_externo_ligado || return 0
  destaque "O link externo das fichas ainda está ligado." \
    "No dia do jogo tudo é pelo Wi-Fi: o melhor é desligar antes de começar."
  if confirmar "Desligar agora? [S/n]" s; then
    scripts/acesso-externo.sh desligar ||
      aviso "Não desligou por inteiro. Depois rode: scripts/acesso-externo.sh desligar"
  else
    aviso "Segue ligado. Para desligar: scripts/acesso-externo.sh desligar"
  fi
}

# --- energia -----------------------------------------------------------------------------

na_bateria() {
  local fonte tomada=""
  for fonte in "$ENERGIA"/*; do
    [[ -r $fonte/type && $(<"$fonte/type") == Mains && -r $fonte/online ]] || continue
    [[ $(<"$fonte/online") == 1 ]] && return 1
    tomada=desligada
  done
  [[ -n $tomada ]]
}

avisar_bateria() {
  destaque "O notebook está NA BATERIA. Ligue na tomada agora."
}

inibir() { # o que impedir
  systemd-inhibit --what="$1" --who=Cripta --why="Sessão de RPG no ar" --mode=block \
    sleep infinity </dev/null >/dev/null 2>&1 &
  INIBIDOR=$!
  sleep "${CRIPTA_PROVA_INIBIDOR:-1}"
  kill -0 "$INIBIDOR" 2>/dev/null && return 0
  wait "$INIBIDOR" 2>/dev/null || true
  INIBIDOR=""
  return 1
}

# Liga cedo, antes de qualquer passo demorado ou que possa falhar; o resultado é dito no fim,
# por `avisar_suspensao`, para não sumir no meio das mensagens.
impedir_suspensao() {
  command -v systemd-inhibit >/dev/null || return 0
  if inibir idle:sleep:handle-lid-switch; then
    SUSPENSAO=sim
  elif inibir idle:sleep; then
    SUSPENSAO=tampa
  fi
}

avisar_suspensao() {
  case $SUSPENSAO in
    sim) passo "Suspensão do computador impedida enquanto esta janela estiver aberta." ;;
    tampa)
      destaque "A suspensão por inatividade está impedida, mas FECHAR A TAMPA ainda suspende." \
        "Deixe o notebook ABERTO o jogo inteiro."
      ;;
    *)
      destaque "NÃO consegui impedir o computador de suspender." \
        "Deixe a tampa aberta e, nas configurações de energia, desligue a suspensão automática."
      ;;
  esac
}

# --- os servidores -----------------------------------------------------------------------

responde() { curl -fsS -o /dev/null --max-time 5 "$1" 2>/dev/null; }

esperar_resposta() { # url
  local tentativa
  for ((tentativa = 0; tentativa < ${CRIPTA_TENTATIVAS:-60}; tentativa++)); do
    responde "$1" && return 0
    sleep "${CRIPTA_ESPERA:-1}"
  done
  return 1
}

porta_ocupada() { [[ -n $(ss -ltnH "sport = :$1" 2>/dev/null) ]]; }

copiar_os_dados() {
  passo "Copiando os dados"
  python3 scripts/copiar_dados.py --sempre || falhar "Sem a cópia, nada foi mudado."
}

# Constrói as duas imagens com outra etiqueta e só depois troca os nomes: se uma falhar, ou a
# janela for fechada no meio, as duas continuam na versão anterior.
construir_o_app() {
  local nova novas
  CRIPTA_ETIQUETA=:nova scripts/docker.sh build || return 1
  novas=$(CRIPTA_ETIQUETA=:nova scripts/docker.sh config --images 2>/dev/null) || return 1
  trap '' INT TERM HUP # As duas trocas de nome não param no meio.
  for nova in $novas; do
    [[ $nova == *:nova ]] || continue
    docker tag "$nova" "${nova%:nova}" ||
      falhar "Não consegui pôr a versão nova no lugar. Rode de novo: scripts/jogar.sh --atualizar"
    docker image rm "$nova" >/dev/null 2>&1 || true
  done
  trap 'exit 130' INT TERM HUP
}

subir_com_docker() { # 1 para atualizar o app
  command -v docker >/dev/null || falhar "Não achei o Docker. Use a reserva: scripts/jogar.sh --sem-docker"
  docker info >/dev/null 2>&1 ||
    falhar "O Docker não respondeu. Tente 'sudo systemctl start docker' ou a reserva: scripts/jogar.sh --sem-docker"
  local imagens pronto=1
  imagens=$(scripts/docker.sh config --images 2>/dev/null)
  # shellcheck disable=SC2086
  docker image inspect $imagens >/dev/null 2>&1 || pronto=0
  copiar_os_dados
  if (($1 || !pronto)); then
    passo "Construindo o app (precisa de internet e demora alguns minutos)"
    if ! construir_o_app; then
      ((pronto)) ||
        falhar "Não deu para construir o app (leia o erro acima). Na primeira vez é preciso internet."
      destaque "Não deu para atualizar o app (o motivo está acima; sem internet?)." \
        "Vou usar o que já estava construído, da versão anterior."
    fi
  else
    passo "Usando o app já construído. Para atualizar (com internet): scripts/jogar.sh --atualizar"
  fi
  passo "Subindo o jogo"
  if ! scripts/docker.sh up -d --no-build --wait; then
    scripts/docker.sh logs --tail 20 >&2 || true
    falhar "O jogo não subiu (veja acima). A reserva é: scripts/docker.sh down && scripts/jogar.sh --sem-docker"
  fi
}

# Sem Docker: os dois servidores em modo de produção, filhos deste script.
subir_sem_docker() {
  local programa porta
  for programa in uv node pnpm python3 curl ss; do
    command -v "$programa" >/dev/null || falhar "Falta o programa $programa."
  done
  no_docker && falhar "O jogo já está no ar com Docker. Antes: scripts/jogar.sh parar"
  for porta in "$PORTA_API" "$PORTA_WEB"; do
    ! porta_ocupada "$porta" ||
      falhar "A porta $porta está em uso (o jogo já está no ar?). Rode: scripts/jogar.sh parar"
  done
  copiar_os_dados
  passo "Preparando o servidor"
  (cd backend && uv sync --frozen --quiet && uv run --no-sync alembic upgrade head) ||
    falhar "O servidor não ficou pronto (veja o erro acima)."
  passo "Construindo o site (leva um ou dois minutos)"
  (cd frontend && pnpm install --frozen-lockfile --prefer-offline &&
    NEXT_PUBLIC_API_PORT="$PORTA_API" pnpm build) >&2 || falhar "O site não foi construído."

  mkdir -p "$REGISTROS"
  # Cada servidor no seu grupo de processos, para encerrar também os filhos.
  set -m
  (cd backend && exec uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port "$PORTA_API" --ws-max-size 65536) \
    </dev/null >"$REGISTROS/servidor.log" 2>&1 &
  SERVIDORES+=($!)
  (cd frontend && exec pnpm exec next start --hostname 0.0.0.0 --port "$PORTA_WEB") \
    </dev/null >"$REGISTROS/site.log" 2>&1 &
  SERVIDORES+=($!)
  set +m
}

# O Docker passa por fora do ufw; os servidores sem Docker, não. Daqui não dá para testar.
avisar_firewall() { # endereço na rede
  systemctl is-active --quiet ufw 2>/dev/null || return 0
  local rede="${1%.*}.0/24"
  destaque "O firewall (ufw) está ligado e costuma barrar os celulares no modo sem Docker." \
    "Se eles não abrirem, rode em outra janela:" \
    "sudo ufw allow from $rede to any port $PORTA_WEB,$PORTA_API proto tcp"
}

encerrar() {
  local grupo tentativa
  [[ -z $INIBIDOR ]] || kill "$INIBIDOR" 2>/dev/null || true
  for grupo in "${SERVIDORES[@]}"; do
    kill -- "-$grupo" 2>/dev/null || kill "$grupo" 2>/dev/null || true
  done
  # Só sai depois deles: quem vem em seguida (restaurar, ligar de novo) conta com isso.
  for grupo in "${SERVIDORES[@]}"; do
    for ((tentativa = 0; tentativa < 100; tentativa++)); do
      kill -0 -- "-$grupo" 2>/dev/null || break
      sleep 0.1
    done
  done
  [[ $(cat "$ARQUIVO_PID" 2>/dev/null) != "$$" ]] || rm -f "$ARQUIVO_PID"
}

comando_de_subir() { # docker|local
  [[ $1 == docker ]] && echo "scripts/jogar.sh" || echo "scripts/jogar.sh --sem-docker"
}

# O número do processo de outro `jogar.sh` aberto, se houver.
outra_janela() {
  local pid
  pid=$(cat "$ARQUIVO_PID" 2>/dev/null) || return 1
  [[ $pid =~ ^[0-9]+$ && $pid != "$$" ]] || return 1
  # Só vale o que ainda é este script: o número pode ter sido reaproveitado.
  grep -q jogar.sh "/proc/$pid/cmdline" 2>/dev/null && echo "$pid"
}

# Fica de olho até o Ctrl+C: é este processo que segura a suspensão.
vigiar() { # docker|local
  local voltas=0 bateria=0 fora=0 grupo
  while [[ -z ${CRIPTA_VOLTAS:-} ]] || ((voltas++ < CRIPTA_VOLTAS)); do
    sleep "${CRIPTA_INTERVALO:-20}" &
    wait $! || true
    if na_bateria; then
      ((bateria)) || avisar_bateria
      bateria=1
    else
      bateria=0
    fi
    if [[ $1 == local ]]; then
      for grupo in "${SERVIDORES[@]}"; do
        kill -0 "$grupo" 2>/dev/null ||
          falhar "Um dos servidores caiu (veja $REGISTROS/). Rode de novo: scripts/jogar.sh --sem-docker"
      done
    fi
    if responde "http://127.0.0.1:$PORTA_API/api/health" && responde "http://127.0.0.1:$PORTA_WEB"; then
      ((!fora)) || passo "O app voltou a responder."
      fora=0
    else
      ((fora)) || destaque "O app parou de responder. Se não voltar em um minuto, feche esta" \
        "janela (Ctrl+C) e rode de novo: $(comando_de_subir "$1")"
      fora=1
    fi
  done
}

jogar() { # docker|local, 1 para atualizar o app
  local endereco
  ! outra_janela >/dev/null ||
    falhar "O jogo já está aberto em outra janela. Use aquela, ou rode antes: scripts/jogar.sh parar"
  endereco=$(scripts/endereco-lan.sh)
  [[ -n $endereco ]] ||
    falhar "Este computador não está em nenhuma rede. Conecte no Wi-Fi da mesa e rode de novo."
  export ENDERECO_LAN=$endereco
  # SO_REDE_LOCAL mal escrita (ou sem IP): para antes de copiar, mexer no link ou subir.
  local so_rede conferencia=()
  [[ $1 == docker ]] || conferencia=(--opcao)
  so_rede=$(scripts/rede-local.sh "${conferencia[@]}") || exit 1
  mkdir -p data

  trap encerrar EXIT
  trap 'exit 130' INT TERM HUP
  echo "$$" >"$ARQUIVO_PID"
  impedir_suspensao
  conferir_link_externo
  if [[ $1 == docker ]]; then subir_com_docker "${2:-0}"; else subir_sem_docker; fi

  esperar_resposta "http://127.0.0.1:$PORTA_API/api/health" ||
    falhar "O servidor não respondeu. Veja: scripts/docker.sh logs backend (sem Docker: $REGISTROS/)"
  esperar_resposta "http://127.0.0.1:$PORTA_WEB" ||
    falhar "O site não respondeu. Veja: scripts/docker.sh logs frontend (sem Docker: $REGISTROS/)"
  # Pelo endereço da rede, como o celular chega (não prova que o roteador deixa passar).
  responde "http://$endereco:$PORTA_WEB" && responde "http://$endereco:$PORTA_API/api/health" ||
    destaque "O app não respondeu em $endereco: veja o firewall em docs/dia-do-jogo.md."

  # O jogo já está no ar: se a mensagem de entrada falhar, a janela continua.
  na_mesa "$1" mostrar ||
    destaque "O jogo subiu, mas não consegui mostrar o QR code, a senha e o link do telão." \
      "Se o app construído é de uma versão antiga, feche esta janela (Ctrl+C) e rode," \
      "com internet: scripts/jogar.sh --atualizar" \
      "Painel: http://localhost:$PORTA_WEB/mestre (senha em data/senha-mestre.txt)." \
      "Celulares: http://$endereco:$PORTA_WEB"
  [[ $1 == docker ]] || avisar_firewall "$endereco"
  [[ $1 == docker || -z $so_rede ]] ||
    destaque "SO_REDE_LOCAL NÃO vale sem Docker: o site e a API respondem em TODAS as redes" \
      "deste computador. Não use assim em Wi-Fi público ou com desconhecidos."
  avisar_suspensao
  ! na_bateria || avisar_bateria
  echo
  if [[ $1 == docker ]]; then
    echo "Deixe esta janela ABERTA durante o jogo. Ctrl+C fecha e libera a suspensão."
    echo "O jogo continua no ar depois do Ctrl+C; para desligar: scripts/jogar.sh parar"
  else
    echo "Deixe esta janela ABERTA: sem Docker, o jogo roda dentro dela. Ctrl+C DESLIGA o jogo"
    echo "e libera a suspensão. Para ligar de novo: scripts/jogar.sh --sem-docker"
  fi
  vigiar "$1"
}

zerar() {
  local onde=local
  no_docker && onde=docker
  responde "http://127.0.0.1:$PORTA_API/api/health" ||
    falhar "O jogo precisa estar no ar para zerar: rode scripts/jogar.sh (ou --sem-docker) em outra janela."
  echo "Saem o combate, o que foi revelado, a sala atual, o cronômetro e o registro; os" >&2
  echo "personagens voltam a ter PV e magias cheios. Fichas, jogadores e imagens ficam." >&2
  confirmar "Zerar a sessão? [s/N]" n || falhar "Nada foi mudado."
  python3 scripts/copiar_dados.py --sempre || falhar "Sem a cópia, nada foi mudado."
  na_mesa "$onde" zerar ||
    falhar "Não consegui zerar. Se o app construído é antigo: scripts/jogar.sh --atualizar"
}

parar() {
  local pid
  if pid=$(outra_janela); then
    passo "Fechando a janela do jogo (suspensão liberada)"
    kill "$pid" 2>/dev/null || true
    # Sem Docker, é ela que desliga os servidores: espera terminar.
    local tentativa
    for ((tentativa = 0; tentativa < 250; tentativa++)); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.1
    done
  fi
  rm -f "$ARQUIVO_PID"
  if docker_no_ar && [[ -n $(scripts/docker.sh ps -q 2>/dev/null) ]]; then
    passo "Desligando os contêineres"
    scripts/docker.sh down
  fi
  passo "Jogo desligado. Os dados continuam em data/."
}

listar_copias() {
  local bancos=(backups/*/cripta.db) nome data i
  echo "Cópias em backups/, da mais nova para a mais antiga:"
  for ((i = ${#bancos[@]} - 1; i >= 0; i--)); do
    nome=${bancos[i]#backups/}
    nome=${nome%/cripta.db}
    # Sem cópia nenhuma o padrão acima fica como está; *.parcial é cópia interrompida.
    [[ -f ${bancos[i]} && $nome != *.parcial ]] || continue
    data=""
    [[ $nome =~ ^data-([0-9]{4})([0-9]{2})([0-9]{2})-([0-9]{2})([0-9]{2}) ]] &&
      data="   de ${BASH_REMATCH[3]}/${BASH_REMATCH[2]}/${BASH_REMATCH[1]}"
    [[ -z $data ]] || data+=" às ${BASH_REMATCH[4]}:${BASH_REMATCH[5]}"
    echo "  $nome$data"
  done
}

# Só mexe em data/ depois de a cópia estar conferida e inteira ao lado.
restaurar() { # nome da cópia, ou vazio para listar
  local nome=${1%/} guardada="" nova=data-restaurando
  nome=${nome#backups/}
  if [[ -z $nome ]]; then
    listar_copias
    echo "Para voltar a uma delas: scripts/jogar.sh restaurar NOME-DA-CÓPIA"
    return
  fi
  if [[ $nome == */* || $nome == *.parcial || ! -f backups/$nome/cripta.db ]]; then
    listar_copias >&2
    falhar "Não há a cópia '$nome'. Nada foi mudado."
  fi
  ! link_externo_ligado ||
    falhar "O link das fichas está ligado. Antes: scripts/acesso-externo.sh desligar"
  echo "O jogo vai ser desligado e data/ volta a ser como na cópia $nome." >&2
  echo "Os dados de agora não se perdem: ficam guardados ao lado." >&2
  confirmar "Voltar a essa cópia? [s/N]" n || falhar "Nada foi mudado."
  parar
  ! responde "http://127.0.0.1:$PORTA_API/api/health" ||
    falhar "O jogo ainda está no ar na porta $PORTA_API. Feche a janela dele e tente de novo. Nada foi mudado."
  rm -rf "$nova"
  if ! cp -a "backups/$nome" "$nova"; then
    rm -rf "$nova"
    falhar "Não consegui copiar (falta espaço em disco?). Nada foi mudado."
  fi
  touch "$nova/.gitkeep"
  if [[ -d data ]]; then
    guardada=data-guardada-$(date +%Y%m%d-%H%M%S-%N)
    chmod --reference=data "$nova"
  fi
  # Entre os dois `mv` não há data/: um Ctrl+C (ou fechar a janela) aqui espera a troca acabar.
  trap '' INT TERM HUP
  [[ -z $guardada ]] || mv data "$guardada"
  mv "$nova" data
  trap - INT TERM HUP
  [[ -z $guardada ]] || passo "Os dados de antes ficaram em $guardada/"
  passo "Pronto. Suba o jogo: scripts/jogar.sh"
}

case "${1:-}" in
  "") jogar docker ;;
  --atualizar) jogar docker 1 ;;
  --sem-docker) jogar local ;;
  zerar) zerar ;;
  parar) parar ;;
  restaurar) restaurar "${2:-}" ;;
  *) falhar "Uso: scripts/jogar.sh [--atualizar | --sem-docker | zerar | parar | restaurar [cópia]]" ;;
esac
