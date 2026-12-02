"""FastAPI app — webhook do Telegram e health check (v1), ARQUITETURA.md §7.
"""
from __future__ import annotations

import logging
import sys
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
    cmd_dashboard,
    cmd_desfazer,
    cmd_editar,
    cmd_exportar,
    cmd_orcamento,
    cmd_recorrencia,
    cmd_recorrencias,
    cmd_removerrecorrencia,
    cmd_resumo,
    on_audio,
    on_callback_confirmacao,
    on_foto,
    on_texto,
)
from app.config import settings
from app.core.recorrencia import gerar_lancamentos_do_mes
from app.core.stt import get_stt_backend
from app.db.repo import carregar_aliases, get_or_create_usuario, listar_recorrencias_ativas
from app.db.session import nova_sessao
from app.reports.resumo_semanal import resumo_semanal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
logging.getLogger("httpx").setLevel(logging.WARNING)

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


def _build_stt_client():
    """Cliente de transcrição de áudio conforme Settings.STT_BACKEND."""
    if settings.STT_BACKEND == "groq" and settings.GROQ_API_KEY:
        try:
            from groq import Groq

            return Groq(api_key=settings.GROQ_API_KEY)
        except ImportError:
            return None
    if settings.STT_BACKEND == "local":
        try:
            from faster_whisper import WhisperModel

            return WhisperModel("small", device="cpu", compute_type="int8")
        except ImportError:
            return None
    return None


def registrar_handlers(ptb_app: Application) -> None:
    ptb_app.add_handler(CommandHandler("resumo", cmd_resumo))
    ptb_app.add_handler(CommandHandler("desfazer", cmd_desfazer))
    ptb_app.add_handler(CommandHandler("editar", cmd_editar))
    ptb_app.add_handler(CommandHandler("categorias", cmd_categorias))
    ptb_app.add_handler(CommandHandler("dashboard", cmd_dashboard))
    ptb_app.add_handler(CommandHandler("orcamento", cmd_orcamento))
    ptb_app.add_handler(CommandHandler("recorrencia", cmd_recorrencia))
    ptb_app.add_handler(CommandHandler("recorrencias", cmd_recorrencias))
    ptb_app.add_handler(CommandHandler("removerrecorrencia", cmd_removerrecorrencia))
    ptb_app.add_handler(CommandHandler("exportar", cmd_exportar))
    ptb_app.add_handler(CallbackQueryHandler(on_callback_confirmacao))
    ptb_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_texto))
    ptb_app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_audio))
    ptb_app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_foto))


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _ptb_app, _usuario_id

    if settings.TELEGRAM_BOT_TOKEN:
        ptb_app = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
        registrar_handlers(ptb_app)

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
        ptb_app.bot_data["stt_backend"] = get_stt_backend(settings.STT_BACKEND)
        ptb_app.bot_data["stt_client"] = _build_stt_client()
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

    if _ptb_app is not None and settings.allowed_chat_ids:
        from decimal import Decimal as _Decimal

        from app.reports.charts import gerar_grafico_pizza

        texto_resumo = (
            "Resumo semanal:\n"
            f"Total desta semana: R$ {resultado['total_atual']:.2f}\n"
            f"Total da semana anterior: R$ {resultado['total_anterior']:.2f}"
        )
        por_categoria_atual: dict[str, _Decimal] = {}
        for lanc in lancamentos_semana_atual:
            if lanc.get("deletado_em") is not None:
                continue
            categoria = lanc["categoria"]
            por_categoria_atual[categoria] = por_categoria_atual.get(
                categoria, _Decimal("0")
            ) + lanc["valor"]
        grafico = gerar_grafico_pizza(por_categoria_atual)

        for chat_id in settings.allowed_chat_ids:
            await _ptb_app.bot.send_message(chat_id=chat_id, text=texto_resumo)
            if grafico is not None:
                await _ptb_app.bot.send_photo(chat_id=chat_id, photo=grafico)

    return {
        "ok": True,
        "resumo": {**resultado, "total_atual": str(resultado["total_atual"]), "total_anterior": str(resultado["total_anterior"])},
    }


@app.post("/jobs/recorrencias-diario")
async def job_recorrencias_diario(x_job_token: str | None = Header(default=None)) -> dict:
    """Job disparado por cron (.github/workflows/recorrencias.yml), rodando
    TODO DIA: lança automaticamente as recorrências (aluguel, assinaturas)
    cujo dia_do_mes (ajustado ao mês) cai em hoje, evitando duplicar caso já
    tenha sido lançado nesse mês (idempotência via listar_lancamentos).
    Protegido por comparação com Settings.JOB_TOKEN.
    """
    if not settings.JOB_TOKEN or x_job_token != settings.JOB_TOKEN:
        raise HTTPException(status_code=401, detail="token inválido")

    from datetime import date

    from app.core.schemas import Origem
    from app.db.repo import listar_lancamentos, salvar_lancamento

    lancados: list = []

    if settings.DATABASE_URL and _usuario_id is not None:
        hoje = date.today()
        sessao = nova_sessao()
        try:
            recorrencias = await listar_recorrencias_ativas(sessao, _usuario_id)
            gerados = gerar_lancamentos_do_mes(recorrencias, hoje)
            gerados_hoje = [lanc for lanc in gerados if lanc.data == hoje]

            if gerados_hoje:
                todos = await listar_lancamentos(sessao, _usuario_id)
                ja_lancados_no_mes = {
                    lanc["categoria"]
                    for lanc in todos
                    if lanc.get("deletado_em") is None
                    and lanc.get("origem") in (Origem.RECORRENCIA, Origem.RECORRENCIA.value)
                    and lanc["data"].year == hoje.year
                    and lanc["data"].month == hoje.month
                }
                for lancamento in gerados_hoje:
                    if lancamento.categoria in ja_lancados_no_mes:
                        continue
                    await salvar_lancamento(sessao, _usuario_id, lancamento)
                    lancados.append(lancamento)
        finally:
            await sessao.close()

    if lancados and _ptb_app is not None and settings.allowed_chat_ids:
        for lancamento in lancados:
            texto = f"💡 Lançamento automático: {lancamento.categoria} R$ {lancamento.valor:.2f}"
            if lancamento.descricao:
                texto += f" ({lancamento.descricao})"
            for chat_id in settings.allowed_chat_ids:
                await _ptb_app.bot.send_message(chat_id=chat_id, text=texto)

    return {
        "ok": True,
        "lancados": [
            {"categoria": l.categoria, "valor": str(l.valor)} for l in lancados
        ],
    }


@app.post("/webhook")
async def webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if settings.TELEGRAM_WEBHOOK_SECRET and (
        x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=401, detail="secret inválido")

    if _ptb_app is None:
        return {"ok": True}

    payload = await request.json()
    update = Update.de_json(payload, _ptb_app.bot)

    if update is None or update.effective_chat is None:
        return {"ok": True}

    sessao = nova_sessao() if settings.DATABASE_URL else None
    try:
        if not await deve_processar(update, settings.allowed_chat_ids, sessao):
            return {"ok": True}

        if sessao is not None:
            from app.db.repo import marcar_processado

            await marcar_processado(sessao, update.update_id)

        _ptb_app.bot_data["session"] = sessao
        await _ptb_app.process_update(update)
    finally:
        if sessao is not None:
            await sessao.close()

    return {"ok": True}
