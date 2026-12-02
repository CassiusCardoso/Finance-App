"""Token assinado e com expiração para o link do dashboard.

Formato: `usuario_id.expira.assinatura` (HMAC-SHA256). A validação fica em
dashboard/token_acesso.py, pois o dashboard é publicado separado do bot.
"""
from __future__ import annotations

import hashlib
import hmac
import time

VALIDADE_SEGUNDOS = 15 * 60


def gerar_token(usuario_id: object, segredo: str, agora: float | None = None) -> str:
    expira = int(time.time() if agora is None else agora) + VALIDADE_SEGUNDOS
    corpo = f"{usuario_id}.{expira}"
    assinatura = hmac.new(segredo.encode(), corpo.encode(), hashlib.sha256).hexdigest()
    return f"{corpo}.{assinatura}"
