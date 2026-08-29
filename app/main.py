"""FastAPI app — webhook do Telegram e health check (v1), ARQUITETURA.md §7.
"""
from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException, Request
from telegram import Bot, Update

from app.bot.guards import deve_processar
from app.bot.keyboards import teclado_confirmacao
from app.config import settings
from app.core.llm import parse_com_llm
from app.core.parser import parse_mensagem
from app.db.repo import marcar_processado

if settings.SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=1.0)
    except ImportError:
        pass

app = FastAPI(title="Finance App Bot")

# Sessão de banco e aliases de categoria injetados em produção; None por padrão
# para não exigir infraestrutura real durante os testes/import deste módulo.
_session = None
_aliases: dict[str, str] = {}
_bot: Bot | None = None
_llm_client = None  # client Anthropic injetado em produção (nunca instanciado aqui)


def _categorias_reais() -> list[str]:
    """Lista de categorias reais para restringir o enum do fallback LLM.

    Em produção viria do banco (categorias cadastradas); por enquanto deriva
    dos aliases configurados, já que não há banco real conectado neste módulo.
    """
    return sorted(set(_aliases.values()))


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/webhook")
async def webhook(request: Request, x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    if settings.TELEGRAM_WEBHOOK_SECRET and (
        x_telegram_bot_api_secret_token != settings.TELEGRAM_WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=401, detail="secret inválido")

    payload = await request.json()
    update = Update.de_json(payload, _bot)

    if update is None or update.effective_chat is None:
        return {"ok": True}

    if not await deve_processar(update, settings.allowed_chat_ids, _session):
        return {"ok": True}

    await marcar_processado(_session, update.update_id)

    texto = update.effective_message.text if update.effective_message else None
    if not texto:
        return {"ok": True}

    lancamento = parse_mensagem(texto, _aliases)
    if lancamento is None and _llm_client is not None:
        try:
            lancamento = await parse_com_llm(texto, _categorias_reais(), _llm_client)
        except Exception:
            lancamento = None

    if lancamento is None:
        await update.effective_message.reply_text(
            "Não entendi. Tente reformular, ex.: 'gastei 50 no mercado'."
        )
        return {"ok": True}

    await update.effective_message.reply_text(
        f"Confirma? R$ {lancamento.valor:.2f} · {lancamento.categoria} · "
        f"{lancamento.data.strftime('%d/%m')}",
        reply_markup=teclado_confirmacao(),
    )
    return {"ok": True}
