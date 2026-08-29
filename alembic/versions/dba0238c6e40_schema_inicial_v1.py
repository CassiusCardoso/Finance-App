"""schema inicial v1

Revision ID: dba0238c6e40
Revises:
Create Date: 2026-08-29 12:58:36.766403

"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "dba0238c6e40"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute('create extension if not exists "pgcrypto"')

    op.create_table(
        "usuarios",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("telegram_id", sa.BigInteger(), nullable=False, unique=True),
        sa.Column("nome", sa.Text(), nullable=False),
        sa.Column("timezone", sa.Text(), nullable=False, server_default="America/Sao_Paulo"),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "categorias",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
        ),
        sa.Column("nome", sa.Text(), nullable=False),
        sa.Column("emoji", sa.Text()),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("ativa", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("tipo in ('despesa','receita')", name="ck_categorias_tipo"),
        sa.UniqueConstraint("usuario_id", "nome"),
    )

    op.create_table(
        "categoria_aliases",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "categoria_id", sa.Integer(), sa.ForeignKey("categorias.id", ondelete="CASCADE")
        ),
        sa.Column("alias", sa.Text(), nullable=False),
        sa.UniqueConstraint("categoria_id", "alias"),
    )

    op.create_table(
        "lancamentos",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "usuario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "categoria_id", sa.Integer(), sa.ForeignKey("categorias.id"), nullable=False
        ),
        sa.Column("valor", sa.Numeric(12, 2), nullable=False),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("descricao", sa.Text()),
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("origem", sa.Text(), nullable=False),
        sa.Column("texto_bruto", sa.Text()),
        sa.Column("confianca", sa.Text()),
        sa.Column("criado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deletado_em", sa.DateTime(timezone=True)),
        sa.CheckConstraint("valor > 0", name="ck_lancamentos_valor_positivo"),
        sa.CheckConstraint("tipo in ('despesa','receita')", name="ck_lancamentos_tipo"),
    )
    op.create_index("ix_lancamentos_usuario_data", "lancamentos", ["usuario_id", "data"])

    op.create_table(
        "orcamentos",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "usuario_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("usuarios.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "categoria_id", sa.Integer(), sa.ForeignKey("categorias.id"), nullable=False
        ),
        sa.Column("valor_limite", sa.Numeric(12, 2), nullable=False),
        sa.Column("mes_referencia", sa.Date(), nullable=False),
        sa.UniqueConstraint("usuario_id", "categoria_id", "mes_referencia"),
    )

    op.create_table(
        "telegram_updates",
        sa.Column("update_id", sa.BigInteger(), primary_key=True),
        sa.Column("processado_em", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("telegram_updates")
    op.drop_table("orcamentos")
    op.drop_index("ix_lancamentos_usuario_data", table_name="lancamentos")
    op.drop_table("lancamentos")
    op.drop_table("categoria_aliases")
    op.drop_table("categorias")
    op.drop_table("usuarios")
