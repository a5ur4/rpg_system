"""Ressalvas das revisões: downloads parados, nomes e textos estranhos, concentração,
0 PV e exaustão."""

import io
import random
import socket
import time

import pytest
import test_mesa_ao_vivo as ao_vivo
import test_tempo_real as tempo_real
from PIL import Image

from mesa import SENHA

jogo, servidor = ao_vivo.jogo, tempo_real.servidor
ESCUDO = {"efeito": "escudo-da-fe", "ativo": True}
NUL = "O texto tem um caractere inválido (NUL)."


# --- Downloads parados ---


def _imagem_pesada() -> bytes:
    ruido = Image.frombytes("RGB", (1600, 1200), random.Random(1).randbytes(1600 * 1200 * 3))
    saida = io.BytesIO()
    ruido.save(saida, "PNG")
    return saida.getvalue()


def test_downloads_parados_nao_travam_a_api(servidor):
    mestre = servidor.pedir("POST", "/api/acesso/mestre", json={"senha": SENHA})["token"]
    imagem = servidor.pedir(
        "POST",
        "/api/imagens",
        mestre,
        data={"tipo": "cenario", "titulo": "Pesada"},
        files={"arquivo": ("p.png", _imagem_pesada(), "image/png")},
    )
    pedido = (
        f"GET /api/imagens/{imagem['id']}/arquivo?versao=original HTTP/1.1\r\n"
        f"Host: teste\r\nAuthorization: Bearer {mestre}\r\n\r\n"
    ).encode()
    parados = []
    try:
        for _ in range(30):
            aparelho = socket.socket()
            aparelho.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
            aparelho.connect(("127.0.0.1", servidor.porta))
            aparelho.sendall(pedido)
            parados.append(aparelho)
        # Lê só o começo da resposta: o resto fica parado no caminho.
        for aparelho in parados:
            aparelho.settimeout(20)
            assert aparelho.recv(12) == b"HTTP/1.1 200"
        antes = time.monotonic()
        servidor.pedir("POST", "/api/acesso/mestre", json={"senha": SENHA})
        servidor.pedir("GET", "/api/sessao", mestre)
        assert time.monotonic() - antes < 5
    finally:
        for aparelho in parados:
            aparelho.close()


# --- Nomes e textos ---


@pytest.mark.parametrize("invisivel", ["\u200b", "\u2060", "\ufeff", "\u3164", "\ufe0f", "\u034f"])
def test_nome_com_invisivel_e_o_mesmo_jogador(mesa, invisivel):
    codigo = mesa.codigo(mesa.mestre())
    base = {"codigo": codigo, "pin": "1234"}
    ana = mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": "Ana"})
    outra = mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": f"A{invisivel}na"})
    assert (outra["jogadorId"], outra["nome"]) == (ana["jogadorId"], "Ana")


@pytest.mark.parametrize(
    "digitado, gravado",
    [
        ("Ana 👨\u200d👩\u200d👧", "Ana 👨\u200d👩\u200d👧"),
        ("Bia ❤\ufe0f", "Bia ❤\ufe0f"),
        ("Caio 🧙🏽\u200d♂\ufe0f", "Caio 🧙🏽\u200d♂\ufe0f"),
        ("Du\u200dda 🐉\u200d", "Duda 🐉"),
    ],
)
def test_emoji_composto_fica_no_nome_e_nao_cria_outro_jogador(mesa, digitado, gravado):
    base = {"codigo": mesa.codigo(mesa.mestre()), "pin": "1234"}
    primeiro = mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": digitado})
    assert primeiro["nome"] == gravado
    # Sem o que monta o emoji (outro teclado), continua sendo a mesma pessoa.
    cru = "".join(c for c in digitado if c not in "\u200d\ufe0f")
    segundo = mesa.ok("POST", "/api/acesso/jogador", json=base | {"nome": cru})
    assert segundo["jogadorId"] == primeiro["jogadorId"]


def test_nul_e_recusado_com_422(mesa):
    mestre = mesa.mestre()
    pedidos = [
        ("POST", "/api/acesso/jogador", {"json": {"codigo": "A", "nome": "a\0b", "pin": "1234"}}),
        ("POST", "/api/personagens", {"json": {"escolhas": {"nome": "a\0b"}}}),
        ("POST", "/api/personagens", {"json": {"escolhas": {"opcoes": {"a\0": ["b"]}}}}),
        ("GET", "/api/imagens/abc%00/arquivo", {}),
        ("GET", "/api/imagens?x=%00", {}),
        (
            "POST",
            "/api/imagens",
            {
                "data": {"tipo": "cenario", "titulo": "a\0b"},
                "files": {"arquivo": ("p.png", b"nada", "image/png")},
            },
        ),
    ]
    for metodo, caminho, resto in pedidos:
        resposta = mesa.pedir(metodo, caminho, mestre, **resto)
        assert (resposta.status_code, resposta.json()) == (422, {"detail": NUL}), caminho


