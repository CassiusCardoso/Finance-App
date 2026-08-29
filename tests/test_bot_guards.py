"""Testes da whitelist de chat_id — ARQUITETURA.md §3/§7 ("só você").

Convenção: app.bot.guards.chat_autorizado(chat_id, whitelist) -> bool,
deve_processar(update, whitelist, session) -> bool (async).
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.bot.guards import chat_autorizado, deve_processar
from tests.conftest import CHAT_ID_AUTORIZADO, CHAT_ID_NAO_AUTORIZADO


def test_chat_id_na_whitelist_e_autorizado(whitelist):
    """Um chat_id presente na whitelist deve ser autorizado."""
    assert chat_autorizado(CHAT_ID_AUTORIZADO, whitelist) is True


def test_chat_id_fora_da_whitelist_e_ignorado(whitelist):
    """Mensagem de chat_id fora da whitelist não deve ser autorizada (bot ignora)."""
    assert chat_autorizado(CHAT_ID_NAO_AUTORIZADO, whitelist) is False


def test_whitelist_vazia_bloqueia_todo_mundo():
    """Whitelist vazia (config quebrada) não deve autorizar ninguém, por segurança."""
    assert chat_autorizado(CHAT_ID_AUTORIZADO, []) is False


@pytest.mark.asyncio
async def test_deve_processar_retorna_false_para_chat_nao_autorizado(whitelist, fake_session):
    """update de chat não autorizado deve ser descartado (bot responde 200 e sai, sem gravar)."""
    update = MagicMock()
    update.effective_chat.id = CHAT_ID_NAO_AUTORIZADO
    update.update_id = 1

    assert await deve_processar(update, whitelist, fake_session) is False


@pytest.mark.asyncio
async def test_deve_processar_retorna_true_para_chat_autorizado_e_update_novo(
    whitelist, fake_session
):
    """update de chat autorizado e update_id inédito deve ser processado."""
    update = MagicMock()
    update.effective_chat.id = CHAT_ID_AUTORIZADO
    update.update_id = 2

    assert await deve_processar(update, whitelist, fake_session) is True
