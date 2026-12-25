import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic.alias_generators import to_camel
from sqlalchemy import column, inspect, select, table, text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.base import Base
from app.db.session import criar_engine
from app.models import SessaoDB, agora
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


# Pelo menos uma linha em cada tabela do banco, na ordem das chaves estrangeiras. Numa
# revisão antiga valem só as tabelas e as colunas que ela já tinha.
MOMENTO = agora()
LINHAS = {
    "imagens": [
        {"id": "monstro-cavaleiro", "tipo": "monstro", "arquivo": "a.webp", "titulo": "Vulto"},
        {"id": "img-0123456789abcdef", "tipo": "mapa", "arquivo": "b.webp", "titulo": "Mapa"},
    ],
    "jogadores": [{"id": "jog-1", "nome": "Ana", "nome_chave": "ana", "pin_hash": "hash"}],
    "acessos": [{"token_hash": "t" * 64, "papel": "jogador", "jogador_id": "jog-1"}],
    "personagens": [
        {
            "id": "pc-1",
            "jogador": "Ana",
            "jogador_id": "jog-1",
            "retrato_imagem_id": "img-0123456789abcdef",
            "finalizado": True,
            "escolhas": {"nome": "Thalia"},
            "derivados": {"ca": 15},
            "estado": {"pvAtual": 7},
        }
    ],
    "sessoes": [
        {
            "id": "mesa",
            "codigo": "ABC234",
            "chave_telao_hash": "c" * 64,
            "situacao": "pausada",
            "sala_atual_id": "sala",
            "modo_telao": "mapa",
            "imagem_telao_id": "img-0123456789abcdef",
            "imagens_reveladas": ["monstro-cavaleiro"],
            "pistas_reveladas": [{"id": "p-1", "pistaId": "terra"}],
            "npcs_revelados": [{"id": "n-2", "npcId": "coveiro"}],
            "dados_virtuais": {"todos": True, "porJogador": {}},
            "iniciativa": [{"id": "c-3"}],
            "rodada": 2,
            "turno_combatente_id": "c-3",
            "proximo_id": 4,
            "segundos": 90.5,
            "contando_desde": MOMENTO,
            "tempo_salas": {"sala": 90.5},
            "historico": [{"id": "d-4"}],
        }
    ],
    "eventos": [
        {"sessao_id": "mesa", "tipo": tipo, "visibilidade": "publico", "dados": {"n": n}}
        for n, tipo in enumerate(["registro", "registro", "rolagem"])
    ],
    "criaturas": [{"tipo": "monstro", "id": "vulto", "dados": {"nome": "Vulto"}}],
    "associacoes_imagem": [
        {"alvo_tipo": "monstro", "alvo_id": "vulto", "imagem_id": "monstro-cavaleiro"}
    ],
}
REVISOES_ANTIGAS = ["0001", "0002", "0003", "0004"]


def _colunas(conexao) -> dict[str, list[str]]:
    inspetor = inspect(conexao)
    return {
        t: [c["name"] for c in inspetor.get_columns(t)]
        for t in inspetor.get_table_names()
        if t != "alembic_version"
    }


def _tabela(nome: str, colunas: list[str]):
    """A tabela só com essas colunas, com os tipos dos modelos."""
    tipos = Base.metadata.tables[nome].columns
    return table(nome, *(column(c, tipos[c].type) for c in colunas))


async def _popular(url: str) -> None:
    engine = criar_engine(url)
    async with engine.begin() as conexao:
        existentes = await conexao.run_sync(_colunas)
        assert set(existentes) <= set(LINHAS), "tabela nova: acrescente uma linha em LINHAS"
        for nome, linhas in LINHAS.items():
            if nome not in existentes:
                continue
            datas = [c for c in ("criado_em", "atualizado_em") if c in existentes[nome]]
            linhas = [linha | dict.fromkeys(datas, MOMENTO) for linha in linhas]
            colunas = [c for c in existentes[nome] if c in linhas[0]]
            await conexao.execute(
                _tabela(nome, colunas).insert(), [{c: li[c] for c in colunas} for li in linhas]
            )
    await engine.dispose()


async def _retrato(url: str) -> dict[str, list[dict]]:
    """Todas as linhas de cada tabela."""
    engine = criar_engine(url)
    async with engine.connect() as conexao:
        dados = {}
        for nome, colunas in (await conexao.run_sync(_colunas)).items():
            linhas = (await conexao.execute(select(_tabela(nome, colunas)))).mappings()
            dados[nome] = sorted((dict(li) for li in linhas), key=repr)
    await engine.dispose()
    return dados


def _como(dados: dict, modelo: dict) -> dict:
    """`dados` só com as tabelas e as colunas que `modelo` tem (as vazias não dizem quais)."""
    return {
        t: sorted(({c: v for c, v in li.items() if c in modelo[t][0]} for li in linhas), key=repr)
        for t, linhas in dados.items()
        if modelo.get(t)
    }


@pytest.mark.parametrize("partida", REVISOES_ANTIGAS)
def test_atualizar_um_banco_populado_nao_perde_nada(url_banco, partida):
    alembic(url_banco, "upgrade", partida)
    asyncio.run(_popular(url_banco))
    antes = asyncio.run(_retrato(url_banco))
    cheias = {t: linhas for t, linhas in antes.items() if linhas}

    alembic(url_banco, "upgrade", "head")
    depois = _como(asyncio.run(_retrato(url_banco)), cheias)
    for nome, linhas in cheias.items():
        assert depois[nome] == linhas, nome

    alembic(url_banco, "downgrade", partida)
    voltou = asyncio.run(_retrato(url_banco))
    for nome, linhas in cheias.items():
        assert voltou[nome] == linhas, nome


@pytest.mark.parametrize("destino", REVISOES_ANTIGAS)
def test_voltar_um_banco_populado_guarda_o_que_a_versao_antiga_tem(url_banco, destino):
    alembic(url_banco, "upgrade", "head")
    asyncio.run(_popular(url_banco))
    antes = asyncio.run(_retrato(url_banco))

    alembic(url_banco, "downgrade", destino)
    depois = asyncio.run(_retrato(url_banco))
    for nome, linhas in _como(antes, depois).items():
        assert depois[nome] == linhas, nome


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
