"""Guards do bot: whitelist de chat_id e idempotência — ARQUITETURA.md §3/§6.

Stub para TDD.
"""
from __future__ import annotations

from typing import Any


def chat_autorizado(chat_id: int, whitelist: list[int]) -> bool:
    """True se `chat_id` está na whitelist de usuários autorizados."""
    raise NotImplementedError


async def deve_processar(update: Any, whitelist: list[int], session: Any) -> bool:
    """Combina whitelist + idempotência: retorna False (e o handler deve
    responder 200 e sair) se o chat não é autorizado ou o update_id já foi
    processado.
    """
    raise NotImplementedError
