"""Testes da lógica pura de autologin em dashboard/app.py."""
import hashlib
import hmac
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import _autologin_valido

SEGREDO = "segredo123"
USUARIO = "3fa85f64-5717-4562-b3fc-2c963f66afa6"


def _token(usuario=USUARIO, expira_em=600):
    corpo = f"{usuario}.{int(time.time()) + expira_em}"
    assinatura = hmac.new(SEGREDO.encode(), corpo.encode(), hashlib.sha256).hexdigest()
    return f"{corpo}.{assinatura}"


def test_autologin_valido():
    assert _autologin_valido(SEGREDO, USUARIO, _token()) is True


def test_autologin_rejeita_token_expirado():
    assert _autologin_valido(SEGREDO, USUARIO, _token(expira_em=-1)) is False


def test_autologin_rejeita_token_de_outro_usuario():
    assert _autologin_valido(SEGREDO, USUARIO, _token(usuario="outro")) is False


def test_autologin_rejeita_token_fixo_antigo():
    assert _autologin_valido(SEGREDO, USUARIO, SEGREDO) is False


def test_autologin_invalido_sem_configuracao_ou_token():
    assert _autologin_valido(None, USUARIO, _token()) is False
    assert _autologin_valido(SEGREDO, None, _token()) is False
    assert _autologin_valido(SEGREDO, USUARIO, None) is False
