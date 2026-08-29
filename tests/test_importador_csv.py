"""Testes de app/core/importador_csv.py."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.importador_csv import (
    CATEGORIA_NAO_CATEGORIZADO,
    ImportacaoCsvError,
    importar_extrato_csv,
)
from app.core.schemas import Confianca, Origem, TipoLancamento

CSV_EXEMPLO = """Data,Historico,Valor
10/03/2026,MERCADO ABC,-150.50
12/03/2026,SALARIO EMPRESA,3000.00
15/03/2026,NETFLIX,-39.90
"""


def test_importa_extrato_csv_com_mapeamento_basico():
    mapeamento = {"data": "Data", "valor": "Valor", "descricao": "Historico"}

    lancamentos = importar_extrato_csv(CSV_EXEMPLO, mapeamento)

    assert len(lancamentos) == 3

    primeiro = lancamentos[0]
    assert primeiro.data == date(2026, 3, 10)
    assert primeiro.valor == Decimal("150.50")
    assert primeiro.tipo == TipoLancamento.DESPESA
    assert primeiro.descricao == "MERCADO ABC"
    assert primeiro.categoria == CATEGORIA_NAO_CATEGORIZADO
    assert primeiro.confianca == Confianca.MANUAL
    assert primeiro.origem == Origem.MANUAL

    segundo = lancamentos[1]
    assert segundo.tipo == TipoLancamento.RECEITA
    assert segundo.valor == Decimal("3000.00")


def test_importa_extrato_csv_com_categoria_mapeada():
    csv_com_categoria = "Data,Valor,Categoria\n01/01/2026,-20.00,Transporte\n"
    mapeamento = {"data": "Data", "valor": "Valor", "categoria": "Categoria"}

    lancamentos = importar_extrato_csv(csv_com_categoria, mapeamento)

    assert lancamentos[0].categoria == "Transporte"


def test_importa_extrato_csv_ignora_linhas_sem_data_ou_valor():
    csv_com_linha_vazia = "Data,Valor\n10/03/2026,-50.00\n,\n"
    mapeamento = {"data": "Data", "valor": "Valor"}

    lancamentos = importar_extrato_csv(csv_com_linha_vazia, mapeamento)

    assert len(lancamentos) == 1


def test_importa_extrato_csv_data_invalida_levanta_erro():
    csv_invalido = "Data,Valor\n32/13/2026,-50.00\n"
    mapeamento = {"data": "Data", "valor": "Valor"}

    with pytest.raises(ImportacaoCsvError):
        importar_extrato_csv(csv_invalido, mapeamento)


def test_importa_extrato_csv_valor_zero_levanta_erro():
    csv_invalido = "Data,Valor\n10/03/2026,0.00\n"
    mapeamento = {"data": "Data", "valor": "Valor"}

    with pytest.raises(ImportacaoCsvError):
        importar_extrato_csv(csv_invalido, mapeamento)
