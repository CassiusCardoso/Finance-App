"""Testes dos handlers /editar e /desfazer com a convenção de posição `#N`.

Convenção: `/editar #2 <texto>` e `/desfazer #2` atuam sobre o 2º lançamento
mais recente. Sem o prefixo `#`, o comportamento é idêntico ao anterior
(sempre atua sobre o mais recente) — inclusive quando o texto do lançamento
começa com um número solto (ex.: "/editar 45 de uber"), que não deve ser
confundido com uma posição.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers import cmd_desfazer, cmd_editar

USUARIO_ID = "usuario-1"


def _fake_update():
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _fake_context(fake_session, args=None, aliases=None):
    context = MagicMock()
    context.bot_data = {
        "session": fake_session,
        "usuario_id": USUARIO_ID,
        "aliases": aliases if aliases is not None else {"uber": "Transporte", "farmacia": "Saúde"},
    }
    context.args = args or []
    return context


async def test_cmd_editar_sem_prefixo_edita_o_mais_recente(fake_session):
    """Regressão: '/editar 45 de uber' não deve ser lido como 'posição 45'."""
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), categoria="Transporte", data=date(2026, 8, 29)
    )
    mais_recente = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("20.00"), categoria="Transporte", data=date(2026, 8, 29)
    )

    update = _fake_update()
    context = _fake_context(fake_session, ["45", "de", "uber"])

    await cmd_editar(update, context)

    assert mais_recente["valor"] == Decimal("45.00")
    texto = update.message.reply_text.call_args[0][0]
    assert "Atualizado" in texto and "#" not in texto


async def test_cmd_editar_com_prefixo_hash_edita_a_posicao_indicada(fake_session):
    primeiro_do_lote = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("50.00"), categoria="Alimentação", data=date(2026, 8, 29)
    )
    segundo_do_lote = fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("30.00"), categoria="Transporte", data=date(2026, 8, 29)
    )

    update = _fake_update()
    context = _fake_context(fake_session, ["#2", "45", "de", "uber"])

    await cmd_editar(update, context)

    assert primeiro_do_lote["valor"] == Decimal("45.00")
    assert segundo_do_lote["valor"] == Decimal("30.00")
    texto = update.message.reply_text.call_args[0][0]
    assert "#2" in texto


async def test_cmd_editar_posicao_fora_do_range(fake_session):
    fake_session.add_lancamento(
        usuario_id=USUARIO_ID, valor=Decimal("10.00"), categoria="Saúde", data=date(2026, 8, 29)
    )

    update = _fake_update()
    context = _fake_context(fake_session, ["#9", "10", "de", "farmacia"])

    await cmd_editar(update, context)

    texto = update.message.reply_text.call_args[0][0]
    assert "Nada para editar" in texto


async def test_cmd_desfazer_sem_prefixo_desfaz_o_mais_recente(fake_session):
    fake_session.add_lancamento(usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 28))
    mais_recente = fake_session.add_lancamento(usuario_id=USUARIO_ID, valor=Decimal("20.00"), data=date(2026, 8, 29))

    update = _fake_update()
    context = _fake_context(fake_session, [])

    await cmd_desfazer(update, context)

    assert mais_recente["deletado_em"] is not None
    texto = update.message.reply_text.call_args[0][0]
    assert texto == "Último lançamento desfeito."


async def test_cmd_desfazer_com_prefixo_hash_desfaz_a_posicao_indicada(fake_session):
    primeiro_do_lote = fake_session.add_lancamento(usuario_id=USUARIO_ID, valor=Decimal("50.00"), data=date(2026, 8, 29))
    segundo_do_lote = fake_session.add_lancamento(usuario_id=USUARIO_ID, valor=Decimal("30.00"), data=date(2026, 8, 29))

    update = _fake_update()
    context = _fake_context(fake_session, ["#2"])

    await cmd_desfazer(update, context)

    assert primeiro_do_lote["deletado_em"] is not None
    assert segundo_do_lote["deletado_em"] is None
    texto = update.message.reply_text.call_args[0][0]
    assert "#2" in texto


async def test_cmd_desfazer_posicao_fora_do_range(fake_session):
    fake_session.add_lancamento(usuario_id=USUARIO_ID, valor=Decimal("10.00"), data=date(2026, 8, 29))

    update = _fake_update()
    context = _fake_context(fake_session, ["#5"])

    await cmd_desfazer(update, context)

    texto = update.message.reply_text.call_args[0][0]
    assert "Nada para desfazer" in texto
