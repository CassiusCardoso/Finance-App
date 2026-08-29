"""Testes do /resumo — agrupamento por categoria/mês (v1) — ARQUITETURA.md §7.

Convenção: app.reports.resumo.resumo_por_categoria(lancamentos, mes_referencia)
-> dict[categoria, Decimal], ignorando soft-deletados e outros meses.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.reports.resumo import resumo_por_categoria


def test_resumo_agrupa_por_categoria_no_mes_atual(lancamentos_exemplo, hoje):
    """Deve somar valores por categoria, apenas do mês de referência informado."""
    resultado = resumo_por_categoria(lancamentos_exemplo, hoje)
    assert resultado["Alimentação"] == Decimal("80.00")
    assert resultado["Transporte"] == Decimal("20.00")


def test_resumo_ignora_lancamentos_soft_deletados(lancamentos_exemplo, hoje):
    """Lançamento com deletado_em preenchido não deve entrar na soma do resumo."""
    resultado = resumo_por_categoria(lancamentos_exemplo, hoje)
    assert "Moradia" not in resultado


def test_resumo_ignora_lancamentos_de_outro_mes(lancamentos_exemplo, hoje):
    """Lançamento de um mês diferente do mes_referencia não deve ser somado."""
    resultado = resumo_por_categoria(lancamentos_exemplo, hoje)
    assert resultado["Alimentação"] != Decimal("95.00")


def test_resumo_sem_lancamentos_retorna_dict_vazio(hoje):
    """Lista vazia de lançamentos deve retornar um resumo vazio, sem erro."""
    assert resumo_por_categoria([], hoje) == {}
