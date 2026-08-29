"""Teclados inline do bot — botões de confirmação de lançamento.
"""
from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

CB_CONFIRMAR = "confirmar"
CB_EDITAR = "editar"
CB_CANCELAR = "cancelar"


def teclado_confirmacao() -> InlineKeyboardMarkup:
    """Botões [✅ Confirmar] [✏️ Editar] [❌ Cancelar] para o preview de lançamento."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("✅ Confirmar", callback_data=CB_CONFIRMAR),
                InlineKeyboardButton("✏️ Editar", callback_data=CB_EDITAR),
                InlineKeyboardButton("❌ Cancelar", callback_data=CB_CANCELAR),
            ]
        ]
    )
