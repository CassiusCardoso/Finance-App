"""Testes do Pydantic Lancamento — ARQUITETURA.md §5 (regras invioláveis).

Convenção: app.core.schemas.Lancamento, TipoLancamento (enum despesa/receita).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.schemas import Lancamento, TipoLancamento


def test_lancamento_aceita_valor_decimal_positivo():
    """Um Lancamento válido com valor Decimal positivo deve ser criado sem erros."""
    lanc = Lancamento(
        valor=Decimal("50.00"),
        categoria="Alimentação",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 29),
    )
    assert lanc.valor == Decimal("50.00")


def test_lancamento_rejeita_valor_zero_ou_negativo():
    """valor deve ser > 0 (regra 'valor > 0' do schema SQL em ARQUITETURA.md §5)."""
    with pytest.raises(ValidationError):
        Lancamento(
            valor=Decimal("0"),
            categoria="Alimentação",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        )
    with pytest.raises(ValidationError):
        Lancamento(
            valor=Decimal("-10"),
            categoria="Alimentação",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        )


def test_lancamento_rejeita_float_impreciso():
    """Nunca aceitar float livre para dinheiro (regra 'nunca float' de ARQUITETURA.md §5)."""
    with pytest.raises(ValidationError):
        Lancamento(
            valor=50.1,
            categoria="Alimentação",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        )


def test_lancamento_tipo_e_enum_despesa_ou_receita():
    """tipo deve ser restrito ao enum TipoLancamento (despesa|receita)."""
    with pytest.raises(ValidationError):
        Lancamento(
            valor=Decimal("50.00"),
            categoria="Alimentação",
            tipo="gasto_qualquer",
            data=date(2026, 8, 29),
        )


def test_lancamento_valor_com_mais_de_duas_casas_decimais_e_rejeitado():
    """Dinheiro é NUMERIC(12,2): mais de 2 casas decimais deve ser rejeitado."""
    with pytest.raises(ValidationError):
        Lancamento(
            valor=Decimal("50.999"),
            categoria="Alimentação",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        )
