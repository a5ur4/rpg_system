"""As datas voltam do banco com fuso (UTC), como os contratos exigem."""

import asyncio
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import StatementError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.db.session import criar_engine
from app.models import EventoDB, ImagemDB, PersonagemDB, SessaoDB
from app.schemas.sessao import RegistroEvento

# 20h no Brasil = 23h UTC
NOITE = datetime(2026, 12, 23, 20, 0, tzinfo=timezone(timedelta(hours=-3)))


async def _ida_e_volta(url: str, *linhas: Base) -> list[Base]:
    """Grava em uma sessão e relê em outra."""
    engine = criar_engine(url)
    try:
        async with engine.begin() as conexao:
            await conexao.run_sync(Base.metadata.create_all)
        async with AsyncSession(engine, expire_on_commit=False) as sessao:
            sessao.add(SessaoDB(id="mesa"))
            await sessao.flush()
            sessao.add_all(linhas)
            await sessao.commit()
            chaves = [(type(linha), linha.id) for linha in linhas]
        async with AsyncSession(engine) as sessao:
            return [await sessao.get(tipo, chave) for tipo, chave in chaves]
    finally:
        await engine.dispose()


def _url(pasta) -> str:
    return f"sqlite+aiosqlite:///{pasta / 'datas.db'}"


def test_datas_voltam_em_utc_e_o_contrato_aceita(tmp_path):
    imagem, personagem, evento = asyncio.run(
        _ida_e_volta(
            _url(tmp_path),
            ImagemDB(id="mapa", tipo="mapa", arquivo="m.png", titulo="Mapa", criado_em=NOITE),
            PersonagemDB(id="p1", escolhas={}, atualizado_em=NOITE),
            EventoDB(sessao_id="mesa", tipo="texto", visibilidade="mestre", dados={}),
        )
    )
    for data in (imagem.criado_em, personagem.atualizado_em, evento.criado_em):
        assert data.utcoffset() == timedelta(0)
    assert imagem.criado_em == personagem.atualizado_em == NOITE
    assert imagem.criado_em.hour == 23
    assert abs(datetime.now(UTC) - evento.criado_em) < timedelta(minutes=1)
    RegistroEvento(id="e1", texto="Porta aberta.", criado_em=evento.criado_em)


def test_data_sem_fuso_nao_e_gravada(tmp_path):
    imagem = ImagemDB(
        id="mapa", tipo="mapa", arquivo="m.png", titulo="Mapa", criado_em=datetime(2026, 1, 1)
    )
    with pytest.raises(StatementError, match="sem fuso"):
        asyncio.run(_ida_e_volta(_url(tmp_path), imagem))
