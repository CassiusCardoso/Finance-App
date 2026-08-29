"""Testes de app/core/orcamento.py (v3) — definição de orçamento e alertas."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.orcamento import definir_orcamento, verificar_alertas


async def test_definir_orcamento_grava_via_repo(fake_session):
    orc = await definir_orcamento(
        fake_session,
        usuario_id="user-1",
        categoria="Alimentação",
        valor_limite=Decimal("500.00"),
        mes_referencia=date(2026, 8, 1),
    )
    assert orc["categoria"] == "Alimentação"
    assert orc["valor_limite"] == Decimal("500.00")
    assert orc["mes_referencia"] == date(2026, 8, 1)
    assert fake_session.orcamentos == [orc]


def test_verificar_alertas_sem_orcamento_definido():
    gastos = {"Alimentação": Decimal("100.00")}
    orcamentos: dict = {}
    assert verificar_alertas(gastos, orcamentos) == []


def test_verificar_alertas_abaixo_de_80_por_cento():
    gastos = {"Alimentação": Decimal("100.00")}
    orcamentos = {"Alimentação": Decimal("500.00")}
    assert verificar_alertas(gastos, orcamentos) == []


def test_verificar_alertas_entre_80_e_100_por_cento():
    gastos = {"Alimentação": Decimal("400.00")}
    orcamentos = {"Alimentação": Decimal("500.00")}
    alertas = verificar_alertas(gastos, orcamentos)
    assert len(alertas) == 1
    assert alertas[0]["categoria"] == "Alimentação"
    assert alertas[0]["nivel"] == "atencao"
    assert alertas[0]["percentual"] == pytest.approx(80.0)


def test_verificar_alertas_acima_de_100_por_cento():
    gastos = {"Alimentação": Decimal("600.00")}
    orcamentos = {"Alimentação": Decimal("500.00")}
    alertas = verificar_alertas(gastos, orcamentos)
    assert len(alertas) == 1
    assert alertas[0]["categoria"] == "Alimentação"
    assert alertas[0]["nivel"] == "estourado"
    assert alertas[0]["percentual"] == pytest.approx(120.0)
