"""Testes do /editar — edição do último lançamento não deletado — ARQUITETURA.md §5/§7."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.schemas import Lancamento, TipoLancamento
from app.db.repo import editar_ultimo

USUARIO_ID = "usuario-1"


@pytest.mark.asyncio
async def test_editar_atualiza_o_ultimo_lancamento_nao_deletado(fake_session):
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("50.00"), categoria="Alimentação", data=date(2026, 8, 28)
    )
    ultimo = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), categoria="Transporte", data=date(2026, 8, 29)
    )

    novo = Lancamento(
        valor=Decimal("45.00"),
        categoria="Transporte",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 29),
    )
    resultado = await editar_ultimo(fake_session, USUARIO_ID, novo)

    assert resultado is ultimo
    assert ultimo["valor"] == Decimal("45.00")


@pytest.mark.asyncio
async def test_editar_ignora_lancamentos_deletados(fake_session):
    ativo = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), categoria="Saúde", data=date(2026, 8, 27)
    )
    deletado = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("99.00"), categoria="Saúde", data=date(2026, 8, 29)
    )
    deletado["deletado_em"] = "2026-08-29T00:00:00"

    novo = Lancamento(
        valor=Decimal("15.00"),
        categoria="Saúde",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 27),
    )
    resultado = await editar_ultimo(fake_session, USUARIO_ID, novo)

    assert resultado is ativo
    assert ativo["valor"] == Decimal("15.00")


@pytest.mark.asyncio
async def test_editar_sem_lancamentos_nao_quebra(fake_session):
    novo = Lancamento(
        valor=Decimal("15.00"),
        categoria="Saúde",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 27),
    )
    resultado = await editar_ultimo(fake_session, USUARIO_ID, novo)
    assert resultado is None
