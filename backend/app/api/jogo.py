"""O que os três papéis leem: as regras e o estado da sessão."""

from fastapi import APIRouter

from app.api.deps import AcervoDoJogo, Banco, Qualquer
from app.schemas.api import Papel, Regras
from app.schemas.sessao import SessaoJogador, SessaoMestre, SessaoTelao
from app.servicos.visao import sessao_mestre, sessao_publica

router = APIRouter(prefix="/api", tags=["jogo"])


@router.get("/regras")
async def regras(quem: Qualquer, acervo: AcervoDoJogo) -> Regras:
    return acervo.regras


@router.get("/sessao")
async def sessao(
    quem: Qualquer, db: Banco, acervo: AcervoDoJogo
) -> SessaoMestre | SessaoJogador | SessaoTelao:
    """A visão é a do papel de quem pede."""
    if quem.papel == Papel.MESTRE:
        return await sessao_mestre(db, acervo)
    return await sessao_publica(db, acervo, quem)
