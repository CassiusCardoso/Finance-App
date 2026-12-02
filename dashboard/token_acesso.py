"""Validação do token do link do dashboard, gerado pelo bot em
app/core/token_dashboard.py.
"""
from __future__ import annotations

import hashlib
import hmac
import time


def validar_token(token: str | None, segredo: str | None, agora: float | None = None) -> str | None:
    """Devolve o usuario_id se o token tem assinatura válida e não expirou."""
    if not token or not segredo:
        return None
    corpo, _, assinatura = token.rpartition(".")
    esperada = hmac.new(segredo.encode(), corpo.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperada.encode(), assinatura.encode()):
        return None
    usuario_id, _, expira = corpo.rpartition(".")
    if (time.time() if agora is None else agora) >= int(expira):
        return None
    return usuario_id
