"""Quem está pedindo e o que as rotas recebem do app."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.portao import de_fora
from app.config import Config
from app.db.session import obter_sessao
from app.models import AcessoDB, JogadorDB
from app.schemas.api import Identidade, Papel
from app.servicos.acervo import Acervo, acervo_do_app
from app.servicos.seguranca import corte_das_sessoes, hash_token, hash_token_do_mestre

portador = HTTPBearer(auto_error=False, description="Token devolvido por `/api/acesso/*`.")
COOKIE = "cripta_{papel}"

# `scope="function"`: a sessão fecha quando a rota retorna, ANTES do envio da resposta. No
# padrão do FastAPI ela ficaria aberta até o fim do envio, e downloads parados esgotariam o pool.
Banco = Annotated[AsyncSession, Depends(obter_sessao, scope="function")]


def obter_config_do_app(request: Request) -> Config:
    return request.app.state.config


def obter_acervo(request: Request) -> Acervo:
    return acervo_do_app(request.app)


Configuracao = Annotated[Config, Depends(obter_config_do_app)]
AcervoDoJogo = Annotated[Acervo, Depends(obter_acervo)]


async def buscar_acesso(db: AsyncSession, token: str, senha_mestre: str) -> AcessoDB | None:
    """A sessão deste token, se ainda vale."""
    acesso = await db.get(AcessoDB, hash_token(token))
    # A do mestre é guardada sob a senha; uma sem ela (de versão anterior) não vale.
    if acesso is None or acesso.papel == Papel.MESTRE:
        acesso = await db.get(AcessoDB, hash_token_do_mestre(token, senha_mestre))
    if acesso is None or acesso.criado_em <= corte_das_sessoes():
        return None
    return acesso


async def identificar(db: AsyncSession, acesso: AcessoDB) -> Identidade:
    """Também serve ao WebSocket: o papel vem do token, nunca do que o cliente declara."""
    jogador = await db.get(JogadorDB, acesso.jogador_id) if acesso.jogador_id else None
    return Identidade(
        papel=Papel(acesso.papel),
        jogador_id=acesso.jogador_id,
        nome=jogador.nome if jogador else None,
    )


def nao_autenticado() -> HTTPException:
    return HTTPException(401, "Entre de novo.", headers={"WWW-Authenticate": "Bearer"})


def exigir(*papeis: Papel):
    """Dependência de rota: só os `papeis` passam. Só vale o cabeçalho (nunca o cookie)."""

    async def conferir(
        request: Request,
        db: Banco,
        credenciais: Annotated[HTTPAuthorizationCredentials | None, Depends(portador)],
    ) -> Identidade:
        acesso = credenciais and await buscar_acesso(
            db, credenciais.credentials, request.app.state.senha_mestre
        )
        if not acesso:
            raise nao_autenticado()
        quem = await identificar(db, acesso)
        # Pelo link externo, token de mestre ou de telão não vale.
        if quem.papel not in papeis or (de_fora(request) and quem.papel != Papel.JOGADOR):
            raise HTTPException(403, "Você não tem permissão para isso.")
        return quem

    return Depends(conferir)


Mestre = Annotated[Identidade, exigir(Papel.MESTRE)]
MestreOuJogador = Annotated[Identidade, exigir(Papel.MESTRE, Papel.JOGADOR)]
MestreOuTelao = Annotated[Identidade, exigir(Papel.MESTRE, Papel.TELAO)]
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
    senha = request.app.state.senha_mestre
    identidades = [
        await identificar(db, acesso)
        for token in tokens
        if (acesso := await buscar_acesso(db, token, senha))
    ]
    if de_fora(request):
        identidades = [quem for quem in identidades if quem.papel == Papel.JOGADOR]
    if not identidades:
        raise nao_autenticado()
    return identidades
