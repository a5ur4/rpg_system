"""Confere, reduz e guarda as imagens enviadas.

Tudo aqui é trabalho pesado e síncrono: as rotas chamam com `asyncio.to_thread`.
Cada imagem tem três arquivos: o original, a versão otimizada e a miniatura (WebP). Os
três saem sem metadados (uma foto de celular pode trazer o local onde foi tirada).
"""

import io
import uuid
from enum import StrEnum
from pathlib import Path

from PIL import ExifTags, Image, ImageMath, JpegImagePlugin

from app.servicos.metadados import sem_metadados

MAXIMO_BYTES = 15 * 1024 * 1024
MAXIMO_PIXELS = 50_000_000
# Formato real do arquivo (MPO é o JPEG de várias fotos de alguns celulares).
EXTENSOES = {"PNG": "png", "JPEG": "jpg", "MPO": "jpg", "WEBP": "webp"}


class Versao(StrEnum):
    OTIMIZADA = "otimizada"
    MINIATURA = "miniatura"
    ORIGINAL = "original"


TAMANHOS = {Versao.OTIMIZADA: 1920, Versao.MINIATURA: 320}
# O que fazer para deixar em pé, por valor da orientação do EXIF (1 já está).
_GIROS = {
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_270,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_90,
}


class ImagemInvalida(ValueError):
    pass


def nome_da_versao(arquivo: str, versao: Versao) -> str:
    if versao == Versao.ORIGINAL:
        return arquivo
    return f"{Path(arquivo).stem}-{versao.value}.webp"


def _em_8_bits(imagem: Image.Image) -> Image.Image:
    """Cinza de 16 bits para 8: sem isto o `convert` corta em 255 e a imagem fica branca."""
    if not imagem.mode.startswith("I"):
        return imagem
    inteiros = imagem.convert("I")
    cinza = inteiros.point(lambda v: v * (1 / 256)).convert("L")
    transparente = cinza.info.pop("transparency", None)
    if transparente is not None:
        alfa = ImageMath.lambda_eval(
            lambda m: m["convert"](m["notequal"](m["v"], transparente) * 255, "L"), v=inteiros
        )
        cinza.putalpha(alfa)
    return cinza


def _giro(imagem: Image.Image) -> Image.Transpose | None:
    """O giro que a orientação do EXIF pede; sem orientação legível, nenhum.

    Só essa etiqueta é lida: o `ImageOps.exif_transpose` reescreve o EXIF inteiro e desiste
    do giro quando outra etiqueta está estragada.
    """
    try:
        return _GIROS.get(imagem.getexif().get(ExifTags.Base.Orientation, 1))
    except Exception:  # o Pillow levanta struct.error, TypeError e outros
        return None


def _mesmo_desenho(dados: bytes, imagem: Image.Image) -> bool:
    """Se o arquivo sem os blocos ainda é a imagem enviada.

    Num JPEG com um byte estragado nos dados comprimidos, o falso bloco leva junto o resto.
    """
    try:
        with Image.open(io.BytesIO(dados)) as limpa:
            return limpa.tobytes() == imagem.tobytes()
    except Exception:  # nem abre
        return False


def _regravar(imagem: Image.Image, em_pe: Image.Image, dados: bytes) -> bytes:
    """O original gravado de novo, já em pé e no mesmo formato, para quando só tirar os
    blocos não basta.

    Uma animação fica só com o primeiro quadro.
    """
    formato = "PNG"
    opcoes: dict = {}
    if isinstance(imagem, JpegImagePlugin.JpegImageFile):
        formato = "JPEG"
        amostragem = JpegImagePlugin.get_sampling(imagem)
        opcoes = {
            # As tabelas do enviado: a perda da segunda compressão não se vê.
            "qtables": imagem.quantization,
            # 4:2:2 (1) reduz a cor só na horizontal: deitada, perderia de novo.
            "subsampling": 0 if amostragem in (-1, 1) else amostragem,
            # Sem `optimize` nem `progressive`: com eles o codificador exige a saída inteira
            # num buffer estimado, e uma foto muito detalhada seria recusada.
        }
    elif imagem.format == "WEBP":
        formato = "WEBP"
        opcoes = {"lossless": True} if b"VP8L" in dados else {"quality": 95}
    opcoes["icc_profile"] = imagem.info.get("icc_profile")
    copia = em_pe.copy()
    copia.info = {k: v for k, v in em_pe.info.items() if k == "transparency"}
    while True:
        saida = io.BytesIO()
        copia.save(saida, formato, **opcoes)
        # Acima do limite do envio o backup não poderia ser restaurado.
        if saida.tell() <= MAXIMO_BYTES:
            return saida.getvalue()
        copia = copia.resize((copia.width * 4 // 5, copia.height * 4 // 5))


def gravar(pasta: Path, dados: bytes) -> str:
    """Valida pelo conteúdo (não pela extensão), grava as três versões e devolve o nome."""
    try:
        with Image.open(io.BytesIO(dados), formats=("PNG", "JPEG", "WEBP")) as imagem:
            # O Pillow só deixa `format` vazio em imagem que não veio de um arquivo.
            extensao = EXTENSOES[imagem.format or ""]
            if imagem.width * imagem.height > MAXIMO_PIXELS:
                raise ImagemInvalida("Imagem grande demais: o limite é de 50 megapixels.")
            imagem.load()
            giro = _giro(imagem)
            em_pe = imagem if giro is None else imagem.transpose(giro)
            formato = imagem.format or ""
            # Sem giro, o original é o arquivo enviado, só que sem os metadados.
            original = sem_metadados(dados, formato) if giro is None else None
            if original is None or not _mesmo_desenho(original, imagem):
                original = sem_metadados(_regravar(imagem, em_pe, dados), formato)
            direita = _em_8_bits(em_pe)
            transparente = direita.has_transparency_data
            direita = direita.convert("RGBA" if transparente else "RGB")
    except ImagemInvalida:
        raise
    except Exception as erro:  # arquivo de fora: qualquer falha ao decodificar é dele
        raise ImagemInvalida(
            "Envie uma imagem PNG, JPG ou WebP que não esteja estragada."
        ) from erro

    arquivo = f"{uuid.uuid4().hex}.{extensao}"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / arquivo).write_bytes(original)
    for versao, lado in TAMANHOS.items():
        copia = direita.copy()
        copia.thumbnail((lado, lado))
        copia.info = {}
        copia.save(pasta / nome_da_versao(arquivo, versao), "WEBP", quality=82)
    return arquivo


def cobrir(caminho: Path, areas: list[tuple[float, float, float, float]]) -> bytes:
    """O mapa com tudo coberto, menos as `areas` (x, y, largura e altura, em frações)."""
    with Image.open(caminho) as imagem:
        original = imagem.convert("RGB")
    largura, altura = original.size
    coberto = Image.new("RGB", original.size, (20, 16, 13))
    for x, y, w, h in areas:
        caixa = (
            round(x * largura),
            round(y * altura),
            round(min(1.0, x + w) * largura),
            round(min(1.0, y + h) * altura),
        )
        if caixa[2] > caixa[0] and caixa[3] > caixa[1]:
            coberto.paste(original.crop(caixa), caixa)
    saida = io.BytesIO()
    coberto.save(saida, "WEBP", quality=82)
    return saida.getvalue()


def apagar(pasta: Path, arquivo: str) -> None:
    for versao in Versao:
        (pasta / nome_da_versao(arquivo, versao)).unlink(missing_ok=True)
