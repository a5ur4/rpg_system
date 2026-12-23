"""Aventura e salas. Só `publico` pode chegar a jogadores e telão."""

from enum import StrEnum
from typing import Annotated

from pydantic import Field

from app.schemas.base import (
    Atributo,
    Esquema,
    Id,
    IdImagem,
    IdMonstro,
    IdNpc,
    IdPericia,
    IdSala,
    Texto,
)


class Teste(Esquema):
    descricao: Texto
    atributo: Atributo
    pericia_id: IdPericia | None = None
    cd: Annotated[int, Field(ge=1, le=30)]
    sucesso: Texto
    falha: str = ""


class Pista(Esquema):
    id: Id
    texto: Texto
    essencial: bool = False
    como_obter: Annotated[list[Texto], Field(min_length=1)]


class MonstroEncontro(Esquema):
    monstro_id: IdMonstro
    quantidade: Annotated[int, Field(ge=1)]


class DificuldadeEncontro(StrEnum):
    BAIXA = "baixa"
    MODERADA = "moderada"
    ALTA = "alta"


class Encontro(Esquema):
    id: Id
    nome: Texto
    descricao: Texto
    dificuldade: DificuldadeEncontro | None = None
    opcional: bool = False
    monstros: list[MonstroEncontro] = []
    npcs: list[IdNpc] = []
    saida_sem_combate: str = ""


class Saida(Esquema):
    sala_id: IdSala
    descricao: Texto


class SalaPublico(Esquema):
    nome: Texto
    texto_leitura: Texto
    """Texto para o mestre ler em voz alta."""
    cenario_imagem_id: IdImagem | None = None


class SalaMestre(Esquema):
    descricao: Texto
    notas: str = ""
    testes: list[Teste] = []
    pistas: list[Pista] = []
    encontros: list[Encontro] = []
    saidas: list[Saida] = []
    tempo_minutos: Annotated[int, Field(ge=1)]
    se_travar: str = ""


class Sala(Esquema):
    id: Id
    publico: SalaPublico
    mestre: SalaMestre


class Aventura(Esquema):
    id: Id
    nome: Texto
    premissa: Texto
    """Resumo que os jogadores podem ler."""
    notas_mestre: str = ""
    salas: Annotated[list[Sala], Field(min_length=1)]
