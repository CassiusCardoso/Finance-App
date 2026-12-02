"""Camada 2 — fallback via LLM (Claude Haiku, tool use) — ARQUITETURA.md §6/§7.

Nunca usa texto livre: a chamada sempre força `tool_choice` para a tool
`registrar_lancamento`, garantindo resposta estruturada e validável.

O `client` é sempre injetado pelo chamador (nunca instanciado aqui) — isso
mantém este módulo testável sem tocar a API real da Anthropic.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from app.core.schemas import Confianca, Lancamento, Origem, TipoLancamento

TOOL_NAME = "registrar_lancamento"
MODEL_ID = "claude-haiku-4-5"


def build_tool_schema(categorias: list[str]) -> dict:
    """Monta o JSON Schema de tool use com `categoria` restrita ao enum real."""
    return {
        "name": TOOL_NAME,
        "description": "Extrai um lançamento financeiro da frase do usuário.",
        "input_schema": {
            "type": "object",
            "properties": {
                "valor": {"type": "number"},
                "categoria": {"type": "string", "enum": list(categorias)},
                "data": {"type": "string", "format": "date"},
                "descricao": {"type": "string"},
                "tipo": {"type": "string", "enum": ["despesa", "receita"]},
            },
            "required": ["valor", "categoria", "data", "tipo"],
        },
    }


def build_multi_tool_schema(categorias: list[str]) -> dict:
    """Variante que aceita uma lista de lançamentos (múltiplos gastos na frase)."""
    item_schema = build_tool_schema(categorias)["input_schema"]
    return {
        "name": "registrar_lancamentos",
        "description": "Extrai uma lista de lançamentos financeiros da frase do usuário.",
        "input_schema": {
            "type": "object",
            "properties": {
                "lancamentos": {
                    "type": "array",
                    "items": item_schema,
                }
            },
            "required": ["lancamentos"],
        },
    }


def _tool_input_para_lancamento(tool_input: dict[str, Any], categorias: list[str], texto: str) -> Lancamento:
    categoria = tool_input["categoria"]
    if categoria not in categorias:
        raise ValueError(f"Categoria '{categoria}' fora do enum permitido: {categorias}")

    data_str = tool_input.get("data")
    data_lanc = date.fromisoformat(data_str) if data_str else date.today()

    return Lancamento(
        valor=Decimal(str(tool_input["valor"])),
        categoria=categoria,
        tipo=TipoLancamento(tool_input["tipo"]),
        data=data_lanc,
        descricao=tool_input.get("descricao"),
        origem=Origem.TEXTO,
        texto_bruto=texto,
        confianca=Confianca.LLM,
    )


async def parse_com_llm(
    texto: str, categorias: list[str], client: Any, instrucao: str = ""
) -> Lancamento:
    """Chama o LLM (client injetado) com tool_choice forçado e retorna um Lancamento.

    Levanta ValueError se a categoria devolvida não estiver no enum esperado
    ou se a resposta não trouxer um tool_use válido.
    """
    schema = build_tool_schema(categorias)

    response = await client.messages.create(
        model=MODEL_ID,
        max_tokens=512,
        tools=[schema],
        tool_choice={"type": "tool", "name": TOOL_NAME},
        messages=[{"role": "user", "content": instrucao + texto}],
    )

    tool_block = next(
        (b for b in response.content if getattr(b, "type", None) == "tool_use" and b.name == TOOL_NAME),
        None,
    )
    if tool_block is None:
        raise ValueError("LLM não retornou tool_use válido")

    return _tool_input_para_lancamento(tool_block.input, categorias, texto)
