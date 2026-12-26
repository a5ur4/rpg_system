#!/usr/bin/env python3
"""A parte de `scripts/acesso-externo.sh` que lê e grava dados. Só a biblioteca padrão.

Grava em `data/externo/` no formato que o servidor lê (`backend/app/servicos/externo.py`:
mudou lá, mude aqui) e lê o banco só para consultar. Funciona com o app fora do ar.
"""

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

PORTA = 8443
CAP_PORTAS = "https://tailscale.com/cap/funnel-ports"
MOTIVOS = {
    "mesa-comecou": "a sessão começou",
    "mestre": "encerrado no painel do mestre",
    "desligado": "desligado por este script",
}


class Falha(Exception):
    """Algo que impede de seguir: a mensagem vai para quem rodou o comando."""


# --- data/externo -----------------------------------------------------------------------


def pasta(dados: Path) -> Path:
    destino = dados / "externo"
    destino.mkdir(mode=0o700, parents=True, exist_ok=True)
    return destino


def preparar(dados: Path) -> str:
    """A marca do portão: criada uma vez, nunca trocada."""
    arquivo = pasta(dados) / "marca"
    if arquivo.is_file():
        marca = arquivo.read_text(encoding="ascii").strip()
        if len(marca) == 64 and all(c in "0123456789abcdef" for c in marca):
            return marca
    marca = secrets.token_hex(32)
    arquivo.touch(mode=0o600)
    arquivo.write_text(marca + "\n", encoding="ascii")
    return marca


