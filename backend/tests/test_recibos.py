"""Os recibos de `sistema.conferir`: o que um aparelho pergunta não apaga o que é dos outros."""

import threading

import anyio
import test_mesa_ao_vivo as ao_vivo
from test_tela_do_jogador import _ate, _conferir, _entrar

from app.realtime import websocket
from app.realtime.recibos import (
    COTA_DA_PESSOA,
    COTA_DO_TOKEN,
    MAXIMO_DE_PESSOAS,
    Recibos,
)

jogo = ao_vivo.jogo
# Mais do que o servidor guardava ao todo.
INUNDACAO = 5_001


def _gravar(recibos: Recibos, dono: str, token: str, *refs: str) -> None:
    for ref in refs:
        recibo = recibos.abrir(dono, token, ref)
        assert recibo is not None
        recibo.fechar()


def _conferido(recibos: Recibos, dono: str, token: str, ref: str) -> tuple[bool, str | None]:
    """Perguntar por um `ref` esquecido guarda um recibo novo, como no servidor."""

    async def perguntar() -> tuple[bool, str | None]:
        recibo = await recibos.conferir(dono, token, ref)
        return recibo.aplicada, recibo.mensagem

    return anyio.run(perguntar)


def _entrou(recibos: Recibos, dono: str, token: str, ref: str) -> bool:
    return _conferido(recibos, dono, token, ref)[0]


def _perguntar_muito(recibos: Recibos, dono: str, token: str, vezes: int = INUNDACAO) -> None:
    async def perguntar() -> None:
        for n in range(vezes):
            await recibos.conferir(dono, token, f"nunca-visto-{n}")

    anyio.run(perguntar)


def test_dentro_do_token_sai_o_mais_antigo_e_a_cota_e_respeitada():
    recibos = Recibos()
    _gravar(recibos, "ana", "celular", *(str(n) for n in range(COTA_DO_TOKEN + 1)))
    assert len(recibos) == COTA_DO_TOKEN
    assert all(_entrou(recibos, "ana", "celular", str(n)) for n in range(1, COTA_DO_TOKEN + 1))
    assert not _entrou(recibos, "ana", "celular", "0")


def test_entrar_muitas_vezes_nao_apaga_o_recibo_de_outra_pessoa():
    """Cada login cria um token: nem todos juntos passam do teto de quem os criou."""
    recibos = Recibos()
    _gravar(recibos, "ana", "celular", "a1")
    for token in range(2_000):
        _perguntar_muito(recibos, "bia", f"login-{token}", vezes=10)
    assert len(recibos) == 1 + COTA_DA_PESSOA
    assert _entrou(recibos, "ana", "celular", "a1")


def test_no_teto_da_pessoa_quem_perde_e_o_token_que_mais_guarda():
    recibos = Recibos()
    _gravar(recibos, "mestre", "tablet", "t1", "t2")
    for token in ("notebook", "celular", "outro"):
        _perguntar_muito(recibos, "mestre", token)
    assert len(recibos) == COTA_DA_PESSOA
    assert _entrou(recibos, "mestre", "tablet", "t1")
    assert _entrou(recibos, "mestre", "tablet", "t2")


def test_o_recibo_recem_guardado_nunca_e_o_que_sai():
    recibos = Recibos()
    for n in range(COTA_DA_PESSOA + 50):
        _gravar(recibos, "bia", f"login-{n}", "a1")
        assert _entrou(recibos, "bia", f"login-{n}", "a1")
    assert len(recibos) == COTA_DA_PESSOA


def test_recibo_em_aberto_nao_e_descartado():
    recibos = Recibos()
    aberto = recibos.abrir("ana", "celular", "a1")
    assert aberto is not None
    _perguntar_muito(recibos, "ana", "celular")
    for token in range(5):
        _perguntar_muito(recibos, "ana", f"login-{token}", vezes=COTA_DO_TOKEN)
    for pessoa in range(MAXIMO_DE_PESSOAS + 1):
        _perguntar_muito(recibos, f"pessoa-{pessoa}", "t", vezes=1)
    aberto.fechar()
    assert _entrou(recibos, "ana", "celular", "a1")


