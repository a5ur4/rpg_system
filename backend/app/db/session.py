"""Engine e sessão assíncronos."""

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine


def criar_engine(url: str, chaves_estrangeiras: bool = True) -> AsyncEngine:
    """`chaves_estrangeiras=False` é só para as migrações (ver `alembic/env.py`)."""
    partes = make_url(url)
    sqlite = partes.get_backend_name() == "sqlite"
    if sqlite and partes.database and partes.database != ":memory:":
        Path(partes.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(url)
    if sqlite and chaves_estrangeiras:
        # O SQLite só aplica chaves estrangeiras se a conexão pedir.
        @event.listens_for(engine.sync_engine, "connect")
        def _ligar_chaves(conexao, _registro) -> None:
            cursor = conexao.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


async def obter_sessao(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessoes() as sessao:
        yield sessao
