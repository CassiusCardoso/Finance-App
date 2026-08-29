"""Resumo semanal automático (v3) — ARQUITETURA.md §7 ("v3 — Enxergar e controlar").

Compara a semana atual com a anterior e embute alertas de orçamento
(via app.core.orcamento.verificar_alertas) quando orçamentos são informados.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core.orcamento import verificar_alertas


def _total_e_por_categoria(lancamentos: list[Any]) -> tuple[Decimal, dict[str, Decimal]]:
    total = Decimal("0")
    por_categoria: dict[str, Decimal] = {}
    for lanc in lancamentos:
        if lanc.get("deletado_em") is not None:
            continue
        valor = lanc["valor"]
        total += valor
        categoria = lanc["categoria"]
        por_categoria[categoria] = por_categoria.get(categoria, Decimal("0")) + valor
    return total, por_categoria


def resumo_semanal(
    lancamentos_semana_atual: list[Any],
    lancamentos_semana_anterior: list[Any],
    orcamentos: dict[str, Decimal] | None = None,
) -> dict:
    """Monta o resumo semanal: total, variação % vs semana anterior e alertas.

    `variacao_percentual` é None quando não há gasto na semana anterior
    (divisão por zero indefinida).
    """
    total_atual, por_categoria_atual = _total_e_por_categoria(lancamentos_semana_atual)
    total_anterior, _ = _total_e_por_categoria(lancamentos_semana_anterior)

    if total_anterior > 0:
        variacao = float((total_atual - total_anterior) / total_anterior * Decimal("100"))
    else:
        variacao = None

    alertas = verificar_alertas(por_categoria_atual, orcamentos or {})

    return {
        "total_atual": total_atual,
        "total_anterior": total_anterior,
        "variacao_percentual": variacao,
        "alertas": alertas,
    }
