"""Testes das funções puras de dashboard/queries.py usando SQLite in-memory.

Não precisa de Postgres real: criamos tabelas mínimas compatíveis com o
schema (lancamentos, categorias) num SQLite in-memory via SQLAlchemy.
"""

import datetime as dt
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from queries import (
    get_lancamentos,
    get_categorias,
    total_periodo,
    totais_por_categoria,
    evolucao_diaria,
    comparativo_mes_atual_vs_anterior,
)

USUARIO_ID = "3fa85f64-5717-4562-b3fc-2c963f66afa6"
# Data fixa: com a data real, os testes falhavam nos primeiros dias do mês.
HOJE = dt.date(2026, 3, 20)


@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                create table categorias (
                    id integer primary key,
                    usuario_id text,
                    nome text,
                    emoji text,
                    tipo text,
                    ativa boolean default 1
                )
                """
            )
        )
        conn.execute(
            text(
                """
                create table lancamentos (
                    id integer primary key,
                    usuario_id text,
                    categoria_id integer,
                    valor numeric,
                    descricao text,
                    data date,
                    deletado_em timestamp
                )
                """
            )
        )

        conn.execute(
            text(
                "insert into categorias (id, usuario_id, nome, emoji, tipo, ativa) values "
                "(1, :u, 'Alimentação', '🍔', 'despesa', 1), "
                "(2, :u, 'Transporte', '🚌', 'despesa', 1), "
                "(3, null, 'Saúde', '💊', 'despesa', 1), "
                "(4, :u, 'Categoria Inativa', '🚫', 'despesa', 0)"
            ),
            {"u": USUARIO_ID},
        )

        # mês atual: hoje
        hoje = HOJE
        inicio_mes = hoje.replace(day=1)
        mes_anterior = (inicio_mes - dt.timedelta(days=1)).replace(day=15)

        lancamentos = [
            # (categoria_id, valor, descricao, data, deletado)
            (1, 50.00, "mercado", inicio_mes, False),
            (1, 30.00, "ifood", inicio_mes + dt.timedelta(days=1), False),
            (2, 20.00, "uber", inicio_mes + dt.timedelta(days=2), False),
            (1, 100.00, "mercado mes passado", mes_anterior, False),
            (1, 999.00, "lancamento desfeito", inicio_mes, True),
        ]
        for cat_id, valor, desc, data, deletado in lancamentos:
            conn.execute(
                text(
                    "insert into lancamentos (usuario_id, categoria_id, valor, descricao, data, deletado_em) "
                    "values (:u, :c, :v, :d, :dt, :del)"
                ),
                {
                    "u": USUARIO_ID,
                    "c": cat_id,
                    "v": valor,
                    "d": desc,
                    "dt": data.isoformat(),
                    "del": "2026-01-01T00:00:00" if deletado else None,
                },
            )
    return eng


def test_get_categorias(engine):
    df = get_categorias(engine, USUARIO_ID)
    # inclui categoria global (usuario_id null), exclui a inativa
    assert set(df["nome"]) == {"Alimentação", "Transporte", "Saúde"}


def test_get_lancamentos_periodo(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje)
    # os 3 lançamentos do mês atual, não o do mês passado nem o desfeito (soft-deleted)
    assert len(df) == 3
    assert set(df["categoria"]) == {"Alimentação", "Transporte"}


def test_get_lancamentos_ignora_soft_deleted(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje)
    assert 999.00 not in df["valor"].values
    assert "lancamento desfeito" not in df["descricao"].values


def test_get_lancamentos_filtra_categoria(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje, categoria="Transporte")
    assert len(df) == 1
    assert df.iloc[0]["categoria"] == "Transporte"


def test_total_periodo(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje)
    assert total_periodo(df) == pytest.approx(100.00)


def test_total_periodo_vazio():
    import pandas as pd

    assert total_periodo(pd.DataFrame(columns=["valor"])) == 0.0


def test_totais_por_categoria(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje)
    agrupado = totais_por_categoria(df)
    total_alimentacao = agrupado.loc[agrupado["categoria"] == "Alimentação", "valor"].iloc[0]
    total_transporte = agrupado.loc[agrupado["categoria"] == "Transporte", "valor"].iloc[0]
    assert total_alimentacao == pytest.approx(80.00)
    assert total_transporte == pytest.approx(20.00)


def test_evolucao_diaria(engine):
    hoje = HOJE
    inicio_mes = hoje.replace(day=1)
    df = get_lancamentos(engine, USUARIO_ID, inicio_mes, hoje)
    evolucao = evolucao_diaria(df)
    assert evolucao["valor"].sum() == pytest.approx(100.00)
    assert len(evolucao) == 3  # 3 dias distintos


def test_comparativo_mes_atual_vs_anterior(engine):
    comp = comparativo_mes_atual_vs_anterior(engine, USUARIO_ID, referencia=HOJE)
    assert comp["total_mes_atual"] == pytest.approx(100.00)
    assert comp["total_mes_anterior"] == pytest.approx(100.00)
    assert comp["variacao_pct"] == pytest.approx(0.0)
