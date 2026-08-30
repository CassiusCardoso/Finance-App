"""Testes do comando /dashboard."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers import cmd_dashboard
from app.config import settings


def _fake_update():
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _fake_context():
    context = MagicMock()
    context.bot_data = {}
    return context


async def test_cmd_dashboard_sem_url_configurada(monkeypatch):
    monkeypatch.setattr(settings, "DASHBOARD_URL", "")
    update = _fake_update()

    await cmd_dashboard(update, _fake_context())

    texto = update.message.reply_text.call_args[0][0]
    assert "não configurado" in texto.lower()


async def test_cmd_dashboard_com_url_sem_token(monkeypatch):
    monkeypatch.setattr(settings, "DASHBOARD_URL", "https://financeapp-cassius.streamlit.app")
    monkeypatch.setattr(settings, "DASHBOARD_AUTO_LOGIN_TOKEN", "")
    update = _fake_update()

    await cmd_dashboard(update, _fake_context())

    texto = update.message.reply_text.call_args[0][0]
    assert texto == "📊 Seu dashboard: https://financeapp-cassius.streamlit.app"


async def test_cmd_dashboard_com_token_de_autologin(monkeypatch):
    monkeypatch.setattr(settings, "DASHBOARD_URL", "https://financeapp-cassius.streamlit.app")
    monkeypatch.setattr(settings, "DASHBOARD_AUTO_LOGIN_TOKEN", "abc123")
    update = _fake_update()

    await cmd_dashboard(update, _fake_context())

    texto = update.message.reply_text.call_args[0][0]
    assert texto == "📊 Seu dashboard: https://financeapp-cassius.streamlit.app?token=abc123"
