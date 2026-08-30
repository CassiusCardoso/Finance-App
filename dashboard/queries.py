"""Funções puras de acesso a dados para o dashboard.

Todas as funções recebem uma engine/conexão SQLAlchemy já pronta e retornam
`pandas.DataFrame`. Nenhuma função aqui importa `streamlit` — isso permite
testar a lógica de consulta e agregação com um SQLite in-memory ou um mock,
sem precisar de um Postgres real.

Schema esperado (ver supabase_sql/01_schema.sql):
    lancamentos(id, usuario_id, categoria_id, valor, descricao, data, ...)
    categorias(id, usuario_id, nome, emoji, tipo)
"""

from __future__ import annotations

import datetime as dt
from typing import Optional

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine


BASE_QUERY = """
    select
        l.id,
        l.data,
        l.valor,
        l.descricao,
        c.nome as categoria,
        c.emoji as categoria_emoji
    from lancamentos l
    join categorias c on c.id = l.categoria_id
    where l.usuario_id = {usuario_id_expr}
      and l.deletado_em is null
      and l.data >= :data_inicio
      and l.data <= :data_fim
"""


def _usuario_id_expr(engine: Engine) -> str:
    """No Postgres, `usuario_id` é uma coluna `uuid` e precisa de cast
    explícito do parâmetro (texto) para comparar sem erro de tipo. No
    SQLite (usado nos testes), a coluna é `text` e o cast `as uuid` não
    existe, então usamos o parâmetro puro nesse caso."""
    return "cast(:usuario_id as uuid)" if engine.dialect.name == "postgresql" else ":usuario_id"


def get_lancamentos(
    engine: Engine,
    usuario_id: str,
    data_inicio: dt.date,
    data_fim: dt.date,
    categoria: Optional[str] = None,
) -> pd.DataFrame:
    """Retorna os lançamentos do usuário no período (e categoria, se informada)."""
    query = BASE_QUERY.format(usuario_id_expr=_usuario_id_expr(engine))
    params = {
        "usuario_id": usuario_id,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
    }
    if categoria and categoria != "Todas":
        query += " and c.nome = :categoria"
        params["categoria"] = categoria
    query += " order by l.data desc"

    df = pd.read_sql(text(query), engine, params=params)
    if not df.empty:
        df["id"] = df["id"].astype(str)
        df["data"] = pd.to_datetime(df["data"])
        df["valor"] = df["valor"].astype(float)
    return df


def get_categorias(engine: Engine, usuario_id: str) -> pd.DataFrame:
    """Lista as categorias do usuário (para popular o filtro).

    Inclui categorias globais (usuario_id is null, seed padrão do sistema)
    além das categorias próprias do usuário, e exclui categorias inativas.
    """
    query = (
        "select id, nome, emoji, tipo from categorias "
        f"where (usuario_id = {_usuario_id_expr(engine)} or usuario_id is null) "
        "and ativa = true "
        "order by nome"
    )
    return pd.read_sql(text(query), engine, params={"usuario_id": usuario_id})


def total_periodo(df_lancamentos: pd.DataFrame) -> float:
    """Soma total de `valor` num DataFrame já filtrado por período/categoria."""
    if df_lancamentos.empty:
        return 0.0
    return float(df_lancamentos["valor"].sum())


def totais_por_categoria(df_lancamentos: pd.DataFrame) -> pd.DataFrame:
    """Agrupa os lançamentos por categoria, somando valor. Usado no gráfico de pizza."""
    if df_lancamentos.empty:
        return pd.DataFrame(columns=["categoria", "valor"])
    return (
        df_lancamentos.groupby("categoria", as_index=False)["valor"]
        .sum()
        .sort_values("valor", ascending=False)
        .reset_index(drop=True)
    )


def evolucao_diaria(df_lancamentos: pd.DataFrame) -> pd.DataFrame:
    """Soma de valor por dia, para o gráfico de linha de evolução no tempo."""
    if df_lancamentos.empty:
        return pd.DataFrame(columns=["data", "valor"])
    out = (
        df_lancamentos.groupby(df_lancamentos["data"].dt.date, as_index=False)["valor"]
        .sum()
        .rename(columns={"data": "data"})
    )
    out = out.sort_values("data").reset_index(drop=True)
    return out


def comparativo_mes_atual_vs_anterior(
    engine: Engine, usuario_id: str, referencia: Optional[dt.date] = None
) -> dict:
    """Retorna totais do mês atual e do mês anterior a partir de `referencia`.

    `referencia` default é hoje. Útil para o card de comparativo no dashboard.
    """
    if referencia is None:
        referencia = dt.date.today()

    inicio_mes_atual = referencia.replace(day=1)
    fim_mes_atual = referencia

    # primeiro dia do mês anterior
    ultimo_dia_mes_anterior = inicio_mes_atual - dt.timedelta(days=1)
    inicio_mes_anterior = ultimo_dia_mes_anterior.replace(day=1)
    fim_mes_anterior = ultimo_dia_mes_anterior

    df_atual = get_lancamentos(engine, usuario_id, inicio_mes_atual, fim_mes_atual)
    df_anterior = get_lancamentos(engine, usuario_id, inicio_mes_anterior, fim_mes_anterior)

    total_atual = total_periodo(df_atual)
    total_anterior = total_periodo(df_anterior)

    variacao_pct = None
    if total_anterior > 0:
        variacao_pct = ((total_atual - total_anterior) / total_anterior) * 100

    return {
        "total_mes_atual": total_atual,
        "total_mes_anterior": total_anterior,
        "variacao_pct": variacao_pct,
        "periodo_atual": (inicio_mes_atual, fim_mes_atual),
        "periodo_anterior": (inicio_mes_anterior, fim_mes_anterior),
    }
