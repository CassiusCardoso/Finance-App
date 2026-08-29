"""Handlers python-telegram-bot: /resumo, /desfazer, /categorias e botões
inline de confirmação — ARQUITETURA.md §7.
"""
from __future__ import annotations

import io
from datetime import date
from decimal import Decimal, InvalidOperation

from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from app.bot.keyboards import CB_CANCELAR, CB_CONFIRMAR, CB_EDITAR, teclado_confirmacao
from app.core.llm import parse_com_llm
from app.core.orcamento import definir_orcamento
from app.core.parser import parse_mensagem
from app.db.repo import desfazer_ultimo, editar_ultimo, listar_lancamentos, salvar_lancamento
from app.reports.exportar import gerar_csv
from app.reports.resumo import resumo_por_categoria


async def on_texto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mensagem livre (não comando): tenta o parser, cai para o LLM, pede confirmação."""
    texto = update.message.text if update.message else None
    if not texto:
        return

    aliases = context.bot_data.get("aliases", {})
    llm_client = context.bot_data.get("llm_client")
    categorias = sorted(set(aliases.values())) if aliases else []

    lancamento = parse_mensagem(texto, aliases)
    if lancamento is None and llm_client is not None and categorias:
        try:
            lancamento = await parse_com_llm(texto, categorias, llm_client)
        except Exception:
            lancamento = None

    if lancamento is None:
        await update.message.reply_text(
            "Não entendi. Tente reformular, ex.: 'gastei 50 no mercado'."
        )
        return

    context.user_data["lancamento_pendente"] = lancamento
    await update.message.reply_text(
        f"Confirma? R$ {lancamento.valor:.2f} · {lancamento.categoria} · "
        f"{lancamento.data.strftime('%d/%m')}",
        reply_markup=teclado_confirmacao(),
    )


async def cmd_resumo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/resumo — agrupa gastos do mês atual por categoria e responde em texto."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")
    lancamentos = await listar_lancamentos(session, usuario_id) if session is not None else []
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


async def cmd_orcamento(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/orcamento <categoria> <valor> — define o orçamento mensal de uma categoria."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "Use: /orcamento <categoria> <valor>, ex.: /orcamento Alimentação 500"
        )
        return

    *categoria_partes, valor_bruto = context.args
    categoria = " ".join(categoria_partes)

    try:
        valor_limite = Decimal(valor_bruto.replace(",", "."))
    except InvalidOperation:
        await update.message.reply_text("Valor inválido. Use um número, ex.: 500 ou 500.00")
        return

    if valor_limite <= 0:
        await update.message.reply_text("O valor do orçamento deve ser positivo.")
        return

    hoje = date.today()
    mes_referencia = date(hoje.year, hoje.month, 1)

    await definir_orcamento(session, usuario_id, categoria, valor_limite, mes_referencia)
    await update.message.reply_text(
        f"Orçamento definido: {categoria} · R$ {valor_limite:.2f}/mês"
    )


async def cmd_exportar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/exportar — gera um CSV do mês atual (por padrão) e envia como documento."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")
    lancamentos = await listar_lancamentos(session, usuario_id) if session is not None else []
    hoje = date.today()

    do_mes = [
        lanc
        for lanc in lancamentos
        if lanc.get("deletado_em") is None
        and lanc["data"].year == hoje.year
        and lanc["data"].month == hoje.month
    ]

    csv_texto = gerar_csv(do_mes)
    arquivo = io.BytesIO(csv_texto.encode("utf-8"))
    arquivo.name = f"lancamentos_{hoje.year}-{hoje.month:02d}.csv"

    await update.message.reply_document(document=arquivo, filename=arquivo.name)


async def on_callback_confirmacao(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Trata os botões [✅ Confirmar] [✏️ Editar] [❌ Cancelar] do preview.

    `lancamento_pendente` é removido (pop) logo de cara para que um segundo
    clique no mesmo botão (double-tap, ou reenvio do callback pelo Telegram)
    seja tratado como no-op em vez de tentar salvar/editar de novo.
    """
    query = update.callback_query
    await query.answer()

    lancamento = context.user_data.pop("lancamento_pendente", None)

    if query.data == CB_CONFIRMAR:
        if lancamento is not None:
            session = context.bot_data.get("session")
            usuario_id = context.bot_data.get("usuario_id")
            if session is not None:
                await salvar_lancamento(session, usuario_id, lancamento)
            texto = "Registrado."
        else:
            texto = "Esse lançamento já foi processado."
    elif query.data == CB_EDITAR:
        texto = "Ok, envie o lançamento corrigido."
    elif query.data == CB_CANCELAR:
        texto = "Cancelado."
    else:
        return

    try:
        await query.edit_message_text(texto)
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


__all__ = [
    "cmd_resumo",
    "cmd_desfazer",
    "cmd_editar",
    "cmd_categorias",
    "cmd_orcamento",
    "cmd_exportar",
    "on_callback_confirmacao",
    "on_texto",
    "teclado_confirmacao",
]
