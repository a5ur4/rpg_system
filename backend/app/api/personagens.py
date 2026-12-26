"""Fichas: prévia, rascunho, finalização, retrato e listas."""

import secrets
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AcervoDoJogo, Banco, Configuracao, Mestre, MestreOuJogador, Qualquer
from app.api.imagens import receber_arquivo
from app.api.portao import Fora
from app.db.escrita import escrita
from app.ficha.calculo import calcular
from app.ficha.estado import estado_inicial
from app.models import ImagemDB, JogadorDB, PersonagemDB
from app.schemas.api import (
    FichaRecusada,
    FichaSalva,
    Identidade,
    NovoPersonagem,
    Papel,
    PedidoPrevia,
    Previa,
)
from app.schemas.imagem import TipoImagem
from app.schemas.personagem import (
    Derivados,
    EscolhasPersonagem,
    EstadoSessao,
    Personagem,
    PersonagemResumo,
)
from app.schemas.sessao import SituacaoSessao
from app.servicos import imagens as arquivos
from app.servicos.acervo import Acervo
from app.servicos.regras_mesa import definir_reducao
from app.servicos.remocao import remover_ficha, remover_retrato_enviado
from app.servicos.visao import (
    ids_publicos,
    montar_personagem,
    personagem_de_fora,
    personagens,
    resumir,
    sala_de_jogo,
)

router = APIRouter(prefix="/api/personagens", tags=["personagens"])


async def _ficha(db: AsyncSession, id_: str, quem: Identidade) -> PersonagemDB:
    """A ficha, se quem pede é o mestre ou o dono."""
    linha = await db.get(PersonagemDB, id_)
    if linha is None:
        raise HTTPException(404, "Personagem não encontrado.")
    if quem.papel != Papel.MESTRE and linha.jogador_id != quem.jogador_id:
        raise HTTPException(403, "Essa ficha não é sua.")
    return linha


def _so_rascunho(linha: PersonagemDB) -> None:
    if linha.finalizado:
        raise HTTPException(409, "Ficha finalizada: só o mestre pode reabri-la.")


def _guardar(linha: PersonagemDB, escolhas: EscolhasPersonagem, previa: Previa) -> None:
    linha.escolhas = escolhas.model_dump(mode="json")
    linha.derivados = previa.derivados.model_dump(mode="json") if previa.derivados else None


async def _mostrar(
    db: AsyncSession, acervo: Acervo, fora: Fora, quem: Identidade, linha: PersonagemDB
) -> Personagem:
    ficha = montar_personagem(linha)
    if not fora:
        return ficha
    assert quem.jogador_id is not None  # por fora, `exigir` só deixa passar jogador
    return await personagem_de_fora(db, acervo, ficha, quem.jogador_id)


def _salva(ficha: Personagem, previa: Previa) -> FichaSalva:
    return FichaSalva(personagem=ficha, erros=previa.erros, pendencias=previa.pendencias)


@router.get("")
async def listar(quem: MestreOuJogador, db: Banco) -> list[Personagem]:
    """O mestre vê todas as fichas; o jogador, só a sua."""
    todas = await personagens(db)
    if quem.papel == Papel.MESTRE:
        return todas
    minhas = await db.scalars(
        select(PersonagemDB.id).where(PersonagemDB.jogador_id == quem.jogador_id)
    )
    ids = set(minhas)
    return [p for p in todas if p.id in ids]


@router.get("/prontos")
async def prontos(quem: MestreOuJogador, acervo: AcervoDoJogo, fora: Fora) -> list[Personagem]:
    """Personagens de `content/characters`, para copiar."""
    lista = list(acervo.prontos.values())
    # Por fora, nenhuma imagem que não seja do próprio jogador.
    return [p.model_copy(update={"retrato_imagem_id": None}) for p in lista] if fora else lista


@router.get("/grupo")
async def grupo(quem: Qualquer, db: Banco) -> list[PersonagemResumo]:
    publicos = await ids_publicos(db)
    return [resumir(p, publicos) for p in await personagens(db)]


@router.post("/previa")
async def previa(corpo: PedidoPrevia, quem: MestreOuJogador, acervo: AcervoDoJogo) -> Previa:
    """Calcula sem salvar."""
    return calcular(corpo.escolhas, acervo.catalogo)


@router.post("", status_code=201)
async def criar(
    corpo: NovoPersonagem, quem: MestreOuJogador, db: Banco, acervo: AcervoDoJogo, fora: Fora
) -> FichaSalva:
    if quem.papel == Papel.JOGADOR:
        if corpo.jogador_id not in (None, quem.jogador_id):
            raise HTTPException(403, "Só o mestre cria ficha para outra pessoa.")
        dono = quem.jogador_id
    else:
        dono = corpo.jogador_id
    if corpo.pronto_id and corpo.escolhas:
        raise HTTPException(422, "Envie `prontoId` ou `escolhas`, não os dois.")
    escolhas = corpo.escolhas or EscolhasPersonagem()
    if corpo.pronto_id:
        if corpo.pronto_id not in acervo.prontos:
            raise HTTPException(404, "Personagem pronto não encontrado.")
        escolhas = acervo.prontos[corpo.pronto_id].escolhas
    resultado = calcular(escolhas, acervo.catalogo)

    async with escrita(db):
        jogador = await db.get(JogadorDB, dono) if dono else None
        if dono and jogador is None:
            raise HTTPException(404, "Jogador não encontrado.")
        meu = select(PersonagemDB.id).where(PersonagemDB.jogador_id == dono)
        if dono and await db.scalar(meu):
            raise HTTPException(409, "Você já tem um personagem: edite-o ou apague o rascunho.")
        linha = PersonagemDB(
            id=f"per-{secrets.token_hex(6)}",
            jogador=jogador.nome if jogador else None,
            jogador_id=dono,
            finalizado=False,
        )
        _guardar(linha, escolhas, resultado)
        db.add(linha)
        await db.commit()
    return _salva(await _mostrar(db, acervo, fora, quem, linha), resultado)


