"""Entrada do mestre, dos jogadores e do telão."""

import asyncio
import hmac
import secrets
import unicodedata
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import COOKIE, Banco, Qualquer, portador
from app.db.escrita import escrita
from app.models import AcessoDB, JogadorDB
from app.schemas.api import (
    Acesso,
    EntradaJogador,
    EntradaMestre,
    EntradaTelao,
    Identidade,
    Papel,
)
from app.servicos.seguranca import conferir_segredo, hash_segredo, hash_token, novo_token
from app.servicos.visao import sala_de_jogo

router = APIRouter(prefix="/api/acesso", tags=["acesso"])

MAXIMO_DE_JOGADORES = 12
VALIDADE_COOKIE = 7 * 24 * 3600
ARQUIVOS = "/api/imagens"


def _limitar(request: Request, chave: str, maximo: int = 5) -> None:
    if espera := request.app.state.limitador.tentar(chave, maximo):
        raise HTTPException(
            429,
            "Muitas tentativas erradas. Espere alguns minutos.",
            headers={"Retry-After": str(int(espera) + 1)},
        )


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


async def _abrir(db: AsyncSession, resposta: Response, quem: Identidade) -> Acesso:
    token = novo_token()
    db.add(AcessoDB(token_hash=hash_token(token), papel=quem.papel, jogador_id=quem.jogador_id))
    await db.commit()
    resposta.set_cookie(
        COOKIE.format(papel=quem.papel.value),
        token,
        max_age=VALIDADE_COOKIE,
        path=ARQUIVOS,
        httponly=True,
        samesite="lax",
    )
    return Acesso(**quem.model_dump(), token=token)


@router.post("/mestre")
async def entrar_mestre(
    corpo: EntradaMestre, request: Request, resposta: Response, db: Banco
) -> Acesso:
    chave = f"mestre:{_ip(request)}"
    _limitar(request, chave)
    if not hmac.compare_digest(corpo.senha.encode(), request.app.state.senha_mestre.encode()):
        raise HTTPException(401, "Senha errada.")
    request.app.state.limitador.acertou(chave)
    async with escrita(db):
        return await _abrir(db, resposta, Identidade(papel=Papel.MESTRE))


@router.post("/jogador")
async def entrar_jogador(
    corpo: EntradaJogador, request: Request, resposta: Response, db: Banco
) -> Acesso:
    """Nome novo cria o jogador; nome que já existe precisa do mesmo PIN."""
    limitador = request.app.state.limitador
    chave_sala = f"sala:{_ip(request)}"
    _limitar(request, chave_sala, 10)
    sala = await sala_de_jogo(db)
    if corpo.codigo.strip().upper() != sala.codigo:
        raise HTTPException(401, "Código da sala errado.")
    limitador.acertou(chave_sala)

    nome = " ".join(unicodedata.normalize("NFC", corpo.nome).split())
    chave_nome = nome.casefold()
    chave_pin = f"pin:{chave_nome}"
    _limitar(request, chave_pin)
    # Do nome até o token sem interrupção: a mesa não passa do limite, e um jogador
    # removido (ou com PIN trocado) no meio do caminho não fica conectado.
    async with escrita(db):
        jogador = await db.scalar(select(JogadorDB).where(JogadorDB.nome_chave == chave_nome))
        if jogador:
            if not await asyncio.to_thread(conferir_segredo, corpo.pin, jogador.pin_hash):
                raise HTTPException(401, "Já há um jogador com esse nome e o PIN não confere.")
        else:
            if await db.scalar(select(func.count()).select_from(JogadorDB)) >= MAXIMO_DE_JOGADORES:
                raise HTTPException(409, "A mesa está cheia.")
            jogador = JogadorDB(
                id=f"jog-{secrets.token_hex(6)}",
                nome=nome,
                nome_chave=chave_nome,
                pin_hash=await asyncio.to_thread(hash_segredo, corpo.pin),
            )
            db.add(jogador)
            try:
                await db.commit()
            except IntegrityError as erro:
                raise HTTPException(409, "Esse nome acabou de entrar. Tente de novo.") from erro
        limitador.acertou(chave_pin)
        quem = Identidade(papel=Papel.JOGADOR, jogador_id=jogador.id, nome=jogador.nome)
        return await _abrir(db, resposta, quem)


@router.post("/telao")
async def entrar_telao(
    corpo: EntradaTelao, request: Request, resposta: Response, db: Banco
) -> Acesso:
    chave = f"telao:{_ip(request)}"
    _limitar(request, chave)
    async with escrita(db):
        sala = await sala_de_jogo(db)
        if not hmac.compare_digest(hash_token(corpo.chave), sala.chave_telao_hash or ""):
            raise HTTPException(401, "Este link do telão não vale mais. Peça um novo ao mestre.")
        request.app.state.limitador.acertou(chave)
        return await _abrir(db, resposta, Identidade(papel=Papel.TELAO))


@router.get("")
async def quem_sou(quem: Qualquer) -> Identidade:
    return quem


@router.delete("", status_code=204)
async def sair(
    quem: Qualquer,
    db: Banco,
    resposta: Response,
    credenciais: Annotated[HTTPAuthorizationCredentials, Depends(portador)],
) -> None:
    async with escrita(db):
        acesso = await db.get(AcessoDB, hash_token(credenciais.credentials))
        if acesso:
            await db.delete(acesso)
            await db.commit()
    resposta.delete_cookie(COOKIE.format(papel=quem.papel.value), path=ARQUIVOS)
