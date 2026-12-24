"""Refaz os derivados das fichas salvas com as regras em vigor.

Os derivados guardam textos (ex.: a observação de cada ataque) calculados na época em que a
ficha foi salva. Ao subir o servidor, e depois de restaurar um backup, eles são refeitos. O
estado de jogo não é tocado.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.escrita import escrita
from app.ficha.calculo import calcular
from app.models import PersonagemDB
from app.schemas.personagem import EscolhasPersonagem
from app.servicos.acervo import Acervo
from app.servicos.visao import ler


async def recalcular_fichas(db: AsyncSession, acervo: Acervo) -> int:
    """Devolve quantas fichas mudaram. A ilegível fica como está."""
    async with escrita(db):
        mudadas = 0
        for linha in await db.scalars(select(PersonagemDB)):
            escolhas = ler(EscolhasPersonagem, linha.escolhas)
            if escolhas is None:
                continue
            resultado = calcular(escolhas, acervo.catalogo)
            # Ficha pronta que as regras novas já não aceitam: melhor o cálculo antigo.
            if linha.finalizado and (resultado.erros or resultado.derivados is None):
                continue
            novos = resultado.derivados.model_dump(mode="json") if resultado.derivados else None
            if novos != linha.derivados:
                linha.derivados = novos
                mudadas += 1
        if mudadas:
            await db.commit()
    return mudadas
