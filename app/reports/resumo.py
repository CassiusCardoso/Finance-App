"""Comando /resumo — agrupamento de gastos por categoria/mês (v1), ARQUITETURA.md §7.

Stub para TDD.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any


def resumo_por_categoria(lancamentos: list[Any], mes_referencia: date) -> dict[str, Decimal]:
    """Agrupa lançamentos (não deletados) do mês de referência por categoria,
    somando o valor. Ignora lançamentos de outros meses ou soft-deletados.
    """
    raise NotImplementedError
