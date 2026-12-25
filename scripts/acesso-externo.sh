#!/usr/bin/env bash
# Link temporário para os jogadores montarem a ficha de casa, pelo Tailscale Funnel (porta
# 8443). No dia do jogo tudo é pelo Wi-Fi. Guia: docs/fichas-antes-da-sessao.md.
#
#   scripts/acesso-externo.sh ligar [--dias 7] [--vagas 6]
#   scripts/acesso-externo.sh estado
#   scripts/acesso-externo.sh desligar
#
# `--simular` mostra os comandos sem executar nada. Portas: PORTA_API (8000), PORTA_WEB
# (3000) e PORTA_PORTAO (8480, só nesta máquina; `ligar` guarda a usada para os outros).
#
# Só a porta 8443 é tocada. Nunca use `tailscale funnel reset` nem `tailscale serve reset`:
# apagariam tudo o que você publica, inclusive na 443.
set -euo pipefail
cd "$(dirname "$0")/.."

PORTA_API=${PORTA_API:-8000}
PORTA_WEB=${PORTA_WEB:-3000}
CRIPTA_UID=$(id -u)
CRIPTA_GID=$(id -g)
export PORTA_API PORTA_WEB CRIPTA_UID CRIPTA_GID
INIBIDOR=data/externo/inibidor.pid
# A porta do portão que o último `ligar` usou: é para ela que a 8443 aponta.
PORTA_GRAVADA=data/externo/porta
SIMULAR=0

passo() { echo "• $*" >&2; }
aviso() { echo "! $*" >&2; }
falhar() {
  echo "✗ $*" >&2
  exit 1
}
mostrar() { echo "  + $*" >&2; }

# Todo comando que muda alguma coisa passa por aqui.
rodar() {
  if ((SIMULAR)); then mostrar "$*"; else "$@"; fi
}

dados() { rodar python3 scripts/acesso_externo.py --dados data "$@"; }
portao() { rodar docker compose --profile externo "$@"; }

porta_gravada() { # vazio se não há
  local porta=""
  [[ ! -f $PORTA_GRAVADA ]] || porta=$(<"$PORTA_GRAVADA")
  [[ ! $porta =~ ^[0-9]{1,5}$ ]] || echo "$porta"
}

usar_porta() {
  PORTA_PORTAO=$1
  ALVO="http://127.0.0.1:$1"
  export PORTA_PORTAO
}

confirmar() { # pergunta, resposta se só der Enter
  local resposta
  printf '%s ' "$1" >&2
  if ((SIMULAR)); then
    echo "(simulação: sim)" >&2
    return 0
  fi
  read -r resposta || return 1
  [[ ${resposta:-$2} == [sS]* ]]
}

# A porta 443 do Tailscale é do usuário: só é lida, para conferir que nada mudou nela.
porta_443() {
  if ((SIMULAR)); then
    mostrar "tailscale serve status --json  # anota a porta 443"
    echo "{}"
  else
    tailscale serve status --json | dados porta443
  fi
}

# Para onde a 8443 está publicada na internet; vazio se não está.
internet_8443() {
  if ((SIMULAR)); then
    mostrar "tailscale serve status --json  # a 8443 está na internet?"
  else
    tailscale serve status --json | dados internet8443
  fi
}

porta_8443() { # livre | nossa | publicada | ocupada
  if ((SIMULAR)); then
    mostrar "tailscale serve status --json  # situação da porta 8443"
    echo "$1"
  else
    tailscale serve status --json | dados porta8443 --alvo "$ALVO"
  fi
}

conferir_443() {
  local depois
  depois=$(porta_443)
  if [[ $depois == "$1" ]]; then
    passo "A porta 443 continua como estava."
  else
    aviso "ATENÇÃO: a configuração da porta 443 mudou durante este comando. Confira com"
    aviso "'tailscale serve status'. Antes: $1  Agora: $depois"
  fi
}

parar_inibidor() {
  [[ -f $INIBIDOR ]] || return 0
  local pid
  pid=$(<"$INIBIDOR")
  # Só se o número ainda for o do nosso inibidor.
  if grep -qa systemd-inhibit "/proc/$pid/cmdline" 2>/dev/null; then
    rodar pkill -P "$pid" || true
    rodar kill "$pid" 2>/dev/null || true
    passo "A suspensão automática voltou ao normal."
  fi
  rodar rm -f "$INIBIDOR"
}

