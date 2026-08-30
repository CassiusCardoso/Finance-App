"""Testes dos comandos /recorrencia, /recorrencias e /removerrecorrencia."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from app.bot.handlers import cmd_recorrencia, cmd_recorrencias, cmd_removerrecorrencia

USUARIO_ID = "usuario-1"


def _fake_update():
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    return update


def _fake_context(fake_session, args=None):
    context = MagicMock()
    context.bot_data = {"session": fake_session, "usuario_id": USUARIO_ID}
    context.args = args or []
    return context


async def test_cmd_recorrencia_cadastra_com_sucesso(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, ["Moradia", "1200", "5", "aluguel", "apê"])

    await cmd_recorrencia(update, context)

    assert len(fake_session.recorrencias) == 1
    registro = fake_session.recorrencias[0]
    assert registro["categoria"] == "Moradia"
    assert registro["dia_do_mes"] == 5
    assert registro["descricao"] == "aluguel apê"
    texto = update.message.reply_text.call_args[0][0]
    assert "Moradia" in texto


async def test_cmd_recorrencia_sem_argumentos_pede_uso_correto(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, [])

    await cmd_recorrencia(update, context)

    assert fake_session.recorrencias == []
    texto = update.message.reply_text.call_args[0][0]
    assert "Use:" in texto


async def test_cmd_recorrencia_valor_invalido(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, ["Moradia", "abc", "5"])

    await cmd_recorrencia(update, context)

    assert fake_session.recorrencias == []
    texto = update.message.reply_text.call_args[0][0]
    assert "inválido" in texto.lower()


async def test_cmd_recorrencia_valor_nao_positivo(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, ["Moradia", "0", "5"])

    await cmd_recorrencia(update, context)

    assert fake_session.recorrencias == []


async def test_cmd_recorrencia_dia_do_mes_invalido(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, ["Moradia", "100", "32"])

    await cmd_recorrencia(update, context)

    assert fake_session.recorrencias == []
    texto = update.message.reply_text.call_args[0][0]
    assert "1 e 31" in texto


async def test_cmd_recorrencias_lista_ativas(fake_session):
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=1200, dia_do_mes=5
    )
    update = _fake_update()
    context = _fake_context(fake_session, [])

    await cmd_recorrencias(update, context)

    texto = update.message.reply_text.call_args[0][0]
    assert "Moradia" in texto


async def test_cmd_recorrencias_vazio(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, [])

    await cmd_recorrencias(update, context)

    texto = update.message.reply_text.call_args[0][0]
    assert "Nenhuma" in texto


async def test_cmd_removerrecorrencia_desativa(fake_session):
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=1200, dia_do_mes=5
    )
    update = _fake_update()
    context = _fake_context(fake_session, ["Moradia"])

    await cmd_removerrecorrencia(update, context)

    assert fake_session.recorrencias[0]["ativa"] is False
    texto = update.message.reply_text.call_args[0][0]
    assert "removida" in texto.lower()


async def test_cmd_removerrecorrencia_inexistente(fake_session):
    update = _fake_update()
    context = _fake_context(fake_session, ["Inexistente"])

    await cmd_removerrecorrencia(update, context)

    texto = update.message.reply_text.call_args[0][0]
    assert "Nenhuma" in texto
