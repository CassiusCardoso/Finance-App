"""Camada 2 — LLM fallback via tool use (Claude Haiku), ARQUITETURA.md §6.

Stub para TDD. Nunca deve ser chamado com a API real em testes — sempre mockar
o client Anthropic.
"""
from __future__ import annotations

from typing import Any

from app.core.schemas import Lancamento

TOOL_NAME = "registrar_lancamento"


def build_tool_schema(categorias_validas: list[str]) -> dict[str, Any]:
    """Monta o JSON Schema da tool use, com `categoria` restrita a enum das
    categorias reais do usuário (nunca texto livre).
    """
    raise NotImplementedError


async def parse_com_llm(
    texto: str,
    categorias_validas: list[str],
    client: Any,
) -> Lancamento:
    """Chama o LLM (client injetado, deve ser mockado nos testes) com tool use
    e converte a resposta estruturada em Lancamento.
    """
    raise NotImplementedError
