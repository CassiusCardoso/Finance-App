"""recorrencias

Revision ID: 5cebded81300
Revises: dba0238c6e40
Create Date: 2026-08-30 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5cebded81300"
down_revision: Union[str, Sequence[str], None] = "dba0238c6e40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "recorrencias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("categoria", sa.Text(), nullable=False),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("dia_do_mes", sa.Integer(), nullable=False),
        sa.Column("descricao", sa.Text()),
        sa.Column("ativa", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint(
            "dia_do_mes >= 1 and dia_do_mes <= 31", name="ck_recorrencias_dia_do_mes"
        ),
    )
    op.create_index(
        "ix_recorrencias_usuario_ativa", "recorrencias", ["usuario_id", "ativa"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_recorrencias_usuario_ativa", table_name="recorrencias")
    op.drop_table("recorrencias")
