"""Ambiente do Alembic. A URL do banco vem de `DATABASE_URL` (ver `app.config`)."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection

import app.models  # noqa: F401  (registra as tabelas)
from app.config import obter_config
from app.db.base import Base
from app.db.session import criar_engine
from app.db.tipos import DataHoraUTC

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def escrever_tipo(categoria: str, objeto: object, _contexto) -> str | bool:
    """Nas migrações geradas, `DataHoraUTC` sai como o tipo do banco, sem importar `app`."""
    if categoria == "type" and isinstance(objeto, DataHoraUTC):
        return "sa.DateTime(timezone=True)"
    return False


# render_as_batch: o SQLite não altera tabelas no lugar.
OPCOES = {
    "target_metadata": Base.metadata,
    "render_as_batch": True,
    "render_item": escrever_tipo,
}


def run_migrations_offline() -> None:
    context.configure(url=obter_config().database_url, literal_binds=True, **OPCOES)
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, **OPCOES)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    # O SQLite altera uma tabela recriando-a, e apagar a antiga com as chaves estrangeiras
    # ligadas apaga em cascata as linhas das outras tabelas (eventos, associações).
    engine = criar_engine(obter_config().database_url, chaves_estrangeiras=False)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_async_migrations())
