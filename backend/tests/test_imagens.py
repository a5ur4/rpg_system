"""Envio, versões, troca, exclusão, associação e quem pode abrir cada imagem."""

import contextlib
import io
import random
import struct

import pytest
from PIL import Image, ImageOps

from app.servicos import imagens as arquivos_de_imagem
from app.servicos.imagens import MAXIMO_BYTES
from fichas import FICHAS
from mesa import imagem


def arquivos(mesa) -> list[str]:
    return sorted(p.name for p in (mesa.config.data_dir / "uploads").glob("*"))


def test_envio_gera_original_otimizada_e_miniatura(mesa):
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre, imagem("JPEG", (3000, 2000)), titulo="Ponte")
    assert enviada["titulo"] == "Ponte" and enviada["revelada"] is False
    assert enviada["arquivo"].endswith(".jpg") and "foto" not in enviada["arquivo"]
    assert len(arquivos(mesa)) == 3
    otimizada = mesa.pedir("GET", enviada["url"], mestre)
    assert otimizada.headers["content-type"] == "image/webp"
    assert otimizada.headers["x-content-type-options"] == "nosniff"
    assert Image.open(io.BytesIO(otimizada.content)).size == (1920, 1280)
    miniatura = mesa.pedir("GET", enviada["urlMiniatura"], mestre)
    assert Image.open(io.BytesIO(miniatura.content)).size == (320, 213)
    original = mesa.pedir("GET", f"{enviada['url']}&versao=original", mestre)
    assert Image.open(io.BytesIO(original.content)).format == "JPEG"


def test_aceita_png_jpg_e_webp_e_confere_o_tipo_real(mesa):
    mestre = mesa.mestre()
    for formato in ("PNG", "JPEG", "WEBP"):
        mesa.enviar_imagem(mestre, imagem(formato))
    antes = arquivos(mesa)
    estragada = imagem("PNG")[:60]
    for dados in (b"isto nao e uma imagem", imagem("GIF"), estragada):
        resposta = mesa.pedir(
            "POST",
            "/api/imagens",
            mestre,
            data={"tipo": "cenario", "titulo": "x"},
            files={"arquivo": ("foto.png", dados, "image/png")},
        )
        assert resposta.status_code == 422, resposta.text
        assert "PNG, JPG ou WebP" in resposta.json()["detail"]
    assert arquivos(mesa) == antes


@pytest.mark.parametrize("erro", [struct.error, TypeError, ValueError, ZeroDivisionError])
def test_exif_estragado_nao_impede_o_envio(mesa, monkeypatch, erro):
    def falhar(imagem):
        raise erro("EXIF ilegível")

    monkeypatch.setattr(ImageOps, "exif_transpose", falhar)
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre, imagem("WEBP", (40, 30)))
    otimizada = mesa.pedir("GET", enviada["url"], mestre)
    assert Image.open(io.BytesIO(otimizada.content)).size == (40, 30)


# O Pillow avisa a cada EXIF estragado que ignora: é o esperado aqui.
@pytest.mark.filterwarnings("ignore::UserWarning")
def test_arquivos_com_bytes_trocados_sao_aceitos_ou_recusados(tmp_path):
    """Nada além de `ImagemInvalida` pode escapar (viraria erro 500)."""
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x010F] = "Fabricante"
    exif.get_ifd(0x8769)[0x9286] = "comentario"
    sorteio = random.Random(1)
    for formato in ("WEBP", "JPEG", "PNG"):
        saida = io.BytesIO()
        Image.new("RGB", (40, 30), "red").save(saida, formato, exif=exif)
        for _ in range(1500):
            ruim = bytearray(saida.getvalue())
            for _ in range(sorteio.randint(1, 6)):
                ruim[sorteio.randrange(len(ruim))] = sorteio.randrange(256)
            with contextlib.suppress(arquivos_de_imagem.ImagemInvalida):
                arquivos_de_imagem.gravar(tmp_path, bytes(ruim))


