"""Tabelas. Só tipos genéricos do SQLAlchemy, para valer também no PostgreSQL.

As colunas JSON guardam objetos validados pelos schemas de `app.schemas`.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.tipos import DataHoraUTC


def agora() -> datetime:
    return datetime.now(UTC)


class ImagemDB(Base):
    __tablename__ = "imagens"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20))
    arquivo: Mapped[str] = mapped_column(String(200))
    titulo: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)


class PersonagemDB(Base):
    __tablename__ = "personagens"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    jogador: Mapped[str | None] = mapped_column(String(80))
    # Sem chave estrangeira (vale para todo id de imagem): ela pode vir de `content/`.
    retrato_imagem_id: Mapped[str | None] = mapped_column(String(80))
    finalizado: Mapped[bool] = mapped_column(default=False)
    escolhas: Mapped[dict[str, Any]] = mapped_column(JSON)
    derivados: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    estado: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    atualizado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora, onupdate=agora)


class SessaoDB(Base):
    __tablename__ = "sessoes"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    situacao: Mapped[str] = mapped_column(String(20), default="preparacao")
    sala_atual_id: Mapped[str | None] = mapped_column(String(80))
    modo_telao: Mapped[str] = mapped_column(String(20), default="espera")
    imagem_telao_id: Mapped[str | None] = mapped_column(String(80))
    imagens_reveladas: Mapped[list[str]] = mapped_column(JSON, default=list)
    pistas_reveladas: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    npcs_revelados: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    # Vazio é o padrão de `DadosVirtuais`: tudo desligado.
    dados_virtuais: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    iniciativa: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    rodada: Mapped[int] = mapped_column(default=0)
    turno_combatente_id: Mapped[str | None] = mapped_column(String(80))


class EventoDB(Base):
    """Registro de eventos e rolagens, em ordem de chegada."""

    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[str] = mapped_column(ForeignKey("sessoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    visibilidade: Mapped[str] = mapped_column(String(10))
    dados: Mapped[dict[str, Any]] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)
