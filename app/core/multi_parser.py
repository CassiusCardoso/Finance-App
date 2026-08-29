"""Suporte a múltiplos lançamentos numa única frase — ARQUITETURA.md §6.

Tenta separar a frase por conectivos (" e ", ",") e rodar `parse_mensagem`
em cada parte. Se qualquer parte falhar (parser determinístico não conseguir
extrair), quem chamar deve cair no fallback LLM usando `build_multi_tool_schema`
(app/core/llm.py) para pedir uma lista de lançamentos de uma vez.
"""
from __future__ import annotations

import re

from app.core.parser import parse_mensagem
from app.core.schemas import Lancamento

_SEPARADOR_RE = re.compile(r"\s+e\s+|,\s*", re.IGNORECASE)


def divide_partes(texto: str) -> list[str]:
    """Divide `texto` em partes candidatas a lançamentos individuais."""
    partes = [p.strip() for p in _SEPARADOR_RE.split(texto) if p.strip()]
    return partes or [texto]


def parse_multiplos(texto: str, aliases: dict[str, str] | None = None) -> list[Lancamento] | None:
    """Tenta extrair múltiplos lançamentos separando por " e " / ",".

    Retorna a lista de Lancamento se TODAS as partes forem reconhecidas pelo
    parser determinístico, ou None se qualquer parte falhar (sinal para o
    chamador cair no fallback LLM).
    """
    partes = divide_partes(texto)
    if len(partes) < 2:
        return None

    resultado: list[Lancamento] = []
    for parte in partes:
        lancamento = parse_mensagem(parte, aliases)
        if lancamento is None:
            return None
        resultado.append(lancamento)
    return resultado


__all__ = ["divide_partes", "parse_multiplos"]