@pytest.mark.parametrize("transparente", [False, True])
def test_cinza_de_16_bits_continua_cinza(mesa, transparente):
    saida = io.BytesIO()
    opcoes = {"transparency": 0} if transparente else {}
    Image.new("I;16", (30, 30), 30000).save(saida, "PNG", **opcoes)
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre, saida.getvalue())
    for url in (enviada["url"], enviada["urlMiniatura"]):
        pixel = Image.open(io.BytesIO(mesa.pedir("GET", url, mestre).content)).getpixel((15, 15))
        assert all(115 <= canal <= 119 for canal in pixel[:3]), pixel


def test_limite_de_15_mb(mesa):
    mestre = mesa.mestre()
    for tamanho in (MAXIMO_BYTES + 1, MAXIMO_BYTES + 3 * 1024 * 1024):
        resposta = mesa.pedir(
            "POST",
            "/api/imagens",
            mestre,
            data={"tipo": "cenario", "titulo": "x"},
            files={"arquivo": ("foto.png", bytes(tamanho), "image/png")},
        )
        assert resposta.status_code == 413, resposta.text


def test_jogador_e_telao_so_abrem_imagem_revelada(mesa):
    mestre = mesa.mestre()
    ana, telao = mesa.jogador("Ana"), mesa.telao(mestre)
    enviada = mesa.enviar_imagem(mestre)
    base = f"/api/imagens/{enviada['id']}/arquivo"
    enderecos = [base, enviada["url"], enviada["urlMiniatura"], f"{base}?versao=original"]
    for token in (ana, telao):
        for url in enderecos:
            assert mesa.pedir("GET", url, token).status_code == 404, url
        assert mesa.ok("GET", "/api/imagens/visiveis", token) == []

    url_revelar = f"/api/imagens/{enviada['id']}/revelada"
    assert mesa.ok("PUT", url_revelar, mestre, json={"revelada": True})["revelada"] is True
    for token in (ana, telao):
        assert mesa.pedir("GET", enviada["url"], token).status_code == 200
        assert mesa.pedir("GET", enviada["urlMiniatura"], token).status_code == 200
        # O original pode ter metadados da foto: é só do mestre.
        assert mesa.pedir("GET", f"{base}?versao=original", token).status_code == 403
        [publica] = mesa.ok("GET", "/api/imagens/visiveis", token)
        assert set(publica) == {"id", "tipo", "titulo", "url"}
    mesa.ok("PUT", url_revelar, mestre, json={"revelada": False})
    assert mesa.pedir("GET", enviada["url"], ana).status_code == 404


def test_cookie_do_login_abre_imagem_em_tag_img(mesa):
    enviada = mesa.enviar_imagem(mesa.mestre())
    mesa.mestre()
    assert mesa.cliente.get(enviada["url"]).status_code == 200
    mesa.cliente.cookies.clear()
    assert mesa.cliente.get(enviada["url"]).status_code == 401
    mesa.mestre()
    # O cookie só serve para abrir arquivos: as rotas que mudam algo exigem o cabeçalho.
    assert mesa.cliente.delete(f"/api/imagens/{enviada['id']}").status_code == 401


def test_retrato_do_proprio_personagem(mesa):
    ana, bia, mestre = mesa.jogador("Ana"), mesa.jogador("Bia"), mesa.mestre()
    corpo = {"escolhas": FICHAS["barbaro"]}
    ficha = mesa.ok("POST", "/api/personagens", ana, json=corpo)["personagem"]
    url = f"/api/personagens/{ficha['id']}/retrato"

    def envio(cor):
        return {"arquivo": ("eu.png", imagem(cor=cor), "image/png")}

    assert mesa.pedir("POST", url, bia, files=envio("red")).status_code == 403
    com_retrato = mesa.ok("POST", url, ana, files=envio("red"))
    primeiro = com_retrato["retratoImagemId"]
    assert mesa.pedir("GET", f"/api/imagens/{primeiro}/arquivo", bia).status_code == 200
    [publica] = mesa.ok("GET", "/api/imagens/visiveis", bia)
    assert publica["tipo"] == "personagem" and publica["titulo"].startswith("Retrato de ")

    segundo = mesa.ok("POST", url, ana, files=envio("blue"))["retratoImagemId"]
    assert segundo != primeiro
    assert [i["id"] for i in mesa.ok("GET", "/api/imagens", mestre)] == [segundo]
    assert len(arquivos(mesa)) == 3
    assert mesa.ok("DELETE", url, ana)["retratoImagemId"] is None
    assert arquivos(mesa) == []


