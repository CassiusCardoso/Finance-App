"""Testes de contrato do fallback LLM (Camada 2, tool use) — ARQUITETURA.md §6.

A API da Anthropic NUNCA deve ser chamada de verdade nestes testes: o client
é sempre um mock/stub injetado em parse_com_llm.
"""
from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.llm import TOOL_NAME, build_tool_schema, parse_com_llm

CATEGORIAS = ["Alimentação", "Transporte", "Saúde", "Moradia", "Assinaturas", "Renda"]


def test_schema_da_tool_restringe_categoria_a_enum():
    """O JSON Schema da tool use deve declarar `categoria` como enum das categorias reais."""
    schema = build_tool_schema(CATEGORIAS)
    propriedades = schema["input_schema"]["properties"]
    assert propriedades["categoria"]["enum"] == CATEGORIAS


def test_schema_da_tool_tem_campos_obrigatorios():
    """O schema deve exigir valor, categoria, data, tipo (descricao é opcional)."""
    schema = build_tool_schema(CATEGORIAS)
    obrigatorios = set(schema["input_schema"]["required"])
    assert {"valor", "categoria", "data", "tipo"}.issubset(obrigatorios)


def test_schema_nao_permite_categoria_fora_do_enum():
    """categoria não pode aceitar texto livre fora da lista de categorias do usuário."""
    schema = build_tool_schema(CATEGORIAS)
    propriedades = schema["input_schema"]["properties"]
    assert "Categoria Inventada" not in propriedades["categoria"]["enum"]


@pytest.mark.asyncio
async def test_parse_com_llm_usa_client_mockado_nunca_api_real():
    """parse_com_llm deve usar exclusivamente o client injetado (mock), nunca uma API real."""
    fake_response = MagicMock()
    fake_response.stop_reason = "tool_use"
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = TOOL_NAME
    tool_block.input = {
        "valor": 50.0,
        "categoria": "Alimentação",
        "data": "2026-08-29",
        "tipo": "despesa",
        "descricao": "mercado",
    }
    fake_response.content = [tool_block]

    client = MagicMock()
    client.messages.create = AsyncMock(return_value=fake_response)

    resultado = await parse_com_llm(
        "paguei a parcela do dentista e ainda comprei um lanche depois",
        CATEGORIAS,
        client,
    )

    client.messages.create.assert_awaited_once()
    assert resultado.valor == Decimal("50.00")
    assert resultado.categoria == "Alimentação"
    assert resultado.confianca.value == "llm"


@pytest.mark.asyncio
async def test_parse_com_llm_rejeita_categoria_fora_do_enum():
    """Se o modelo (por algum motivo) devolver categoria fora do enum, deve levantar erro."""
    fake_response = MagicMock()
    fake_response.stop_reason = "tool_use"
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = TOOL_NAME
    tool_block.input = {
        "valor": 50.0,
        "categoria": "Categoria Inventada",
        "data": "2026-08-29",
        "tipo": "despesa",
    }
    fake_response.content = [tool_block]

    client = MagicMock()
    client.messages.create = AsyncMock(return_value=fake_response)

    with pytest.raises(ValueError):
        await parse_com_llm("frase qualquer", CATEGORIAS, client)
