"""Testes do comando /dashboard."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers import cmd_dashboard
from app.config import settings

URL = "https://financeapp-cassius.streamlit.app"
USUARIO = "3fa85f64-5717-4562-b3fc-2c963f66afa6"


def _fake_update():
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _fake_context():
    context = MagicMock()
    context.bot_data = {"usuario_id": USUARIO}
    return context


async def _executa(monkeypatch, url, segredo) -> str:
    monkeypatch.setattr(settings, "DASHBOARD_URL", url)
    monkeypatch.setattr(settings, "DASHBOARD_TOKEN_SECRET", segredo)
    update = _fake_update()

    await cmd_dashboard(update, _fake_context())

    return update.message.reply_text.call_args[0][0]


async def test_cmd_dashboard_sem_url_configurada(monkeypatch):
    texto = await _executa(monkeypatch, "", "")

    assert "não configurado" in texto.lower()


async def test_cmd_dashboard_sem_segredo_manda_so_a_url(monkeypatch):
    texto = await _executa(monkeypatch, URL, "")

    assert texto == f"📊 Seu dashboard: {URL}"


async def test_cmd_dashboard_com_link_assinado(monkeypatch):
    monkeypatch.setattr("time.time", lambda: 1_800_000_000.0)

    texto = await _executa(monkeypatch, URL, "segredo")

    primeira, segunda = texto.split("\n")
    assert primeira.startswith(f"📊 Seu dashboard: {URL}?token={USUARIO}.1800000900.")
    assert "segredo" not in texto
    assert segunda == "O link expira em 15 minutos."
