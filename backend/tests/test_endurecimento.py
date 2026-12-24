"""Muitas gravações de uma vez não esgotam as conexões, e coluna com o tipo errado não trava."""

import asyncio
import json

import httpx2
import pytest
import test_mesa_robusta as robusta
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.session import criar_engine
from app.models import PersonagemDB, SessaoDB
from app.servicos.conferencia import MENSAGEM
from app.servicos.visao import ID_SESSAO
from fichas import FICHAS

cena, servidor = robusta.cena, robusta.servidor
entrar, no_banco, pedir = robusta.entrar, robusta.no_banco, robusta.pedir


def _ao_mesmo_tempo(cena, pedidos: list[tuple[str, str, str, dict]]) -> list[httpx2.Response]:
    """`(método, caminho, token, corpo)`, todos de uma vez, contra o servidor de verdade."""

    async def mandar():
        limites = httpx2.Limits(max_connections=len(pedidos))
        async with httpx2.AsyncClient(
            base_url=cena.servidor.base, timeout=60, limits=limites
        ) as cliente:
            return await asyncio.gather(
                *(
                    cliente.request(
                        metodo,
                        caminho,
                        # À mão: o surrogate solto só passa escapado.
                        content=json.dumps(corpo),
                        headers={
                            "authorization": f"Bearer {token}",
                            "content-type": "application/json",
                        },
                    )
                    for metodo, caminho, token, corpo in pedidos
                )
            )

    return asyncio.run(mandar())


def _salvar(cena, nome_jogador: str, nome: str) -> tuple[str, str, str, dict]:
    ficha = cena.fichas[nome_jogador]
    escolhas = {"escolhas": FICHAS["barbaro"] | {"nome": nome}}
    return "PUT", f"/api/personagens/{ficha}", cena.tokens[nome_jogador], escolhas


def _reabrir(cena, nome_jogador: str) -> None:
    url = f"/api/personagens/{cena.fichas[nome_jogador]}/reabrir"
    cena.servidor.pedir("POST", url, cena.mestre_token)


def test_muitas_gravacoes_recusadas_nao_esgotam_as_conexoes(cena):
    _reabrir(cena, "Ana")
    respostas = _ao_mesmo_tempo(cena, [_salvar(cena, "Ana", "\ud800")] * 60)
    assert [(r.status_code, r.json()) for r in respostas] == [(422, {"detail": MENSAGEM})] * 60


def test_muitas_gravacoes_com_estado_ja_ilegivel_nao_dao_erro(cena, url_banco):
    async def estragar():
        engine = criar_engine(url_banco)
        async with async_sessionmaker(engine)() as db:
            linha = await db.get(PersonagemDB, cena.fichas["Bia"])
            linha.estado = {"pvAtual": -1}
            await db.commit()
        await engine.dispose()

    asyncio.run(estragar())
    _reabrir(cena, "Ana")
    respostas = _ao_mesmo_tempo(cena, [_salvar(cena, "Ana", f"Grum {n}") for n in range(20)])
    assert [r.status_code for r in respostas] == [200] * 20


# --- Colunas da sessão com o tipo errado (só acontece mexendo no banco) ---


def _preparar(mesa, coluna: str, valor) -> tuple[str, str, str]:
    """Sessão em andamento numa sala, combate montado e a coluna estragada no banco."""
    mestre, ana, telao = mesa.mestre(), mesa.jogador("Ana"), mesa.telao()
    mestre = mesa.mestre()
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        for tipo, dados in [
            ("sessao.sala", {"salaId": "sala-teste"}),
            ("sessao.iniciar", {}),
            ("combate.iniciar", {"encontroId": "encontro-teste"}),
        ]:
            assert pedir(ws, tipo, **dados)[-1]["tipo"] == "acao.confirmada"

    async def estragar(db, sala):
        setattr(sala, coluna, valor)

    no_banco(mesa, estragar)
    return mestre, ana, telao


def _gravado(mesa, coluna: str):
    async def ler(db, sala: SessaoDB):
        assert sala.id == ID_SESSAO
        return getattr(sala, coluna)

    return no_banco(mesa, ler)


