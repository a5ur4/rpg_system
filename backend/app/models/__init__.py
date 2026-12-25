"""Tabelas. Só tipos genéricos do SQLAlchemy, para valer também no PostgreSQL.

As colunas JSON guardam objetos validados pelos schemas de `app.schemas`.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, String, text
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
    enviado_por: Mapped[str | None] = mapped_column(String(80))
    """Id do jogador que enviou; nulo quando foi o mestre."""
    id_publico: Mapped[str | None] = mapped_column(String(80), unique=True)
    """Id que jogador e telão veem, quando o `id` entregaria o que é a imagem."""
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)


class JogadorDB(Base):
    __tablename__ = "jogadores"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    nome: Mapped[str] = mapped_column(String(80))
    nome_chave: Mapped[str] = mapped_column(String(240), unique=True)
    """Nome sem diferença de maiúsculas (`casefold` pode alongar)."""
    pin_hash: Mapped[str] = mapped_column(String(200))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)


class AcessoDB(Base):
    """Uma sessão aberta. Só o hash do token fica no banco."""

    __tablename__ = "acessos"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    papel: Mapped[str] = mapped_column(String(10))
    jogador_id: Mapped[str | None] = mapped_column(
        ForeignKey("jogadores.id", ondelete="CASCADE"), index=True
    )
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)


class PersonagemDB(Base):
    __tablename__ = "personagens"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    jogador: Mapped[str | None] = mapped_column(String(80))
    jogador_id: Mapped[str | None] = mapped_column(
        ForeignKey("jogadores.id", ondelete="SET NULL"), unique=True
    )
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
    codigo: Mapped[str | None] = mapped_column(String(12))
    """Código que os jogadores digitam para entrar."""
    chave_telao_hash: Mapped[str | None] = mapped_column(String(64))
    situacao: Mapped[str] = mapped_column(String(20), default="preparacao")
    sala_atual_id: Mapped[str | None] = mapped_column(String(80))
    modo_telao: Mapped[str] = mapped_column(String(20), default="espera")
    imagem_telao_id: Mapped[str | None] = mapped_column(String(80))
    destaque_telao: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    destaque_celulares: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    areas_mapa: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    imagens_reveladas: Mapped[list[str]] = mapped_column(JSON, default=list)
    pistas_reveladas: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    npcs_revelados: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    # Vazio é o padrão de `DadosVirtuais`: tudo desligado.
    dados_virtuais: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    iniciativa: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    rodada: Mapped[int] = mapped_column(default=0)
    turno_combatente_id: Mapped[str | None] = mapped_column(String(80))
    # Numera combatentes, revelações e registro com ids que não dizem o que são.
    proximo_id: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    # Cronômetro: tempo acumulado e desde quando está contando.
    segundos: Mapped[float] = mapped_column(Float, default=0, server_default=text("0"))
    contando_desde: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    tempo_salas: Mapped[dict[str, float]] = mapped_column(
        JSON, default=dict, server_default=text("'{}'")
    )
    # Pilha do desfazer: as últimas ações, a mais nova no fim.
    historico: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, default=list, server_default=text("'[]'")
    )


class EventoDB(Base):
    """Registro de eventos e rolagens, em ordem de chegada."""

    __tablename__ = "eventos"

    id: Mapped[int] = mapped_column(primary_key=True)
    sessao_id: Mapped[str] = mapped_column(ForeignKey("sessoes.id", ondelete="CASCADE"), index=True)
    tipo: Mapped[str] = mapped_column(String(40))
    visibilidade: Mapped[str] = mapped_column(String(10))
    dados: Mapped[dict[str, Any]] = mapped_column(JSON)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora)


class CriaturaDB(Base):
    """Monstro ou NPC criado ou editado pelo mestre; vale sobre o de `content/`."""

    __tablename__ = "criaturas"

    tipo: Mapped[str] = mapped_column(String(10), primary_key=True)
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    dados: Mapped[dict[str, Any]] = mapped_column(JSON)
    atualizado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora, onupdate=agora)


class AssociacaoDB(Base):
    """Imagem ligada a uma sala, monstro ou NPC. O retrato fica no personagem."""

    __tablename__ = "associacoes_imagem"

    alvo_tipo: Mapped[str] = mapped_column(String(10), primary_key=True)
    alvo_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    imagem_id: Mapped[str] = mapped_column(ForeignKey("imagens.id", ondelete="CASCADE"), index=True)