def test_nul_no_websocket_e_recusado(jogo):
    mensagem = jogo.mestre.recusa(
        "personagem.item",
        personagemId=jogo.ana_id,
        nome="a\0b",
        itemId=None,
        quantidade=1,
    )
    assert mensagem == NUL


def test_token_invalido_devolve_o_ref(mesa):
    with mesa.cliente.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.send_json({"tipo": "sistema.autenticar", "dados": {"token": "nada"}, "ref": "r-1"})
        resposta = ws.receive_json()
        assert (resposta["tipo"], resposta["dados"]["ref"]) == ("sistema.erro", "r-1")


# --- Concentração ---


def _escudo_na_ana(jogo) -> int:
    """Bia conjura o Escudo da Fé na Ana. Devolve a CA da Ana sem a magia."""
    base = jogo.ficha()["caEmVigor"]
    jogo.mestre.acao(
        "personagem.ajuste-ca", personagemId=jogo.ana_id, conjuradorId=jogo.bia_id, **ESCUDO
    )
    assert jogo.ficha()["caEmVigor"] == base + 2
    return base


def _condicao(jogo, personagem_id: str, condicao: str, ativa: bool = True) -> None:
    jogo.mestre.acao(
        "personagem.condicao", personagemId=personagem_id, condicaoId=condicao, ativa=ativa
    )


@pytest.mark.parametrize(
    "condicao", ["incapacitado", "atordoado", "inconsciente", "paralisado", "petrificado"]
)
def test_incapacitado_encerra_a_concentracao_e_o_efeito(jogo, condicao):
    base = _escudo_na_ana(jogo)
    _condicao(jogo, jogo.bia_id, condicao)
    assert jogo.estado(jogo.bia_id)["concentracaoMagiaId"] is None
    assert jogo.ficha()["caEmVigor"] == base

    for tipo, dados in [
        ("personagem.concentracao", {"personagemId": jogo.bia_id, "magiaId": "escudo-da-fe"}),
        ("personagem.ajuste-ca", {"personagemId": jogo.bia_id} | ESCUDO),
    ]:
        assert "concentrar" in jogo.mestre.recusa(tipo, **dados)

    [ultima, *_] = jogo.sessao()["desfazer"]
    jogo.mestre.acao("sessao.desfazer", acaoId=ultima["id"])
    assert jogo.estado(jogo.bia_id)["concentracaoMagiaId"] == "escudo-da-fe"
    assert jogo.ficha()["caEmVigor"] == base + 2


def test_condicao_que_nao_incapacita_mantem_a_concentracao(jogo):
    base = _escudo_na_ana(jogo)
    _condicao(jogo, jogo.bia_id, "envenenado")
    assert jogo.ficha()["caEmVigor"] == base + 2


def test_descanso_curto_so_do_conjurador_encerra_o_efeito_no_aliado(jogo):
    base = _escudo_na_ana(jogo)
    jogo.mestre.acao(
        "personagem.descanso",
        personagemId=jogo.bia_id,
        tipo="curto",
        resultados=[],
        virtuais=False,
    )
    assert jogo.estado(jogo.bia_id)["concentracaoMagiaId"] is None
    assert jogo.ficha()["caEmVigor"] == base


# --- 0 PV e exaustão ---


def test_jogador_com_0_pv_nao_tira_o_inconsciente(jogo):
    jogo.ana.acao("personagem.dano", personagemId=jogo.ana_id, valor=27)
    acordar = {"personagemId": jogo.ana_id, "condicaoId": "inconsciente", "ativa": False}
    assert "0 PV" in jogo.ana.recusa("personagem.condicao", **acordar)
    assert "inconsciente" in jogo.estado()["condicoes"]
    jogo.mestre.acao("personagem.condicao", **acordar)
    assert "inconsciente" not in jogo.estado()["condicoes"]


def test_jogador_com_pv_tira_o_inconsciente(jogo):
    """Sono, por exemplo: com PV, o próprio jogador marca que acordou."""
    dados = {"personagemId": jogo.ana_id, "condicaoId": "inconsciente"}
    jogo.ana.acao("personagem.condicao", ativa=True, **dados)
    jogo.ana.acao("personagem.condicao", ativa=False, **dados)
    assert jogo.estado()["condicoes"] == []


def test_exaustao_6_mata_e_avisa_o_mestre(jogo):
    for _ in range(5):
        _condicao(jogo, jogo.ana_id, "exaustao")
    assert jogo.estado()["testesContraMorte"]["falhas"] == 0
    _condicao(jogo, jogo.ana_id, "exaustao")
    estado = jogo.estado()
    assert (estado["pvAtual"], estado["testesContraMorte"]["falhas"]) == (0, 3)
    registro = [r["texto"] for r in jogo.sessao()["registro"]]
    assert any("nível 6 de Exaustão" in t for t in registro)
    assert any("morreu" in t for t in registro)
