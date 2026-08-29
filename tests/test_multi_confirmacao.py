"""Testes da mensagem de confirmação para múltiplos lançamentos e transcrição
de áudio — plano v3 "Enxergar e controlar" (item 4: confirmação completa).

Não há hoje infraestrutura de mock de Update/Context do python-telegram-bot
nos testes existentes (ver tests/test_bot_guards.py, que só mocka `Update`
para os guards, não para o fluxo de handlers). Para não depender de uma
infraestrutura pesada de mocks, testamos diretamente a função helper pura
`_monta_mensagem_confirmacao(lancamentos, texto_transcrito=None) -> str`
que `app/bot/handlers.py` deve expor após a implementação (ARQUITETURA.md §7).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.core.schemas import Lancamento, TipoLancamento

pytestmark = pytest.mark.usefixtures("categorias_aliases")


def _importa_monta_mensagem_confirmacao():
    """Import isolado para que a suíte falhe apenas nos testes que dependem
    da função ainda não implementada, com uma mensagem clara do que falta."""
    from app.bot.handlers import _monta_mensagem_confirmacao

    return _monta_mensagem_confirmacao


def test_monta_mensagem_confirmacao_com_um_lancamento():
    monta = _importa_monta_mensagem_confirmacao()
    lancamento = Lancamento(
        valor=Decimal("50.00"),
        categoria="Alimentação",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 29),
        descricao="compra pro churrasco",
    )

    mensagem = monta([lancamento])

    assert "50" in mensagem
    assert "Alimentação" in mensagem
    assert "Despesa" in mensagem or "despesa" in mensagem.lower()
    assert "churrasco" in mensagem


def test_monta_mensagem_confirmacao_com_multiplos_lancamentos():
    monta = _importa_monta_mensagem_confirmacao()
    lancamentos = [
        Lancamento(
            valor=Decimal("50.00"),
            categoria="Alimentação",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        ),
        Lancamento(
            valor=Decimal("30.00"),
            categoria="Transporte",
            tipo=TipoLancamento.DESPESA,
            data=date(2026, 8, 29),
        ),
    ]

    mensagem = monta(lancamentos)

    assert "50" in mensagem
    assert "Alimentação" in mensagem
    assert "30" in mensagem
    assert "Transporte" in mensagem
    # Mensagem deve deixar claro que há mais de um lançamento a confirmar.
    assert "2" in mensagem


def test_monta_mensagem_confirmacao_com_transcricao_de_audio():
    monta = _importa_monta_mensagem_confirmacao()
    lancamento = Lancamento(
        valor=Decimal("50.00"),
        categoria="Alimentação",
        tipo=TipoLancamento.DESPESA,
        data=date(2026, 8, 29),
    )

    mensagem = monta([lancamento], texto_transcrito="gastei 50 no mercado")

    assert "gastei 50 no mercado" in mensagem
