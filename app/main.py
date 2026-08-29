"""FastAPI app — webhook do Telegram e health check (v1), ARQUITETURA.md §7.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request
from telegram import Bot, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from app.bot.guards import deve_processar
from app.bot.handlers import (
    cmd_categorias,
    cmd_desfazer,
    cmd_editar,
    cmd_exportar,
    cmd_orcamento,
    cmd_resumo,
    on_callback_confirmacao,
    on_texto,
)
from app.config import settings
from app.db.repo import carregar_aliases, get_or_create_usuario
from app.db.session import nova_sessao
from app.reports.resumo_semanal import resumo_semanal

if settings.SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=1.0)
    except ImportError:
        pass

_ptb_app: Application | None = None
_usuario_id = None


def _build_llm_client():
    if not settings.ANTHROPIC_API_KEY:
        return None
    try:
        from anthropic import AsyncAnthropic

        return AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    except ImportError:
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _ptb_app, _usuario_id

    if settings.TELEGRAM_BOT_TOKEN:
        ptb_app = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
        ptb_app.add_handler(CommandHandler("resumo", cmd_resumo))
        ptb_app.add_handler(CommandHandler("desfazer", cmd_desfazer))
        ptb_app.add_handler(CommandHandler("editar", cmd_editar))
        ptb_app.add_handler(CommandHandler("categorias", cmd_categorias))
        ptb_app.add_handler(CommandHandler("orcamento", cmd_orcamento))
        ptb_app.add_handler(CommandHandler("exportar", cmd_exportar))
        ptb_app.add_handler(CallbackQueryHandler(on_callback_confirmacao))
        ptb_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_texto))

        await ptb_app.initialize()

        if settings.DATABASE_URL and settings.allowed_chat_ids:
            sessao_setup = nova_sessao()
            try:
                _usuario_id = await get_or_create_usuario(
                    sessao_setup, settings.allowed_chat_ids[0]
                )
                aliases = await carregar_aliases(sessao_setup, _usuario_id)
            finally:
                await sessao_setup.close()
            ptb_app.bot_data["aliases"] = aliases
            ptb_app.bot_data["usuario_id"] = _usuario_id

        ptb_app.bot_data["llm_client"] = _build_llm_client()
        _ptb_app = ptb_app

    yield

    if _ptb_app is not None:
        await _ptb_app.shutdown()


app = FastAPI(title="Finance App Bot", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/jobs/resumo-semanal")
async def job_resumo_semanal(x_job_token: str | None = Header(default=None)) -> dict:
    """Job disparado por cron (.github/workflows/resumo.yml): gera o resumo
    semanal automático. Protegido por comparação com Settings.JOB_TOKEN.
    """
    if not settings.JOB_TOKEN or x_job_token != settings.JOB_TOKEN:
        raise HTTPException(status_code=401, detail="token inválido")

    from datetime import date, timedelta

    from app.db.repo import listar_lancamentos

    lancamentos_semana_atual: list = []
    lancamentos_semana_anterior: list = []

    if settings.DATABASE_URL and _usuario_id is not None:
        sessao = nova_sessao()
        try:
            todos = await listar_lancamentos(sessao, _usuario_id)
        finally:
            await sessao.close()

        hoje = date.today()
        inicio_semana_atual = hoje - timedelta(days=hoje.weekday())
        inicio_semana_anterior = inicio_semana_atual - timedelta(days=7)

        lancamentos_semana_atual = [
            lanc
            for lanc in todos
            if lanc.get("deletado_em") is None and lanc["data"] >= inicio_semana_atual
        ]
        lancamentos_semana_anterior = [
            lanc
            for lanc in todos
            if lanc.get("deletado_em") is None
            and inicio_semana_anterior <= lanc["data"] < inicio_semana_atual
        ]

    resultado = resumo_semanal(lancamentos_semana_atual, lancamentos_semana_anterior)
    return {
        "ok": True,
        "resumo": {**resultado, "total_atual": str(resultado["total_atual"]), "total_anterior": str(resultado["total_anterior"])},
    }


import logging

_log = logging.getLogger("webhook_debug")


@app.post("/webhook")
async def webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if settings.TELEGRAM_WEBHOOK_SECRET and (
        x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=401, detail="secret inválido")

    payload = await request.json()
    _log.warning("WEBHOOK payload recebido: %s", payload)

    if _ptb_app is None:
        _log.warning("WEBHOOK: _ptb_app é None, abortando (bot token ausente?)")
        return {"ok": True}

    update = Update.de_json(payload, _ptb_app.bot)
    _log.warning(
        "WEBHOOK: update parseado. update_id=%s chat=%s texto=%r",
        getattr(update, "update_id", None),
        getattr(update.effective_chat, "id", None) if update else None,
        update.effective_message.text if update and update.effective_message else None,
    )

    if update is None or update.effective_chat is None:
        _log.warning("WEBHOOK: update ou effective_chat é None, abortando")
        return {"ok": True}

    sessao = nova_sessao() if settings.DATABASE_URL else None
    try:
        deve = await deve_processar(update, settings.allowed_chat_ids, sessao)
        _log.warning(
            "WEBHOOK: deve_processar=%s whitelist=%s", deve, settings.allowed_chat_ids
        )
        if not deve:
            return {"ok": True}

        if sessao is not None:
            from app.db.repo import marcar_processado

            await marcar_processado(sessao, update.update_id)

        _ptb_app.bot_data["session"] = sessao
        _log.warning(
            "WEBHOOK: aliases carregados=%d chaves, llm_client=%s",
            len(_ptb_app.bot_data.get("aliases", {})),
            _ptb_app.bot_data.get("llm_client") is not None,
        )
        await _ptb_app.process_update(update)
        _log.warning("WEBHOOK: process_update concluído sem exceção")
    except Exception:
        _log.exception("WEBHOOK: excecao nao tratada")
        raise
    finally:
        if sessao is not None:
            await sessao.close()

    return {"ok": True}
