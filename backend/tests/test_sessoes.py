"""Quanto tempo vale um login: o prazo e a troca da senha do mestre."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from starlette.websockets import WebSocketDisconnect

from app.db.escrita import escrita
from app.main import criar_app
from app.models import AcessoDB
from app.servicos.seguranca import VALIDADE_DA_SESSAO, hash_token
from mesa import SENHA, Mesa

PAPEIS = ("mestre", "jogador", "telao")
NOVA_SENHA = "outra-senha-do-mestre"


def envelhecer(mesa, idade: timedelta) -> None:
    """Todas as sessões abertas passam a ter sido criadas há `idade`."""

    async def mudar():
        async with mesa.app.state.sessoes() as db:
            await db.execute(update(AcessoDB).values(criado_em=datetime.now(UTC) - idade))
            await db.commit()

    mesa.cliente.portal.call(mudar)


def gravar(mesa) -> None:
    """Uma gravação qualquer, que faz o servidor transmitir o que mudou."""

    async def mudar():
        async with mesa.app.state.sessoes() as db, escrita(db):
            await db.commit()

    mesa.cliente.portal.call(mudar)


def entrar_todos(mesa) -> dict[str, str]:
    mestre = mesa.mestre()
    return {"mestre": mestre, "jogador": mesa.jogador("Ana"), "telao": mesa.telao(mestre)}


def autenticar(socket, token: str) -> None:
    assert socket.receive_json()["tipo"] == "sistema.conectado"
    socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}})
    assert socket.receive_json()["tipo"] == "sessao.estado"
    assert socket.receive_json()["tipo"] == "acao.confirmada"


def fechamento(socket) -> int:
    with pytest.raises(WebSocketDisconnect) as fechada:
        for _ in range(10):
            socket.receive_json()
    return fechada.value.code


def recusado_no_websocket(mesa, token: str) -> None:
    with mesa.cliente.websocket_connect("/ws") as socket:
        assert socket.receive_json()["tipo"] == "sistema.conectado"
        socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}})
        assert socket.receive_json()["dados"]["mensagem"] == "Entre de novo."
        assert fechamento(socket) == 4401


def abre_arquivo(mesa, papel: str, token: str) -> int:
    """Como o `<img src>`: só o cookie. Numa imagem que não existe, 404 quer dizer que entrou."""
    mesa.cliente.cookies.clear()
    cookie = {"cookie": f"cripta_{papel}={token}"}
    return mesa.cliente.get("/api/imagens/nao-existe/arquivo", headers=cookie).status_code


def test_sessao_vencida_nao_vale_na_api_nas_imagens_nem_no_websocket(mesa):
    tokens = entrar_todos(mesa)
    envelhecer(mesa, VALIDADE_DA_SESSAO + timedelta(minutes=1))

    for papel, token in tokens.items():
        assert mesa.pedir("GET", "/api/acesso", token).status_code == 401, papel
        assert mesa.pedir("GET", "/api/sessao", token).status_code == 401, papel
        url = "/api/imagens/nao-existe/arquivo"
        assert mesa.pedir("GET", url, token).status_code == 401, papel
        assert abre_arquivo(mesa, papel, token) == 401, papel
        recusado_no_websocket(mesa, token)


def test_sessao_recente_continua_valendo(mesa):
    tokens = entrar_todos(mesa)
    envelhecer(mesa, VALIDADE_DA_SESSAO - timedelta(minutes=1))

    for papel, token in tokens.items():
        assert mesa.ok("GET", "/api/acesso", token)["papel"] == papel
        assert abre_arquivo(mesa, papel, token) == 404, papel
        with mesa.cliente.websocket_connect("/ws") as socket:
            autenticar(socket, token)
            socket.send_json({"tipo": "sistema.ping", "dados": {}})
            assert socket.receive_json()["tipo"] == "sistema.pong"


def test_o_prazo_da_sessao_e_o_do_cookie(mesa):
    resposta = mesa.pedir("POST", "/api/acesso/mestre", json={"senha": SENHA})
    assert "Max-Age=604800" in resposta.headers["set-cookie"]
    assert VALIDADE_DA_SESSAO == timedelta(days=7)


@pytest.mark.parametrize("papel", PAPEIS)
def test_sessao_que_vence_com_a_tela_aberta_cai_no_ping(mesa, monkeypatch, papel):
    token = entrar_todos(mesa)[papel]
    # O prazo é anotado na entrada: encurtar aqui é o mesmo que o tempo passar.
    envelhecer(mesa, VALIDADE_DA_SESSAO - timedelta(seconds=1))
    with mesa.cliente.websocket_connect("/ws") as socket:
        autenticar(socket, token)
        mais_tarde = datetime.now(UTC) + timedelta(seconds=2)

        class Relogio(datetime):
            @classmethod
            def now(cls, tz=None):
                return mais_tarde

        monkeypatch.setattr("app.realtime.websocket.datetime", Relogio)
        socket.send_json({"tipo": "sistema.ping", "dados": {}})
        assert socket.receive_json()["dados"]["mensagem"] == "Entre de novo."
        assert fechamento(socket) == 4401


@pytest.mark.parametrize("papel", PAPEIS)
def test_tela_parada_com_sessao_vencida_nao_recebe_mais_nada(mesa, papel):
    token = entrar_todos(mesa)[papel]
    with mesa.cliente.websocket_connect("/ws") as socket:
        autenticar(socket, token)
        envelhecer(mesa, VALIDADE_DA_SESSAO + timedelta(minutes=1))
        gravar(mesa)
        assert fechamento(socket) == 4401


def servidor_com(configuracao, senha: str):
    return TestClient(criar_app(configuracao.model_copy(update={"senha_mestre": senha})))


def test_trocar_a_senha_do_mestre_encerra_as_sessoes_dele(configuracao):
    with TestClient(criar_app(configuracao)) as cliente:
        antes = entrar_todos(Mesa(cliente, configuracao))

    with servidor_com(configuracao, NOVA_SENHA) as cliente:
        mesa = Mesa(cliente, configuracao)
        assert mesa.pedir("GET", "/api/acesso", antes["mestre"]).status_code == 401
        assert mesa.pedir("GET", "/api/mestre/jogadores", antes["mestre"]).status_code == 401
        assert abre_arquivo(mesa, "mestre", antes["mestre"]) == 401
        recusado_no_websocket(mesa, antes["mestre"])
        # A senha é a do mestre: os outros continuam.
        for papel in ("jogador", "telao"):
            assert mesa.ok("GET", "/api/acesso", antes[papel])["papel"] == papel
        entrada = mesa.ok("POST", "/api/acesso/mestre", json={"senha": NOVA_SENHA})
        with cliente.websocket_connect("/ws") as socket:
            autenticar(socket, entrada["token"])
            gravar(mesa)
            socket.send_json({"tipo": "sistema.ping", "dados": {}})
            assert socket.receive_json()["tipo"] == "sistema.pong"
        mesa.ok("DELETE", "/api/acesso", entrada["token"])
        assert mesa.pedir("GET", "/api/acesso", entrada["token"]).status_code == 401


def test_depois_de_restaurar_um_backup_a_sessao_da_senha_antiga_continua_sem_valer(configuracao):
    with TestClient(criar_app(configuracao)) as cliente:
        antigo = Mesa(cliente, configuracao).mestre()

    with servidor_com(configuracao, NOVA_SENHA) as cliente:
        mesa = Mesa(cliente, configuracao)
        novo = mesa.ok("POST", "/api/acesso/mestre", json={"senha": NOVA_SENHA})["token"]
        copia = mesa.pedir("GET", "/api/mestre/backup", novo).content
        zipado = {"content-type": "application/zip"}
        resposta = mesa.pedir("POST", "/api/mestre/backup", novo, content=copia, headers=zipado)
        assert resposta.status_code == 200, resposta.text

        assert mesa.pedir("GET", "/api/acesso", antigo).status_code == 401
        assert mesa.ok("GET", "/api/acesso", novo)["papel"] == "mestre"


def test_sessao_do_mestre_aberta_por_versao_anterior_pede_a_senha_de_novo(mesa):
    """Antes, a do mestre era guardada sem a senha: não dá para saber sob qual foi aberta."""

    async def gravar_como_antes():
        async with mesa.app.state.sessoes() as db:
            db.add(AcessoDB(token_hash=hash_token("token-de-antes"), papel="mestre"))
            await db.commit()
            return list(await db.scalars(select(AcessoDB.papel)))

    assert mesa.cliente.portal.call(gravar_como_antes) == ["mestre"]
    assert mesa.pedir("GET", "/api/acesso", "token-de-antes").status_code == 401
