"""O que o `/ws` aceita de quem ainda não entrou: tamanho, prazo e quantidade."""

import json
import re
import time

import pytest
from starlette.websockets import WebSocketDisconnect

from app.realtime.transmissao import MAXIMO_SEM_LOGIN
from app.realtime.websocket import MAIOR_MENSAGEM
from app.schemas.acoes import DadosIniciarCombate
from app.schemas.sessao import NovaRolagem
from mesa import BACKEND

GRANDE = "Mensagem grande demais."


def mandar(socket, tipo: str, /, **dados) -> list[dict]:
    """Manda uma ação e devolve o que chegou até a resposta dela (a última da lista)."""
    socket.send_json({"tipo": tipo, "dados": dados, "ref": "r"})
    recebidas = [socket.receive_json()]
    while recebidas[-1]["dados"].get("ref") != "r":
        recebidas.append(socket.receive_json())
    return recebidas


def abrir(socket, token: str | None = None) -> None:
    assert socket.receive_json()["tipo"] == "sistema.conectado"
    if token:
        assert mandar(socket, "sistema.autenticar", token=token)[-1]["tipo"] == "acao.confirmada"


def pong(socket) -> None:
    socket.send_json({"tipo": "sistema.ping", "dados": {}})
    assert socket.receive_json()["tipo"] == "sistema.pong"


def fechamento(socket) -> int:
    with pytest.raises(WebSocketDisconnect) as fechada:
        for _ in range(10):
            socket.receive_json()
    return fechada.value.code


def test_mensagem_acima_do_teto_e_recusada_sem_passar_pela_validacao(mesa, monkeypatch):
    validadas = []

    class Espiao:
        def validate_json(self, texto):
            validadas.append(texto)
            raise AssertionError("não devia validar")

    monkeypatch.setattr("app.realtime.websocket.CLIENTE", Espiao())
    with mesa.cliente.websocket_connect("/ws") as socket:
        abrir(socket)
        socket.send_text("x" * (MAIOR_MENSAGEM + 1))
        assert socket.receive_json()["dados"]["mensagem"] == GRANDE
    assert validadas == []


def test_as_maiores_acoes_legitimas_continuam_aceitas(mesa):
    mestre = mesa.mestre()
    mapa = mesa.enviar_imagem(mestre, tipo="mapa")
    fracao = 0.123456789012345
    area = {"x": fracao, "y": fracao, "largura": fracao, "altura": fracao}
    with mesa.cliente.websocket_connect("/ws") as socket:
        abrir(socket, mestre)
        # O mapa com todas as áreas e um combate com os 60 combatentes que cabem.
        resposta = mandar(socket, "sessao.mapa", imagemId=mapa["id"], areas=[area] * 40)[-1]
        assert resposta["tipo"] == "acao.confirmada", resposta
        monstros = [{"monstroId": "vulto-teste", "quantidade": 3, "oculto": False}] * 20
        recebidas = mandar(socket, "combate.iniciar", monstros=monstros, personagemIds=[])
        assert recebidas[-1]["tipo"] == "acao.confirmada", recebidas[-1]
        ids = [c["id"] for c in mesa.ok("GET", "/api/sessao", mestre)["iniciativa"]]
        assert len(ids) == 60
        resposta = mandar(socket, "combate.desempate", ids=ids)[-1]
        assert resposta["tipo"] == "acao.confirmada", resposta
    # Mesmo com cem ids do maior tamanho, sobra folga.
    maior = {"tipo": "combate.desempate", "dados": {"ids": ["a" * 80] * 100}, "ref": "r" * 40}
    assert len(json.dumps(maior)) < MAIOR_MENSAGEM / 4


@pytest.mark.parametrize(
    ("modelo", "campo", "maximo", "resto"),
    [
        (DadosIniciarCombate, "personagemIds", 100, {}),
        (NovaRolagem, "resultados", 20, {"dado": "d6", "quantidade": 20}),
    ],
)
def test_as_listas_tem_tamanho_maximo(modelo, campo, maximo, resto):
    item = "ana" if campo == "personagemIds" else 1
    assert modelo.model_validate(resto | {campo: [item] * maximo})
    with pytest.raises(ValueError, match="at most"):
        modelo.model_validate(resto | {campo: [item] * (maximo + 1)})


