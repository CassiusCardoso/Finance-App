"""Testes do endpoint POST /jobs/resumo-semanal (v3), protegido por X-Job-Token."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

import app.main as main_module
from app.config import settings
from app.main import app


def test_job_resumo_semanal_token_correto(monkeypatch):
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    client = TestClient(app)
    resposta = client.post("/jobs/resumo-semanal", headers={"X-Job-Token": "segredo-123"})
    assert resposta.status_code == 200


def test_job_resumo_semanal_token_errado(monkeypatch):
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    client = TestClient(app)
    resposta = client.post("/jobs/resumo-semanal", headers={"X-Job-Token": "errado"})
    assert resposta.status_code == 401


def test_job_resumo_semanal_token_ausente(monkeypatch):
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    client = TestClient(app)
    resposta = client.post("/jobs/resumo-semanal")
    assert resposta.status_code == 401


def test_job_resumo_semanal_envia_mensagem_e_grafico_de_verdade(monkeypatch):
    """v3: o job deixa de só devolver JSON e passa a enviar de fato a
    mensagem (+ gráfico) via bot.send_message/send_photo para os chats
    configurados em settings.allowed_chat_ids (ARQUITETURA.md §7)."""
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    monkeypatch.setattr(settings, "allowed_chat_ids", [111111])

    bot_fake = MagicMock()
    bot_fake.send_message = AsyncMock()
    bot_fake.send_photo = AsyncMock()

    ptb_app_fake = MagicMock()
    ptb_app_fake.bot = bot_fake
    monkeypatch.setattr(main_module, "_ptb_app", ptb_app_fake)

    client = TestClient(app)
    resposta = client.post("/jobs/resumo-semanal", headers={"X-Job-Token": "segredo-123"})

    assert resposta.status_code == 200
    assert bot_fake.send_message.await_count >= 1 or bot_fake.send_photo.await_count >= 1
