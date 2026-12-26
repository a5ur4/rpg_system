"""Confere, reduz e guarda as imagens enviadas.

Tudo aqui é trabalho pesado e síncrono: as rotas chamam com `asyncio.to_thread`.
Cada imagem tem três arquivos: o original, a versão otimizada e a miniatura (WebP). Os
dois últimos saem sem metadados (uma foto de celular pode trazer o local onde foi tirada).
"""

import io
import uuid
from enum import StrEnum
from pathlib import Path

from PIL import Image, ImageMath, ImageOps

MAXIMO_BYTES = 15 * 1024 * 1024
MAXIMO_PIXELS = 50_000_000
# Formato real do arquivo (MPO é o JPEG de várias fotos de alguns celulares).
EXTENSOES = {"PNG": "png", "JPEG": "jpg", "MPO": "jpg", "WEBP": "webp"}


class Versao(StrEnum):
    OTIMIZADA = "otimizada"
    MINIATURA = "miniatura"
    ORIGINAL = "original"


TAMANHOS = {Versao.OTIMIZADA: 1920, Versao.MINIATURA: 320}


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


def _em_pe(imagem: Image.Image) -> Image.Image:
    """Aplica a orientação do EXIF; se ele estiver ilegível, a imagem entra sem girar."""
    try:
        return ImageOps.exif_transpose(imagem)
    except Exception:  # o Pillow levanta struct.error, TypeError e outros
        return imagem


def gravar(pasta: Path, dados: bytes) -> str:
    """Valida pelo conteúdo (não pela extensão), grava as três versões e devolve o nome."""
    try:
        with Image.open(io.BytesIO(dados), formats=("PNG", "JPEG", "WEBP")) as imagem:
            # O Pillow só deixa `format` vazio em imagem que não veio de um arquivo.
            extensao = EXTENSOES[imagem.format or ""]
            if imagem.width * imagem.height > MAXIMO_PIXELS:
                raise ImagemInvalida("Imagem grande demais: o limite é de 50 megapixels.")
            imagem.load()
            direita = _em_8_bits(_em_pe(imagem))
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
    (pasta / arquivo).write_bytes(dados)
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
