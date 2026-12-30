"""`sistema.autenticar`: quem é recusado não atrapalha a mesa, e quem entra não perde nada."""

import asyncio
import threading
from contextlib import contextmanager
from datetime import timedelta

import anyio
import pytest
import test_externo
from sqlalchemy import delete
from starlette.websockets import WebSocketDisconnect
from test_sessoes import entrar_todos, envelhecer, fechamento

from app.db.escrita import escrita
from app.models import AcessoDB
from app.realtime import websocket
from app.servicos import externo
from app.servicos.seguranca import VALIDADE_DA_SESSAO, hash_token
from app.servicos.visao import sala_de_jogo

link = test_externo.link
# Segundos até a trava de teste se soltar sozinha, para um erro não pendurar a suíte.
PRAZO = 5


def pedir_entrada(socket, token: str) -> None:
    assert socket.receive_json()["tipo"] == "sistema.conectado"
    socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": token}, "ref": "entrada"})


def entrar(socket, token: str) -> dict:
    """Devolve o estado recebido."""
    pedir_entrada(socket, token)
    estado = socket.receive_json()
    assert estado["tipo"] == "sessao.estado", estado
    assert socket.receive_json()["tipo"] == "acao.confirmada"
    return estado["dados"]


def conferir_recusa(socket) -> None:
    recusa = socket.receive_json()
    assert recusa["tipo"] == "sistema.erro", recusa
    assert (recusa["dados"]["mensagem"], recusa["dados"]["ref"]) == ("Entre de novo.", "entrada")
    assert fechamento(socket) == 4401


def contar_retransmissoes(mesa, monkeypatch) -> list:
    chamadas = []
    sincronizar = mesa.app.state.transmissor.sincronizar

    async def anotar() -> None:
        chamadas.append(1)
        await sincronizar()

    monkeypatch.setattr(mesa.app.state.transmissor, "sincronizar", anotar)
    return chamadas


@contextmanager
def trava_ocupada(mesa, mudar=None, **opcoes):
    """Outro pedido fica com a trava de escrita até o fim do bloco. `mudar(db)` é gravado por
    ele logo antes de soltar. Devolve o que aconteceu: `venceu` diz se o prazo estourou."""
    aconteceu = {"venceu": False}

    async def segurar(*, task_status) -> None:
        async with mesa.app.state.sessoes() as db, escrita(db, **opcoes):
            soltar = anyio.Event()
            task_status.started(soltar)
            with anyio.move_on_after(PRAZO) as prazo:
                await soltar.wait()
            aconteceu["venceu"] = prazo.cancelled_caught
            if mudar:
                await mudar(db)
                await db.commit()

    portal = mesa.cliente.portal
    tarefa, soltar = portal.start_task(segurar)
    try:
        yield aconteceu
    finally:
        portal.call(soltar.set)
        tarefa.result(PRAZO)


def avisar_quando_conferir(monkeypatch) -> threading.Event:
    """Marcado assim que a entrada confere o token pela primeira vez."""
    conferido = threading.Event()
    buscar = websocket.buscar_acesso

    async def buscar_e_avisar(*argumentos):
        acesso = await buscar(*argumentos)
        conferido.set()
        return acesso

    monkeypatch.setattr(websocket, "buscar_acesso", buscar_e_avisar)
    return conferido


async def proxima_rodada(db) -> None:
    (await sala_de_jogo(db)).rodada = 7


@pytest.mark.parametrize("vencido", [False, True])
def test_token_invalido_ou_vencido_nao_retransmite(mesa, monkeypatch, vencido):
    token = "token-inventado"
    if vencido:
        token = mesa.jogador("Ana")
        envelhecer(mesa, VALIDADE_DA_SESSAO + timedelta(minutes=1))
    chamadas = contar_retransmissoes(mesa, monkeypatch)
    with mesa.cliente.websocket_connect("/ws") as socket:
        pedir_entrada(socket, token)
        conferir_recusa(socket)
    assert chamadas == []


def test_quem_ja_entrou_e_manda_token_invalido_perde_o_acesso(mesa, monkeypatch):
    mestre = mesa.mestre()
    with mesa.cliente.websocket_connect("/ws") as socket:
        entrar(socket, mestre)
        chamadas = contar_retransmissoes(mesa, monkeypatch)
        socket.send_json({"tipo": "sistema.autenticar", "dados": {"token": "x"}, "ref": "entrada"})
        conferir_recusa(socket)
    assert chamadas == []


def test_token_invalido_e_recusado_sem_esperar_a_trava(mesa):
    with mesa.cliente.websocket_connect("/ws") as socket, trava_ocupada(mesa) as trava:
        pedir_entrada(socket, "token-inventado")
        conferir_recusa(socket)
        assert not trava["venceu"], "a recusa só saiu depois de a trava se soltar"


