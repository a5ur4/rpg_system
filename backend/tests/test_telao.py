"""Cartões do telão e dos celulares, áreas do mapa e as rotas do telão."""

import asyncio
import io
import json
import shutil

import pytest
import test_mesa_ao_vivo as ao_vivo
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import criar_app
from mesa import Mesa, imagem

jogo = ao_vivo.jogo


@pytest.fixture
def telao(jogo) -> str:
    return jogo.mesa.telao(jogo.token_mestre)


def _mostrar(jogo, tipo: str, id_: str) -> None:
    jogo.mestre.acao("sessao.telao", modo="imagem", alvo={"tipo": tipo, "id": id_})


def _celulares(jogo, tipo: str, id_: str) -> None:
    jogo.mestre.acao("sessao.celulares", alvo={"tipo": tipo, "id": id_})


def _enviar(jogo, **campos) -> dict:
    return jogo.mesa.enviar_imagem(jogo.token_mestre, **campos)


def _status(jogo, url: str, token: str) -> int:
    return jogo.mesa.pedir("GET", url, token).status_code


# --- Cartões ---


@pytest.mark.parametrize(
    ("tipo", "id_", "nome", "texto"),
    [
        ("monstro", "vulto-teste", "Vulto", "Uma sombra alta."),
        ("npc", "velho-teste", "Velho Anselmo", "Barba branca."),
        ("cenario", "sala-teste", "Salão", ""),
        ("pista", "pista-segredo", "Pista", "Há marcas no chão."),
    ],
)
def test_telao_mostra_o_cartao_sem_imagem_e_sem_segredos(jogo, telao, tipo, id_, nome, texto):
    _mostrar(jogo, tipo, id_)
    visao = jogo.sessao(telao)
    destaque = visao["destaque"]
    assert visao["modo"] == "imagem"
    assert (destaque["tipo"], destaque["nome"], destaque["texto"]) == (tipo, nome, texto)
    assert destaque["imagem"] is None and destaque["id"].startswith("h-")
    bruto = json.dumps(visao)
    assert "SEGREDO" not in bruto and id_ not in bruto
    assert jogo.sessao()["destaqueTelao"] == {"tipo": tipo, "id": id_}
    # O cartão do telão não vai para os celulares.
    assert jogo.sessao(jogo.token_ana)["destaque"] is None
    jogo.mestre.acao("sessao.telao", modo="espera")
    assert jogo.sessao(telao)["destaque"] is None


def test_telao_mostra_personagem_com_o_nome_da_ficha(jogo, telao):
    _mostrar(jogo, "personagem", jogo.ana_id)
    assert jogo.sessao(telao)["destaque"]["nome"] == jogo.ficha()["escolhas"]["nome"]


def test_imagem_do_cartao_so_e_publica_enquanto_aparece(jogo, telao):
    foto = _enviar(jogo, tipo="monstro", titulo="Sombra")
    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{foto['id']}/associacao",
        jogo.token_mestre,
        json={"alvoTipo": "monstro", "alvoId": "vulto-teste"},
    )
    assert _status(jogo, foto["url"], telao) == 404
    _mostrar(jogo, "monstro", "vulto-teste")
    publica = jogo.sessao(telao)["destaque"]["imagem"]
    assert publica["titulo"] == "Sombra"
    assert _status(jogo, publica["url"], telao) == 200
    assert _status(jogo, publica["url"], jogo.token_ana) == 200
    jogo.mestre.acao("sessao.telao", modo="combate")
    assert _status(jogo, publica["url"], telao) == 404


def test_celulares_abrem_o_cartao_e_revelam(jogo, telao):
    foto = _enviar(jogo, tipo="monstro", titulo="Sombra")
    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{foto['id']}/associacao",
        jogo.token_mestre,
        json={"alvoTipo": "monstro", "alvoId": "vulto-teste"},
    )
    _celulares(jogo, "monstro", "vulto-teste")
    visao = jogo.sessao(jogo.token_ana)
    assert visao["destaque"]["nome"] == "Vulto"
    assert visao["destaque"]["imagem"]["titulo"] == "Sombra"
    assert [i["titulo"] for i in visao["imagensReveladas"]] == ["Sombra"]
    assert "vulto" not in json.dumps(visao).replace("Vulto", "")
    assert jogo.sessao(telao)["destaque"] is None
    primeiro = visao["destaque"]["id"]

    _celulares(jogo, "npc", "velho-teste")
    visao = jogo.sessao(jogo.token_ana)
    assert visao["destaque"]["id"] != primeiro
    assert [n["nome"] for n in visao["npcs"]] == ["Velho Anselmo"]

    _celulares(jogo, "pista", "pista-segredo")
    visao = jogo.sessao(jogo.token_ana)
    assert visao["destaque"]["texto"] == "Há marcas no chão."
    assert [p["texto"] for p in visao["pistas"]] == ["Há marcas no chão."]
    # Escondida de novo, o cartão some junto.
    jogo.mestre.acao("revelar.pista", pistaId="pista-segredo", revelada=False)
    assert jogo.sessao(jogo.token_ana)["destaque"] is None

    jogo.mestre.acao("sessao.celulares", alvo=None)
    assert jogo.sessao()["destaqueCelulares"] is None