def _o_mestre_continua(ws, mesa, mestre: str) -> None:
    """Passar o turno, pausar, desfazer e encerrar o combate seguem funcionando."""
    for tipo in ["combate.proximo-turno", "sessao.pausar"]:
        resposta = pedir(ws, tipo)[-1]
        assert resposta["tipo"] == "acao.confirmada", (tipo, resposta)
    ultima = mesa.ok("GET", "/api/sessao", mestre)["desfazer"][0]["id"]
    resposta = pedir(ws, "sessao.desfazer", acaoId=ultima)[-1]
    assert resposta["tipo"] == "acao.confirmada", resposta
    assert pedir(ws, "combate.encerrar")[-1]["tipo"] == "acao.confirmada"


@pytest.mark.parametrize("valor", [{"a": 1}, 7, "x"])
def test_historico_que_nao_e_lista(mesa, valor):
    mestre, ana, telao = _preparar(mesa, "historico", valor)
    for token in (mestre, ana, telao):
        mesa.ok("GET", "/api/sessao", token)
    assert any("desfazer" in a for a in mesa.ok("GET", "/api/sessao", mestre)["avisos"])
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        _o_mestre_continua(ws, mesa, mestre)
    assert mesa.ok("GET", "/api/sessao", mestre)["avisos"] == []


@pytest.mark.parametrize("valor", [[{}, 3, None, "Não É Id"], {"a": 1}, 7])
def test_imagens_reveladas_com_tipo_errado(mesa, valor):
    mestre, ana, telao = _preparar(mesa, "imagens_reveladas", valor)
    for token in (mestre, ana, telao):
        assert mesa.ok("GET", "/api/sessao", token)["imagensReveladas"] == []
    assert any("imagens" in a for a in mesa.ok("GET", "/api/sessao", mestre)["avisos"])
    assert mesa.ok("GET", "/api/imagens/visiveis", ana) == []
    assert mesa.ok("GET", "/api/imagens", mestre) == []
    imagem = mesa.enviar_imagem(mestre)["id"]
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        _o_mestre_continua(ws, mesa, mestre)
        assert pedir(ws, "revelar.imagem", imagemId=imagem)[-1]["tipo"] == "acao.confirmada"
        # Desfazer não traz o lixo de volta.
        ultima = mesa.ok("GET", "/api/sessao", mestre)["desfazer"][0]["id"]
        assert pedir(ws, "sessao.desfazer", acaoId=ultima)[-1]["tipo"] == "acao.confirmada"
    assert _gravado(mesa, "imagens_reveladas") == []
    assert mesa.ok("GET", "/api/sessao", mestre)["avisos"] == []


def test_imagens_reveladas_mantem_os_itens_bons(mesa):
    mestre = mesa.mestre()
    imagem = mesa.enviar_imagem(mestre)["id"]
    _preparar(mesa, "imagens_reveladas", [{}, imagem])
    mestre = mesa.mestre()
    assert mesa.ok("GET", "/api/sessao", mestre)["imagensReveladas"] == [imagem]
    mesa.ok("PUT", f"/api/imagens/{imagem}/revelada", mestre, json={"revelada": True})
    assert _gravado(mesa, "imagens_reveladas") == [imagem]
    mesa.ok("DELETE", f"/api/imagens/{imagem}", mestre)


@pytest.mark.parametrize("valor", [[], 7, {"sala-teste": "muito", "outra": None}])
def test_tempo_salas_com_tipo_errado(mesa, valor):
    mestre, ana, telao = _preparar(mesa, "tempo_salas", valor)
    for token in (mestre, ana, telao):
        mesa.ok("GET", "/api/sessao", token)
    sessao = mesa.ok("GET", "/api/sessao", mestre)
    if valor != []:
        assert any("tempo" in a for a in sessao["avisos"])
    assert [s["segundos"] for s in sessao["cronometro"]["salas"]] == [0]
    with mesa.cliente.websocket_connect("/ws") as ws:
        entrar(ws, mestre)
        _o_mestre_continua(ws, mesa, mestre)
    assert mesa.ok("GET", "/api/sessao", mestre)["avisos"] == []
