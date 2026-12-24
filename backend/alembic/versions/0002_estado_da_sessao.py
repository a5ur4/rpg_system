"""situação da sessão, telão, revelados e dados virtuais

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-23 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # `server_default` preenche as sessões que já existem.
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        for nome, tipo, padrao in (
            ("situacao", sa.String(length=20), "preparacao"),
            ("modo_telao", sa.String(length=20), "espera"),
            ("pistas_reveladas", sa.JSON(), "[]"),
            ("npcs_revelados", sa.JSON(), "[]"),
            ("dados_virtuais", sa.JSON(), "{}"),
        ):
            batch_op.add_column(sa.Column(nome, tipo, nullable=False, server_default=padrao))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        batch_op.drop_column("dados_virtuais")
        batch_op.drop_column("npcs_revelados")
        batch_op.drop_column("pistas_reveladas")
        batch_op.drop_column("modo_telao")
        batch_op.drop_column("situacao")
