"""Entrada do mestre, dos jogadores e do telão."""

import asyncio
import hmac
import secrets
from collections.abc import Sequence
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import COOKIE, Banco, Qualquer, buscar_acesso, portador
from app.api.portao import DeFora, Fora
from app.db.escrita import escrita
from app.models import AcessoDB, JogadorDB
from app.schemas.api import (
    Acesso,
    EntradaJogador,
    EntradaMestre,
    EntradaTelao,
    Identidade,
    Papel,
    chave_do_nome,
)
from app.servicos import externo
from app.servicos.seguranca import (
    VALIDADE_DA_SESSAO,
    conferir_segredo,
    hash_segredo,
    hash_token,
    hash_token_do_mestre,
    novo_token,
)
from app.servicos.visao import sala_de_jogo

router = APIRouter(prefix="/api/acesso", tags=["acesso"])

MAXIMO_DE_JOGADORES = 12
# Por fora, cada login certo abre um acesso novo: de um mesmo jogador ficam os mais novos.
MAXIMO_DE_ACESSOS_DE_FORA = 3
VALIDADE_COOKIE = int(VALIDADE_DA_SESSAO.total_seconds())
UM_DIA = 24 * 3600
ARQUIVOS = "/api/imagens"


def _limitar(request: Request, chave: str, maximo: int = 5, janela: float | None = None) -> None:
    if espera := request.app.state.limitador.tentar(chave, maximo, janela):
        mensagem = "Muitas tentativas erradas. Espere alguns minutos."
        if chave.startswith("fora-nome:"):
            # O nome fica trancado um dia inteiro: quem libera antes é o mestre.
            horas = ceil(espera / 3600)
            mensagem = (
                "Muitos PINs errados com este nome: ele fica trancado pelo link por até "
                f"{horas} h. "
                "Peça ao mestre para redefinir o seu PIN no painel, que libera na hora."
            )
        raise HTTPException(429, mensagem, headers={"Retry-After": str(int(espera) + 1)})


def _regras_de_fora(fora: DeFora) -> list[tuple[str, int, float | None]]:
    """Primeiro a pessoa, depois o total: quem estoura o próprio limite para de contar no
    de todos."""
    return [(f"fora:{fora.ip}", 10, None), ("fora", 60, None)]


def _contar(request: Request, regras: Sequence[tuple[str, int, float | None]]) -> list[str]:
    """Conta a tentativa em cada regra; a primeira estourada recusa. Devolve as chaves."""
    for chave, maximo, janela in regras:
        _limitar(request, chave, maximo, janela)
    return [chave for chave, _, _ in regras]


def _acertou(request: Request, chaves: list[str]) -> None:
    for chave in chaves:
        request.app.state.limitador.acertou(chave)


def _ip(request: Request) -> str:
    return request.client.host if request.client else "?"


async def _abrir(
    db: AsyncSession,
    resposta: Response,
    quem: Identidade,
    seguro: bool = False,
    senha_mestre: str = "",
) -> Acesso:
    token = novo_token()
    if quem.papel == Papel.MESTRE:
        chave = hash_token_do_mestre(token, senha_mestre)
    else:
        chave = hash_token(token)
    db.add(AcessoDB(token_hash=chave, papel=quem.papel, jogador_id=quem.jogador_id))
    await db.commit()
    resposta.set_cookie(
        COOKIE.format(papel=quem.papel.value),
        token,
        max_age=VALIDADE_COOKIE,
        path=ARQUIVOS,
        httponly=True,
        samesite="lax",
        # Pelo link externo tudo é HTTPS; no Wi-Fi, o navegador recusaria o cookie.
        secure=seguro,
    )
    return Acesso(**quem.model_dump(), token=token)


@router.post("/mestre")
async def entrar_mestre(
    corpo: EntradaMestre, request: Request, resposta: Response, db: Banco
) -> Acesso:
    chave = f"mestre:{_ip(request)}"
    _limitar(request, chave)
    senha = request.app.state.senha_mestre
    if not hmac.compare_digest(corpo.senha.encode(), senha.encode()):
        raise HTTPException(401, "Senha errada.")
    request.app.state.limitador.acertou(chave)
    async with escrita(db):
        quem = Identidade(papel=Papel.MESTRE)
        return await _abrir(db, resposta, quem, senha_mestre=senha)


