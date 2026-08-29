"""Repositório de acesso a dados (SQLAlchemy) — ARQUITETURA.md §5/§8.

Stub para TDD: idempotência de update_id do Telegram, gravação de lançamento
e soft delete.
"""
from __future__ import annotations

from typing import Any

from app.core.schemas import Lancamento


async def ja_processado(session: Any, update_id: int) -> bool:
    """True se `update_id` já está registrado em telegram_updates."""
    raise NotImplementedError


async def marcar_processado(session: Any, update_id: int) -> None:
    """Registra `update_id` em telegram_updates (idempotência)."""
    raise NotImplementedError


async def salvar_lancamento(session: Any, usuario_id: Any, lancamento: Lancamento) -> Any:
    """Persiste um Lancamento confirmado. Retorna o registro criado."""
    raise NotImplementedError


async def desfazer_ultimo(session: Any, usuario_id: Any) -> Any:
    """Soft delete (`deletado_em`) do último lançamento não deletado do usuário."""
    raise NotImplementedError
