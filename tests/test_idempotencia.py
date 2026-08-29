"""Testes de idempotência de update_id do Telegram — ARQUITETURA.md §3/§5.

O Telegram reentrega updates; processar o mesmo update_id duas vezes não
pode duplicar lançamento. Convenção: app.db.repo.ja_processado /
marcar_processado / salvar_lancamento (todos async, recebem `session`).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.schemas import Lancamento, TipoLancamento
from app.db.repo import ja_processado, marcar_processado, salvar_lancamento


@pytest.mark.asyncio
async def test_update_id_novo_nao_esta_processado(fake_session):
    """Um update_id nunca visto deve retornar False em ja_processado."""
    assert await ja_processado(fake_session, 12345) is False


@pytest.mark.asyncio
async def test_marcar_processado_registra_update_id(fake_session):
    """Depois de marcar_processado, o mesmo update_id deve ser reconhecido como já processado."""
    await marcar_processado(fake_session, 12345)
    assert await ja_processado(fake_session, 12345) is True


@pytest.mark.asyncio
async def test_reentrega_do_mesmo_update_id_nao_duplica_lancamento(fake_session):
    """Processar o mesmo update_id duas vezes não deve resultar em dois lançamentos salvos."""
    update_id = 555
    lancamento = Lancamento(
        valor=Decimal("50.00"),
        categoria="Alimentação",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 29),
    )

    async def processar_update():
        if await ja_processado(fake_session, update_id):
            return
        await salvar_lancamento(fake_session, "usuario-1", lancamento)
        await marcar_processado(fake_session, update_id)

    await processar_update()
    await processar_update()  # reentrega do Telegram

    assert len(fake_session.lancamentos) == 1