@pytest.mark.parametrize("por", ["acao", "rota"])
def test_esconder_a_imagem_fecha_o_cartao_e_revelar_nao_o_reabre(jogo, por):
    foto = _enviar(jogo, tipo="monstro", titulo="Sombra")
    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{foto['id']}/associacao",
        jogo.token_mestre,
        json={"alvoTipo": "monstro", "alvoId": "vulto-teste"},
    )

    def revelada(valor: bool):
        if por == "acao":
            jogo.mestre.acao("revelar.imagem", imagemId=foto["id"], revelada=valor)
        else:
            url = f"/api/imagens/{foto['id']}/revelada"
            jogo.mesa.ok("PUT", url, jogo.token_mestre, json={"revelada": valor})

    for tipo, id_ in [("monstro", "vulto-teste"), ("imagem", foto["id"])]:
        _celulares(jogo, tipo, id_)
        revelada(False)
        assert jogo.sessao(jogo.token_ana)["destaque"] is None
        assert jogo.sessao()["destaqueCelulares"] is None
        revelada(True)
        assert jogo.sessao(jogo.token_ana)["destaque"] is None


@pytest.mark.parametrize(
    ("tipo", "id_", "acao", "chave", "campo"),
    [
        ("pista", "pista-segredo", "revelar.pista", "pistaId", "revelada"),
        ("npc", "velho-teste", "revelar.npc", "npcId", "revelado"),
    ],
)
def test_esconder_pista_ou_npc_fecha_o_cartao_de_vez(jogo, tipo, id_, acao, chave, campo):
    _celulares(jogo, tipo, id_)
    jogo.mestre.acao(acao, **{chave: id_, campo: False})
    assert jogo.sessao()["destaqueCelulares"] is None
    jogo.mestre.acao(acao, **{chave: id_, campo: True})
    assert jogo.sessao(jogo.token_ana)["destaque"] is None


def test_desfazer_um_cartao_nao_reabre_o_anterior(jogo):
    def desfazer():
        [ultima, *_] = jogo.sessao()["desfazer"]
        jogo.mestre.acao("sessao.desfazer", acaoId=ultima["id"])
        return jogo.sessao()["destaqueCelulares"]

    _celulares(jogo, "npc", "velho-teste")
    _celulares(jogo, "pista", "pista-segredo")
    assert desfazer() is None
    assert jogo.sessao(jogo.token_ana)["pistas"] == []

    # Já o desfazer de fechar (ou de esconder) devolve o que o mestre tirou.
    _celulares(jogo, "pista", "pista-segredo")
    jogo.mestre.acao("sessao.celulares", alvo=None)
    assert desfazer() == {"tipo": "pista", "id": "pista-segredo"}


def test_previa_dos_celulares_e_o_que_o_jogador_recebe(jogo, telao):
    def previa():
        return jogo.mesa.ok("GET", "/api/mestre/celulares", jogo.token_mestre)

    assert previa() is None
    foto = _enviar(jogo, tipo="monstro", titulo="Sombra")
    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{foto['id']}/associacao",
        jogo.token_mestre,
        json={"alvoTipo": "monstro", "alvoId": "vulto-teste"},
    )
    _celulares(jogo, "monstro", "vulto-teste")
    assert previa() == jogo.sessao(jogo.token_ana)["destaque"]
    assert previa()["imagem"]["titulo"] == "Sombra"
    assert jogo.mesa.pedir("GET", "/api/mestre/celulares", jogo.token_ana).status_code == 403
    assert jogo.mesa.pedir("GET", "/api/mestre/celulares", telao).status_code == 403


def test_mostrar_nos_celulares_se_desfaz_de_uma_vez(jogo):
    _celulares(jogo, "npc", "velho-teste")
    [ultima, *_] = jogo.sessao()["desfazer"]
    assert ultima["descricao"] == "Mostrar nos celulares: Velho Anselmo"
    jogo.mestre.acao("sessao.desfazer", acaoId=ultima["id"])
    visao = jogo.sessao(jogo.token_ana)
    assert visao["destaque"] is None and visao["npcs"] == []


