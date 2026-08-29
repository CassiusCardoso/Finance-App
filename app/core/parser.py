"""Camada 1 — parser determinístico via regex (ARQUITETURA.md §6).

Reconhece valor (50 | 50,00 | R$50 | 1.250,30), data (hoje | ontem | dia 12 | 12/08)
e categoria via alias. Retorna None quando não conseguir extrair valor OU
categoria com confiança, ou houver ambiguidade, forçando o fallback ao LLM.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from app.core.schemas import Lancamento, TipoLancamento

RECEITA_KEYWORDS = ("recebi", "salario", "salário")

# Valor: aceita "R$" opcional, milhar com ponto, decimal com vírgula ou ponto.
_VALOR_RE = re.compile(
    r"r?\$?\s*(?P<num>\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)",
    re.IGNORECASE,
)


class ParseError(Exception):
    """Levantado quando o parser determinístico não consegue extrair o lançamento."""


def _sem_acento(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _normaliza(texto: str) -> str:
    return _sem_acento(texto).lower()


def _parse_valor(
    texto: str, spans_excluidos: list[tuple[int, int]] | None = None
) -> tuple[Decimal, tuple[int, int]] | None:
    """Extrai um único valor monetário do texto. Retorna None se ambíguo/ausente."""
    # Bloqueia intervalos explícitos ("entre 40 e 50") e "e" ligando dois valores numéricos.
    if re.search(r"\bentre\b.*\d", texto, re.IGNORECASE):
        return None

    candidatos = []
    for m in _VALOR_RE.finditer(texto):
        bruto = m.group("num")
        candidatos.append((m.start(), m.end(), bruto))

    if not candidatos:
        return None

    # Se houver mais de um número candidato a valor monetário (fora do contexto
    # de data ou de um alias numérico como "99"), é ambíguo — números que fazem
    # parte de datas (dia 12, 12/08) ou de aliases não devem contar.
    datas_spans = [m.span() for m in re.finditer(r"\bdia\s+\d{1,2}(?:/\d{1,2})?\b|\b\d{1,2}/\d{1,2}\b", texto, re.IGNORECASE)]
    spans_excluidos = spans_excluidos or []

    def excluido(start: int, end: int) -> bool:
        for s, e in datas_spans + spans_excluidos:
            if start < e and end > s:
                return True
        return False

    valores_reais = [(pos, end, bruto) for pos, end, bruto in candidatos if not excluido(pos, end)]

    if not valores_reais:
        return None
    if len(valores_reais) > 1:
        return None

    pos, end, bruto = valores_reais[0]
    normalizado = _normaliza_numero(bruto)
    try:
        valor = Decimal(normalizado)
    except InvalidOperation:
        return None
    if valor <= 0:
        return None
    return valor, (pos, end)


def _normaliza_numero(bruto: str) -> str:
    """Converte '1.250,30' ou '50,00' ou '50.00' ou '50' para string decimal."""
    if "," in bruto and "." in bruto:
        # 1.250,30 -> milhar com ponto, decimal com vírgula
        bruto = bruto.replace(".", "").replace(",", ".")
    elif "," in bruto:
        bruto = bruto.replace(",", ".")
    return bruto


def _parse_data(texto_norm: str, hoje: date) -> tuple[date, tuple[int, int] | None]:
    m = re.search(r"\bontem\b", texto_norm)
    if m:
        return hoje - timedelta(days=1), m.span()
    m = re.search(r"\bhoje\b", texto_norm)
    if m:
        return hoje, m.span()

    m = re.search(r"\bdia\s+(\d{1,2})/(\d{1,2})\b", texto_norm)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2))
        return date(hoje.year, mes, dia), m.span()

    m = re.search(r"\b(\d{1,2})/(\d{1,2})\b", texto_norm)
    if m:
        dia, mes = int(m.group(1)), int(m.group(2))
        return date(hoje.year, mes, dia), m.span()

    m = re.search(r"\bdia\s+(\d{1,2})\b", texto_norm)
    if m:
        dia = int(m.group(1))
        return date(hoje.year, hoje.month, dia), m.span()

    return hoje, None


_FILLER_RE = re.compile(r"\b(?:gastei|paguei|recebi|reais|r\$)\b", re.IGNORECASE)
_CONECTOR_PALAVRA = r"(?:e|de|do|da|no|na|em|com|por|pelo|pela)"
_CONECTORES_BORDA_INICIO = re.compile(
    rf"^(?:\s*[,\-–]\s*|\s*\b{_CONECTOR_PALAVRA}\b\s*)+", re.IGNORECASE
)
_CONECTORES_BORDA_FIM = re.compile(
    rf"(?:\s*[,\-–]\s*|\s*\b{_CONECTOR_PALAVRA}\b\s*)+$", re.IGNORECASE
)


def _extrai_descricao(texto: str, spans_usados: list[tuple[int, int]]) -> str | None:
    """Devolve o texto residual fora dos spans já reconhecidos como valor,
    data ou categoria, limpo de conectores soltos nas pontas."""
    spans = sorted(s for s in spans_usados if s is not None)
    merged: list[tuple[int, int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    partes = []
    pos = 0
    for s, e in merged:
        partes.append(texto[pos:s])
        pos = e
    partes.append(texto[pos:])

    residual = " ".join(p.strip() for p in partes if p.strip())
    residual = _FILLER_RE.sub(" ", residual)
    residual = re.sub(r"\s+", " ", residual).strip()

    anterior = None
    while anterior != residual:
        anterior = residual
        residual = _CONECTORES_BORDA_INICIO.sub("", residual)
        residual = _CONECTORES_BORDA_FIM.sub("", residual)
        residual = residual.strip(" ,.-")

    if len(residual) < 3:
        return None
    return residual


def _parse_categoria(texto_norm: str, aliases: dict[str, str]) -> tuple[str | None, list[tuple[int, int]]]:
    encontrados = set()
    spans: list[tuple[int, int]] = []
    for alias, categoria in aliases.items():
        alias_norm = _normaliza(alias)
        if alias_norm.isdigit():
            # Evita casar um alias numérico (ex.: "99") quando ele é parte de
            # um valor decimal maior, como em "99,99".
            padrao = rf"(?<![\d,.]){re.escape(alias_norm)}(?![\d,.])"
        else:
            padrao = rf"\b{re.escape(alias_norm)}\b"
        m = re.search(padrao, texto_norm)
        if m:
            encontrados.add(categoria)
            spans.append(m.span())

    if len(encontrados) != 1:
        return None, []
    return next(iter(encontrados)), spans


def _multiplos_gastos(texto_norm: str) -> bool:
    """Heurística: mais de uma ocorrência de verbo de gasto ou " e " ligando
    dois valores numéricos distintos costuma indicar múltiplos lançamentos."""
    verbos = len(re.findall(r"\b(gastei|paguei|recebi)\b", texto_norm))
    if verbos > 1:
        return True
    return False


def parse_mensagem(texto: str, aliases: dict[str, str] | None = None) -> Lancamento | None:
    """Tenta extrair um Lancamento de `texto` usando regras determinísticas.

    Retorna None se não houver valor OU categoria reconhecíveis, ou se houver
    ambiguidade (ex.: múltiplos gastos na frase).
    """
    if not texto or not texto.strip():
        return None

    aliases = aliases or {}
    texto_norm = _normaliza(texto)

    if _multiplos_gastos(texto_norm):
        return None

    categoria, alias_spans = _parse_categoria(texto_norm, aliases)
    if categoria is None:
        return None

    resultado_valor = _parse_valor(texto_norm, alias_spans)
    if resultado_valor is None:
        return None
    valor, valor_span = resultado_valor

    hoje = date.today()
    data_lanc, data_span = _parse_data(texto_norm, hoje)

    tipo = TipoLancamento.RECEITA if any(k in texto_norm for k in RECEITA_KEYWORDS) else TipoLancamento.DESPESA

    spans_usados = list(alias_spans) + [valor_span]
    if data_span is not None:
        spans_usados.append(data_span)
    descricao = _extrai_descricao(texto, spans_usados)

    return Lancamento(
        valor=valor,
        categoria=categoria,
        tipo=tipo,
        data=data_lanc,
        texto_bruto=texto,
        descricao=descricao,
    )