@router.post("/jogador")
async def entrar_jogador(
    corpo: EntradaJogador, request: Request, resposta: Response, db: Banco, fora: Fora
) -> Acesso:
    """Nome novo cria o jogador; nome que já existe precisa do mesmo PIN.

    Por fora os limites são outros e têm chaves próprias: erro de PIN pela internet não
    tranca a conta de ninguém no Wi-Fi.
    """
    nome = corpo.nome
    chave_nome = chave_do_nome(nome)
    data_dir = request.app.state.config.data_dir

    def recusar(status: int, mensagem: str, motivo: str) -> HTTPException:
        if fora:
            externo.registrar(data_dir, resultado="recusado", motivo=motivo, ip=fora.ip, nome=nome)
        return HTTPException(status, mensagem)

    chaves = _contar(
        request, _regras_de_fora(fora) if fora else [(f"sala:{_ip(request)}", 10, None)]
    )
    sala = await sala_de_jogo(db)
    if corpo.codigo.strip().upper() != sala.codigo:
        raise recusar(401, "Código da sala errado.", "codigo")
    _acertou(request, chaves)

    if fora:
        regras = _regras_de_fora(fora) + [
            (f"fora-pin:{fora.ip}:{chave_nome}", 5, None),
            # Muita gente tentando o mesmo nome: 10 mil PINs não cabem em uma semana.
            (f"fora-nome:{chave_nome}", 30, UM_DIA),
        ]
    else:
        regras = [(f"pin:{chave_nome}", 5, None)]
    chaves = _contar(request, regras)
    # Do nome até o token sem interrupção: a mesa não passa do limite, e um jogador
    # removido (ou com PIN trocado) no meio do caminho não fica conectado.
    async with escrita(db):
        jogador = await db.scalar(select(JogadorDB).where(JogadorDB.nome_chave == chave_nome))
        novo = jogador is None
        if jogador:
            if not await asyncio.to_thread(conferir_segredo, corpo.pin, jogador.pin_hash):
                raise recusar(401, "Já há um jogador com esse nome e o PIN não confere.", "pin")
        else:
            na_mesa = select(func.count()).select_from(JogadorDB)
            if (await db.execute(na_mesa)).scalar_one() >= MAXIMO_DE_JOGADORES:
                raise recusar(409, "A mesa está cheia.", "mesa-cheia")
            if fora:
                convite = externo.ler_convite(data_dir)
                de_fora = select(func.count()).where(
                    JogadorDB.id.in_(externo.criados_por_fora(data_dir))
                )
                vagas = convite.vagas if convite else 0
                if (await db.execute(de_fora)).scalar_one() >= vagas:
                    raise recusar(409, "As vagas pelo link acabaram. Fale com o mestre.", "vagas")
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
        _acertou(request, chaves)
        if fora:
            # Ainda com a trava: a próxima criação já conta esta.
            externo.registrar(
                data_dir,
                resultado="novo" if novo else "entrou",
                ip=fora.ip,
                jogadorId=jogador.id,
                nome=jogador.nome,
            )
        quem = Identidade(papel=Papel.JOGADOR, jogador_id=jogador.id, nome=jogador.nome)
        acesso = await _abrir(db, resposta, quem, seguro=fora is not None)
        if fora:
            await _aposentar_de_fora(request, db, jogador.id, acesso.token)
        return acesso


async def _aposentar_de_fora(
    request: Request, db: AsyncSession, jogador_id: str, token: str
) -> None:
    """Login certo repetido por fora não acumula acessos. Os do Wi-Fi não entram na conta."""
    abertos = request.app.state.acessos_de_fora.setdefault(jogador_id, [])
    abertos.append(hash_token(token))
    if antigos := abertos[:-MAXIMO_DE_ACESSOS_DE_FORA]:
        del abertos[:-MAXIMO_DE_ACESSOS_DE_FORA]
        await db.execute(delete(AcessoDB).where(AcessoDB.token_hash.in_(antigos)))
        await db.commit()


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
    request: Request,
    db: Banco,
    resposta: Response,
    credenciais: Annotated[HTTPAuthorizationCredentials, Depends(portador)],
) -> None:
    async with escrita(db):
        senha = request.app.state.senha_mestre
        acesso = await buscar_acesso(db, credenciais.credentials, senha)
        if acesso:
            await db.delete(acesso)
            await db.commit()
    resposta.delete_cookie(COOKIE.format(papel=quem.papel.value), path=ARQUIVOS)
