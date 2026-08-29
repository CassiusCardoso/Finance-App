"""Camada 1 — parser determinístico via regex (ARQUITETURA.md §6).

Stub para TDD. Deve reconhecer valor (50 | 50,00 | R$50 | 1.250,30),
data (hoje | ontem | dia 12 | 12/08) e categoria via alias.
Retorna None quando não conseguir extrair valor OU categoria com confiança,
forçando o fallback ao LLM.
"""
from __future__ import annotations

from app.core.schemas import Lancamento


class ParseError(Exception):
    """Levantado quando o parser determinístico não consegue extrair o lançamento."""


def parse_mensagem(texto: str, aliases: dict[str, str] | None = None) -> Lancamento | None:
    """Tenta extrair um Lancamento de `texto` usando regras determinísticas.

    Retorna None (ou levanta ParseError) se não houver valor OU categoria
    reconhecíveis, ou se houver ambiguidade (ex.: múltiplos gastos na frase).
    """
    raise NotImplementedError
