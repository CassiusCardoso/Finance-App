"""Testes de app/reports/resumo_semanal.py (v3)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.reports.resumo_semanal import resumo_semanal


def _lanc(categoria, valor, dia):
    return {"categoria": categoria, "valor": Decimal(valor), "data": dia, "deletado_em": None}


def test_resumo_semanal_total_e_variacao():
    semana_atual = [
        _lanc("Alimentação", "100.00", date(2026, 8, 24)),
        _lanc("Transporte", "50.00", date(2026, 8, 25)),
    ]
    semana_anterior = [
        _lanc("Alimentação", "100.00", date(2026, 8, 17)),
    ]
    resultado = resumo_semanal(semana_atual, semana_anterior)
    assert resultado["total_atual"] == Decimal("150.00")
    assert resultado["total_anterior"] == Decimal("100.00")
    assert resultado["variacao_percentual"] == 50.0
    assert resultado["alertas"] == []


def test_resumo_semanal_sem_semana_anterior():
    semana_atual = [_lanc("Alimentação", "100.00", date(2026, 8, 24))]
    resultado = resumo_semanal(semana_atual, [])
    assert resultado["total_atual"] == Decimal("100.00")
    assert resultado["total_anterior"] == Decimal("0")
    assert resultado["variacao_percentual"] is None


def test_resumo_semanal_com_alertas_de_orcamento():
    semana_atual = [_lanc("Alimentação", "450.00", date(2026, 8, 24))]
    resultado = resumo_semanal(
        semana_atual, [], orcamentos={"Alimentação": Decimal("500.00")}
    )
    assert len(resultado["alertas"]) == 1
    assert resultado["alertas"][0]["nivel"] == "atencao"


def test_resumo_semanal_ignora_soft_deletados():
    semana_atual = [
        {
            "categoria": "Alimentação",
            "valor": Decimal("999.00"),
            "data": date(2026, 8, 24),
            "deletado_em": date(2026, 8, 25),
        }
    ]
    resultado = resumo_semanal(semana_atual, [])
    assert resultado["total_atual"] == Decimal("0")
