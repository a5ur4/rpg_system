"""Engine e sessão assíncronos."""

from collections.abc import AsyncIterator
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import obter_config


def criar_engine(url: str) -> AsyncEngine:
    partes = make_url(url)
    sqlite = partes.get_backend_name() == "sqlite"
    if sqlite and partes.database and partes.database != ":memory:":
        Path(partes.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(url)
    if sqlite:
        # O SQLite só aplica chaves estrangeiras se a conexão pedir.
        @event.listens_for(engine.sync_engine, "connect")
        def _ligar_chaves(conexao, _registro) -> None:
            cursor = conexao.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = criar_engine(obter_config().database_url)
Sessao = async_sessionmaker(engine, expire_on_commit=False)


async def obter_sessao() -> AsyncIterator[AsyncSession]:
    async with Sessao() as sessao:
        yield sessao
