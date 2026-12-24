"""sessão ao vivo: cronômetro, desfazer, ids opacos

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-24 02:00:00.000000
"""

import secrets
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("proximo_id", sa.Integer(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("segundos", sa.Float(), server_default=sa.text("0"), nullable=False)
        )
        batch_op.add_column(sa.Column("contando_desde", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("tempo_salas", sa.JSON(), server_default=sa.text("'{}'"), nullable=False)
        )
        batch_op.add_column(
            sa.Column("historico", sa.JSON(), server_default=sa.text("'[]'"), nullable=False)
        )

    with op.batch_alter_table("imagens", schema=None) as batch_op:
        batch_op.add_column(sa.Column("id_publico", sa.String(length=80), nullable=True))
        batch_op.create_unique_constraint(batch_op.f("uq_imagens_id_publico"), ["id_publico"])

    # Imagens já enviadas no lugar de uma esperada têm id que conta a história.
    imagens = sa.table("imagens", sa.column("id"), sa.column("id_publico"))
    conexao = op.get_bind()
    for (id_,) in conexao.execute(sa.select(imagens.c.id)).all():
        if not id_.startswith("img-"):
            conexao.execute(
                imagens.update()
                .where(imagens.c.id == id_)
                .values(id_publico=f"img-{secrets.token_hex(8)}")
            )


def downgrade() -> None:
    with op.batch_alter_table("imagens", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("uq_imagens_id_publico"), type_="unique")
        batch_op.drop_column("id_publico")

    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        for coluna in ("historico", "tempo_salas", "contando_desde", "segundos", "proximo_id"):
            batch_op.drop_column(coluna)