def ler_convite(dados: Path) -> dict | None:
    try:
        convite = json.loads((dados / "externo" / "convite.json").read_text(encoding="utf-8"))
        datetime.fromisoformat(convite["expiraEm"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return convite


def _gravar(dados: Path, convite: dict) -> None:
    destino = pasta(dados) / "convite.json"
    novo = destino.with_suffix(".novo")
    novo.touch(mode=0o600)
    novo.write_text(json.dumps(convite, indent=2) + "\n", encoding="utf-8")
    os.replace(novo, destino)


def criar_convite(dados: Path, origem: str, dias: int, vagas: int) -> str:
    """Um convite novo, que substitui o anterior. Devolve o segredo; só o hash é guardado."""
    if not 1 <= dias <= 30:
        raise Falha("--dias vai de 1 a 30.")
    if not 0 <= vagas <= 11:
        raise Falha("--vagas vai de 0 a 11 (a mesa tem 12 lugares).")
    preparar(dados)
    segredo = secrets.token_urlsafe(32)
    agora = datetime.now(UTC)
    _gravar(
        dados,
        {
            "hash": hashlib.sha256(segredo.encode()).hexdigest(),
            "criadoEm": agora.isoformat(timespec="seconds"),
            "expiraEm": (agora + timedelta(days=dias)).isoformat(timespec="seconds"),
            "origem": origem,
            "vagas": vagas,
            "encerrado": None,
        },
    )
    return segredo


def encerrar(dados: Path, motivo: str = "desligado") -> bool:
    convite = ler_convite(dados)
    if convite is None:
        # Arquivo estragado não vale para ninguém, mas some mesmo assim.
        (dados / "externo" / "convite.json").unlink(missing_ok=True)
        return False
    if convite.get("encerrado"):
        return False
    _gravar(dados, convite | {"encerrado": motivo})
    return True


def validade(convite: dict) -> str:
    return datetime.fromisoformat(convite["expiraEm"]).astimezone().strftime("%d/%m às %H:%M")


# --- o banco (só leitura) ---------------------------------------------------------------


def _consultar(banco: Path, sql: str) -> list[tuple]:
    if not banco.is_file():
        raise Falha(f"Não achei o banco em {banco}. O app já subiu alguma vez?")
    # `mode=ro`: nunca cria nem muda o banco do jogo.
    with closing(sqlite3.connect(f"{banco.resolve().as_uri()}?mode=ro", uri=True)) as conexao:
        return conexao.execute(sql).fetchall()


def mesa(banco: Path) -> tuple[str, str]:
    """Situação da sessão e código da sala."""
    linhas = _consultar(banco, "SELECT situacao, codigo FROM sessoes WHERE id = 'mesa'")
    if not linhas or not linhas[0][1]:
        raise Falha("A mesa ainda não tem código: abra o app uma vez.")
    return linhas[0]


def _entradas(dados: Path) -> list[dict]:
    try:
        linhas = (dados / "externo" / "entradas.jsonl").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    lidas = []
    for linha in linhas:
        try:
            lidas.append(json.loads(linha))
        except ValueError:
            continue
    return lidas


def _legivel(texto: str) -> str:
    """Nomes vêm de fora: nada de caractere de controle no terminal."""
    return "".join(c for c in texto if c.isprintable())


def estado(dados: Path, banco: Path) -> str:
    """O relatório do comando `estado`."""
    convite = ler_convite(dados)
    if convite is None:
        linhas = ["Convite: nenhum."]
    elif convite.get("encerrado"):
        motivo = MOTIVOS.get(convite["encerrado"], convite["encerrado"])
        linhas = [f"Convite: não vale mais ({motivo})."]
    elif datetime.fromisoformat(convite["expiraEm"]) <= datetime.now(UTC):
        linhas = [f"Convite: venceu em {validade(convite)}."]
    else:
        linhas = [f"Convite: valendo até {validade(convite)}, em {convite['origem']}."]

    entradas = _entradas(dados)
    quando = {e["jogadorId"]: e["quando"] for e in entradas if e.get("jogadorId")}
    recusas = sum(e.get("resultado") == "recusado" for e in entradas)
    try:
        jogadores = _consultar(
            banco,
            "SELECT j.id, j.nome, p.finalizado, p.escolhas FROM jogadores j "
            "LEFT JOIN personagens p ON p.jogador_id = j.id ORDER BY j.nome_chave",
        )
    except (Falha, sqlite3.Error) as erro:
        return "\n".join([*linhas, f"Não deu para ler as fichas: {erro}"])
    # O mesmo que o cartão "Fichas de casa" do painel: primeiro quem falta.
    faltam, prontos = [], []
    for id_, nome, finalizado, escolhas in jogadores:
        lido = json.loads(escolhas) if escolhas else None
        heroi = lido.get("nome") if isinstance(lido, dict) else None
        heroi = _legivel(heroi).strip() if isinstance(heroi, str) else ""
        ficha = "" if finalizado else "ficha em rascunho" if escolhas else "ainda sem ficha"
        descricao = " ".join(filter(None, [ficha, f"({heroi})" if heroi else ""]))
        entrada = "não entrou pelo link"
        if id_ in quando:
            ultima = datetime.fromisoformat(quando[id_]).astimezone().strftime("%d/%m %H:%M")
            entrada = f"entrou pelo link {ultima}"
        linha = f"  {_legivel(nome)}: " + ", ".join(filter(None, [descricao, entrada]))
        (prontos if finalizado else faltam).append(linha)
    if not jogadores:
        linhas.append("Ninguém na mesa ainda.")
    elif faltam:
        linhas += [f"FALTA TERMINAR ({len(faltam)}):", *faltam]
    else:
        linhas.append("Todos terminaram a ficha.")
    if prontos:
        linhas += [f"Ficha pronta ({len(prontos)}):", *prontos]
    if recusas:
        linhas.append(f"Tentativas recusadas: {recusas} (ver data/externo/entradas.jsonl).")
    return "\n".join(linhas)


# --- Tailscale (lê o JSON de `tailscale ... --json`) ------------------------------------


def _da_porta(mapa: dict | None, porta: int) -> dict:
    return {k: v for k, v in (mapa or {}).items() if k.rsplit(":", 1)[-1] == str(porta)}


def porta_443(config: dict) -> str:
    """Tudo o que o usuário tem na 443, para comparar antes e depois."""
    fundo = {
        "TCP": (config.get("TCP") or {}).get("443"),
        "Web": _da_porta(config.get("Web"), 443),
        "Funnel": _da_porta(config.get("AllowFunnel"), 443),
    }
    return json.dumps(fundo, sort_keys=True, separators=(",", ":"))


def porta_8443(config: dict, alvo: str) -> str:
    """`livre`, `publicada` (só o nosso portão, na internet), `nossa` (o nosso portão, sem
    Funnel) ou `ocupada` (outra coisa: não mexer)."""
    tcp = (config.get("TCP") or {}).get(str(PORTA))
    webs = _da_porta(config.get("Web"), PORTA)
    funil = _da_porta(config.get("AllowFunnel"), PORTA)
    primeiro_plano = [
        porta
        for sessao in (config.get("Foreground") or {}).values()
        for porta in (sessao.get("TCP") or {})
    ]
    if str(PORTA) in primeiro_plano:
        return "ocupada"
    if tcp is None and not webs and not any(funil.values()):
        return "livre"
    nosso = [{"Handlers": {"/": {"Proxy": alvo}}}]
    if tcp != {"HTTPS": True} or list(webs.values()) != nosso:
        return "ocupada"
    return "publicada" if any(funil.values()) else "nossa"


def internet_8443(config: dict) -> str:
    """Para onde a 8443 está publicada na internet, ou vazio. Para as mensagens."""
    destinos = []
    for parte in [config, *(config.get("Foreground") or {}).values()]:
        if not any(_da_porta(parte.get("AllowFunnel"), PORTA).values()):
            continue
        achados = [
            pagina.get("Proxy") or pagina.get("Path") or "um texto fixo"
            for web in _da_porta(parte.get("Web"), PORTA).values()
            for pagina in (web.get("Handlers") or {}).values()
        ]
        destinos += achados or ["um encaminhamento de porta"]
    return ", ".join(destinos)


def nome_no_tailscale(status: dict) -> str:
    if status.get("BackendState") != "Running":
        raise Falha("O Tailscale não está conectado. Abra-o e tente de novo.")
    eu = status.get("Self") or {}
    nome = (eu.get("DNSName") or "").rstrip(".")
    capacidades = eu.get("CapMap") or {}
    portas = [
        porta
        for chave in capacidades
        if chave.startswith(CAP_PORTAS)
        for porta in chave.partition("ports=")[2].split(",")
    ]
    if "funnel" not in capacidades or str(PORTA) not in portas:
        raise Falha(f"A sua conta do Tailscale não libera o Funnel na porta {PORTA}.")
    if not nome or not status.get("CertDomains"):
        raise Falha("Ligue o HTTPS (MagicDNS) no painel do Tailscale.")
    return nome


def ip_publico(resposta: dict) -> str:
    """Primeiro endereço IPv4 de uma resposta DNS-over-HTTPS, ou vazio."""
    return next((a["data"] for a in resposta.get("Answer") or [] if a.get("type") == 1), "")


# --- linha de comando -------------------------------------------------------------------


def main(argumentos: list[str]) -> int:
    analise = argparse.ArgumentParser(description=__doc__)
    analise.add_argument("--dados", type=Path, default=Path(__file__).parents[1] / "data")
    comandos = analise.add_subparsers(dest="comando", required=True)
    for nome in ("preparar", "mesa", "estado", "porta443", "internet8443", "nome", "ip-publico"):
        comandos.add_parser(nome)
    convidar = comandos.add_parser("convidar")
    convidar.add_argument("--origem", required=True)
    convidar.add_argument("--dias", type=int, default=7)
    convidar.add_argument("--vagas", type=int, default=6)
    encerrando = comandos.add_parser("encerrar")
    encerrando.add_argument("--motivo", default="desligado")
    comandos.add_parser("porta8443").add_argument("--alvo", required=True)
    comandos.add_parser("validade")
    pedido = analise.parse_args(argumentos)
    dados, banco = pedido.dados, pedido.dados / "cripta.db"
    try:
        match pedido.comando:
            case "preparar":
                preparar(dados)
            case "mesa":
                print(mesa(banco)[0])
            case "estado":
                print(estado(dados, banco))
            case "convidar":
                situacao, codigo = mesa(banco)
                if situacao != "preparacao":
                    raise Falha(
                        "A sessão já começou: o link externo só existe durante a preparação."
                    )
                segredo = criar_convite(dados, pedido.origem, pedido.dias, pedido.vagas)
                # O código da sala vai junto, para o campo já vir preenchido.
                print(f"{codigo}.{segredo}")
            case "encerrar":
                feito = encerrar(dados, pedido.motivo)
                print("Convite encerrado." if feito else "Não havia convite valendo.")
            case "validade":
                convite = ler_convite(dados)
                print(validade(convite) if convite else "")
            case "porta443":
                print(porta_443(json.load(sys.stdin) or {}))
            case "porta8443":
                print(porta_8443(json.load(sys.stdin) or {}, pedido.alvo))
            case "internet8443":
                print(internet_8443(json.load(sys.stdin) or {}))
            case "nome":
                print(nome_no_tailscale(json.load(sys.stdin)))
            case "ip-publico":
                print(ip_publico(json.load(sys.stdin)))
    except Falha as falha:
        print(falha, file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, ValueError) as erro:
        print(f"Não deu certo ({pedido.comando}): {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
