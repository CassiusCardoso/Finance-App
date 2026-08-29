"""Testes do endpoint POST /jobs/resumo-semanal (v3), protegido por X-Job-Token."""
from __future__ import annotations

from fastapi.testclient import TestClient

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
