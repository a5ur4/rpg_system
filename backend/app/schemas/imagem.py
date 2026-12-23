"""Imagens enviadas pelo mestre ou pelo jogador."""

from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

from app.schemas.base import Esquema, Id, Texto

type NomeArquivo = Annotated[
    str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", max_length=200)
]
"""Só o nome do arquivo, sem pastas."""

type TituloImagem = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class TipoImagem(StrEnum):
    CENARIO = "cenario"
    PERSONAGEM = "personagem"
    MONSTRO = "monstro"
    NPC = "npc"
    MAPA = "mapa"


class Imagem(Esquema):
    id: Id
    tipo: TipoImagem
    arquivo: NomeArquivo
    titulo: TituloImagem


class ImagemPublica(Esquema):
    """Imagem já revelada: sem o nome do arquivo em disco."""

    id: Id
    tipo: TipoImagem
    titulo: TituloImagem
    url: Texto