def test_a_idade_conta_de_quando_a_gravacao_termina():
    """Uma ação demorada não sai da cota assim que termina."""
    recibos = Recibos()
    demorada = recibos.abrir("ana", "celular", "a1")
    assert demorada is not None
    _perguntar_muito(recibos, "ana", "celular", vezes=COTA_DO_TOKEN)
    demorada.fechar()
    _gravar(recibos, "ana", "celular", *(str(n) for n in range(COTA_DO_TOKEN - 1)))
    assert _entrou(recibos, "ana", "celular", "a1")


def test_com_muitos_tokens_e_pessoas_o_total_fica_no_limite():
    recibos = Recibos()
    for pessoa in range(MAXIMO_DE_PESSOAS + 10):
        for token in range(3):
            refs = (str(n) for n in range(COTA_DO_TOKEN))
            _gravar(recibos, f"pessoa-{pessoa}", f"{pessoa}-{token}", *refs)
    assert len(recibos) == MAXIMO_DE_PESSOAS * COTA_DA_PESSOA


def test_o_que_nao_entrou_continua_sem_valer_e_a_recusa_fica_guardada():
    recibos = Recibos()
    assert not _entrou(recibos, "ana", "celular", "a1")
    assert recibos.abrir("ana", "celular", "a1") is None
    # O mesmo `ref` de outro token é outra ação.
    recusada = recibos.abrir("bia", "celular-da-bia", "a1")
    assert recusada is not None
    recusada.fechar("Sem permissão.")
    assert _conferido(recibos, "bia", "celular-da-bia", "a1") == (False, "Sem permissão.")


def _inundar(socket, instancia: str, prefixo: str) -> None:
    """Milhares de `sistema.conferir` de ações que o servidor nunca viu."""
    for inicio in range(0, INUNDACAO, 100):
        refs = range(inicio, min(inicio + 100, INUNDACAO))
        for n in refs:
            dados = {"ref": f"{prefixo}-{n}", "instancia": instancia}
            socket.send_json({"tipo": "sistema.conferir", "dados": dados})
        for _ in refs:
            _ate(socket, "acao.conferida")


def _dano(jogo, ref: str) -> dict:
    dados = {"personagemId": jogo.ana_id, "valor": 3}
    return {"tipo": "personagem.dano", "dados": dados, "ref": ref}


def test_conferir_de_um_token_nao_remove_o_recibo_de_outro(jogo):
    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        instancia = _entrar(socket, jogo.token_ana)
        socket.send_json(_dano(jogo, "a1"))
        _ate(socket, "acao.confirmada")

    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        _entrar(socket, jogo.token_bia)
        _inundar(socket, instancia, "bia")

    with jogo.mesa.cliente.websocket_connect("/ws") as socket:
        _entrar(socket, jogo.token_ana)
        assert _conferir(socket, "a1", instancia)["aplicada"] is True


def test_acao_em_gravacao_resiste_a_inundacao(jogo, monkeypatch):
    chegou, soltar = threading.Event(), threading.Event()
    executar = websocket.executar

    async def segurar(*argumentos) -> None:
        chegou.set()
        await anyio.to_thread.run_sync(soltar.wait, 60)
        await executar(*argumentos)

    monkeypatch.setattr(websocket, "executar", segurar)
    cliente = jogo.mesa.cliente
    with (
        cliente.websocket_connect("/ws") as caida,
        cliente.websocket_connect("/ws") as volta,
        cliente.websocket_connect("/ws") as outra,
    ):
        instancia = _entrar(caida, jogo.token_ana)
        _entrar(volta, jogo.token_ana)
        _entrar(outra, jogo.token_bia)
        caida.send_json(_dano(jogo, "a1"))
        try:
            assert chegou.wait(10)
            # O mesmo token por outra conexão, e outro token.
            _inundar(volta, instancia, "ana")
            _inundar(outra, instancia, "bia")
            dados = {"ref": "a1", "instancia": instancia}
            volta.send_json({"tipo": "sistema.conferir", "dados": dados})
        finally:
            soltar.set()
        assert _ate(volta, "acao.conferida")["aplicada"] is True
        _ate(caida, "acao.confirmada")
    assert jogo.estado()["pvAtual"] == 24
