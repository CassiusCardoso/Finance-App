"""Testes do token do link do dashboard: gerado no bot (app/) e validado no
dashboard (dashboard/token_acesso.py) — o teste garante o contrato entre os dois."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from app.core.token_dashboard import VALIDADE_SEGUNDOS, gerar_token

_spec = importlib.util.spec_from_file_location(
    "token_acesso", Path(__file__).parents[1] / "dashboard" / "token_acesso.py"
)
token_acesso = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(token_acesso)

SEGREDO = "segredo-de-teste"
USUARIO = "3fa85f64-5717-4562-b3fc-2c963f66afa6"
AGORA = 1_800_000_000


def _token(**kwargs):
    return gerar_token(USUARIO, SEGREDO, agora=AGORA, **kwargs)


def test_validade_de_15_minutos():
    assert VALIDADE_SEGUNDOS == 15 * 60


def test_token_valido_devolve_usuario():
    assert token_acesso.validar_token(_token(), SEGREDO, agora=AGORA + 899) == USUARIO


def test_token_expirado():
    assert token_acesso.validar_token(_token(), SEGREDO, agora=AGORA + 900) is None


def test_token_com_outro_segredo():
    assert token_acesso.validar_token(_token(), "outro", agora=AGORA) is None


def test_token_com_validade_adulterada():
    usuario, expira, assinatura = _token().split(".")
    adulterado = f"{usuario}.{int(expira) + 9999}.{assinatura}"

    assert token_acesso.validar_token(adulterado, SEGREDO, agora=AGORA) is None


@pytest.mark.parametrize("token", [None, "", "token-fixo-antigo", "a.b.c", "a.1.ç"])
def test_token_malformado_ou_fixo(token):
    assert token_acesso.validar_token(token, SEGREDO, agora=AGORA) is None


def test_sem_segredo_configurado_rejeita():
    token = gerar_token(USUARIO, "", agora=AGORA)

    assert token_acesso.validar_token(token, "", agora=AGORA) is None
