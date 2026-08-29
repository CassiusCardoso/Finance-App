"""Testes do parser determinístico (Camada 1) — ARQUITETURA.md §6.

Convenção: parse_mensagem(texto, aliases) retorna um Lancamento quando
consegue extrair valor + categoria com confiança, ou None quando falha
(forçando fallback ao LLM).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.parser import parse_mensagem

pytestmark = pytest.mark.usefixtures("categorias_aliases")

# (texto, valor_esperado, categoria_esperada, data_esperada)
CASOS_VALIDOS = [
    ("gastei 50 no mercado", Decimal("50"), "Alimentação", None),
    ("gastei 50,00 no mercado", Decimal("50.00"), "Alimentação", None),
    ("gastei R$50 no mercado", Decimal("50"), "Alimentação", None),
    ("gastei R$ 50,00 no mercado", Decimal("50.00"), "Alimentação", None),
    ("gastei 1.250,30 no mercado", Decimal("1250.30"), "Alimentação", None),
    ("50 reais no mercado", Decimal("50"), "Alimentação", None),
    ("gastei 30 de uber", Decimal("30"), "Transporte", None),
    ("gastei 25 no ifood hoje", Decimal("25"), "Alimentação", "hoje"),
    ("gastei 25 no ifood ontem", Decimal("25"), "Alimentação", "ontem"),
    ("gastei 40 na farmacia dia 12", Decimal("40"), "Saúde", "dia12"),
    ("gastei 40 na farmácia dia 12/08", Decimal("40"), "Saúde", "12/08"),
    ("paguei 19,90 de netflix", Decimal("19.90"), "Assinaturas", None),
    ("paguei 21,90 de spotify", Decimal("21.90"), "Assinaturas", None),
    ("gastei 100 de gasolina", Decimal("100"), "Transporte", None),
    ("gastei 15 de onibus", Decimal("15"), "Transporte", None),
    ("gastei 8 no lanche", Decimal("8"), "Alimentação", None),
    ("gastei 45 na padaria", Decimal("45"), "Alimentação", None),
    ("gastei 200 no restaurante", Decimal("200"), "Alimentação", None),
    ("paguei 60 de remedio", Decimal("60"), "Saúde", None),
    ("paguei 1500 de aluguel", Decimal("1500"), "Moradia", None),
    ("paguei 90 de luz", Decimal("90"), "Moradia", None),
    ("paguei 70 de agua", Decimal("70"), "Moradia", None),
    ("paguei 99,99 de internet", Decimal("99.99"), "Moradia", None),
    ("recebi 3000 de salario", Decimal("3000"), "Renda", None),
    ("gastei 12,50 no supermercado", Decimal("12.50"), "Alimentação", None),
    ("35 no uber ontem", Decimal("35"), "Transporte", "ontem"),
    ("gastei 22 de 99 (corrida)", Decimal("22"), "Transporte", None),
    ("gastei R$1.000,00 no mercado", Decimal("1000.00"), "Alimentação", None),
    ("gastei 5,5 no lanche", Decimal("5.5"), "Alimentação", None),
    ("mercado 33,20", Decimal("33.20"), "Alimentação", None),
]


@pytest.mark.parametrize("texto,valor,categoria,_data", CASOS_VALIDOS)
def test_parser_extrai_valor_e_categoria(texto, valor, categoria, _data, categorias_aliases):
    """Frases determinísticas comuns devem virar Lancamento com valor e categoria corretos."""
    resultado = parse_mensagem(texto, categorias_aliases)
    assert resultado is not None
    assert resultado.valor == valor
    assert resultado.categoria == categoria


# Frases que devem FALHAR o parser determinístico e forçar fallback ao LLM
CASOS_INVALIDOS = [
    "gastei no mercado",  # sem valor
    "50 reais",  # sem categoria reconhecível
    "gastei 50 no mercado e 30 de uber",  # múltiplos gastos numa frase
    "paguei a parcela do dentista e ainda comprei um lanche depois",  # ambíguo + múltiplo
    "cinquenta reais no mercado",  # valor por extenso, fora do regex
    "gastei uma grana no rolê",  # valor vago
    "",  # vazio
    "bom dia",  # não é um gasto
    "quanto gastei esse mes",  # pergunta, não lançamento
    "gastei entre 40 e 50 no mercado",  # valor ambíguo (intervalo)
]


@pytest.mark.parametrize("texto", CASOS_INVALIDOS)
def test_parser_falha_e_forca_fallback_llm(texto, categorias_aliases):
    """Frases ambíguas, sem valor ou com múltiplos gastos devem retornar None (fallback ao LLM)."""
    resultado = parse_mensagem(texto, categorias_aliases)
    assert resultado is None


# (texto, fragmentos_esperados_na_descricao)
CASOS_COM_DESCRICAO = [
    ("gastei 50 no mercado, foi uma compra pro churrasco", ["compra", "churrasco"]),
    ("gastei 30 de uber do trabalho pra casa", ["trabalho", "casa"]),
    ("gastei 40 no ifood, hamburguer pelo aplicativo", ["hamburguer"]),
]


@pytest.mark.parametrize("texto,fragmentos", CASOS_COM_DESCRICAO)
def test_parser_extrai_descricao_do_texto_residual(texto, fragmentos, categorias_aliases):
    """Texto que sobra após extrair valor/categoria/data deve virar `descricao`."""
    resultado = parse_mensagem(texto, categorias_aliases)
    assert resultado is not None
    assert resultado.descricao is not None
    descricao_norm = resultado.descricao.lower()
    for fragmento in fragmentos:
        assert fragmento in descricao_norm


def test_parser_sem_texto_residual_descricao_e_none(categorias_aliases):
    """Frase simples, sem sobra de texto além de valor/categoria/data, não deve gerar descrição."""
    resultado = parse_mensagem("gastei 50 no mercado", categorias_aliases)
    assert resultado is not None
    assert resultado.descricao is None
