"""Testes do endpoint POST /jobs/recorrencias-diario (lançamento automático
de recorrências), protegido por X-Job-Token, com idempotência mensal."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

import app.main as main_module
from app.config import settings
from app.main import app

USUARIO_ID = "usuario-1"


class _FakeSessionAsyncClose:
    """Wrapper simples: FakeSession + close() assíncrono, como AsyncSession real."""

    def __init__(self, fake_session):
        self._fake = fake_session

    def __getattr__(self, item):
        return getattr(self._fake, item)

    async def close(self):
        return None


def test_job_recorrencias_token_correto(monkeypatch):
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    client = TestClient(app)
    resposta = client.post("/jobs/recorrencias-diario", headers={"X-Job-Token": "segredo-123"})
    assert resposta.status_code == 200


def test_job_recorrencias_token_errado(monkeypatch):
    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    client = TestClient(app)
    resposta = client.post("/jobs/recorrencias-diario", headers={"X-Job-Token": "errado"})
    assert resposta.status_code == 401


def test_job_recorrencias_lanca_e_avisa(monkeypatch, fake_session):
    hoje = date.today()
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=Decimal("1200.00"), dia_do_mes=hoje.day,
        descricao="aluguel apê",
    )

    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://fake")
    monkeypatch.setattr(settings, "allowed_chat_ids", [111111])
    monkeypatch.setattr(main_module, "_usuario_id", USUARIO_ID)
    monkeypatch.setattr(
        main_module, "nova_sessao", lambda: _FakeSessionAsyncClose(fake_session)
    )

    bot_fake = MagicMock()
    bot_fake.send_message = AsyncMock()
    ptb_app_fake = MagicMock()
    ptb_app_fake.bot = bot_fake
    monkeypatch.setattr(main_module, "_ptb_app", ptb_app_fake)

    client = TestClient(app)
    resposta = client.post("/jobs/recorrencias-diario", headers={"X-Job-Token": "segredo-123"})

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["lancados"] == [{"categoria": "Moradia", "valor": "1200.00"}]
    assert len(fake_session.lancamentos) == 1
    assert fake_session.lancamentos[0]["categoria"] == "Moradia"
    bot_fake.send_message.assert_awaited()


def test_job_recorrencias_nao_duplica_no_mesmo_mes(monkeypatch, fake_session):
    hoje = date.today()
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=Decimal("1200.00"), dia_do_mes=hoje.day,
    )

    monkeypatch.setattr(settings, "JOB_TOKEN", "segredo-123")
    monkeypatch.setattr(settings, "DATABASE_URL", "postgresql://fake")
    monkeypatch.setattr(settings, "allowed_chat_ids", [111111])
    monkeypatch.setattr(main_module, "_usuario_id", USUARIO_ID)
    monkeypatch.setattr(
        main_module, "nova_sessao", lambda: _FakeSessionAsyncClose(fake_session)
    )

    bot_fake = MagicMock()
    bot_fake.send_message = AsyncMock()
    ptb_app_fake = MagicMock()
    ptb_app_fake.bot = bot_fake
    monkeypatch.setattr(main_module, "_ptb_app", ptb_app_fake)

    client = TestClient(app)

    resposta1 = client.post("/jobs/recorrencias-diario", headers={"X-Job-Token": "segredo-123"})
    assert resposta1.status_code == 200
    assert len(fake_session.lancamentos) == 1

    resposta2 = client.post("/jobs/recorrencias-diario", headers={"X-Job-Token": "segredo-123"})
    assert resposta2.status_code == 200
    assert resposta2.json()["lancados"] == []
    # Segunda rodada no mesmo dia/mês não duplica o lançamento.
    assert len(fake_session.lancamentos) == 1
