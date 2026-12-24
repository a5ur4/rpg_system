import asyncio
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

# O servidor de teste (`mesa`) e o conteúdo próprio dos testes de API.
pytest_plugins = ["mesa"]

# Vazio: SQLite temporário. Com um servidor PostgreSQL, os testes criam (e apagam) bancos
# próprios nele, sem mexer no banco da URL.
SERVIDOR = os.environ.get("TEST_DATABASE_URL")

# Antes de qualquer import de `app`: os testes não tocam no banco de `data/`.
os.environ["DATABASE_URL"] = SERVIDOR or f"sqlite+aiosqlite:///{Path(tempfile.mkdtemp())}/teste.db"
# Nem nas imagens, nem no `.env` (senão o app de `app.main` geraria uma senha nele).
os.environ["DATA_DIR"] = tempfile.mkdtemp()
os.environ["SENHA_MESTRE"] = "senha-de-teste"


async def _no_servidor(comando: str) -> None:
    engine = create_async_engine(SERVIDOR, isolation_level="AUTOCOMMIT")
    async with engine.connect() as conexao:
        await conexao.execute(text(comando))
    await engine.dispose()


@pytest.fixture
def url_banco(tmp_path):
    """URL de um banco vazio, só deste teste."""
    if not SERVIDOR:
        yield f"sqlite+aiosqlite:///{tmp_path / 'novo' / 'banco.db'}"
        return
    nome = f"teste_{uuid.uuid4().hex}"
    asyncio.run(_no_servidor(f"CREATE DATABASE {nome}"))
    yield make_url(SERVIDOR).set(database=nome).render_as_string(hide_password=False)
    asyncio.run(_no_servidor(f"DROP DATABASE {nome} WITH (FORCE)"))
