"""Testes de integração orçamento + alertas (v3) — ARQUITETURA.md §7.

Cobre a nova função dual-mode `app.db.repo.listar_orcamentos(session,
usuario_id, mes_referencia) -> dict[str, Decimal]` (ainda não implementada
no início do TDD) combinada com `verificar_alertas` (já existe, não muda).

Regra de negócio esperada em app/bot/handlers.py::on_callback_confirmacao:
apenas lançamentos do tipo DESPESA entram no cálculo de gastos_por_categoria
usado para gerar alertas — RECEITA nunca deve disparar alerta de orçamento.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.orcamento import verificar_alertas
from app.core.schemas import Lancamento, TipoLancamento

USUARIO_ID = "usuario-1"
MES_REFERENCIA = date(2026, 8, 1)


def _importa_listar_orcamentos():
    """Import isolado: `listar_orcamentos` ainda não existe em app/db/repo.py
    no início do TDD (item 5 do plano); isolar o import evita que um
    ImportError quebre a coleta de toda a suíte (RED esperado por teste,
    não por módulo)."""
    from app.db.repo import listar_orcamentos

    return listar_orcamentos


@pytest.mark.asyncio
async def test_listar_orcamentos_retorna_dict_categoria_valor(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Transporte",
        valor_limite=Decimal("200.00"),
        mes_referencia=MES_REFERENCIA,
    )

    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    assert orcamentos == {
        "Alimentação": Decimal("100.00"),
        "Transporte": Decimal("200.00"),
    }


@pytest.mark.asyncio
async def test_listar_orcamentos_ignora_outros_usuarios_e_meses(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    fake_session.add_orcamento(
        usuario_id="outro-usuario",
        categoria="Alimentação",
        valor_limite=Decimal("999.00"),
        mes_referencia=MES_REFERENCIA,
    )
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("50.00"),
        mes_referencia=date(2026, 7, 1),
    )

    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    assert orcamentos == {"Alimentação": Decimal("100.00")}


@pytest.mark.asyncio
async def test_alerta_atencao_com_85_por_cento_do_orcamento(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    gastos_por_categoria = {"Alimentação": Decimal("85.00")}
    alertas = verificar_alertas(gastos_por_categoria, orcamentos)

    assert len(alertas) == 1
    assert alertas[0]["categoria"] == "Alimentação"
    assert alertas[0]["nivel"] == "atencao"


@pytest.mark.asyncio
async def test_alerta_estourado_com_110_por_cento_do_orcamento(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    gastos_por_categoria = {"Alimentação": Decimal("110.00")}
    alertas = verificar_alertas(gastos_por_categoria, orcamentos)

    assert len(alertas) == 1
    assert alertas[0]["categoria"] == "Alimentação"
    assert alertas[0]["nivel"] == "estourado"


@pytest.mark.asyncio
async def test_categoria_sem_orcamento_nao_gera_alerta(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Alimentação",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    gastos_por_categoria = {"Transporte": Decimal("500.00")}
    alertas = verificar_alertas(gastos_por_categoria, orcamentos)

    assert alertas == []


def _gastos_por_categoria_apenas_despesas(lancamentos: list[Lancamento]) -> dict[str, Decimal]:
    """Reproduz a regra de negócio esperada em on_callback_confirmacao: só
    lançamentos DESPESA entram no cálculo de gastos usado para alertas."""
    totais: dict[str, Decimal] = {}
    for lanc in lancamentos:
        if lanc.tipo != TipoLancamento.DESPESA:
            continue
        totais[lanc.categoria] = totais.get(lanc.categoria, Decimal("0")) + lanc.valor
    return totais


@pytest.mark.asyncio
async def test_receita_nunca_gera_alerta_mesmo_com_orcamento_na_mesma_categoria(fake_session):
    fake_session.add_orcamento(
        usuario_id=USUARIO_ID,
        categoria="Renda",
        valor_limite=Decimal("100.00"),
        mes_referencia=MES_REFERENCIA,
    )
    orcamentos = await _importa_listar_orcamentos()(fake_session, USUARIO_ID, MES_REFERENCIA)

    lancamentos = [
        Lancamento(
            valor=Decimal("3000.00"),
            categoria="Renda",
            tipo=TipoLancamento.RECEITA,
            data=date(2026, 8, 29),
        )
    ]
    gastos_por_categoria = _gastos_por_categoria_apenas_despesas(lancamentos)
    alertas = verificar_alertas(gastos_por_categoria, orcamentos)

    assert alertas == []
