"""Testes da lógica pura de autologin em dashboard/app.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import _autologin_valido


def test_autologin_valido_com_token_certo():
    assert _autologin_valido("segredo123", "segredo123") is True


def test_autologin_invalido_com_token_errado():
    assert _autologin_valido("segredo123", "outro") is False


def test_autologin_invalido_sem_token_configurado():
    assert _autologin_valido(None, "qualquer") is False
    assert _autologin_valido("", "qualquer") is False


def test_autologin_invalido_sem_token_recebido():
    assert _autologin_valido("segredo123", None) is False
