"""Testes de app/db/repo.py: criar_recorrencia/listar_recorrencias_ativas/
desativar_recorrencia (dual-mode via FakeSession)."""
from __future__ import annotations

from decimal import Decimal

from app.core.recorrencia import Recorrencia
from app.db.repo import criar_recorrencia, desativar_recorrencia, listar_recorrencias_ativas

USUARIO_ID = "usuario-1"


async def test_criar_recorrencia_grava_via_repo(fake_session):
    registro = await criar_recorrencia(
        fake_session, USUARIO_ID, "Moradia", Decimal("1200.00"), 5, "aluguel apê"
    )
    assert registro["categoria"] == "Moradia"
    assert registro["valor"] == Decimal("1200.00")
    assert registro["dia_do_mes"] == 5
    assert registro["descricao"] == "aluguel apê"
    assert registro["ativa"] is True
    assert fake_session.recorrencias == [registro]


async def test_listar_recorrencias_ativas_retorna_apenas_ativas(fake_session):
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=Decimal("1200.00"), dia_do_mes=5
    )
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID,
        categoria="Streaming",
        valor=Decimal("39.90"),
        dia_do_mes=10,
        ativa=False,
    )
    fake_session.add_recorrencia(
        usuario_id="outro-usuario", categoria="Aluguel", valor=Decimal("999"), dia_do_mes=1
    )

    resultado = await listar_recorrencias_ativas(fake_session, USUARIO_ID)

    assert len(resultado) == 1
    assert isinstance(resultado[0], Recorrencia)
    assert resultado[0].categoria == "Moradia"
    assert resultado[0].valor == Decimal("1200.00")
    assert resultado[0].dia_do_mes == 5


async def test_desativar_recorrencia_marca_ativa_false(fake_session):
    fake_session.add_recorrencia(
        usuario_id=USUARIO_ID, categoria="Moradia", valor=Decimal("1200.00"), dia_do_mes=5
    )

    removida = await desativar_recorrencia(fake_session, USUARIO_ID, "Moradia")

    assert removida is True
    assert fake_session.recorrencias[0]["ativa"] is False


async def test_desativar_recorrencia_inexistente_retorna_false(fake_session):
    removida = await desativar_recorrencia(fake_session, USUARIO_ID, "Inexistente")
    assert removida is False
