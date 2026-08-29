"""Testes de app/mcp_server.py — sem subir servidor real, com dados mockados."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.schemas import Confianca, Lancamento, Origem, TipoLancamento
from app.mcp_server import consultar_gastos, registrar_gasto


def _lancamento_exemplo(**overrides) -> Lancamento:
    dados = dict(
        valor=Decimal("50.00"),
        categoria="Mercado",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 3, 10),
    )
    dados.update(overrides)
    return Lancamento(**dados)


def test_consultar_gastos_retorna_lista_de_dicts_no_formato_esperado():
    lancamentos_mockados = [_lancamento_exemplo(), _lancamento_exemplo(categoria="Transporte", valor=Decimal("20.00"))]

    def fake_buscar(usuario_id, mes):
        assert usuario_id == 42
        assert mes == date(2026, 3, 1)
        return lancamentos_mockados

    resultado = consultar_gastos(42, date(2026, 3, 1), buscar_lancamentos=fake_buscar)

    assert resultado == [
        {
            "valor": "50.00",
            "categoria": "Mercado",
            "tipo": "despesa",
            "data": "2026-03-10",
            "descricao": None,
            "origem": "texto",
            "confianca": "parser",
        },
        {
            "valor": "20.00",
            "categoria": "Transporte",
            "tipo": "despesa",
            "data": "2026-03-10",
            "descricao": None,
            "origem": "texto",
            "confianca": "parser",
        },
    ]


def test_consultar_gastos_lista_vazia():
    resultado = consultar_gastos(1, date(2026, 1, 1), buscar_lancamentos=lambda uid, mes: [])
    assert resultado == []


def test_registrar_gasto_interpreta_texto_e_persiste():
    salvos = []

    def fake_salvar(usuario_id, lancamento):
        salvos.append((usuario_id, lancamento))

    resultado = registrar_gasto(
        7,
        "gastei 50 no mercado",
        salvar_lancamento=fake_salvar,
        aliases={"mercado": "Mercado"},
    )

    assert resultado["categoria"] == "Mercado"
    assert resultado["valor"] == "50"
    assert resultado["tipo"] == "despesa"
    assert len(salvos) == 1
    assert salvos[0][0] == 7
    assert isinstance(salvos[0][1], Lancamento)


def test_registrar_gasto_texto_nao_interpretavel_levanta_value_error():
    with pytest.raises(ValueError):
        registrar_gasto(7, "blablabla sem sentido", salvar_lancamento=lambda uid, lanc: None)
