"""acesso, donos das fichas, criaturas e associações de imagem

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23 21:38:06.748562
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "criaturas",
        sa.Column("tipo", sa.String(length=10), nullable=False),
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("dados", sa.JSON(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("tipo", "id", name=op.f("pk_criaturas")),
    )
    op.create_table(
        "jogadores",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("nome", sa.String(length=80), nullable=False),
        sa.Column("nome_chave", sa.String(length=240), nullable=False),
        sa.Column("pin_hash", sa.String(length=200), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jogadores")),
        sa.UniqueConstraint("nome_chave", name=op.f("uq_jogadores_nome_chave")),
    )
    op.create_table(
        "acessos",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("papel", sa.String(length=10), nullable=False),
        sa.Column("jogador_id", sa.String(length=80), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["jogador_id"],
            ["jogadores.id"],
            name=op.f("fk_acessos_jogador_id_jogadores"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_acessos")),
    )
    with op.batch_alter_table("acessos", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_acessos_jogador_id"), ["jogador_id"], unique=False)

    op.create_table(
        "associacoes_imagem",
        sa.Column("alvo_tipo", sa.String(length=10), nullable=False),
        sa.Column("alvo_id", sa.String(length=80), nullable=False),
        sa.Column("imagem_id", sa.String(length=80), nullable=False),
        sa.ForeignKeyConstraint(
            ["imagem_id"],
            ["imagens.id"],
            name=op.f("fk_associacoes_imagem_imagem_id_imagens"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("alvo_tipo", "alvo_id", name=op.f("pk_associacoes_imagem")),
    )
    with op.batch_alter_table("associacoes_imagem", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_associacoes_imagem_imagem_id"), ["imagem_id"], unique=False
        )

    with op.batch_alter_table("imagens", schema=None) as batch_op:
        batch_op.add_column(sa.Column("enviado_por", sa.String(length=80), nullable=True))

    with op.batch_alter_table("personagens", schema=None) as batch_op:
        batch_op.add_column(sa.Column("jogador_id", sa.String(length=80), nullable=True))
        batch_op.create_unique_constraint(batch_op.f("uq_personagens_jogador_id"), ["jogador_id"])
        batch_op.create_foreign_key(
            batch_op.f("fk_personagens_jogador_id_jogadores"),
            "jogadores",
            ["jogador_id"],
            ["id"],
            ondelete="SET NULL",
        )

    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("codigo", sa.String(length=12), nullable=True))
        batch_op.add_column(sa.Column("chave_telao_hash", sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        batch_op.drop_column("chave_telao_hash")
        batch_op.drop_column("codigo")

    with op.batch_alter_table("personagens", schema=None) as batch_op:
        batch_op.drop_constraint(
            batch_op.f("fk_personagens_jogador_id_jogadores"), type_="foreignkey"
        )
        batch_op.drop_constraint(batch_op.f("uq_personagens_jogador_id"), type_="unique")
        batch_op.drop_column("jogador_id")

    with op.batch_alter_table("imagens", schema=None) as batch_op:
        batch_op.drop_column("enviado_por")

    with op.batch_alter_table("associacoes_imagem", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_associacoes_imagem_imagem_id"))

    op.drop_table("associacoes_imagem")
    with op.batch_alter_table("acessos", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_acessos_jogador_id"))

    op.drop_table("acessos")
    op.drop_table("jogadores")
    op.drop_table("criaturas")
