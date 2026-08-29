"""Pydantic schemas — o Lançamento e tipos relacionados.

Stub para TDD (Agente QA). Implementação real fica a cargo dos Agentes 2/3.
"""
from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class TipoLancamento(str, enum.Enum):
    DESPESA = "despesa"
    RECEITA = "receita"


class Origem(str, enum.Enum):
    TEXTO = "texto"
    AUDIO = "audio"
    MANUAL = "manual"


class Confianca(str, enum.Enum):
    PARSER = "parser"
    LLM = "llm"


class Lancamento(BaseModel):
    """Representa um lançamento financeiro validado.

    valor: Decimal positivo, NUNCA float (regra de ARQUITETURA.md §5).
    """

    valor: Decimal
    categoria: str
    tipo: TipoLancamento
    data: date
    descricao: str | None = None
    origem: Origem = Origem.TEXTO
    texto_bruto: str | None = None
    confianca: Confianca = Confianca.PARSER

    def __init__(self, **data):
        raise NotImplementedError
