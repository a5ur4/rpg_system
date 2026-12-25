"""Zerar a sessão: a mesa volta ao começo, e o que foi preparado antes fica.

Ficam os jogadores e os PINs, as fichas e os retratos, as imagens e as associações, os
monstros e NPCs editados, o código da sala e o link do telão. Saem a sala atual, os cartões,
as revelações, o mapa, o combate, o cronômetro, o registro, as rolagens e o desfazer; os
heróis prontos voltam a ter PV cheios, o inventário e o ouro do começo.
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ficha.calculo import calcular
from app.ficha.estado import estado_inicial
from app.models import EventoDB, PersonagemDB
from app.schemas.personagem import EscolhasPersonagem
from app.schemas.sessao import ModoTelao, SituacaoSessao
from app.servicos.acervo import Acervo
from app.servicos.visao import ID_SESSAO, ler, sala_de_jogo

COMECO = {
    "situacao": SituacaoSessao.PREPARACAO,
    "sala_atual_id": None,
    "modo_telao": ModoTelao.ESPERA,
    "imagem_telao_id": None,
    "destaque_telao": None,
    "destaque_celulares": None,
    "areas_mapa": {},
    "imagens_reveladas": [],
    "pistas_reveladas": [],
    "npcs_revelados": [],
    "dados_virtuais": {},
    "iniciativa": [],
    "rodada": 0,
    "turno_combatente_id": None,
    "segundos": 0,
    "contando_desde": None,
    "tempo_salas": {},
    "historico": [],
}


async def zerar_sessao(db: AsyncSession, acervo: Acervo) -> int:
    """Chame dentro de `escrita(db)`; não faz `commit`. Devolve quantas fichas voltaram ao
    começo. Ficha ilegível fica como está (o painel já a acusa)."""
    sala = await sala_de_jogo(db)
    for campo, valor in COMECO.items():
        setattr(sala, campo, valor.copy() if isinstance(valor, dict | list) else valor)
    await db.execute(delete(EventoDB).where(EventoDB.sessao_id == ID_SESSAO))
    zeradas = 0
    for linha in await db.scalars(select(PersonagemDB)):
        escolhas = ler(EscolhasPersonagem, linha.escolhas)
        if escolhas is None:
            continue
        resultado = calcular(escolhas, acervo.catalogo)
        if linha.finalizado and resultado.derivados:
            estado = estado_inicial(escolhas, resultado.derivados, resultado)
            linha.estado = estado.model_dump(mode="json")
            zeradas += 1
        else:
            # Ficha reaberta: ao terminar de novo, começa do zero.
            linha.estado = None
    return zeradas