@router.get("/{personagem_id}")
async def ler(personagem_id: str, quem: MestreOuJogador, db: Banco) -> Personagem:
    return montar_personagem(await _ficha(db, personagem_id, quem))


@router.put("/{personagem_id}")
async def salvar(
    personagem_id: str,
    corpo: PedidoPrevia,
    quem: MestreOuJogador,
    db: Banco,
    acervo: AcervoDoJogo,
    fora: Fora,
) -> FichaSalva:
    """Guarda o rascunho, mesmo incompleto, e diz o que falta ou está errado."""
    resultado = calcular(corpo.escolhas, acervo.catalogo)
    async with escrita(db):
        linha = await _ficha(db, personagem_id, quem)
        _so_rascunho(linha)
        _guardar(linha, corpo.escolhas, resultado)
        await db.commit()
    return _salva(await _mostrar(db, acervo, fora, quem, linha), resultado)


def _manter_estado(antigo: EstadoSessao, derivados: Derivados) -> EstadoSessao:
    """Ficha reaberta durante o jogo: o que aconteceu na mesa continua valendo."""
    maximos = {u.id: u.maximo for u in derivados.usos}
    # A redução do máximo continua, e os PV não passam do que sobrou.
    antigo = definir_reducao(antigo, derivados.pv_maximo, antigo.reducao_pv_maximo)
    return antigo.model_copy(
        update={
            "usos_gastos": {
                k: min(v, maximos[k]) for k, v in antigo.usos_gastos.items() if k in maximos
            },
        }
    )


@router.post("/{personagem_id}/finalizar")
async def finalizar(
    personagem_id: str, quem: MestreOuJogador, db: Banco, acervo: AcervoDoJogo, fora: Fora
) -> Personagem:
    async with escrita(db):
        linha = await _ficha(db, personagem_id, quem)
        _so_rascunho(linha)
        escolhas = EscolhasPersonagem.model_validate(linha.escolhas)
        resultado = calcular(escolhas, acervo.catalogo)
        if resultado.erros or resultado.pendencias or resultado.derivados is None:
            recusa = FichaRecusada(
                mensagem="A ficha ainda não pode ser finalizada.",
                erros=resultado.erros,
                pendencias=resultado.pendencias,
            )
            raise HTTPException(422, recusa.model_dump(mode="json"))
        sala = await sala_de_jogo(db)
        if linha.estado and sala.situacao != SituacaoSessao.PREPARACAO:
            estado = _manter_estado(EstadoSessao.model_validate(linha.estado), resultado.derivados)
        else:
            estado = estado_inicial(escolhas, resultado.derivados, resultado)
        _guardar(linha, escolhas, resultado)
        linha.estado = estado.model_dump(mode="json")
        linha.finalizado = True
        await db.commit()
    return await _mostrar(db, acervo, fora, quem, linha)


@router.post("/{personagem_id}/reabrir")
async def reabrir(personagem_id: str, quem: Mestre, db: Banco) -> Personagem:
    async with escrita(db):
        linha = await _ficha(db, personagem_id, quem)
        linha.finalizado = False
        await db.commit()
    return montar_personagem(linha)


@router.delete("/{personagem_id}", status_code=204)
async def apagar(
    personagem_id: str, quem: MestreOuJogador, db: Banco, config: Configuracao
) -> None:
    async with escrita(db):
        linha = await _ficha(db, personagem_id, quem)
        if quem.papel != Papel.MESTRE:
            _so_rascunho(linha)
        arquivo = await remover_ficha(db, linha)
        await db.commit()
    if arquivo:
        arquivos.apagar(config.data_dir / "uploads", arquivo)


@router.post("/{personagem_id}/retrato")
async def enviar_retrato(
    personagem_id: str,
    quem: MestreOuJogador,
    request: Request,
    db: Banco,
    config: Configuracao,
    arquivo: Annotated[UploadFile, File()],
    acervo: AcervoDoJogo,
    fora: Fora,
) -> Personagem:
    # A permissão vem antes de gastar tempo com a imagem, processada fora da trava.
    await _ficha(db, personagem_id, quem)
    novo = await receber_arquivo(request, arquivo)
    try:
        async with escrita(db):
            linha = await _ficha(db, personagem_id, quem)
            nome = linha.escolhas.get("nome", "").strip() or "personagem"
            imagem = ImagemDB(
                id=f"img-{secrets.token_hex(8)}",
                tipo=TipoImagem.PERSONAGEM,
                arquivo=novo,
                titulo=f"Retrato de {nome}"[:200],
                enviado_por=quem.jogador_id,
            )
            db.add(imagem)
            antigo = await remover_retrato_enviado(db, linha.retrato_imagem_id)
            linha.retrato_imagem_id = imagem.id
            await db.commit()
    except BaseException:
        arquivos.apagar(config.data_dir / "uploads", novo)
        raise
    if antigo:
        arquivos.apagar(config.data_dir / "uploads", antigo)
    return await _mostrar(db, acervo, fora, quem, linha)


@router.delete("/{personagem_id}/retrato")
async def remover_retrato(
    personagem_id: str, quem: MestreOuJogador, db: Banco, config: Configuracao
) -> Personagem:
    async with escrita(db):
        linha = await _ficha(db, personagem_id, quem)
        antigo = await remover_retrato_enviado(db, linha.retrato_imagem_id)
        linha.retrato_imagem_id = None
        await db.commit()
    if antigo:
        arquivos.apagar(config.data_dir / "uploads", antigo)
    return montar_personagem(linha)
