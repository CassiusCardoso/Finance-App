"""Guards do bot: whitelist de chat_id e idempotência — ARQUITETURA.md §3/§6.
"""
from __future__ import annotations

from typing import Any

from app.db.repo import ja_processado


def chat_autorizado(chat_id: int, whitelist: list[int]) -> bool:
    """True se `chat_id` está na whitelist de usuários autorizados."""
    if not whitelist:
        return False
    return chat_id in whitelist


async def deve_processar(update: Any, whitelist: list[int], session: Any) -> bool:
    """Combina whitelist + idempotência: retorna False (e o handler deve
    responder 200 e sair) se o chat não é autorizado ou o update_id já foi
    processado.
    """
    chat_id = update.effective_chat.id
    if not chat_autorizado(chat_id, whitelist):
        return False

    if await ja_processado(session, update.update_id):
        return False

    return True