def test_cartao_de_algo_que_nao_existe_e_recusado(jogo):
    for tipo in ["cenario", "monstro", "npc", "personagem", "pista", "imagem"]:
        alvo = {"tipo": tipo, "id": "nao-existe"}
        assert jogo.mestre.recusa("sessao.telao", modo="imagem", alvo=alvo)
        assert jogo.mestre.recusa("sessao.celulares", alvo=alvo)
    assert jogo.ana.recusa("sessao.celulares", alvo=None) == "Você não tem permissão para isso."


def test_mapa_sem_imagem_vai_para_o_telao(jogo, telao):
    jogo.mestre.acao("sessao.telao", modo="mapa")
    visao = jogo.sessao(telao)
    assert (visao["modo"], visao["imagemTelao"]) == ("mapa", None)


# --- Mapa ---


def _cor(jogo, url: str, token: str, ponto: tuple[int, int]) -> tuple[int, int, int]:
    resposta = jogo.mesa.pedir("GET", url, token)
    assert resposta.status_code == 200, resposta.text
    with Image.open(io.BytesIO(resposta.content)) as aberta:
        return aberta.convert("RGB").getpixel(ponto)


def _vermelho(cor) -> bool:
    return cor[0] > 200 and cor[1] < 60


def test_mapa_so_mostra_as_areas_reveladas(jogo, telao):
    mapa = _enviar(jogo, tipo="mapa", titulo="Mapa", dados=imagem(tamanho=(400, 200)))
    jogo.mestre.acao("sessao.telao", modo="mapa", imagemId=mapa["id"])
    antes = jogo.sessao(telao)["imagemTelao"]["url"]
    assert not _vermelho(_cor(jogo, antes, telao, (50, 100)))

    esquerda = {"x": 0, "y": 0, "largura": 0.5, "altura": 1}
    jogo.mestre.acao("sessao.mapa", imagemId=mapa["id"], areas=[esquerda])
    depois = jogo.sessao(telao)["imagemTelao"]["url"]
    assert depois != antes
    for token in (telao, jogo.token_ana):
        for url in (depois, depois + "&versao=miniatura"):
            assert _vermelho(_cor(jogo, url, token, (20, 50)))
            assert not _vermelho(_cor(jogo, url, token, (300 if "mini" not in url else 250, 50)))
    # Telão aberto no navegador do mestre: a URL pública continua coberta.
    assert not _vermelho(_cor(jogo, depois, jogo.token_mestre, (300, 100)))
    # O mestre, pela URL dele, vê o mapa inteiro.
    assert _vermelho(_cor(jogo, mapa["url"], jogo.token_mestre, (300, 100)))
    # Jogador e telão não pedem o original nem a versão sem máscara.
    sem_marca = depois.split("&m=")[0]
    assert not _vermelho(_cor(jogo, sem_marca, telao, (300, 100)))
    for url in (sem_marca + "&versao=original", depois + "&versao=original"):
        assert _status(jogo, url, telao) == 403
    assert jogo.sessao()["areasMapa"] == {mapa["id"]: [esquerda]}

    [ultima, *_] = jogo.sessao()["desfazer"]
    jogo.mestre.acao("sessao.desfazer", acaoId=ultima["id"])
    assert jogo.sessao(telao)["imagemTelao"]["url"] == antes


def test_trocar_o_arquivo_do_mapa_cobre_as_areas_de_novo(jogo, telao):
    mapa = _enviar(jogo, tipo="mapa", titulo="Mapa", dados=imagem(tamanho=(400, 200)))
    outro = _enviar(jogo, tipo="mapa", titulo="Outro", dados=imagem(tamanho=(400, 200)))
    jogo.mestre.acao("sessao.telao", modo="mapa", imagemId=mapa["id"])
    tudo = {"x": 0, "y": 0, "largura": 1, "altura": 1}
    for id_ in (mapa["id"], outro["id"]):
        jogo.mestre.acao("sessao.mapa", imagemId=id_, areas=[tudo])

    jogo.mesa.ok(
        "PUT",
        f"/api/imagens/{mapa['id']}/arquivo",
        jogo.token_mestre,
        files={"arquivo": ("novo.png", imagem(tamanho=(400, 200)), "image/png")},
    )
    # O desenho é outro: o que estava à vista pode cair em cima de um segredo dele.
    assert jogo.sessao()["areasMapa"] == {outro["id"]: [tudo]}
    url = jogo.sessao(telao)["imagemTelao"]["url"]
    assert not _vermelho(_cor(jogo, url, telao, (200, 100)))


