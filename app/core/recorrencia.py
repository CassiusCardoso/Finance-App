"""Lançamentos recorrentes (aluguel, assinaturas) — v5 extra opcional.

Reaproveita o schema `Lancamento` existente (app/core/schemas.py). Não toca
em app/db/repo.py: quem for persistir os lançamentos gerados injeta sua
própria função de save (assinatura sugerida em `PersistirLancamento` abaixo).
"""
from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from typing import Protocol

from pydantic import BaseModel, field_validator

from app.core.schemas import Confianca, Lancamento, Origem, TipoLancamento


class Recorrencia(BaseModel):
    """Define um lançamento que se repete todo mês (aluguel, assinatura etc.)."""

    categoria: str
    valor: Decimal
    dia_do_mes: int
    descricao: str | None = None

    @field_validator("valor", mode="before")
    @classmethod
    def _valor_deve_ser_decimal(cls, v):
        if isinstance(v, float):
            raise ValueError("valor não pode ser float; use Decimal ou str")
        return v

    @field_validator("valor")
    @classmethod
    def _valor_positivo(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("valor deve ser positivo")
        return v

    @field_validator("dia_do_mes")
    @classmethod
    def _dia_valido(cls, v: int) -> int:
        if not 1 <= v <= 31:
            raise ValueError("dia_do_mes deve estar entre 1 e 31")
        return v


class PersistirLancamento(Protocol):
    """Interface esperada de uma função de persistência injetada pelo chamador.

    Assinatura sugerida para app/db/repo.py (ainda não implementada lá,
    para não conflitar com edição em paralelo):
        def salvar_lancamento(usuario_id: int, lancamento: Lancamento) -> None: ...
    """

    def __call__(self, usuario_id: int, lancamento: Lancamento) -> None: ...


def _dia_ajustado_ao_mes(ano: int, mes: int, dia_do_mes: int) -> int:
    """Ajusta dia_do_mes para o último dia válido do mês (ex.: 31 em fevereiro -> 28/29)."""
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    return min(dia_do_mes, ultimo_dia)


def gerar_lancamentos_do_mes(
    recorrencias: list[Recorrencia], mes_referencia: date
) -> list[Lancamento]:
    """Gera os lançamentos automáticos do mês a partir de uma lista de recorrências.

    Args:
        recorrencias: lançamentos recorrentes cadastrados (aluguel, assinaturas etc.).
        mes_referencia: qualquer data dentro do mês/ano para o qual gerar os lançamentos.

    Returns:
        Lista de `Lancamento` com origem=Origem.RECORRENCIA e confianca=Confianca.PARSER.
    """
    ano, mes = mes_referencia.year, mes_referencia.month
    lancamentos: list[Lancamento] = []
    for rec in recorrencias:
        dia = _dia_ajustado_ao_mes(ano, mes, rec.dia_do_mes)
        lancamentos.append(
            Lancamento(
                valor=rec.valor,
                categoria=rec.categoria,
                tipo=TipoLancamento.DESPESA,
                data=date(ano, mes, dia),
                descricao=rec.descricao,
                origem=Origem.RECORRENCIA,
                texto_bruto="recorrencia",
                confianca=Confianca.PARSER,
            )
        )
    return lancamentos
