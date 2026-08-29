"""Sessão async do SQLAlchemy — cria o engine a partir de settings.DATABASE_URL.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            # O Supabase "Transaction pooler" (porta 6543) usa pgbouncer em modo
            # transaction, que não suporta prepared statements reutilizáveis do
            # asyncpg — sem isso, chamadas concorrentes derrubam com
            # "DuplicatePreparedStatementError". Ver aviso oficial do asyncpg/SQLAlchemy.
            connect_args={"statement_cache_size": 0},
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


def nova_sessao() -> AsyncSession:
    """Abre uma AsyncSession nova. Chame `await session.close()` ao terminar."""
    return get_session_factory()()