def test_troca_titulo_e_exclusao(mesa):
    mestre = mesa.mestre()
    enviada = mesa.enviar_imagem(mestre)
    url = f"/api/imagens/{enviada['id']}"
    mudada = mesa.ok("PATCH", url, mestre, json={"titulo": "Novo", "tipo": "mapa"})
    assert (mudada["titulo"], mudada["tipo"]) == ("Novo", "mapa")
    antes = arquivos(mesa)
    trocada = mesa.ok(
        "PUT",
        f"{url}/arquivo",
        mestre,
        files={"arquivo": ("n.webp", imagem("WEBP", cor="blue"), "image/webp")},
    )
    assert trocada["id"] == enviada["id"] and trocada["url"] != enviada["url"]
    assert len(arquivos(mesa)) == 3 and not set(arquivos(mesa)) & set(antes)
    mesa.ok("PUT", f"{url}/revelada", mestre, json={"revelada": True})
    mesa.ok("DELETE", url, mestre)
    assert arquivos(mesa) == [] and mesa.ok("GET", "/api/imagens", mestre) == []
    assert mesa.ok("GET", "/api/sessao", mestre)["imagensReveladas"] == []
    assert mesa.pedir("GET", f"{url}/arquivo", mestre).status_code == 404


def test_associa_a_sala_monstro_npc_e_personagem(mesa):
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    ficha = mesa.ok("POST", "/api/personagens", ana, json={})["personagem"]
    enviada = mesa.enviar_imagem(mestre, tipo="personagem")
    url = f"/api/imagens/{enviada['id']}/associacao"
    for tipo, alvo in [
        ("sala", "sala-teste"),
        ("monstro", "vulto-teste"),
        ("npc", "velho-teste"),
        ("personagem", ficha["id"]),
    ]:
        mesa.ok("PUT", url, mestre, json={"alvoTipo": tipo, "alvoId": alvo})
    [lida] = mesa.ok("GET", "/api/imagens", mestre)
    assert {a["alvoTipo"] for a in lida["associacoes"]} == {"sala", "monstro", "npc", "personagem"}
    assert mesa.ok("GET", "/api/monstros/vulto-teste", mestre)["publico"]["imagemId"] == lida["id"]
    sala = mesa.ok("GET", "/api/mestre/aventura", mestre)["salas"][0]
    assert sala["publico"]["cenarioImagemId"] == lida["id"]
    assert mesa.ok("GET", f"/api/personagens/{ficha['id']}", ana)["retratoImagemId"] == lida["id"]

    mesa.ok("DELETE", f"{url}?alvoTipo=monstro&alvoId=vulto-teste", mestre)
    monstro = mesa.ok("GET", "/api/monstros/vulto-teste", mestre)
    assert monstro["publico"]["imagemId"] == "monstro-teste"
    falta = mesa.pedir("PUT", url, mestre, json={"alvoTipo": "sala", "alvoId": "nao-existe"})
    assert falta.status_code == 404


def test_ocupa_o_lugar_de_uma_imagem_esperada_pela_aventura(mesa):
    mestre = mesa.mestre()
    esperadas = mesa.ok("GET", "/api/imagens/esperadas", mestre)
    assert {e["id"] for e in esperadas} == {"cenario-teste", "monstro-teste", "npc-teste"}
    assert mesa.enviar_imagem(mestre, id="cenario-teste")["id"] == "cenario-teste"
    enviadas = mesa.ok("GET", "/api/imagens/esperadas", mestre)
    assert [e["id"] for e in enviadas if e["enviada"]] == ["cenario-teste"]
    for id_, status in [("cenario-teste", 409), ("qualquer-coisa", 422)]:
        resposta = mesa.pedir(
            "POST",
            "/api/imagens",
            mestre,
            data={"tipo": "cenario", "titulo": "x", "id": id_},
            files={"arquivo": ("f.png", imagem(), "image/png")},
        )
        assert resposta.status_code == status, resposta.text
