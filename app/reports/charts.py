"""Geração de gráficos (v3) — ARQUITETURA.md §7 ("v3 — Enxergar e controlar").

Usa matplotlib com backend não-interativo ('Agg') para gerar PNGs em memória,
sem tocar o disco. Entrada vazia retorna None (documentado em cada função).
"""
from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


def gerar_grafico_pizza(dados: dict[str, Decimal]) -> bytes | None:
    """Gera um gráfico de pizza (gastos por categoria) como PNG em bytes.

    Retorna None se `dados` estiver vazio (nada a desenhar).
    """
    if not dados:
        return None

    categorias = list(dados.keys())
    valores = [float(v) for v in dados.values()]

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(valores, labels=categorias, autopct="%1.1f%%")
    ax.set_title("Gastos por categoria")

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    return buffer.getvalue()


def gerar_grafico_linha(serie: list[tuple[date, Decimal]]) -> bytes | None:
    """Gera um gráfico de linha (evolução ao longo do tempo) como PNG em bytes.

    Retorna None se `serie` estiver vazia.
    """
    if not serie:
        return None

    datas = [item[0] for item in serie]
    valores = [float(item[1]) for item in serie]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(datas, valores, marker="o")
    ax.set_title("Evolução de gastos")
    fig.autofmt_xdate()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)
    return buffer.getvalue()
