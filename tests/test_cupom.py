"""Testes de app/core/cupom.py — textos de cupom como saem do OCR."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.core.cupom import parse_cupom, tem_valor_monetario

ALIASES = {"mercado": "Mercado", "supermercado": "Mercado", "drogaria": "Saúde"}

CUPOM_MERCADO = """SUPERMERCADO BOM PRECO LTDA
CNPJ: 12.345.678/0001-90
RUA DAS FLORES, 100
CUPOM FISCAL ELETRONICO
001 ARROZ 5KG       1 UN x 27,90    27,90
002 FEIJAO 1KG      2 UN x 8,50     17,00
QTD. TOTAL DE ITENS            2
VALOR TOTAL R$                 44,90
CARTAO DEBITO                  44,90
Total aproximado dos tributos R$ 9,12
15/03/2026 18:42:10
"""

CUPOM_COM_DESCONTO = """DROGARIA SAO JOAO
SUBTOTAL            1.300,00
VALOR TOTAL R$      1.300,00
DESCONTO               50,00
VALOR A PAGAR R$    1.250,00
"""


def test_extrai_total_categoria_estabelecimento_e_data():
    lancamento = parse_cupom(CUPOM_MERCADO, ALIASES, hoje=date(2026, 3, 20))

    assert lancamento.valor == Decimal("44.90")
    assert lancamento.categoria == "Mercado"
    assert lancamento.descricao == "SUPERMERCADO BOM PRECO LTDA"
    assert lancamento.data == date(2026, 3, 15)
    assert lancamento.texto_bruto == CUPOM_MERCADO


def test_valor_a_pagar_tem_prioridade_sobre_total():
    lancamento = parse_cupom(CUPOM_COM_DESCONTO, ALIASES, hoje=date(2026, 3, 20))

    assert lancamento.valor == Decimal("1250.00")
    assert lancamento.data == date(2026, 3, 20)


def test_data_futura_ou_invalida_usa_hoje():
    texto = "MERCADO X\nTOTAL 10,00\n45/13/2026\n10/04/2026"

    lancamento = parse_cupom(texto, ALIASES, hoje=date(2026, 3, 20))

    assert lancamento.data == date(2026, 3, 20)


def test_sem_linha_de_total_retorna_none():
    assert parse_cupom("MERCADO X\nARROZ 27,90\nFEIJAO 8,50", ALIASES) is None


def test_totais_divergentes_retorna_none():
    assert parse_cupom("MERCADO X\nTOTAL 10,00\nTOTAL 20,00", ALIASES) is None


def test_sem_categoria_reconhecida_retorna_none():
    assert parse_cupom("LOJA DO ZE\nTOTAL R$ 10,00", ALIASES) is None


def test_tem_valor_monetario():
    assert tem_valor_monetario("TOTAL 45,90")
    assert not tem_valor_monetario("~~ .. ;; l1I 2026")
    assert not tem_valor_monetario("")
