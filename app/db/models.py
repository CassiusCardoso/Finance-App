"""Modelos SQLAlchemy 2.0 — ARQUITETURA.md §5 (DDL).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    nome: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(Text, nullable=False, default="America/Sao_Paulo")
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Categoria(Base):
    __tablename__ = "categorias"
    __table_args__ = (UniqueConstraint("usuario_id", "nome"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE")
    )
    nome: Mapped[str] = mapped_column(Text, nullable=False)
    emoji: Mapped[str | None] = mapped_column(Text)
    tipo: Mapped[str] = mapped_column(
        Text, CheckConstraint("tipo in ('despesa','receita')"), nullable=False
    )
    ativa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    aliases: Mapped[list["CategoriaAlias"]] = relationship(back_populates="categoria")


class CategoriaAlias(Base):
    __tablename__ = "categoria_aliases"
    __table_args__ = (UniqueConstraint("categoria_id", "alias"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    categoria_id: Mapped[int | None] = mapped_column(
        ForeignKey("categorias.id", ondelete="CASCADE")
    )
    alias: Mapped[str] = mapped_column(Text, nullable=False)

    categoria: Mapped["Categoria"] = relationship(back_populates="aliases")


class Lancamento(Base):
    __tablename__ = "lancamentos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"), nullable=False)
    valor: Mapped[float] = mapped_column(
        Numeric(12, 2), CheckConstraint("valor > 0"), nullable=False
    )
    tipo: Mapped[str] = mapped_column(
        Text, CheckConstraint("tipo in ('despesa','receita')"), nullable=False
    )
    descricao: Mapped[str | None] = mapped_column(Text)
    data: Mapped[date] = mapped_column(Date, nullable=False)
    origem: Mapped[str] = mapped_column(Text, nullable=False)
    texto_bruto: Mapped[str | None] = mapped_column(Text)
    confianca: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deletado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Orcamento(Base):
    __tablename__ = "orcamentos"
    __table_args__ = (UniqueConstraint("usuario_id", "categoria_id", "mes_referencia"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    categoria_id: Mapped[int] = mapped_column(ForeignKey("categorias.id"), nullable=False)
    valor_limite: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    mes_referencia: Mapped[date] = mapped_column(Date, nullable=False)


class Recorrencia(Base):
    __tablename__ = "recorrencias"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    categoria: Mapped[str] = mapped_column(Text, nullable=False)
    valor: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    dia_do_mes: Mapped[int] = mapped_column(
        Integer, CheckConstraint("dia_do_mes >= 1 and dia_do_mes <= 31"), nullable=False
    )
    descricao: Mapped[str | None] = mapped_column(Text)
    ativa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TelegramUpdate(Base):
    __tablename__ = "telegram_updates"

    update_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    processado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
