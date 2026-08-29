"""Comando /resumo — agrupamento de gastos por categoria/mês (v1), ARQUITETURA.md §7.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any


def resumo_por_categoria(lancamentos: list[Any], mes_referencia: date) -> dict[str, Decimal]:
    """Agrupa lançamentos (não deletados) do mês de referência por categoria,
    somando o valor. Ignora lançamentos de outros meses ou soft-deletados.
    """
    resultado: dict[str, Decimal] = {}
    for lanc in lancamentos:
        if lanc.get("deletado_em") is not None:
            continue
        data_lanc: date = lanc["data"]
        if data_lanc.year != mes_referencia.year or data_lanc.month != mes_referencia.month:
            continue
        categoria = lanc["categoria"]
        resultado[categoria] = resultado.get(categoria, Decimal("0")) + lanc["valor"]
    return resultado
