"""Testes de suporte a múltiplos lançamentos numa frase — ARQUITETURA.md §6."""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.core.multi_parser import divide_partes, parse_multiplos

pytestmark = pytest.mark.usefixtures("categorias_aliases")


def test_divide_partes_por_conectivo_e():
    assert divide_partes("50 no mercado e 30 de uber") == ["50 no mercado", "30 de uber"]


def test_divide_partes_por_virgula():
    assert divide_partes("50 no mercado, 30 de uber") == ["50 no mercado", "30 de uber"]


def test_parse_multiplos_extrai_dois_lancamentos(categorias_aliases):
    resultado = parse_multiplos("gastei 50 no mercado e 30 de uber", categorias_aliases)

    assert resultado is not None
    assert len(resultado) == 2
    assert resultado[0].valor == Decimal("50")
    assert resultado[0].categoria == "Alimentação"
    assert resultado[1].valor == Decimal("30")
    assert resultado[1].categoria == "Transporte"


def test_parse_multiplos_retorna_none_se_uma_parte_falhar(categorias_aliases):
    resultado = parse_multiplos("gastei 50 no mercado e alguma coisa aleatoria", categorias_aliases)
    assert resultado is None


def test_parse_multiplos_retorna_none_para_frase_unica(categorias_aliases):
    resultado = parse_multiplos("gastei 50 no mercado", categorias_aliases)
    assert resultado is None
