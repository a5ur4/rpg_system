"""Confere, reduz e guarda as imagens enviadas.

Tudo aqui é trabalho pesado e síncrono: as rotas chamam com `asyncio.to_thread`.
Cada imagem tem três arquivos: o original, a versão otimizada e a miniatura (WebP). Os
dois últimos saem sem metadados (uma foto de celular pode trazer o local onde foi tirada).
"""

import io
import uuid
from enum import StrEnum
from pathlib import Path

from PIL import Image, ImageOps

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


def gravar(pasta: Path, dados: bytes) -> str:
    """Valida pelo conteúdo (não pela extensão), grava as três versões e devolve o nome."""
    try:
        with Image.open(io.BytesIO(dados), formats=("PNG", "JPEG", "WEBP")) as imagem:
            extensao = EXTENSOES[imagem.format]
            if imagem.width * imagem.height > MAXIMO_PIXELS:
                raise ImagemInvalida("Imagem grande demais: o limite é de 50 megapixels.")
            imagem.load()
            direita = ImageOps.exif_transpose(imagem)
            transparente = direita.has_transparency_data
            direita = direita.convert("RGBA" if transparente else "RGB")
    except ImagemInvalida:
        raise
    except (OSError, SyntaxError, ValueError, KeyError, Image.DecompressionBombError) as erro:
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


def apagar(pasta: Path, arquivo: str) -> None:
    for versao in Versao:
        (pasta / nome_da_versao(arquivo, versao)).unlink(missing_ok=True)
