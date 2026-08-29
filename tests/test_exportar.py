"""Testes de app/reports/exportar.py (v3) — geração de CSV em memória."""
from __future__ import annotations

import csv
import io
from datetime import date
from decimal import Decimal

from app.reports.exportar import gerar_csv


def test_gerar_csv_cabecalho_e_linhas():
    lancamentos = [
        {
            "data": date(2026, 8, 1),
            "categoria": "Alimentação",
            "tipo": "despesa",
            "valor": Decimal("50.00"),
            "descricao": "mercado",
        },
        {
            "data": date(2026, 8, 2),
            "categoria": "Transporte",
            "tipo": "despesa",
            "valor": Decimal("20.00"),
            "descricao": None,
        },
    ]
    csv_texto = gerar_csv(lancamentos)
    leitor = csv.reader(io.StringIO(csv_texto))
    linhas = list(leitor)

    assert linhas[0] == ["data", "categoria", "tipo", "valor", "descricao"]
    assert linhas[1] == ["2026-08-01", "Alimentação", "despesa", "50.00", "mercado"]
    assert linhas[2] == ["2026-08-02", "Transporte", "despesa", "20.00", ""]


def test_gerar_csv_vazio_retorna_so_cabecalho():
    csv_texto = gerar_csv([])
    leitor = csv.reader(io.StringIO(csv_texto))
    linhas = list(leitor)
    assert linhas == [["data", "categoria", "tipo", "valor", "descricao"]]