oferecer_inibidor() { # segundos
  command -v systemd-inhibit >/dev/null || return 0
  parar_inibidor
  confirmar "Impedir que o notebook suspenda enquanto o link vale? [S/n]" s || return 0
  local comando=(systemd-inhibit --what=sleep:idle:handle-lid-switch --who=Cripta
    "--why=Link das fichas ligado" sleep "$1")
  if ((SIMULAR)); then
    mostrar "nohup ${comando[*]} &"
    return 0
  fi
  nohup "${comando[@]}" </dev/null >/dev/null 2>&1 &
  echo $! >"$INIBIDOR"
  sleep 1
  if kill -0 $! 2>/dev/null; then
    passo "Suspensão impedida até o link vencer ou você rodar 'desligar' (encerrar pelo painel"
    passo "ou começar a sessão não libera). Não guarde o notebook fechado na mochila assim."
  else
    rm -f "$INIBIDOR"
    aviso "Não consegui impedir a suspensão: desative-a nas configurações de energia."
  fi
}

conferir_app() {
  passo "Conferindo o app"
  rodar curl -fsS -o /dev/null --max-time 5 "http://127.0.0.1:$PORTA_API/api/health" ||
    falhar "O app não responde na porta $PORTA_API. Suba com: scripts/docker.sh up -d"
  rodar curl -fsS -o /dev/null --max-time 30 "http://127.0.0.1:$PORTA_WEB/entrar" ||
    falhar "O site não responde na porta $PORTA_WEB. Suba com: scripts/docker.sh up -d"
  dados preparar
  if ((SIMULAR)); then
    mostrar "curl -H 'X-Cripta-Portao: …' http://127.0.0.1:$PORTA_API/api/externo/conferir"
    return 0
  fi
  # Um app de antes deste recurso trataria quem vem de fora como se estivesse no Wi-Fi.
  local codigo
  codigo=$(printf 'X-Cripta-Portao: %s\n' "$(<data/externo/marca)" |
    curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H @- \
      "http://127.0.0.1:$PORTA_API/api/externo/conferir") || true
  case $codigo in
    401) ;;
    404) falhar "O app no ar é de antes do link externo. Atualize: scripts/docker.sh up -d --build" ;;
    *) falhar "O app respondeu $codigo à marca do portão. Suba-o desta pasta: scripts/docker.sh up -d" ;;
  esac
}

status_de() { # argumentos do curl
  curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$@" || true
}

# O portão entrega a página neutra e aceita o convite, antes de ir para a internet.
testar_portao() { # origem, segredo
  if ((SIMULAR)); then
    mostrar "curl $ALVO/  # espera a página neutra (401)"
    mostrar "curl -X POST $ALVO/api/externo/convite  # espera 204"
    return 0
  fi
  # O portão recusa quem chega sem este cabeçalho, que o Funnel sempre põe.
  local daqui="X-Forwarded-For: 127.0.0.1"
  [[ $(status_de -H "$daqui" "$ALVO/") == 401 ]] || falhar "O portão não respondeu como devia. Veja: docker compose --profile externo logs portao"
  local status
  status=$(printf '{"convite":"%s"}' "$2" |
    status_de -H "$daqui" -H "Origin: $1" -H "Content-Type: application/json" --data-binary @- \
      "$ALVO/api/externo/convite")
  [[ $status == 204 ]] || falhar "O app não aceitou o convite pelo portão (resposta $status)."
}

# Da própria máquina, o nome resolve para dentro do Tailscale. Com o endereço do DNS público,
# o teste passa pelo Funnel, como o celular de um jogador.
testar_de_fora() { # nome, origem
  if ((SIMULAR)); then
    mostrar "curl https://1.1.1.1/dns-query?name=$1  # endereço público"
    mostrar "curl --resolve $1:8443:IP $2/  # espera a página neutra (401)"
    return 0
  fi
  passo "Testando o endereço pela internet (na primeira vez pode demorar)"
  local ip status="" tentativa resolver=()
  ip=$(curl -fsS --max-time 10 -H 'accept: application/dns-json' \
    "https://1.1.1.1/dns-query?name=$1&type=A" 2>/dev/null | dados ip-publico 2>/dev/null) || ip=""
  [[ -n $ip ]] && resolver=(--resolve "$1:8443:$ip")
  for ((tentativa = 0; tentativa < ${CRIPTA_TENTATIVAS:-12}; tentativa++)); do
    status=$(status_de "${resolver[@]}" "$2/")
    [[ $status == 401 ]] && break
    sleep "${CRIPTA_ESPERA:-5}"
  done
  if [[ $status != 401 ]]; then
    aviso "O endereço ainda não respondeu (última resposta: $status). Espere uns minutos e"
    aviso "abra $2 num celular com o Wi-Fi desligado: deve aparecer 'Convite necessário'."
  elif [[ -z $ip ]]; then
    aviso "Respondeu, mas só consegui testar por dentro do Tailscale. Confira num celular"
    aviso "com o Wi-Fi desligado: $2 deve mostrar 'Convite necessário'."
  else
    passo "O endereço respondeu pela internet."
  fi
}

