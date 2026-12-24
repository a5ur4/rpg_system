"""O conteúdo de `content/` em memória, somado ao que o mestre mudou pelo app."""

import logging
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.content.carregar import carregar_conteudo
from app.ficha.calculo import Catalogo, calcular
from app.models import AssociacaoDB, CriaturaDB
from app.schemas.api import Regras, TipoAlvo
from app.schemas.aventura import Aventura, Pista
from app.schemas.criaturas import Monstro, Npc
from app.schemas.imagem import Imagem
from app.schemas.personagem import Personagem

MODELOS = {TipoAlvo.MONSTRO: Monstro, TipoAlvo.NPC: Npc}

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Acervo:
    """O que veio dos arquivos. Não muda enquanto o servidor roda."""

    catalogo: Catalogo
    regras: Regras
    aventura: Aventura | None
    monstros: dict[str, Monstro]
    npcs: dict[str, Npc]
    prontos: dict[str, Personagem]
    imagens_esperadas: dict[str, Imagem]

    @property
    def salas(self) -> set[str]:
        return {sala.id for sala in self.aventura.salas} if self.aventura else set()

    @property
    def pistas(self) -> dict[str, Pista]:
        salas = self.aventura.salas if self.aventura else []
        return {pista.id: pista for sala in salas for pista in sala.mestre.pistas}

    def originais(self, tipo: TipoAlvo) -> dict[str, Monstro] | dict[str, Npc]:
        return self.monstros if tipo == TipoAlvo.MONSTRO else self.npcs


def carregar_acervo(pasta: Path) -> Acervo:
    conteudo, problemas = carregar_conteudo(pasta)
    if problemas:
        lista = "\n".join(str(p) for p in problemas)
        raise RuntimeError(f"Conteúdo inválido em {pasta}:\n{lista}")

    def indice(colecao: str) -> dict:
        return {objeto.id: objeto for objeto in conteudo.objetos(colecao)}

    catalogo = Catalogo.de_conteudo(conteudo)
    return Acervo(
        catalogo=catalogo,
        regras=Regras(
            **{nome: conteudo.objetos(nome) for nome in Regras.model_fields if nome != "atributos"},
            atributos=catalogo.atributos,
        ),
        aventura=next(iter(conteudo.objetos("aventura")), None),
        monstros=indice("monstros"),
        npcs=indice("npcs"),
        # O app calcula os derivados: os do arquivo podem faltar ou estar velhos.
        prontos={
            k: p.model_copy(update={"derivados": calcular(p.escolhas, catalogo).derivados})
            for k, p in indice("personagens").items()
            if p.finalizado
        },
        imagens_esperadas=indice("imagens"),
    )


def acervo_do_app(app) -> Acervo:
    """Carrega no primeiro uso, se o app subiu sem o ciclo de vida."""
    if app.state.acervo is None:
        app.state.acervo = carregar_acervo(app.state.config.content_dir)
    return app.state.acervo


async def associacoes(db: AsyncSession, tipo: TipoAlvo) -> dict[str, str]:
    """Id do alvo -> id da imagem que o mestre ligou a ele."""
    linhas = await db.scalars(select(AssociacaoDB).where(AssociacaoDB.alvo_tipo == tipo.value))
    return {linha.alvo_id: linha.imagem_id for linha in linhas}


async def criaturas(db: AsyncSession, acervo: Acervo, tipo: TipoAlvo) -> dict:
    """Monstros ou NPCs em vigor: os de `content/`, cobertos pelos do mestre."""
    todas = dict(acervo.originais(tipo))
    linhas = await db.scalars(select(CriaturaDB).where(CriaturaDB.tipo == tipo.value))
    for linha in linhas:
        try:
            todas[linha.id] = MODELOS[tipo].model_validate(linha.dados)
        except ValidationError:
            # Fica o original, se houver; o resto da mesa não depende dessa linha.
            log.warning("%s %s gravado está ilegível", tipo.value, linha.id)
    for id_, imagem_id in (await associacoes(db, tipo)).items():
        if id_ in todas:
            criatura = todas[id_]
            publico = criatura.publico.model_copy(update={"imagem_id": imagem_id})
            todas[id_] = criatura.model_copy(update={"publico": publico})
    return todas


async def aventura_em_vigor(db: AsyncSession, acervo: Acervo) -> Aventura | None:
    """A aventura com os cenários que o mestre associou às salas."""
    if acervo.aventura is None:
        return None
    cenarios = await associacoes(db, TipoAlvo.SALA)
    salas = [
        sala.model_copy(
            update={
                "publico": sala.publico.model_copy(update={"cenario_imagem_id": cenarios[sala.id]})
            }
        )
        if sala.id in cenarios
        else sala
        for sala in acervo.aventura.salas
    ]
    return acervo.aventura.model_copy(update={"salas": salas})
