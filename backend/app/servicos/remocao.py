"""Apagar imagem ou ficha, ou esconder uma imagem, sem deixar referência para trás.

Nada aqui faz `commit`, e os arquivos ficam com quem chama, para apagar depois dele.
Chame dentro de `escrita(db)`.
"""

from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AssociacaoDB, ImagemDB, PersonagemDB, SessaoDB
from app.schemas.sessao import TipoCombatente
from app.servicos.acervo import Acervo
from app.servicos.visao import alvo_gravado, descrever_alvo, imagens_reveladas, sala_de_jogo


async def fechar_cartao_da_imagem(
    db: AsyncSession, acervo: Acervo, sala: SessaoDB, imagem_id: str
) -> None:
    """Esconder a imagem fecha o cartão dos celulares que a mostra, e de vez."""
    alvo = alvo_gravado(sala.destaque_celulares)
    descricao = await descrever_alvo(db, acervo, alvo) if alvo else None
    if descricao and descricao[2] == imagem_id:
        sala.destaque_celulares = None


def cobrir_mapa(sala: SessaoDB, imagem_id: str) -> None:
    """Esquece as áreas reveladas de uma imagem: o mapa volta a ficar todo coberto."""
    if isinstance(sala.areas_mapa, dict) and imagem_id in sala.areas_mapa:
        sala.areas_mapa = {k: v for k, v in sala.areas_mapa.items() if k != imagem_id}


async def remover_imagem(db: AsyncSession, linha: ImagemDB) -> None:
    sala = await sala_de_jogo(db)
    sala.imagens_reveladas = [i for i in imagens_reveladas(sala) if i != linha.id]
    if sala.imagem_telao_id == linha.id:
        sala.imagem_telao_id = None
    cobrir_mapa(sala, linha.id)
    await db.execute(
        update(PersonagemDB)
        .where(PersonagemDB.retrato_imagem_id == linha.id)
        .values(retrato_imagem_id=None)
    )
    await db.execute(delete(AssociacaoDB).where(AssociacaoDB.imagem_id == linha.id))
    await db.delete(linha)


async def remover_retrato_enviado(db: AsyncSession, imagem_id: str | None) -> str | None:
    """Apaga um retrato enviado por jogador e devolve o arquivo dele.

    Imagem do mestre fica na biblioteca: aí não faz nada.
    """
    imagem = await db.get(ImagemDB, imagem_id) if imagem_id else None
    if imagem is None or imagem.enviado_por is None:
        return None
    await remover_imagem(db, imagem)
    return imagem.arquivo


async def remover_ficha(db: AsyncSession, linha: PersonagemDB) -> str | None:
    """Apaga a ficha, o retrato enviado por jogador e o lugar dela na sessão."""
    arquivo = await remover_retrato_enviado(db, linha.retrato_imagem_id)
    sala = await sala_de_jogo(db)
    # O combate pode ter um item ilegível: não o deixe impedir a remoção.
    saem = [
        c
        for c in sala.iniciativa
        if isinstance(c, dict)
        and c.get("tipo") == TipoCombatente.PERSONAGEM
        and c.get("referenciaId") == linha.id
    ]
    if saem:
        sala.iniciativa = [c for c in sala.iniciativa if c not in saem]
        if sala.turno_combatente_id in [c.get("id") for c in saem]:
            sala.turno_combatente_id = None
    virtuais = sala.dados_virtuais or {}
    if linha.id in virtuais.get("porJogador", {}):
        resto = {k: v for k, v in virtuais["porJogador"].items() if k != linha.id}
        sala.dados_virtuais = virtuais | {"porJogador": resto}
    await db.delete(linha)
    return arquivo
