"""Orçamentos e alertas (v3) — ARQUITETURA.md §7 ("v3 — Enxergar e controlar").

Limiares: >=80% do limite gera alerta 'atencao'; >=100% gera 'estourado'.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from app.db.repo import salvar_orcamento

LIMIAR_ATENCAO = Decimal("80")
LIMIAR_ESTOURADO = Decimal("100")


async def definir_orcamento(
    session: Any,
    usuario_id: Any,
    categoria: str,
    valor_limite: Decimal,
    mes_referencia: date,
) -> Any:
    """Define (grava) o orçamento de uma categoria para um mês de referência."""
    return await salvar_orcamento(session, usuario_id, categoria, valor_limite, mes_referencia)


def verificar_alertas(
    gastos_por_categoria: dict[str, Decimal],
    orcamentos: dict[str, Decimal],
) -> list[dict]:
    """Compara gastos com orçamentos definidos e retorna alertas.

    Um alerta é gerado quando o gasto de uma categoria atinge >=80% do seu
    orçamento ('atencao') ou >=100% ('estourado'). Categorias sem orçamento
    definido não geram alerta.
    """
    alertas: list[dict] = []
    for categoria, gasto in gastos_por_categoria.items():
        limite = orcamentos.get(categoria)
        if not limite:
            continue

        percentual = (gasto / limite) * Decimal("100")
        if percentual >= LIMIAR_ESTOURADO:
            nivel = "estourado"
        elif percentual >= LIMIAR_ATENCAO:
            nivel = "atencao"
        else:
            continue

        alertas.append(
            {
                "categoria": categoria,
                "percentual": float(percentual),
                "nivel": nivel,
            }
        )
    return alertas
