"""cartões do telão e dos celulares e áreas reveladas do mapa

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-24 23:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        batch_op.add_column(sa.Column("destaque_telao", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("destaque_celulares", sa.JSON(), nullable=True))
        batch_op.add_column(
            sa.Column("areas_mapa", sa.JSON(), server_default=sa.text("'{}'"), nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("sessoes", schema=None) as batch_op:
        for coluna in ("areas_mapa", "destaque_celulares", "destaque_telao"):
            batch_op.drop_column(coluna)
