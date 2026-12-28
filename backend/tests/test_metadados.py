"""O que fica em `uploads/` não leva a localização nem outros metadados da foto."""

import io
import random
import struct

import pytest
from PIL import (
    Image,
    ImageChops,
    ImageCms,
    ImageOps,
    ImageStat,
    JpegImagePlugin,
    PngImagePlugin,
)

from app.servicos import imagens as arquivos_de_imagem
from app.servicos.imagens import MAXIMO_BYTES, Versao, nome_da_versao
from fichas import FICHAS

SEGREDO = b"SEGREDO-DA-FOTO"
GIRAR_90 = 6
XMP = (
    b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
    b'xmlns:dc="http://purl.org/dc/elements/1.1/" dc:source="SEGREDO-DA-FOTO"/>'
    b"</rdf:RDF></x:xmpmeta>"
)


def exif_com_gps(orientacao: int = 1) -> Image.Exif:
    exif = Image.Exif()
    exif[0x0112] = orientacao
    exif[0x010F] = SEGREDO.decode()  # fabricante
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2] = "S", (23.0, 33.0, 1.0)
    gps[3], gps[4] = "W", (46.0, 38.0, 2.0)
    return exif


def desenho(tamanho=(64, 48)) -> Image.Image:
    """Metade esquerda vermelha, direita azul, com um degradê: mostra giro e recompressão."""
    largura, altura = tamanho
    imagem = Image.new("RGB", tamanho, (200, 0, 0))
    imagem.paste((0, 0, 200), (largura // 2, 0, largura, altura))
    for x in range(largura):
        for y in range(0, altura, 3):
            imagem.putpixel((x, y), (x * 3 % 256, y * 5 % 256, (x + y) % 256))
    return imagem


def degrade() -> Image.Image:
    """Como o `desenho`, mas suave como uma foto: serve para medir a perda da recompressão."""
    imagem = Image.merge("RGB", [Image.linear_gradient("L").resize((64, 48))] * 3)
    imagem.paste((200, 0, 0), (0, 0, 32, 48), Image.new("L", (32, 48), 190))
    imagem.paste((0, 0, 200), (32, 0, 64, 48), Image.new("L", (32, 48), 190))
    return imagem


def salvar(imagem: Image.Image, formato: str, **opcoes) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, formato, **opcoes)
    return saida.getvalue()


def foto(formato: str, orientacao: int = 1, imagem: Image.Image | None = None, **opcoes) -> bytes:
    """Uma imagem com tudo o que um celular ou editor costuma guardar junto."""
    opcoes |= {"exif": exif_com_gps(orientacao)}
    if formato == "PNG":
        texto = PngImagePlugin.PngInfo()
        texto.add_text("Comment", SEGREDO.decode())
        texto.add_text("Local", SEGREDO.decode(), zip=True)
        texto.add_itxt("XML:com.adobe.xmp", XMP.decode())
        opcoes["pnginfo"] = texto
    else:
        opcoes["xmp"] = XMP
    if formato == "JPEG":
        opcoes["comment"] = SEGREDO
    return salvar(imagem or desenho(), formato, **opcoes)


def gravada(pasta, dados: bytes) -> bytes:
    """O arquivo original que ficou no disco."""
    return (pasta / arquivos_de_imagem.gravar(pasta, dados)).read_bytes()


def abrir(dados: bytes) -> Image.Image:
    imagem = Image.open(io.BytesIO(dados))
    imagem.load()
    return imagem


def sem_metadados(dados: bytes) -> None:
    assert SEGREDO not in dados
    imagem = abrir(dados)
    assert dict(imagem.getexif()) == {}
    assert not {"exif", "xmp", "comment", "XML:com.adobe.xmp", "Comment", "Local"} & set(
        imagem.info
    )


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_nenhuma_versao_guarda_metadados_e_o_original_nao_e_recomprimido(tmp_path, formato):
    enviada = foto(formato)
    assert SEGREDO in enviada and abrir(enviada).getexif().get_ifd(0x8825)
    nome = arquivos_de_imagem.gravar(tmp_path, enviada)
    for versao in Versao:
        sem_metadados((tmp_path / nome_da_versao(nome, versao)).read_bytes())
    original = abrir((tmp_path / nome).read_bytes())
    assert original.format == formato
    assert original.tobytes() == abrir(enviada).tobytes()


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_orientacao_do_exif_vale_para_todas_as_versoes(tmp_path, formato):
    enviada = foto(formato, GIRAR_90, degrade())
    nome = arquivos_de_imagem.gravar(tmp_path, enviada)
    esperada = abrir(enviada).transpose(Image.Transpose.ROTATE_270)
    for versao in Versao:
        dados = (tmp_path / nome_da_versao(nome, versao)).read_bytes()
        sem_metadados(dados)
        imagem = abrir(dados).convert("RGB")
        assert imagem.size == (48, 64), versao
        # Em cima o que era a metade esquerda (vermelha), embaixo a direita (azul).
        alto, baixo = imagem.getpixel((24, 10)), imagem.getpixel((24, 54))
        assert alto[0] > alto[2] and baixo[2] > baixo[0], (versao, alto, baixo)
    assert abrir((tmp_path / nome).read_bytes()).format == formato
    original = abrir((tmp_path / nome).read_bytes()).convert("RGB")
    assert max(ImageStat.Stat(ImageChops.difference(original, esperada)).mean) < 3


@pytest.mark.parametrize("orientacao", range(2, 9))
def test_cada_orientacao_gira_como_o_exif_manda(tmp_path, orientacao):
    enviada = foto("PNG", orientacao)
    esperada = ImageOps.exif_transpose(abrir(enviada))
    original = abrir(gravada(tmp_path, enviada))
    assert original.size == esperada.size
    assert original.convert("RGB").tobytes() == esperada.convert("RGB").tobytes()


def exif_com_etiqueta_em_texto(etiqueta: int) -> bytes:
    """Orientação 6 legível ao lado de uma etiqueta numérica gravada como texto (ASCII):
    o `exif_transpose` do Pillow não consegue reescrever este EXIF."""
    valores = 8 + 2 + 3 * 12 + 4  # depois do cabeçalho TIFF e das três entradas
    return (
        b"Exif\0\0II*\0"
        + struct.pack("<IH", 8, 3)
        + struct.pack("<HHII", 0x010F, 2, len(SEGREDO) + 1, valores)
        + struct.pack("<HHIHH", 0x0112, 3, 1, GIRAR_90, 0)
        + struct.pack("<HHI4s", etiqueta, 2, 3, b"72\0")
        + struct.pack("<I", 0)
        + SEGREDO
        + b"\0"
    )


@pytest.mark.parametrize("etiqueta", [0x011A, 0x0128])  # XResolution e ResolutionUnit
@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_gira_mesmo_com_outra_etiqueta_do_exif_estragada(tmp_path, formato, etiqueta):
    enviada = salvar(degrade(), formato, exif=exif_com_etiqueta_em_texto(etiqueta))
    assert abrir(enviada).getexif()[0x0112] == GIRAR_90
    nome = arquivos_de_imagem.gravar(tmp_path, enviada)
    for versao in Versao:
        dados = (tmp_path / nome_da_versao(nome, versao)).read_bytes()
        sem_metadados(dados)
        imagem = abrir(dados).convert("RGB")
        assert imagem.size == (48, 64), versao
        alto, baixo = imagem.getpixel((24, 10)), imagem.getpixel((24, 54))
        assert alto[0] > alto[2] and baixo[2] > baixo[0], (versao, alto, baixo)


@pytest.mark.parametrize("codigo", [0xE1, 0xEF, 0xFE])
def test_jpeg_com_byte_estragado_continua_abrindo(tmp_path, codigo):
    """Um FF00 dos dados comprimidos vira o que parece o começo de outro bloco."""
    ruido = Image.frombytes("RGB", (64, 48), random.Random(1).randbytes(64 * 48 * 3))
    enviada = bytearray(foto("JPEG", imagem=ruido, quality=95))
    enviada[enviada.index(b"\xff\x00", enviada.index(b"\xff\xda")) + 1] = codigo
    enviada = bytes(enviada)
    esperada = abrir(enviada).convert("RGB")  # o Pillow aceita o arquivo estragado
    dados = gravada(tmp_path, enviada)
    sem_metadados(dados)
    original = abrir(dados).convert("RGB")
    assert original.size == esperada.size
    assert max(ImageStat.Stat(ImageChops.difference(original, esperada)).mean) < 3


def test_png_e_webp_sem_perdas_girados_continuam_sem_perdas(tmp_path):
    esperada = desenho().transpose(Image.Transpose.ROTATE_270)
    for formato, opcoes in (("PNG", {}), ("WEBP", {"lossless": True})):
        original = abrir(gravada(tmp_path, foto(formato, GIRAR_90, **opcoes)))
        assert original.convert("RGB").tobytes() == esperada.tobytes(), formato


def test_jpeg_4_2_2_girado_nao_reduz_a_cor_de_novo(tmp_path):
    original = abrir(gravada(tmp_path, foto("JPEG", GIRAR_90, subsampling=1)))
    assert JpegImagePlugin.get_sampling(original) == 0


@pytest.mark.parametrize("subamostragem", [0, 2])
def test_jpeg_girado_mantem_a_qualidade_do_enviado(tmp_path, subamostragem):
    enviada = foto("JPEG", GIRAR_90, quality=97, subsampling=subamostragem, progressive=True)
    original = abrir(gravada(tmp_path, enviada))
    assert original.quantization == abrir(enviada).quantization
    assert original.layer == abrir(enviada).layer


def test_jpeg_girado_muito_detalhado_e_aceito(tmp_path):
    """Ruído em qualidade máxima: o arquivo passa de 2 bytes por pixel."""
    ruido = Image.merge("RGB", [Image.effect_noise((400, 300), 200) for _ in range(3)])
    enviada = salvar(ruido, "JPEG", quality=100, subsampling=0, exif=exif_com_gps(GIRAR_90))
    assert len(enviada) > 2 * 400 * 300
    original = abrir(gravada(tmp_path, enviada))
    assert original.size == (300, 400)


def test_perfil_de_cor_fica(tmp_path):
    perfil = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    for formato in ("JPEG", "PNG", "WEBP"):
        for orientacao in (1, GIRAR_90):
            dados = gravada(tmp_path, foto(formato, orientacao, icc_profile=perfil))
            assert abrir(dados).info["icc_profile"] == perfil, (formato, orientacao)


@pytest.mark.parametrize("orientacao", [1, GIRAR_90])
def test_transparencia_e_16_bits_ficam_no_original(tmp_path, orientacao):
    paleta = Image.new("P", (20, 10), 1)
    paleta.putpalette([255, 0, 0, 0, 255, 0])
    for enviada, opcoes in (
        (Image.new("RGBA", (20, 10), (1, 2, 3, 90)), {}),
        (paleta, {"transparency": 1}),
        (Image.new("I;16", (20, 10), 30000), {}),
        (Image.new("L", (20, 10), 7), {"transparency": 7}),
    ):
        dados = gravada(tmp_path, foto("PNG", orientacao, enviada, **opcoes))
        original = abrir(dados)
        assert original.mode == enviada.mode, enviada.mode
        assert original.getpixel((0, 0)) == enviada.getpixel((0, 0)), enviada.mode
        assert original.info.get("transparency") == opcoes.get("transparency"), enviada.mode
        sem_metadados(dados)


def test_webp_com_perdas_e_transparencia_fica_igual(tmp_path):
    enviada = foto("WEBP", 1, Image.new("RGBA", (20, 10), (1, 2, 3, 90)))
    assert b"ALPH" in enviada
    dados = gravada(tmp_path, enviada)
    assert abrir(dados).tobytes() == abrir(enviada).tobytes()
    sem_metadados(dados)


@pytest.mark.parametrize("formato", ["PNG", "WEBP"])
def test_animacao_continua_no_original(tmp_path, formato):
    quadros = [Image.new("RGB", (20, 10), cor) for cor in ("red", "blue")]
    enviada = foto(formato, 1, quadros[0], save_all=True, append_images=quadros[1:])
    dados = gravada(tmp_path, enviada)
    assert abrir(dados).n_frames == 2
    assert SEGREDO not in dados


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_o_que_vem_depois_do_fim_da_imagem_sai(tmp_path, formato):
    """Há celulares que penduram ali um vídeo ou outra foto, com a localização junto."""
    sem_metadados(gravada(tmp_path, foto(formato) + b"ftypmp42" + SEGREDO))


def test_mpo_guarda_so_a_primeira_foto_sem_metadados(tmp_path):
    enviada = salvar(
        desenho(),
        "MPO",
        save_all=True,
        append_images=[desenho().rotate(180)],
        exif=exif_com_gps(),
    )
    assert abrir(enviada).format == "MPO"
    dados = gravada(tmp_path, enviada)
    sem_metadados(dados)
    assert abrir(dados).format == "JPEG"
    assert abrir(dados).tobytes() == abrir(enviada).tobytes()


@pytest.mark.parametrize("formato", ["JPEG", "PNG", "WEBP"])
def test_exif_ilegivel_tambem_sai(tmp_path, formato):
    enviada = salvar(desenho(), formato, exif=b"Exif\0\0isto nao e um TIFF " + SEGREDO)
    assert SEGREDO in enviada
    dados = gravada(tmp_path, enviada)
    assert SEGREDO not in dados
    assert abrir(dados).tobytes() == abrir(enviada).tobytes()


def test_original_girado_nao_passa_do_limite_do_envio(tmp_path, monkeypatch):
    """O backup recusa arquivo acima do limite: girar não pode criar um que não volta."""
    enviada = foto("WEBP", GIRAR_90, desenho((200, 150)), quality=5)
    limite = len(enviada)
    assert limite < MAXIMO_BYTES
    monkeypatch.setattr(arquivos_de_imagem, "MAXIMO_BYTES", limite)
    dados = gravada(tmp_path, enviada)
    assert len(dados) <= limite
    assert abrir(dados).height > abrir(dados).width


def test_todo_caminho_que_grava_imagem_sai_limpo(mesa):
    """Envio e troca do mestre e retrato do jogador; o original baixado também."""
    mestre, ana = mesa.mestre(), mesa.jogador("Ana")
    ficha = mesa.ok("POST", "/api/personagens", ana, json={"escolhas": FICHAS["barbaro"]})
    pasta = mesa.config.data_dir / "uploads"

    def envio(formato):
        return {"arquivo": ("eu.jpg", foto(formato, GIRAR_90), "image/jpeg")}

    def conferir():
        nomes = list(pasta.glob("*"))
        assert nomes
        for caminho in nomes:
            sem_metadados(caminho.read_bytes())

    enviada = mesa.enviar_imagem(mestre, foto("JPEG"))
    conferir()
    mesa.ok("PUT", f"/api/imagens/{enviada['id']}/arquivo", mestre, files=envio("WEBP"))
    conferir()
    url = f"/api/personagens/{ficha['personagem']['id']}/retrato"
    retrato = mesa.ok("POST", url, ana, files=envio("JPEG"))["retratoImagemId"]
    conferir()
    baixado = mesa.pedir("GET", f"/api/imagens/{retrato}/arquivo?versao=original", mestre)
    sem_metadados(baixado.content)
    assert abrir(baixado.content).size == (48, 64)
