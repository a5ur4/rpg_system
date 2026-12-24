"""Antes de cada `commit` da trava de escrita: as telas continuam legíveis?

A visão de cada papel é montada com o estado novo e vai e volta pelo JSON, como se fosse
enviada. Se a gravação estragar alguma, ela é desfeita. O que já estava ilegível antes não
conta, senão o mestre não conseguiria gravar nem o conserto.
"""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import JogadorDB
from app.schemas.api import Identidade, Papel
from app.servicos.acervo import Acervo
from app.servicos.regras_mesa import Recusa
from app.servicos.visao import visoes

MENSAGEM = (
    "Nada foi gravado: com isso, alguma tela não conseguiria mais mostrar a sessão. "
    "Confira o que foi digitado."
)

log = logging.getLogger(__name__)


class EstadoInvalido(Recusa):
    """A gravação deixaria a sessão ilegível para alguém."""


async def problemas(db: AsyncSession, acervo: Acervo) -> set[str]:
    """O que não dá para mostrar no estado que `db` enxerga. Vazio: está tudo certo."""
    avisos: dict[str, str] = {}
    try:
        quens = [Identidade(papel=Papel.MESTRE), Identidade(papel=Papel.TELAO)]
        quens += [
            Identidade(papel=Papel.JOGADOR, jogador_id=i)
            for i in await db.scalars(select(JogadorDB.id))
        ]
        for visao in await visoes(db, acervo, quens, avisos):
            type(visao).model_validate_json(visao.model_dump_json())
    except Exception as erro:
        log.exception("A visão da sessão não pôde ser montada")
        avisos[f"visao:{type(erro).__name__}"] = str(erro)
    return set(avisos)


async def conferir(db: AsyncSession, acervo: Acervo) -> None:
    """Levanta `EstadoInvalido` se o que `db` vai gravar estraga alguma visão."""
    depois = await problemas(db, acervo)
    if not depois:
        return
    # Outra conexão ainda enxerga o que está gravado.
    async with AsyncSession(db.bind, expire_on_commit=False) as gravado:
        antes = await problemas(gravado, acervo)
    if novos := depois - antes:
        log.warning("Gravação recusada: %s", "; ".join(sorted(novos))[:2000])
        raise EstadoInvalido(MENSAGEM)
