"""Testes de app/reports/charts.py (v3) — geração de gráficos em bytes PNG."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.reports.charts import gerar_grafico_linha, gerar_grafico_pizza


def test_gerar_grafico_pizza_retorna_bytes_png():
    dados = {"Alimentação": Decimal("100.00"), "Transporte": Decimal("50.00")}
    resultado = gerar_grafico_pizza(dados)
    assert isinstance(resultado, bytes)
    assert len(resultado) > 0
    assert resultado[:8] == b"\x89PNG\r\n\x1a\n"


def test_gerar_grafico_pizza_vazio_retorna_none():
    assert gerar_grafico_pizza({}) is None


def test_gerar_grafico_linha_retorna_bytes_png():
    serie = [
        (date(2026, 8, 1), Decimal("10.00")),
        (date(2026, 8, 2), Decimal("20.00")),
    ]
    resultado = gerar_grafico_linha(serie)
    assert isinstance(resultado, bytes)
    assert len(resultado) > 0
    assert resultado[:8] == b"\x89PNG\r\n\x1a\n"


def test_gerar_grafico_linha_vazia_retorna_none():
    assert gerar_grafico_linha([]) is None
