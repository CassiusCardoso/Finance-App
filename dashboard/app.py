"""Dashboard Streamlit (v4) — visualização read-only dos gastos.

Roda separado do bot (app/). Lê do mesmo banco Supabase, idealmente com o
usuário read-only criado em supabase_sql/06_usuario_readonly_metabase.sql.

Autenticação simples via st.secrets: usuário/senha fixos, senha nunca em
texto puro no código nem no secrets.toml (guardamos apenas o hash sha256).

Rodar localmente:
    streamlit run dashboard/app.py

Configuração: copie dashboard/.streamlit/secrets.toml.example para
dashboard/.streamlit/secrets.toml e preencha com valores reais (não commitar).
"""

from __future__ import annotations

import hashlib
import datetime as dt

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine

from queries import (
    get_lancamentos,
    get_categorias,
    total_periodo,
    totais_por_categoria,
    evolucao_diaria,
    comparativo_mes_atual_vs_anterior,
)
from token_acesso import validar_token

st.set_page_config(page_title="Finance App — Dashboard", page_icon="💰", layout="wide")


def _hash(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def checar_login(usuario: str, senha: str) -> bool:
    """Compara com o hash armazenado em st.secrets — nunca compara senha em texto puro."""
    try:
        usuario_esperado = st.secrets["auth"]["usuario"]
        hash_esperado = st.secrets["auth"]["senha_hash"]
    except (KeyError, FileNotFoundError):
        st.error(
            "Secrets de autenticação não configurados. "
            "Veja dashboard/.streamlit/secrets.toml.example."
        )
        return False
    return usuario == usuario_esperado and _hash(senha) == hash_esperado


def _autologin_valido(segredo: str | None, usuario_id: str | None, token: str | None) -> bool:
    """True se o token vindo por query param (?token=...) é assinado, não
    expirou e é do usuário exibido. Usado pelo link que o bot manda via
    /dashboard, para não precisar digitar usuário/senha de novo."""
    return bool(usuario_id) and validar_token(token, segredo) == usuario_id


def tela_login() -> bool:
    """Renderiza o form de login. Retorna True se autenticado nesta sessão."""
    if st.session_state.get("autenticado"):
        return True

    segredo = st.secrets.get("auth", {}).get("token_secret")
    usuario_id = st.secrets.get("app", {}).get("usuario_id")
    if _autologin_valido(segredo, usuario_id, st.query_params.get("token")):
        st.session_state["autenticado"] = True
        return True

    st.title("🔒 Login")
    with st.form("login_form"):
        usuario = st.text_input("Usuário")
        senha = st.text_input("Senha", type="password")
        enviado = st.form_submit_button("Entrar")

    if enviado:
        if checar_login(usuario, senha):
            st.session_state["autenticado"] = True
            st.rerun()
        else:
            st.error("Usuário ou senha inválidos.")

    return False


@st.cache_resource
def get_engine():
    database_url = st.secrets.get("database", {}).get("url")
    if not database_url:
        st.error("DATABASE_URL não configurada em st.secrets['database']['url'].")
        st.stop()
    return create_engine(database_url, pool_pre_ping=True)


def main():
    if not tela_login():
        return

    st.sidebar.button("Sair", on_click=lambda: st.session_state.clear())

    st.title("💰 Dashboard de Gastos")

    engine = get_engine()
    usuario_id = st.secrets.get("app", {}).get("usuario_id")
    if not usuario_id:
        st.error(
            "usuario_id não configurado em st.secrets['app']['usuario_id']. "
            "Use o UUID (usuarios.id) do usuário cujos dados serão exibidos."
        )
        st.stop()

    categorias_df = get_categorias(engine, usuario_id)
    opcoes_categoria = ["Todas"] + categorias_df["nome"].tolist() if not categorias_df.empty else ["Todas"]

    # --- filtros ---
    st.sidebar.header("Filtros")
    hoje = dt.date.today()
    inicio_padrao = hoje.replace(day=1)
    data_inicio, data_fim = st.sidebar.date_input(
        "Período",
        value=(inicio_padrao, hoje),
        max_value=hoje,
    )
    categoria = st.sidebar.selectbox("Categoria", opcoes_categoria)

    df = get_lancamentos(engine, usuario_id, data_inicio, data_fim, categoria)

    # --- total do período ---
    total = total_periodo(df)
    st.metric("Total gasto no período", f"R$ {total:,.2f}")

    # --- comparativo mês atual vs anterior ---
    comp = comparativo_mes_atual_vs_anterior(engine, usuario_id)
    c1, c2, c3 = st.columns(3)
    c1.metric("Mês atual", f"R$ {comp['total_mes_atual']:,.2f}")
    c2.metric("Mês anterior", f"R$ {comp['total_mes_anterior']:,.2f}")
    if comp["variacao_pct"] is not None:
        c3.metric("Variação", f"{comp['variacao_pct']:+.1f}%")
    else:
        c3.metric("Variação", "N/A")

    # --- gráficos ---
    col_pizza, col_linha = st.columns(2)

    with col_pizza:
        st.subheader("Por categoria")
        df_cat = totais_por_categoria(df)
        if df_cat.empty:
            st.info("Sem lançamentos no período.")
        else:
            st.plotly_chart(
                _pizza_chart(df_cat), use_container_width=True
            )

    with col_linha:
        st.subheader("Evolução no tempo")
        df_evolucao = evolucao_diaria(df)
        if df_evolucao.empty:
            st.info("Sem lançamentos no período.")
        else:
            st.line_chart(df_evolucao.set_index("data")["valor"])

    # --- tabela detalhada ---
    st.subheader("Lançamentos do período")
    st.dataframe(df, use_container_width=True)


def _pizza_chart(df_cat: pd.DataFrame):
    import plotly.express as px

    return px.pie(df_cat, names="categoria", values="valor")


if __name__ == "__main__":
    main()
