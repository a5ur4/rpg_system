import asyncio
import os
import subprocess
import sys
from pathlib import Path

from pydantic.alias_generators import to_camel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.session import criar_engine
from app.models import SessaoDB
from app.schemas.sessao import DadosVirtuais, SessaoMestre

BACKEND = Path(__file__).resolve().parents[1]


def alembic(url: str, *argumentos: str) -> None:
    resultado = subprocess.run(
        [sys.executable, "-m", "alembic", *argumentos],
        cwd=BACKEND,
        env=os.environ | {"DATABASE_URL": url},
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_migracoes_sobem_descem_e_batem_com_os_modelos(url_banco):
    alembic(url_banco, "upgrade", "head")
    alembic(url_banco, "check")
    alembic(url_banco, "downgrade", "base")
    alembic(url_banco, "upgrade", "head")


def test_sessao_antiga_ganha_os_padroes(url_banco):
    alembic(url_banco, "upgrade", "0001")
    asyncio.run(_inserir_sessao_antiga(url_banco))
    alembic(url_banco, "upgrade", "head")
    sessao = asyncio.run(_ler_sessao(url_banco))
    assert (sessao.situacao, sessao.modo_telao) == ("preparacao", "espera")
    assert (sessao.pistas_reveladas, sessao.npcs_revelados) == ([], [])
    assert DadosVirtuais.model_validate(sessao.dados_virtuais) == DadosVirtuais()
    assert (sessao.proximo_id, sessao.segundos, sessao.contando_desde) == (0, 0, None)
    assert (sessao.tempo_salas, sessao.historico) == ({}, [])


def test_imagem_enviada_antes_da_migracao_ganha_id_opaco(url_banco):
    alembic(url_banco, "upgrade", "0003")
    asyncio.run(_inserir_imagens(url_banco, ["monstro-cavaleiro", "img-0123456789abcdef"]))
    alembic(url_banco, "upgrade", "head")
    publicos = asyncio.run(_ids_publicos(url_banco))
    assert publicos["img-0123456789abcdef"] is None
    assert publicos["monstro-cavaleiro"].startswith("img-")


async def _inserir_imagens(url: str, ids: list[str]) -> None:
    engine = criar_engine(url)
    async with engine.begin() as conexao:
        for id_ in ids:
            await conexao.execute(
                text(
                    "INSERT INTO imagens (id, tipo, arquivo, titulo, criado_em)"
                    " VALUES (:id, 'monstro', 'a.webp', 'A', CURRENT_TIMESTAMP)"
                ),
                {"id": id_},
            )
    await engine.dispose()


async def _ids_publicos(url: str) -> dict:
    engine = criar_engine(url)
    async with engine.connect() as conexao:
        linhas = await conexao.execute(text("SELECT id, id_publico FROM imagens"))
        publicos = dict(linhas.all())
    await engine.dispose()
    return publicos


def test_estado_da_sessao_persiste(url_banco):
    alembic(url_banco, "upgrade", "head")
    mestre = SessaoMestre.model_validate(
        {
            "id": "mesa",
            "situacao": "pausada",
            "modoTelao": "mapa",
            "pistasReveladas": [{"id": "p-1", "pistaId": "terra"}],
            "npcsRevelados": [{"id": "n-1", "npcId": "coveiro"}],
            "dadosVirtuais": {"todos": True, "porJogador": {"ana": False}},
        }
    )
    campos = ["situacao", "modo_telao", "pistas_reveladas", "npcs_revelados", "dados_virtuais"]
    dados = mestre.model_dump(mode="json", by_alias=True)
    colunas = {campo: dados[to_camel(campo)] for campo in campos}
    asyncio.run(_gravar(url_banco, SessaoDB(id="mesa", **colunas)))
    lida = asyncio.run(_ler_sessao(url_banco))
    relida = SessaoMestre.model_validate(
        {"id": lida.id} | {to_camel(campo): getattr(lida, campo) for campo in campos}
    )
    assert relida == mestre


async def _inserir_sessao_antiga(url: str) -> None:
    engine = criar_engine(url)
    async with engine.begin() as conexao:
        await conexao.execute(
            text(
                "INSERT INTO sessoes (id, imagens_reveladas, iniciativa, rodada)"
                " VALUES ('mesa', '[]', '[]', 0)"
            )
        )
    await engine.dispose()


async def _gravar(url: str, objeto: SessaoDB) -> None:
    engine = criar_engine(url)
    async with async_sessionmaker(engine)() as sessao:
        sessao.add(objeto)
        await sessao.commit()
    await engine.dispose()


async def _ler_sessao(url: str) -> SessaoDB:
    engine = criar_engine(url)
    async with async_sessionmaker(engine)() as sessao:
        lida = await sessao.get_one(SessaoDB, "mesa")
    await engine.dispose()
    return lida
