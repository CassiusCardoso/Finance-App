"""FastAPI app — webhook do Telegram e health check (v1), ARQUITETURA.md §7.
"""
from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException, Request
from telegram import Bot, Update

from app.bot.guards import deve_processar
from app.bot.keyboards import teclado_confirmacao
from app.config import settings
from app.core.parser import parse_mensagem
from app.db.repo import marcar_processado

app = FastAPI(title="Finance App Bot")

# Sessão de banco e aliases de categoria injetados em produção; None por padrão
# para não exigir infraestrutura real durante os testes/import deste módulo.
_session = None
_aliases: dict[str, str] = {}
_bot: Bot | None = None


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
    if lancamento is None:
        # v1 não tem fallback LLM — isso é escopo do Agente v2.
        await update.effective_message.reply_text(
            "Não entendi. Tente algo como: 'gastei 50 no mercado'."
        )
        return {"ok": True}

    await update.effective_message.reply_text(
        f"Confirma? R$ {lancamento.valor:.2f} · {lancamento.categoria} · "
        f"{lancamento.data.strftime('%d/%m')}",
        reply_markup=teclado_confirmacao(),
    )
    return {"ok": True}