@pytest.mark.parametrize("papel", ["mestre", "jogador", "telao"])
def test_token_valido_recebe_o_estado_sem_retransmitir(mesa, monkeypatch, papel):
    token = entrar_todos(mesa)[papel]
    chamadas = contar_retransmissoes(mesa, monkeypatch)
    with mesa.cliente.websocket_connect("/ws") as socket:
        assert entrar(socket, token) == mesa.ok("GET", "/api/sessao", token)
    assert chamadas == []


def test_gravacao_feita_enquanto_espera_a_vez_vem_no_estado(mesa, monkeypatch):
    mestre = mesa.mestre()
    conferido = avisar_quando_conferir(monkeypatch)
    with mesa.cliente.websocket_connect("/ws") as socket:
        with trava_ocupada(mesa, mudar=proxima_rodada):
            pedir_entrada(socket, mestre)
            assert conferido.wait(PRAZO)
        estado = socket.receive_json()
    assert (estado["tipo"], estado["dados"]["rodada"]) == ("sessao.estado", 7)


def test_gravacao_feita_enquanto_o_estado_e_montado_chega_como_evento(mesa, monkeypatch):
    mestre = mesa.mestre()
    montar = websocket.visoes
    gravacoes = []

    async def gravar() -> None:
        async with mesa.app.state.sessoes() as db, escrita(db):
            await proxima_rodada(db)
            await db.commit()

    async def montar_e_gravar(*argumentos):
        visao = await montar(*argumentos)
        gravacoes.append(asyncio.create_task(gravar()))
        # Dá à gravação a chance de passar na frente, se a trava deixasse.
        await asyncio.wait(gravacoes, timeout=0.2)
        return visao

    async def gravacao_terminar() -> None:
        await asyncio.wait_for(gravacoes[0], PRAZO)

    monkeypatch.setattr(websocket, "visoes", montar_e_gravar)
    with mesa.cliente.websocket_connect("/ws") as socket:
        pedir_entrada(socket, mestre)
        estado = socket.receive_json()
        assert (estado["tipo"], estado["dados"]["rodada"]) == ("sessao.estado", 0)
        mesa.cliente.portal.call(gravacao_terminar)
        # O pong fecha a fila: a confirmação da entrada e o evento da gravação, em qualquer
        # ordem, vêm antes dele. Sem o evento, o teste falha em vez de esperar para sempre.
        socket.send_json({"tipo": "sistema.ping", "dados": {}})
        depois = {}
        while (mensagem := socket.receive_json())["tipo"] != "sistema.pong":
            depois[mensagem["tipo"]] = mensagem["dados"]
    assert depois.keys() == {"acao.confirmada", "combate.atualizado"}
    assert depois["combate.atualizado"]["rodada"] == 7


def test_token_revogado_durante_a_espera_e_recusado(mesa, monkeypatch):
    token = mesa.jogador("Ana")

    async def revogar(db) -> None:
        await db.execute(delete(AcessoDB).where(AcessoDB.token_hash == hash_token(token)))

    conferido = avisar_quando_conferir(monkeypatch)
    with mesa.cliente.websocket_connect("/ws") as socket:
        with trava_ocupada(mesa, mudar=revogar):
            pedir_entrada(socket, token)
            assert conferido.wait(PRAZO)
        conferir_recusa(socket)


@pytest.mark.parametrize("papel", ["mestre", "telao"])
def test_por_fora_mestre_e_telao_sao_recusados_sem_trava_nem_retransmissao(
    link, monkeypatch, papel
):
    token = entrar_todos(link.mesa)[papel]
    chamadas = contar_retransmissoes(link.mesa, monkeypatch)
    with link.ws() as socket, trava_ocupada(link.mesa) as trava:
        pedir_entrada(socket, token)
        conferir_recusa(socket)
        assert not trava["venceu"]
        assert chamadas == []


def test_por_fora_convite_encerrado_durante_a_espera_nao_recebe_o_estado(link, monkeypatch):
    token = link.jogador("Ana")
    conferido = avisar_quando_conferir(monkeypatch)
    with link.ws() as socket:
        # Quem está na frente é outra entrada: não retransmite, e só a própria conferência
        # de quem espera pode notar que o script encerrou o convite.
        with trava_ocupada(link.mesa, so_leitura=True):
            pedir_entrada(socket, token)
            assert conferido.wait(PRAZO)
            externo.encerrar(link.data_dir, "desligado")
        assert fechamento_direto(socket) == 4403


def fechamento_direto(socket) -> int:
    """O código do fechamento, sem nenhuma mensagem antes."""
    with pytest.raises(WebSocketDisconnect) as fim:
        recebida = socket.receive_json()
        raise AssertionError(f"recebeu {recebida}")
    return fim.value.code
