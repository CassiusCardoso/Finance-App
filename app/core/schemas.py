"""Pydantic schemas — o Lançamento e tipos relacionados.

Regras invioláveis (ARQUITETURA.md §5):
- valor é Decimal, sempre > 0, no máximo 2 casas decimais (NUMERIC(12,2)).
- Nunca aceitar float livre para dinheiro.
"""
from __future__ import annotations

import enum
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, field_validator


class TipoLancamento(str, enum.Enum):
    DESPESA = "despesa"
    RECEITA = "receita"


class Origem(str, enum.Enum):
    TEXTO = "texto"
    AUDIO = "audio"
    MANUAL = "manual"
    RECORRENCIA = "recorrencia"


class Confianca(str, enum.Enum):
    PARSER = "parser"
    LLM = "llm"
    MANUAL = "manual"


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

    @field_validator("valor", mode="before")
    @classmethod
    def _valor_deve_ser_decimal(cls, v):
        if isinstance(v, float):
            raise ValueError("valor não pode ser float; use Decimal ou str")
        return v

    @field_validator("valor")
    @classmethod
    def _valor_positivo_e_duas_casas(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("valor deve ser positivo")
        expoente = v.as_tuple().exponent
        if isinstance(expoente, int) and expoente < -2:
            raise ValueError("valor não pode ter mais de 2 casas decimais")
        return v
