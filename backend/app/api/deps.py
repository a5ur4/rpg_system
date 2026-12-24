"""Quem está pedindo e o que as rotas recebem do app."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Config
from app.db.session import obter_sessao
from app.models import AcessoDB, JogadorDB
from app.schemas.api import Identidade, Papel
from app.servicos.acervo import Acervo, carregar_acervo
from app.servicos.seguranca import hash_token

portador = HTTPBearer(auto_error=False, description="Token devolvido por `/api/acesso/*`.")
COOKIE = "cripta_{papel}"

Banco = Annotated[AsyncSession, Depends(obter_sessao)]


def obter_config_do_app(request: Request) -> Config:
    return request.app.state.config


def obter_acervo(request: Request) -> Acervo:
    if request.app.state.acervo is None:
        request.app.state.acervo = carregar_acervo(request.app.state.config.content_dir)
    return request.app.state.acervo


Configuracao = Annotated[Config, Depends(obter_config_do_app)]
AcervoDoJogo = Annotated[Acervo, Depends(obter_acervo)]


async def identificar(db: AsyncSession, token: str) -> Identidade | None:
    """Também serve ao WebSocket: o papel vem do token, nunca do que o cliente declara."""
    acesso = await db.get(AcessoDB, hash_token(token))
    if acesso is None:
        return None
    jogador = await db.get(JogadorDB, acesso.jogador_id) if acesso.jogador_id else None
    return Identidade(
        papel=acesso.papel, jogador_id=acesso.jogador_id, nome=jogador.nome if jogador else None
    )


def nao_autenticado() -> HTTPException:
    return HTTPException(401, "Entre de novo.", headers={"WWW-Authenticate": "Bearer"})


def exigir(*papeis: Papel):
    """Dependência de rota: só os `papeis` passam. Só vale o cabeçalho (nunca o cookie)."""

    async def conferir(
        db: Banco,
        credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(portador)],
    ) -> Identidade:
        quem = await identificar(db, credenciais.credentials) if credenciais else None
        if quem is None:
            raise nao_autenticado()
        if quem.papel not in papeis:
            raise HTTPException(403, "Você não tem permissão para isso.")
        return quem

    return Depends(conferir)


Mestre = Annotated[Identidade, exigir(Papel.MESTRE)]
MestreOuJogador = Annotated[Identidade, exigir(Papel.MESTRE, Papel.JOGADOR)]
Qualquer = Annotated[Identidade, exigir(*Papel)]


async def quem_abre_arquivo(
    request: Request,
    db: Banco,
    credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(portador)],
) -> list[Identidade]:
    """Para `<img src>`, que não manda cabeçalho: aceita também os cookies do login."""
    if credenciais:
        tokens = [credenciais.credentials]
    else:
        tokens = [t for p in Papel if (t := request.cookies.get(COOKIE.format(papel=p.value)))]
    identidades = [quem for token in tokens if (quem := await identificar(db, token))]
    if not identidades:
        raise nao_autenticado()
    return identidades
