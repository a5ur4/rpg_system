import re

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import Config
from app.main import app

LAN = "http://192.168.0.106:3000"
cliente = TestClient(app)


@pytest.fixture(autouse=True, scope="module")
def _um_so_laco_de_eventos():
    # Fora do `with`, cada pedido usa um laço novo, e o pool do asyncpg não passa de um a outro.
    with cliente:
        yield


def test_health():
    resposta = cliente.get("/api/health", headers={"origin": LAN})
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok", "banco": True, "versao": "0.1.0"}
    assert resposta.headers["access-control-allow-origin"] == LAN


def test_cors_recusa_origem_de_fora():
    resposta = cliente.get("/api/health", headers={"origin": "https://exemplo.com"})
    assert "access-control-allow-origin" not in resposta.headers


def test_websocket_saudacao_ping_e_mensagem_invalida():
    with cliente.websocket_connect("/ws", headers={"origin": LAN}) as socket:
        assert socket.receive_json()["tipo"] == "sistema.conectado"
        socket.send_json({"tipo": "sistema.ping"})
        assert socket.receive_json()["tipo"] == "sistema.pong"
        socket.send_text("oi")
        assert socket.receive_json()["tipo"] == "sistema.erro"


def test_websocket_responde_erro_a_frame_binario_e_segue():
    with cliente.websocket_connect("/ws", headers={"origin": LAN}) as socket:
        socket.receive_json()
        socket.send_bytes(b'{"tipo": "sistema.ping"}')
        assert socket.receive_json()["tipo"] == "sistema.erro"
        socket.send_json({"tipo": "sistema.ping"})
        assert socket.receive_json()["tipo"] == "sistema.pong"


def test_endereco_lan_entra_nas_origens_aceitas():
    config = Config(_env_file=None, endereco_lan="mesa.casa")
    assert re.fullmatch(config.cors_origin_regex, "http://mesa.casa:3000")
    assert re.fullmatch(config.cors_origin_regex, LAN)
    assert not re.fullmatch(config.cors_origin_regex, "http://mesaXcasa:3000")
    assert not re.fullmatch(config.cors_origin_regex, "http://mesa.casa.exemplo.com")
    sem = Config(_env_file=None, endereco_lan="")
    assert not re.fullmatch(sem.cors_origin_regex, "http://mesa.casa:3000")


def test_websocket_recusa_origem_de_fora():
    with pytest.raises(WebSocketDisconnect):
        with cliente.websocket_connect("/ws", headers={"origin": "https://exemplo.com"}):
            pass
