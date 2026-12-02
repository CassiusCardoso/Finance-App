"""Parser determinístico do texto bruto de cupom fiscal (saída do OCR).

Só aceita quando acha um total sem ambiguidade E uma única categoria; caso
contrário retorna None para o chamador cair no fallback LLM.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from app.core.parser import _normaliza, _normaliza_numero, _parse_categoria
from app.core.schemas import Lancamento, TipoLancamento

# Repetições limitadas evitam backtracking excessivo em texto ruidoso.
_DINHEIRO_RE = re.compile(
    r"(?<![\d.,])(?:\d{1,3}(?:\.\d{3}){1,3},\d{2}|\d{1,9}[.,]\d{2})(?![\d.,])"
)
_DATA_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")
_NAO_E_TOTAL_RE = re.compile(r"sub\s*-?total|tributo|imposto|desconto|troco|itens")
_NAO_E_NOME_RE = re.compile(r"cnpj|cupom|danfe|documento|extrato|nota fiscal")


def tem_valor_monetario(texto: str) -> bool:
    """Sem nenhum valor em formato de dinheiro, o cupom é considerado ilegível."""
    return _DINHEIRO_RE.search(texto) is not None


def _extrai_total(texto_norm: str) -> Decimal | None:
    """"Valor a pagar" tem prioridade sobre "total"; valores divergentes = None."""
    linhas = texto_norm.splitlines()
    for padrao in (r"a pagar", r"total"):
        valores = {
            Decimal(_normaliza_numero(achados[-1]))
            for linha in linhas
            if re.search(padrao, linha)
            and not _NAO_E_TOTAL_RE.search(linha)
            and (achados := _DINHEIRO_RE.findall(linha))
        }
        if valores:
            total = valores.pop()
            return total if not valores and total > 0 else None
    return None


def _extrai_estabelecimento(texto: str) -> str | None:
    """Primeira linha com cara de nome (costuma ser o topo do cupom)."""
    for linha in texto.splitlines():
        if re.search(r"[^\W\d_]{3,}", linha) and not _NAO_E_NOME_RE.search(_normaliza(linha)):
            return linha.strip()[:60]
    return None


def _extrai_data(texto: str, hoje: date) -> date:
    m = _DATA_RE.search(texto)
    if m:
        dia, mes, ano = map(int, m.groups())
        try:
            data = date(ano, mes, dia)
        except ValueError:
            return hoje
        if data <= hoje:
            return data
    return hoje


def parse_cupom(
    texto: str, aliases: dict[str, str], hoje: date | None = None
) -> Lancamento | None:
    texto_norm = _normaliza(texto)
    total = _extrai_total(texto_norm)
    categoria, _ = _parse_categoria(texto_norm, aliases)
    if total is None or categoria is None:
        return None

    return Lancamento(
        valor=total,
        categoria=categoria,
        tipo=TipoLancamento.DESPESA,
        data=_extrai_data(texto, hoje or date.today()),
        descricao=_extrai_estabelecimento(texto),
        texto_bruto=texto,
    )
