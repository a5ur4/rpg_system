"""Nomes gravados antes de os invisíveis saírem na entrada (`app.servicos.nomes`)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import criar_app
from app.models import JogadorDB, PersonagemDB
from fichas import FICHAS
from mesa import Mesa

# Como o app anterior gravava: o nome e a chave com o caractere invisível.
CORACAO = "Bia \u2764\ufe0f"


def envelhecer(mesa, *nomes: tuple[str, str]) -> None:
    """Troca o nome de jogadores já criados pelo que o app anterior teria gravado."""

    async def gravar():
        async with mesa.app.state.sessoes() as db:
            for ordem, (atual, antigo) in enumerate(nomes):
                jogador = await db.scalar(select(JogadorDB).where(JogadorDB.nome == atual))
                jogador.nome, jogador.nome_chave = antigo, antigo.casefold()
                jogador.criado_em = datetime.now(UTC) - timedelta(days=1, minutes=-ordem)
                ficha = await db.scalar(
                    select(PersonagemDB).where(PersonagemDB.jogador_id == jogador.id)
                )
                if ficha:
                    ficha.jogador = antigo
            await db.commit()

    mesa.cliente.portal.call(gravar)


def com_ficha(mesa, nome: str) -> str:
    token = mesa.jogador(nome)
    corpo = {"escolhas": FICHAS["barbaro"]}
    return mesa.ok("POST", "/api/personagens", token, json=corpo)["personagem"]["id"]


def ficha_de_quem_entra(mesa, nome: str) -> str | None:
    meu = mesa.ok("GET", "/api/sessao", mesa.jogador(nome))["personagem"]
    return meu and meu["id"]


def nomes(mesa) -> list[str]:
    jogadores = mesa.ok("GET", "/api/mestre/jogadores", mesa.mestre())
    return sorted(j["nome"] for j in jogadores)


@pytest.fixture
def subir(configuracao):
    """Cada chamada é um início do servidor sobre o mesmo banco."""

    class Servidor:
        def __enter__(self) -> Mesa:
            self.cliente = TestClient(criar_app(configuracao))
            return Mesa(self.cliente.__enter__(), configuracao)

        def __exit__(self, *erro):
            self.cliente.__exit__(*erro)

    return Servidor


def test_jogador_antigo_continua_com_a_ficha(subir):
    with subir() as mesa:
        ficha = com_ficha(mesa, "Bia")
        envelhecer(mesa, ("Bia", CORACAO))
    with subir() as mesa:
        assert ficha_de_quem_entra(mesa, CORACAO) == ficha
        # O desenho do emoji fica no nome; só a chave deixa de tê-lo.
        assert nomes(mesa) == [CORACAO]
        lida = mesa.ok("GET", f"/api/personagens/{ficha}", mesa.mestre())
        assert lida["jogador"] == CORACAO


def test_nomes_que_ficam_iguais_o_de_quem_tem_ficha_fica_com_o_nome(subir):
    with subir() as mesa:
        mesa.jogador("Ana")
        ficha = com_ficha(mesa, "Ana B")
        mesa.jogador("Ana C")
        envelhecer(mesa, ("Ana", "Ana"), ("Ana B", "Ana\u200b"), ("Ana C", "A\u00adna"))
    with subir() as mesa:
        assert nomes(mesa) == ["Ana", "Ana (2)", "Ana (3)"]
        assert ficha_de_quem_entra(mesa, "Ana") == ficha
        assert ficha_de_quem_entra(mesa, "Ana (2)") is None
    # Um segundo início não mexe em mais nada.
    with subir() as mesa:
        assert nomes(mesa) == ["Ana", "Ana (2)", "Ana (3)"]


def test_nome_so_de_invisiveis_vira_um_nome_visivel(subir):
    with subir() as mesa:
        mesa.jogador("Cai")
        envelhecer(mesa, ("Cai", "\u200b"))
    with subir() as mesa:
        assert nomes(mesa) == ["Jogador"]


def test_backup_com_nome_antigo_volta_limpo(mesa):
    ficha = com_ficha(mesa, "Bia")
    envelhecer(mesa, ("Bia", CORACAO))
    mestre = mesa.mestre()
    copia = mesa.pedir("GET", "/api/mestre/backup", mestre).content
    cabecalhos = {"content-type": "application/zip"}
    resposta = mesa.pedir("POST", "/api/mestre/backup", mestre, content=copia, headers=cabecalhos)

    assert resposta.status_code == 200, resposta.text
    assert ficha_de_quem_entra(mesa, CORACAO) == ficha
