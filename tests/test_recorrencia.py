"""Testes de app/core/recorrencia.py."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.core.recorrencia import Recorrencia, gerar_lancamentos_do_mes
from app.core.schemas import Confianca, Origem, TipoLancamento


def test_gera_lancamento_para_uma_recorrencia_simples():
    recorrencias = [
        Recorrencia(categoria="Aluguel", valor=Decimal("1500.00"), dia_do_mes=5, descricao="Aluguel do apê"),
    ]

    lancamentos = gerar_lancamentos_do_mes(recorrencias, date(2026, 3, 15))

    assert len(lancamentos) == 1
    lanc = lancamentos[0]
    assert lanc.categoria == "Aluguel"
    assert lanc.valor == Decimal("1500.00")
    assert lanc.data == date(2026, 3, 5)
    assert lanc.tipo == TipoLancamento.DESPESA
    assert lanc.origem == Origem.RECORRENCIA
    assert lanc.confianca == Confianca.PARSER
    assert lanc.descricao == "Aluguel do apê"


def test_gera_lancamentos_para_multiplas_recorrencias():
    recorrencias = [
        Recorrencia(categoria="Aluguel", valor=Decimal("1500"), dia_do_mes=5),
        Recorrencia(categoria="Streaming", valor=Decimal("39.90"), dia_do_mes=10),
    ]

    lancamentos = gerar_lancamentos_do_mes(recorrencias, date(2026, 6, 1))

    assert len(lancamentos) == 2
    assert {l.categoria for l in lancamentos} == {"Aluguel", "Streaming"}


def test_ajusta_dia_do_mes_quando_mes_nao_tem_esse_dia():
    # Fevereiro de 2026 (não bissexto) tem 28 dias.
    recorrencias = [Recorrencia(categoria="Assinatura", valor=Decimal("10"), dia_do_mes=31)]

    lancamentos = gerar_lancamentos_do_mes(recorrencias, date(2026, 2, 10))

    assert lancamentos[0].data == date(2026, 2, 28)


def test_lista_vazia_de_recorrencias_gera_lista_vazia():
    assert gerar_lancamentos_do_mes([], date(2026, 1, 1)) == []


def test_recorrencia_rejeita_valor_float():
    with pytest.raises(ValidationError):
        Recorrencia(categoria="Aluguel", valor=1500.0, dia_do_mes=5)


def test_recorrencia_rejeita_valor_nao_positivo():
    with pytest.raises(ValidationError):
        Recorrencia(categoria="Aluguel", valor=Decimal("0"), dia_do_mes=5)


def test_recorrencia_rejeita_dia_do_mes_invalido():
    with pytest.raises(ValidationError):
        Recorrencia(categoria="Aluguel", valor=Decimal("10"), dia_do_mes=32)
