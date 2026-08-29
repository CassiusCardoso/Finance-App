"""Handlers python-telegram-bot: /resumo, /desfazer, /categorias e botões
inline de confirmação — ARQUITETURA.md §7.
"""
from __future__ import annotations

from datetime import date

from telegram import Update
from telegram.ext import ContextTypes

from app.bot.keyboards import CB_CANCELAR, CB_CONFIRMAR, CB_EDITAR, teclado_confirmacao
from app.core.parser import parse_mensagem
from app.db.repo import desfazer_ultimo, editar_ultimo, salvar_lancamento
from app.reports.resumo import resumo_por_categoria


async def cmd_resumo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/resumo — agrupa gastos do mês atual por categoria e responde em texto."""
    session = context.bot_data.get("session")
    lancamentos = context.bot_data.get("lancamentos", [])
    hoje = date.today()

    resultado = resumo_por_categoria(lancamentos, date(hoje.year, hoje.month, 1))
    if not resultado:
        texto = "Nenhum lançamento neste mês ainda."
    else:
        linhas = [f"{categoria}: R$ {valor:.2f}" for categoria, valor in resultado.items()]
        texto = "Resumo do mês:\n" + "\n".join(linhas)

    await update.message.reply_text(texto)


async def cmd_desfazer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/desfazer — soft delete do último lançamento do usuário."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    desfeito = await desfazer_ultimo(session, usuario_id)
    if desfeito is None:
        await update.message.reply_text("Nada para desfazer.")
    else:
        await update.message.reply_text("Último lançamento desfeito.")


async def cmd_editar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/editar <texto> — reinterpreta <texto> e substitui o último lançamento não deletado."""
    session = context.bot_data.get("session")
    aliases = context.bot_data.get("aliases", {})
    usuario_id = context.bot_data.get("usuario_id")

    texto = " ".join(context.args) if context.args else ""
    if not texto.strip():
        await update.message.reply_text(
            "Use: /editar <novo lançamento>, ex.: /editar 45 de uber"
        )
        return

    novo_lancamento = parse_mensagem(texto, aliases)
    if novo_lancamento is None:
        await update.message.reply_text(
            "Não entendi o novo lançamento. Tente reformular."
        )
        return

    editado = await editar_ultimo(session, usuario_id, novo_lancamento)
    if editado is None:
        await update.message.reply_text("Nada para editar.")
    else:
        await update.message.reply_text(
            f"Atualizado: R$ {novo_lancamento.valor:.2f} · {novo_lancamento.categoria}"
        )


async def cmd_categorias(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/categorias — lista as categorias/aliases disponíveis."""
    aliases = context.bot_data.get("aliases", {})
    if not aliases:
        await update.message.reply_text("Nenhuma categoria configurada.")
        return

    categorias = sorted(set(aliases.values()))
    await update.message.reply_text("Categorias:\n" + "\n".join(f"- {c}" for c in categorias))


async def on_callback_confirmacao(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Trata os botões [✅ Confirmar] [✏️ Editar] [❌ Cancelar] do preview."""
    query = update.callback_query
    await query.answer()

    if query.data == CB_CONFIRMAR:
        lancamento = context.user_data.get("lancamento_pendente")
        session = context.bot_data.get("session")
        usuario_id = context.bot_data.get("usuario_id")
        if lancamento is not None and session is not None:
            await salvar_lancamento(session, usuario_id, lancamento)
        await query.edit_message_text("Registrado.")
    elif query.data == CB_EDITAR:
        await query.edit_message_text("Ok, envie o lançamento corrigido.")
    elif query.data == CB_CANCELAR:
        context.user_data.pop("lancamento_pendente", None)
        await query.edit_message_text("Cancelado.")


__all__ = [
    "cmd_resumo",
    "cmd_desfazer",
    "cmd_editar",
    "cmd_categorias",
    "on_callback_confirmacao",
    "teclado_confirmacao",
]