# Se algo falhar antes de publicar, nada fica ligado.
desfazer() {
  aviso "Não deu para ligar: encerrando o convite."
  dados encerrar >&2 || true
  # Publicado de antes, o portão fica (só a página neutra): a porta não pode ficar vaga.
  if [[ $(porta_8443 livre) == publicada ]]; then
    aviso "O endereço continua publicado. Para tirar: scripts/acesso-externo.sh desligar"
  else
    portao rm -sf portao >&2 || true
  fi
}

ligar() { # dias, vagas
  local programa situacao nome origem antes porta segredo
  if ! ((SIMULAR)); then
    for programa in docker tailscale curl python3 ss; do
      command -v "$programa" >/dev/null || falhar "Falta o programa $programa."
    done
  fi

  conferir_app
  passo "Conferindo a sessão"
  if ((SIMULAR)); then
    mostrar "python3 scripts/acesso_externo.py mesa  # precisa ser 'preparacao'"
  else
    situacao=$(dados mesa)
    [[ $situacao == preparacao ]] ||
      falhar "A sessão já começou ($situacao): o link externo só existe na preparação."
  fi

  passo "Conferindo o Tailscale"
  if ((SIMULAR)); then
    mostrar "tailscale status --json  # conectado e com Funnel na 8443"
    nome="SEU-COMPUTADOR.ts.net"
  else
    nome=$(tailscale status --json | dados nome)
  fi
  antes=$(porta_443)
  porta=$(porta_8443 livre)
  local anterior
  anterior=$(porta_gravada)
  if [[ $porta == ocupada && -n $anterior && $anterior != "$PORTA_PORTAO" ]] &&
    [[ $(ALVO="http://127.0.0.1:$anterior" porta_8443 livre) == @(publicada|nossa) ]]; then
    falhar "A 8443 ainda aponta para o portão na porta $anterior. Para trocar de porta, rode antes: $0 desligar"
  fi
  [[ $porta != ocupada ]] ||
    falhar "A porta 8443 do Tailscale já serve outra coisa. Veja: tailscale serve status"
  if ! ((SIMULAR)) && [[ -z $(portao ps -q portao) && -n $(ss -ltnH "sport = :$PORTA_PORTAO") ]]; then
    falhar "A porta $PORTA_PORTAO desta máquina está em uso. Escolha outra: PORTA_PORTAO=8481 $0 ligar"
  fi

  origem="https://$nome:8443"
  passo "Criando o convite (o anterior deixa de valer)"
  if ((SIMULAR)); then
    mostrar "python3 scripts/acesso_externo.py convidar --origem $origem --dias $1 --vagas $2"
    segredo="CODIGO.SEGREDO"
  else
    segredo=$(dados convidar --origem "$origem" --dias "$1" --vagas "$2")
    trap desfazer EXIT
  fi
  # Antes de subir o portão: `desligar` e `estado` precisam saber a porta, aconteça o que for.
  if ((SIMULAR)); then
    mostrar "echo $PORTA_PORTAO > $PORTA_GRAVADA"
  else
    echo "$PORTA_PORTAO" >"$PORTA_GRAVADA"
  fi

  passo "Subindo o portão"
  # `--no-deps`: o site e o servidor no ar não são tocados.
  portao up -d --no-deps --force-recreate --wait portao
  testar_portao "$origem" "${segredo#*.}"

  if [[ $porta != publicada ]]; then
    echo >&2
    echo "Agora o endereço vai para a internet. Preciso rodar, como administrador:" >&2
    echo >&2
    echo "    sudo tailscale funnel --bg --https=8443 $ALVO" >&2
    echo >&2
    confirmar "Executar agora? [s/N]" n || falhar "Nada foi publicado."
    rodar sudo tailscale funnel --bg --https=8443 "$ALVO"
  fi
  trap - EXIT
  conferir_443 "$antes"
  [[ $(porta_8443 publicada) == publicada ]] ||
    aviso "O Tailscale não mostra a porta 8443 publicada. Veja: tailscale funnel status"
  testar_de_fora "$nome" "$origem"

  echo
  if ((SIMULAR)); then
    echo "Link para os jogadores (simulação): $origem/convite#$segredo"
  else
    echo "Link para mandar aos jogadores (vale até $(dados validade), sessão em preparação):"
    echo
    echo "    $origem/convite#$segredo"
  fi
  echo
  aviso "Com o notebook suspenso, desligado ou sem internet, o link não abre."
  oferecer_inibidor "$(($1 * 86400))"
}

