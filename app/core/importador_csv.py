"""Importador de extrato bancário genérico via CSV — v5 extra opcional.

Lê um CSV de extrato com colunas configuráveis (nomes variam por banco) e
converte cada linha em um `Lancamento`, marcando confianca=Confianca.MANUAL
e categoria=None (pedindo categorização manual posterior pelo usuário).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.core.schemas import Confianca, Lancamento, Origem, TipoLancamento

CATEGORIA_NAO_CATEGORIZADO = "Não categorizado"

_FORMATOS_DATA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y")


class ImportacaoCsvError(Exception):
    """Levantado quando uma linha do CSV não pode ser convertida em Lancamento."""


def _parse_data(bruto: str) -> date:
    bruto = bruto.strip()
    for fmt in _FORMATOS_DATA:
        try:
            return datetime.strptime(bruto, fmt).date()
        except ValueError:
            continue
    raise ImportacaoCsvError(f"Data inválida ou formato não reconhecido: {bruto!r}")


def _parse_valor(bruto: str) -> tuple[Decimal, TipoLancamento]:
    """Extrai valor absoluto e tipo (despesa se negativo, receita se positivo)."""
    bruto = bruto.strip().replace("R$", "").strip()
    negativo = bruto.startswith("-")
    if negativo:
        bruto = bruto[1:].strip()
    # Trata separador de milhar '.' e decimal ',' (padrão brasileiro), com fallback.
    if "," in bruto and "." in bruto:
        bruto = bruto.replace(".", "").replace(",", ".")
    elif "," in bruto:
        bruto = bruto.replace(",", ".")
    try:
        valor = Decimal(bruto)
    except InvalidOperation as exc:
        raise ImportacaoCsvError(f"Valor inválido: {bruto!r}") from exc
    if valor < 0:
        negativo = True
        valor = -valor
    if valor == 0:
        raise ImportacaoCsvError("Valor não pode ser zero")
    tipo = TipoLancamento.DESPESA if negativo else TipoLancamento.RECEITA
    return valor, tipo


def importar_extrato_csv(
    conteudo_csv: str, mapeamento_colunas: dict
) -> list[Lancamento]:
    """Importa um extrato bancário em CSV para uma lista de `Lancamento`.

    Args:
        conteudo_csv: conteúdo bruto do arquivo CSV (já lido como string).
        mapeamento_colunas: mapeia os campos lógicos para os nomes de coluna
            reais do arquivo, ex: {'data': 'Data', 'valor': 'Valor',
            'descricao': 'Histórico'}. A chave 'categoria' é opcional.

    Returns:
        Lista de `Lancamento` com categoria='Não categorizado' (ou a coluna
        mapeada, se houver) e confianca=Confianca.MANUAL, origem=Origem.MANUAL.

    Raises:
        ImportacaoCsvError: se uma linha tiver data ou valor inválidos.
    """
    col_data = mapeamento_colunas["data"]
    col_valor = mapeamento_colunas["valor"]
    col_descricao = mapeamento_colunas.get("descricao")
    col_categoria = mapeamento_colunas.get("categoria")

    leitor = csv.DictReader(io.StringIO(conteudo_csv))
    lancamentos: list[Lancamento] = []

    for linha in leitor:
        if not linha.get(col_data) or not linha.get(col_valor):
            continue

        data_lanc = _parse_data(linha[col_data])
        valor, tipo = _parse_valor(linha[col_valor])
        descricao = linha.get(col_descricao) if col_descricao else None
        categoria = (
            linha.get(col_categoria) or CATEGORIA_NAO_CATEGORIZADO
            if col_categoria
            else CATEGORIA_NAO_CATEGORIZADO
        )

        lancamentos.append(
            Lancamento(
                valor=valor,
                categoria=categoria,
                tipo=tipo,
                data=data_lanc,
                descricao=descricao,
                origem=Origem.MANUAL,
                texto_bruto=None,
                confianca=Confianca.MANUAL,
            )
        )

    return lancamentos
