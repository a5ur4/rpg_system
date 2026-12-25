"""Acesso externo (as fichas preenchidas de casa): convite, marca do portão e registro.

Tudo fica em `data/externo/`, fora do banco: o convite não entra no backup (restaurar não o
ressuscita) e `scripts/acesso-externo.sh` o encerra mesmo com o app fora do ar. O formato é
escrito por `scripts/acesso_externo.py`; mudou aqui, mude lá.

- `marca`: segredo que só o portão e o servidor conhecem. Fica sempre o mesmo.
- `convite.json`: o hash do segredo que vai no link, a validade, o endereço exato do link e
  se já foi encerrado. Só existe um: ligar de novo substitui.
- `entradas.jsonl`: quem entrou por fora, sem PIN nem convite.
"""

import hmac
import json
import logging
import os
import re
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pydantic import AwareDatetime, ValidationError

from app.schemas.base import Esquema
from app.servicos.seguranca import hash_token

PASTA = "externo"
COOKIE_CONVITE = "cripta_convite"
MAXIMO_DO_REGISTRO = 1024 * 1024
_MARCA = re.compile(r"[0-9a-f]{64}")

log = logging.getLogger(__name__)


class Acesso(StrEnum):
    """O que o convite de um pedido vale agora."""

    LIBERADO = "liberado"
    MESA_COMECOU = "mesa-comecou"
    SEM_CONVITE = "sem-convite"


class Convite(Esquema):
    hash: str
    criado_em: AwareDatetime
    expira_em: AwareDatetime
    origem: str
    """Esquema, nome e porta do link: a única origem aceita por fora."""
    vagas: int = 6
    """Quantos jogadores novos podem ser criados por fora."""
    encerrado: str | None = None
    """Por que deixou de valer: `mesa-comecou`, `mestre` ou `desligado`."""

    @property
    def ativo(self) -> bool:
        return self.encerrado is None and datetime.now(UTC) < self.expira_em


def ler_marca(data_dir: Path) -> str | None:
    try:
        marca = (data_dir / PASTA / "marca").read_text(encoding="ascii").strip()
    except OSError, UnicodeError:
        return None
    return marca if _MARCA.fullmatch(marca) else None


def ler_convite(data_dir: Path) -> Convite | None:
    """None também para um arquivo estragado: na dúvida, ninguém entra."""
    try:
        return Convite.model_validate_json((data_dir / PASTA / "convite.json").read_bytes())
    except OSError, ValidationError:
        return None


def _gravar(data_dir: Path, convite: Convite) -> None:
    destino = data_dir / PASTA / "convite.json"
    novo = destino.with_suffix(".novo")
    novo.touch(mode=0o600)
    novo.write_text(convite.model_dump_json(indent=2) + "\n", encoding="utf-8")
    # A troca é atômica: ninguém lê meio arquivo.
    os.replace(novo, destino)


def encerrar(data_dir: Path, motivo: str) -> bool:
    """Encerra o convite em vigor. Falso se não havia um."""
    convite = ler_convite(data_dir)
    if convite is None or convite.encerrado:
        return False
    _gravar(data_dir, convite.model_copy(update={"encerrado": motivo}))
    log.warning("Acesso externo encerrado (%s).", motivo)
    return True


def conferir_convite(convite: Convite | None, segredo: str) -> Acesso:
    """Sem olhar a mesa. Quem tem o segredo de um convite encerrado pelo começo do jogo
    fica sabendo disso; qualquer outro caso é só "sem convite"."""
    if convite is None or not hmac.compare_digest(hash_token(segredo), convite.hash):
        return Acesso.SEM_CONVITE
    if datetime.now(UTC) >= convite.expira_em:
        return Acesso.SEM_CONVITE
    if convite.encerrado == Acesso.MESA_COMECOU:
        return Acesso.MESA_COMECOU
    return Acesso.LIBERADO if convite.encerrado is None else Acesso.SEM_CONVITE


def registrar(data_dir: Path, **dados) -> None:
    """Uma linha por entrada ou recusa. Uma falha de disco não derruba o pedido."""
    linha = {"quando": datetime.now(UTC).isoformat(timespec="seconds"), **dados}
    log.info("Acesso externo: %s", linha)
    arquivo = data_dir / PASTA / "entradas.jsonl"
    try:
        # Recusas repetidas não enchem o disco; quem entrou continua registrado.
        if dados["resultado"] == "recusado" and arquivo.exists():
            if arquivo.stat().st_size > MAXIMO_DO_REGISTRO:
                return
        with arquivo.open("a", encoding="utf-8") as registro:
            registro.write(json.dumps(linha) + "\n")
    except OSError:
        log.exception("Não deu para registrar a entrada externa")


def entradas(data_dir: Path) -> list[dict]:
    try:
        texto = (data_dir / PASTA / "entradas.jsonl").read_text(encoding="utf-8")
    except OSError:
        return []
    lidas = []
    for linha in texto.splitlines():
        try:
            dados = json.loads(linha)
        except ValueError:
            continue
        if isinstance(dados, dict):
            lidas.append(dados)
    return lidas


def ultimas_entradas(data_dir: Path) -> dict[str, datetime]:
    """Quando cada jogador entrou por fora pela última vez (o registro está em ordem)."""
    ultimas = {}
    for entrada in entradas(data_dir):
        try:
            quando = datetime.fromisoformat(entrada["quando"])
            if quando.tzinfo:
                ultimas[str(entrada["jogadorId"])] = quando
        except KeyError, TypeError, ValueError:
            continue
    return ultimas


def criados_por_fora(data_dir: Path) -> set[str]:
    """Ids dos jogadores que nasceram por fora, inclusive os já removidos."""
    return {e["jogadorId"] for e in entradas(data_dir) if e.get("resultado") == "novo"}
