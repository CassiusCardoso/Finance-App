"""Exportação de lançamentos em CSV (v3) — ARQUITETURA.md §7.

Gera o CSV em memória (io.StringIO), sem tocar disco; a função é pura para
facilitar testes. O handler do bot é responsável por enviar como documento.
"""
from __future__ import annotations

import csv
import io
from typing import Any

CABECALHO = ["data", "categoria", "tipo", "valor", "descricao"]


def gerar_csv(lancamentos: list[Any]) -> str:
    """Gera um CSV (string) com os lançamentos informados.

    Colunas: data (ISO), categoria, tipo, valor (2 casas), descricao.
    Lista vazia gera apenas o cabeçalho.
    """
    buffer = io.StringIO()
    escritor = csv.writer(buffer)
    escritor.writerow(CABECALHO)

    for lanc in lancamentos:
        escritor.writerow(
            [
                lanc["data"].isoformat(),
                lanc["categoria"],
                lanc["tipo"],
                f"{lanc['valor']:.2f}",
                lanc.get("descricao") or "",
            ]
        )

    return buffer.getvalue()
