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

_PALETA = [
    "#6C5CE7",
    "#00B894",
    "#FDCB6E",
    "#E17055",
    "#0984E3",
    "#D63031",
    "#00CEC9",
    "#FD79A8",
]


def gerar_grafico_pizza(dados: dict[str, Decimal]) -> bytes | None:
    """Gera um gráfico de rosca (donut) de gastos por categoria como PNG em bytes.

    Retorna None se `dados` estiver vazio (nada a desenhar).
    """
    if not dados:
        return None

    categorias = list(dados.keys())
    valores = [float(v) for v in dados.values()]
    total = sum(valores)
    cores = [_PALETA[i % len(_PALETA)] for i in range(len(categorias))]

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.pie(
        valores,
        labels=categorias,
        autopct="%1.1f%%",
        pctdistance=0.82,
        colors=cores,
        wedgeprops=dict(width=0.4, edgecolor="white", linewidth=2),
        textprops={"fontsize": 10},
    )
    ax.set_title("Gastos por categoria", fontsize=14, fontweight="bold")
    ax.text(
        0,
        0,
        f"R$ {total:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."),
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
    )

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()


def gerar_grafico_linha(serie: list[tuple[date, Decimal]]) -> bytes | None:
    """Gera um gráfico de linha com área preenchida (evolução ao longo do
    tempo) como PNG em bytes.

    Retorna None se `serie` estiver vazia.
    """
    if not serie:
        return None

    datas = [item[0] for item in serie]
    valores = [float(item[1]) for item in serie]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(datas, valores, marker="o", color=_PALETA[0], linewidth=2, zorder=3)
    ax.fill_between(datas, valores, color=_PALETA[0], alpha=0.15)
    ax.set_title("Evolução de gastos", fontsize=14, fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ultimo_x, ultimo_y = datas[-1], valores[-1]
    ax.annotate(
        f"R$ {ultimo_y:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."),
        xy=(ultimo_x, ultimo_y),
        xytext=(10, 10),
        textcoords="offset points",
        fontsize=10,
        fontweight="bold",
    )

    fig.autofmt_xdate()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return buffer.getvalue()
