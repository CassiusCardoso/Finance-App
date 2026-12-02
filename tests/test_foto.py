"""Testes do handler de foto de cupom (on_foto) e do seu registro no app."""
from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
from telegram import Chat, Document, Message, PhotoSize, Update
from telegram.ext import MessageHandler

from app.bot import handlers
from app.core.ocr import OcrIndisponivelError
from app.main import registrar_handlers

ALIASES = {"mercado": "Mercado"}


def _fake_update(foto: bool = True):
    update = MagicMock()
    if foto:
        update.message.photo = [MagicMock(file_id="pequena"), MagicMock(file_id="grande")]
    else:
        update.message.photo = []
        update.message.document.file_id = "documento"
    update.message.reply_text = AsyncMock()
    update.effective_message = update.message
    return update


def _fake_context(llm_client=None):
    context = MagicMock()
    context.bot_data = {"aliases": ALIASES, "llm_client": llm_client}
    context.user_data = {}
    context.bot.get_file = AsyncMock()
    context.bot.get_file.return_value.download_to_drive = AsyncMock()
    return context


def _ocr_devolve(monkeypatch, texto=None, erro=None):
    monkeypatch.setattr(
        handlers, "extrair_texto_cupom", MagicMock(return_value=texto, side_effect=erro)
    )


def _llm_que_responde(**tool_input):
    bloco = MagicMock(type="tool_use", input=tool_input)
    bloco.name = "registrar_lancamento"
    client = MagicMock()
    client.messages.create = AsyncMock(return_value=MagicMock(content=[bloco]))
    return client


def _resposta(update) -> str:
    return update.message.reply_text.call_args[0][0]


async def test_foto_baixa_a_maior_e_mostra_preview_com_botoes(monkeypatch):
    _ocr_devolve(monkeypatch, "MERCADO CENTRAL\nTOTAL R$ 45,90")
    update, context = _fake_update(), _fake_context()

    await handlers.on_foto(update, context)

    context.bot.get_file.assert_awaited_once_with("grande")
    assert _resposta(update).startswith("🧾 Cupom lido\nConfirma? R$ 45.90 · Mercado · Despesa")
    assert "MERCADO CENTRAL" in _resposta(update)
    assert update.message.reply_text.call_args.kwargs["reply_markup"] is not None
    assert context.user_data["lancamento_pendente"][0].valor == Decimal("45.90")


async def test_foto_enviada_como_documento(monkeypatch):
    _ocr_devolve(monkeypatch, "MERCADO CENTRAL\nTOTAL R$ 45,90")
    update, context = _fake_update(foto=False), _fake_context()

    await handlers.on_foto(update, context)

    context.bot.get_file.assert_awaited_once_with("documento")
    assert _resposta(update).startswith("🧾 Cupom lido")


async def test_parser_nao_resolve_cai_no_llm(monkeypatch):
    texto = "LOJA DO ZE\nTOTAL R$ 32,00"
    _ocr_devolve(monkeypatch, texto)
    llm = _llm_que_responde(valor=32.0, categoria="Mercado", data="2026-03-15", tipo="despesa")
    update, context = _fake_update(), _fake_context(llm)

    await handlers.on_foto(update, context)

    enviado = llm.messages.create.call_args.kwargs["messages"][0]["content"]
    assert "cupom fiscal" in enviado
    assert texto in enviado
    assert context.user_data["lancamento_pendente"][0].texto_bruto == texto
    assert _resposta(update).startswith("🧾 Cupom lido")


async def test_ocr_indisponivel(monkeypatch):
    _ocr_devolve(monkeypatch, erro=OcrIndisponivelError("sem tesseract"))
    update, context = _fake_update(), _fake_context()

    await handlers.on_foto(update, context)

    assert _resposta(update) == handlers.MSG_OCR_INDISPONIVEL


@pytest.mark.parametrize("texto", ["", "  \n ", "~~ ;; l1I ??"])
async def test_cupom_ilegivel_nao_chama_llm(monkeypatch, texto):
    _ocr_devolve(monkeypatch, texto)
    llm = _llm_que_responde()
    update, context = _fake_update(), _fake_context(llm)

    await handlers.on_foto(update, context)

    assert _resposta(update) == handlers.MSG_CUPOM_ILEGIVEL
    llm.messages.create.assert_not_awaited()


async def test_falha_inesperada_no_ocr_responde_ilegivel(monkeypatch):
    _ocr_devolve(monkeypatch, erro=OSError("imagem corrompida"))
    update, context = _fake_update(), _fake_context()

    await handlers.on_foto(update, context)

    assert _resposta(update) == handlers.MSG_CUPOM_ILEGIVEL


async def test_cupom_lido_mas_sem_lancamento(monkeypatch):
    _ocr_devolve(monkeypatch, "LOJA DO ZE\nTOTAL R$ 32,00")
    update, context = _fake_update(), _fake_context()

    await handlers.on_foto(update, context)

    assert _resposta(update) == handlers.MSG_CUPOM_SEM_LANCAMENTO
    assert "lancamento_pendente" not in context.user_data


def _update_real(**campos) -> Update:
    mensagem = Message(
        message_id=1,
        date=datetime.now(UTC),
        chat=Chat(id=1, type="private"),
        **campos,
    )
    return Update(update_id=1, message=mensagem)


@pytest.mark.parametrize(
    "campos",
    [
        {"photo": (PhotoSize(file_id="a", file_unique_id="a", width=1, height=1),)},
        {"document": Document(file_id="d", file_unique_id="d", mime_type="image/jpeg")},
    ],
)
def test_app_registra_handler_de_foto(campos):
    ptb_app = MagicMock()
    registrar_handlers(ptb_app)
    registrados = [c.args[0] for c in ptb_app.add_handler.call_args_list]
    update = _update_real(**campos)

    callbacks = [
        h.callback
        for h in registrados
        if isinstance(h, MessageHandler) and h.filters.check_update(update)
    ]

    assert callbacks == [handlers.on_foto]