def test_conexao_sem_login_e_fechada_depois_do_prazo_mesmo_com_ping(mesa, monkeypatch):
    monkeypatch.setattr("app.realtime.websocket.PRAZO_PARA_ENTRAR", 0.5)
    with mesa.cliente.websocket_connect("/ws") as parada:
        abrir(parada)
        assert fechamento(parada) == 1008

    with mesa.cliente.websocket_connect("/ws") as insistente:
        abrir(insistente)
        inicio = time.monotonic()
        with pytest.raises(WebSocketDisconnect) as fechada:
            while time.monotonic() < inicio + 5:
                pong(insistente)
                time.sleep(0.05)
        assert fechada.value.code == 1008


def test_quem_entrou_nao_tem_prazo(mesa, monkeypatch):
    monkeypatch.setattr("app.realtime.websocket.PRAZO_PARA_ENTRAR", 0.5)
    mestre = mesa.mestre()
    with mesa.cliente.websocket_connect("/ws") as socket:
        abrir(socket, mestre)
        time.sleep(0.8)
        pong(socket)


def test_cheio_o_teto_sai_a_conexao_sem_login_mais_antiga(mesa, monkeypatch):
    monkeypatch.setattr("app.realtime.transmissao.MAXIMO_SEM_LOGIN", 3)
    mestre = mesa.mestre()
    abertas = [mesa.cliente.websocket_connect("/ws") for _ in range(5)]
    sockets = []
    try:
        entrou = abertas[0].__enter__()
        sockets.append(entrou)
        abrir(entrou, mestre)
        for contexto in abertas[1:]:
            sockets.append(contexto.__enter__())
            abrir(sockets[-1])
        # Quatro sem login com teto de três: sai só a primeira delas. Quem entrou não conta.
        assert fechamento(sockets[1]) == 1013
        for socket in (sockets[0], *sockets[2:]):
            pong(socket)
        assert len(mesa.app.state.transmissor.conexoes) == 4
    finally:
        for contexto, _ in zip(abertas, sockets, strict=False):
            contexto.__exit__(None, None, None)


def test_a_mesa_inteira_reconectando_junta_nao_bate_no_teto(mesa):
    mestre = mesa.mestre()
    jogadores = [mesa.jogador(nome) for nome in ("Ana", "Bia", "Caio", "Davi")]
    tokens = [mestre, mesa.telao(mestre), *jogadores]
    assert MAXIMO_SEM_LOGIN >= 2 * len(tokens)
    abertas = [mesa.cliente.websocket_connect("/ws") for _ in tokens]
    sockets = [contexto.__enter__() for contexto in abertas]
    try:
        # Todos abertos e ainda sem login ao mesmo tempo, e só então entram.
        for socket, token in zip(sockets, tokens, strict=True):
            abrir(socket, token)
        for socket in sockets:
            pong(socket)
    finally:
        for contexto in abertas:
            contexto.__exit__(None, None, None)


@pytest.mark.skipif(
    not (BACKEND.parent / "scripts").is_dir(), reason="o contêiner de testes não tem scripts/"
)
def test_todo_uvicorn_sobe_com_o_mesmo_teto():
    """A aplicação só vê a mensagem já recebida: quem a corta antes é o `--ws-max-size`."""
    raiz = BACKEND.parent
    for nome in (
        "backend/Dockerfile",
        "scripts/dev.sh",
        "scripts/jogar.sh",
        "scripts/simular_mesa.py",
        "scripts/estabilidade.py",
        "frontend/e2e/api.mjs",
        "frontend/scripts/imprimir.mjs",
    ):
        texto = (raiz / nome).read_text(encoding="utf-8")
        tetos = re.findall(r"""--ws-max-size["', ]+(\d+)""", texto)
        assert tetos == [str(MAIOR_MENSAGEM)] * texto.count("app.main:app"), nome