def test_areas_so_valem_para_mapa_e_saem_com_a_imagem(jogo):
    cena = _enviar(jogo, tipo="cenario")
    area = {"x": 0, "y": 0, "largura": 1, "altura": 1}
    assert jogo.mestre.recusa("sessao.mapa", imagemId=cena["id"], areas=[area])
    mapa = _enviar(jogo, tipo="mapa")
    for ruim in [area | {"largura": 0}, area | {"x": 2}, area | {"altura": -1}]:
        assert jogo.mestre.recusa("sessao.mapa", imagemId=mapa["id"], areas=[ruim])
    jogo.mestre.acao("sessao.mapa", imagemId=mapa["id"], areas=[area])
    jogo.mesa.ok("DELETE", f"/api/imagens/{mapa['id']}", jogo.token_mestre)
    assert jogo.sessao()["areasMapa"] == {}


# --- Rotas do telão ---


def test_entrada_previa_e_roteiro(jogo, telao):
    entrada = jogo.mesa.ok("GET", "/api/telao/entrada", telao)
    assert entrada == jogo.mesa.ok("GET", "/api/mestre/sala-de-jogo", jogo.token_mestre)
    assert entrada["urlJogadores"].startswith("http://192.168.0.50:3000/entrar?codigo=")
    _mostrar(jogo, "monstro", "vulto-teste")
    previa = jogo.mesa.ok("GET", "/api/mestre/telao", jogo.token_mestre)
    assert previa == jogo.sessao(telao)
    # O conteúdo de teste fica numa pasta sem `docs/`.
    assert jogo.mesa.pedir("GET", "/api/mestre/roteiro", jogo.token_mestre).status_code == 404


def test_cartao_gravado_ilegivel_vira_aviso(jogo, telao, url_banco):
    _mostrar(jogo, "monstro", "vulto-teste")
    ao_vivo_sql(url_banco, "UPDATE sessoes SET destaque_telao = '\"quebrado\"', areas_mapa = '7'")
    assert jogo.sessao(telao)["destaque"] is None
    avisos = " ".join(jogo.sessao()["avisos"])
    assert "cartão" in avisos and "mapa" in avisos


def ao_vivo_sql(url: str, comando: str) -> None:
    async def rodar() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conexao:
            await conexao.execute(text(comando))
        await engine.dispose()

    asyncio.run(rodar())


# --- Cenário e sala ---


@pytest.fixture
def duas_salas(configuracao, tmp_path):
    """A aventura de teste com uma segunda sala, sem imagem, depois do salão."""
    pasta = tmp_path / "duas-salas"
    shutil.copytree(configuracao.content_dir, pasta)
    arquivo = pasta / "adventure" / "aventura.json"
    aventura = json.loads(arquivo.read_text(encoding="utf-8"))
    publico = {"nome": "Ossuário", "textoLeitura": "Ossos.", "cenarioImagemId": None}
    mestre = {"descricao": "Fria.", "tempoMinutos": 5}
    aventura["salas"].append({"id": "sala-dois", "publico": publico, "mestre": mestre})
    arquivo.write_text(json.dumps(aventura), encoding="utf-8")
    configuracao.content_dir = pasta
    with TestClient(criar_app(configuracao)) as cliente:
        yield Mesa(cliente, configuracao)


def test_cenario_do_telao_e_sempre_o_da_sala_atual(duas_salas):
    mesa = duas_salas
    token = mesa.mestre()
    telao = mesa.telao(token)
    mesa.enviar_imagem(token, id="cenario-teste", titulo="O salão")
    mestre = ao_vivo.Aparelho(mesa, token)

    def na_tela():
        visao = mesa.ok("GET", "/api/sessao", telao)
        imagem_ = visao["imagemTelao"]
        return visao["salaAtual"] and visao["salaAtual"]["nome"], imagem_ and imagem_["titulo"]

    try:
        # Na preparação o nome da sala não vai para as telas.
        mestre.acao("sessao.iniciar")
        mestre.acao("sessao.sala", salaId="sala-teste")
        mestre.acao("sessao.telao", modo="cenario")
        assert na_tela() == ("Salão", "O salão")
        mestre.acao("sessao.sala", salaId="sala-dois")
        assert na_tela() == ("Ossuário", None)
        mestre.acao("sessao.sala", salaId="sala-teste")
        assert na_tela() == ("Salão", "O salão")
        mestre.acao("sessao.sala", salaId=None)
        assert na_tela() == (None, None)
        desfazer = mesa.ok("GET", "/api/sessao", token)["desfazer"][0]
        mestre.acao("sessao.desfazer", acaoId=desfazer["id"])
        assert na_tela() == ("Salão", "O salão")
    finally:
        mestre.fechar()