desligar() {
  local antes porta falta="" publicado
  antes=$(porta_443) || antes=""
  # O convite morre primeiro: vale mesmo com o app, o Docker ou o Tailscale fora do ar.
  passo "Encerrando o convite"
  dados encerrar >&2 || falta="não consegui encerrar o convite"

  porta=$(porta_8443 publicada) || porta=desconhecida
  if [[ $porta == publicada || $porta == nossa ]]; then
    echo >&2
    echo "Para tirar o endereço da internet, preciso rodar, como administrador:" >&2
    echo >&2
    echo "    sudo tailscale funnel --https=8443 off" >&2
    echo >&2
    if confirmar "Executar agora? [s/N]" n; then
      rodar sudo tailscale funnel --https=8443 off || aviso "O comando falhou."
      porta=$(porta_8443 livre) || porta=desconhecida
    fi
  fi

  if [[ $porta == publicada || $porta == nossa ]]; then
    aviso "A porta 8443 continua ligada ao portão, que fica no ar só com a página neutra."
    aviso "Rode 'desligar' de novo ou: sudo tailscale funnel --https=8443 off"
    falta="a porta 8443 continua ligada ao portão"
  else
    passo "Parando o portão"
    portao rm -sf portao >&2 || aviso "Não consegui parar o portão (o Docker está no ar?)."
    case $porta in
      desconhecida)
        aviso "Não consegui consultar o Tailscale. Quando ele voltar, confira com"
        aviso "'tailscale funnel status' e, se a 8443 estiver lá: sudo tailscale funnel --https=8443 off"
        falta="não sei se a porta 8443 saiu da internet"
        ;;
      ocupada)
        aviso "A porta 8443 serve outra coisa, que não é o portão: não mexo nela."
        publicado=$(internet_8443) || publicado="?"
        if [[ -n $publicado ]]; then
          aviso "Ela está NA INTERNET, para: $publicado"
          aviso "Se for sobra deste script: sudo tailscale funnel --https=8443 off"
          falta="a porta 8443 continua na internet"
        fi
        ;;
      *) rodar rm -f "$PORTA_GRAVADA" ;;
    esac
  fi
  parar_inibidor
  [[ -z $antes ]] || conferir_443 "$antes"
  if [[ -n $falta ]]; then
    falhar "Ainda NÃO está tudo desligado: $falta."
  fi
  if ((SIMULAR)); then
    passo "Simulação: nada foi mudado."
  else
    passo "Desligado: o convite não vale mais e a 8443 não está na internet."
  fi
}

estado() {
  if ((SIMULAR)); then
    mostrar "python3 scripts/acesso_externo.py estado"
  else
    dados estado
  fi
  local porta publicado
  porta=$(porta_8443 livre) || porta=desconhecida
  case $porta in
    publicada) echo "Internet: publicado na porta 8443." ;;
    nossa) echo "Internet: não publicado (a 8443 só atende a sua rede Tailscale)." ;;
    livre) echo "Internet: não publicado." ;;
    ocupada)
      publicado=$(internet_8443) || publicado="?"
      echo "Internet: a porta 8443 serve outra coisa, que não é o portão${publicado:+, e está publicada para: $publicado}."
      ;;
    *) echo "Internet: não consegui consultar o Tailscale." ;;
  esac
  if ((SIMULAR)); then
    mostrar "docker compose --profile externo ps -q portao"
  elif [[ -n $(portao ps -q portao 2>/dev/null) ]]; then
    echo "Portão: no ar."
  else
    echo "Portão: parado."
  fi
}

uso() {
  sed -n '2,10s/^# \{0,1\}//p' "$0" >&2
  exit 2
}

comando=${1:-}
[[ $# -gt 0 ]] && shift
dias=7
vagas=6
while (($#)); do
  case $1 in
    --simular) SIMULAR=1 ;;
    --dias | --vagas)
      [[ ${2:-} =~ ^[0-9]{1,2}$ ]] || falhar "$1 pede um número."
      if [[ $1 == --dias ]]; then dias=$((10#$2)); else vagas=$((10#$2)); fi
      shift
      ;;
    *) uso ;;
  esac
  shift
done
((dias >= 1 && dias <= 30)) || falhar "--dias vai de 1 a 30."
((vagas <= 11)) || falhar "--vagas vai de 0 a 11 (a mesa tem 12 lugares)."

# `ligar` aceita uma porta nova na variável; `desligar` e `estado` valem-se da que foi usada.
gravada=$(porta_gravada)
case $comando in
  ligar)
    usar_porta "${PORTA_PORTAO:-${gravada:-8480}}"
    ligar "$dias" "$vagas"
    ;;
  desligar | estado)
    usar_porta "${gravada:-${PORTA_PORTAO:-8480}}"
    "$comando"
    ;;
  *) uso ;;
esac
