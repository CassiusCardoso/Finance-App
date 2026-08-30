"""Testes do /desfazer — soft delete do último lançamento — ARQUITETURA.md §5/§7.

Convenção: app.db.repo.desfazer_ultimo(session, usuario_id) marca
`deletado_em` no lançamento mais recente não deletado do usuário; NUNCA
apaga a linha (regra "soft delete" de ARQUITETURA.md §5).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.db.repo import desfazer_ultimo

USUARIO_ID = "usuario-1"


@pytest.mark.asyncio
async def test_desfazer_marca_deletado_em_no_ultimo_lancamento(fake_session):
    """desfazer_ultimo deve preencher deletado_em no lançamento mais recente do usuário."""
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("50.00"), data=date(2026, 8, 28)
    )
    ultimo = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), data=date(2026, 8, 29)
    )

    await desfazer_ultimo(fake_session, USUARIO_ID)

    assert ultimo["deletado_em"] is not None


@pytest.mark.asyncio
async def test_desfazer_nao_apaga_a_linha_apenas_soft_delete(fake_session):
    """Soft delete nunca remove a linha do lançamento — ele continua existindo na lista."""
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), data=date(2026, 8, 29)
    )

    await desfazer_ultimo(fake_session, USUARIO_ID)

    assert len(fake_session.lancamentos) == 1


@pytest.mark.asyncio
async def test_desfazer_nao_afeta_lancamentos_ja_deletados(fake_session):
    """Um segundo /desfazer não deve re-afetar um lançamento já soft-deletado; deve pegar o
    próximo mais recente ainda ativo."""
    mais_antigo = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 27)
    )
    mais_recente = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("20.00"), data=date(2026, 8, 29)
    )

    await desfazer_ultimo(fake_session, USUARIO_ID)  # desfaz mais_recente
    await desfazer_ultimo(fake_session, USUARIO_ID)  # deve desfazer mais_antigo agora

    assert mais_recente["deletado_em"] is not None
    assert mais_antigo["deletado_em"] is not None


@pytest.mark.asyncio
async def test_desfazer_sem_lancamentos_nao_quebra(fake_session):
    """Chamar /desfazer sem nenhum lançamento não deve levantar exceção não tratada."""
    resultado = await desfazer_ultimo(fake_session, USUARIO_ID)
    assert resultado is None


@pytest.mark.asyncio
async def test_desfazer_sem_posicao_continua_desfazendo_o_mais_recente(fake_session):
    """Regressão: chamar desfazer_ultimo sem o argumento posicao continua
    exatamente como antes (desfaz sempre o mais recente)."""
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 27)
    )
    mais_recente = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("20.00"), data=date(2026, 8, 29)
    )

    resultado = await desfazer_ultimo(fake_session, USUARIO_ID)

    assert resultado is mais_recente
    assert mais_recente["deletado_em"] is not None


@pytest.mark.asyncio
async def test_desfazer_por_posicao_2_desfaz_o_segundo_mais_recente(fake_session):
    """Simula um lote de 2 lançamentos confirmados juntos (mesma data, inseridos
    em sequência) — posicao=2 deve desfazer o primeiro dos dois, sem tocar no segundo."""
    primeiro_do_lote = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("50.00"), data=date(2026, 8, 29)
    )
    segundo_do_lote = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), data=date(2026, 8, 29)
    )

    resultado = await desfazer_ultimo(fake_session, USUARIO_ID, posicao=2)

    assert resultado is primeiro_do_lote
    assert primeiro_do_lote["deletado_em"] is not None
    assert segundo_do_lote["deletado_em"] is None


@pytest.mark.asyncio
async def test_desfazer_por_posicao_3(fake_session):
    l1 = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 27)
    )
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("20.00"), data=date(2026, 8, 28)
    )
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), data=date(2026, 8, 29)
    )

    resultado = await desfazer_ultimo(fake_session, USUARIO_ID, posicao=3)

    assert resultado is l1
    assert l1["deletado_em"] is not None


@pytest.mark.asyncio
async def test_desfazer_posicao_fora_do_range_retorna_none(fake_session):
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 27)
    )

    resultado = await desfazer_ultimo(fake_session, USUARIO_ID, posicao=5)

    assert resultado is None
