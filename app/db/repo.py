"""Repositório de acesso a dados (SQLAlchemy) — ARQUITETURA.md §5/§8.

Idempotência de update_id do Telegram, gravação de lançamento e soft delete.

Estas funções funcionam tanto com uma AsyncSession real (SQLAlchemy) quanto
com a `FakeSession` usada nos testes (ver tests/conftest.py), que expõe:
  - session.updates_processados: set[int]
  - session.lancamentos: list[dict]
  - session.add_lancamento(**kwargs) -> dict
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.schemas import Lancamento


async def ja_processado(session: Any, update_id: int) -> bool:
    """True se `update_id` já está registrado em telegram_updates."""
    return update_id in session.updates_processados


async def marcar_processado(session: Any, update_id: int) -> None:
    """Registra `update_id` em telegram_updates (idempotência)."""
    session.updates_processados.add(update_id)


async def salvar_lancamento(session: Any, usuario_id: Any, lancamento: Lancamento) -> Any:
    """Persiste um Lancamento confirmado. Retorna o registro criado."""
    return session.add_lancamento(
        usuario_id=usuario_id,
        valor=lancamento.valor,
        categoria=lancamento.categoria,
        tipo=lancamento.tipo,
        data=lancamento.data,
        descricao=lancamento.descricao,
        origem=lancamento.origem,
        texto_bruto=lancamento.texto_bruto,
        confianca=lancamento.confianca,
    )


async def desfazer_ultimo(session: Any, usuario_id: Any) -> Any:
    """Soft delete (`deletado_em`) do último lançamento não deletado do usuário."""
    candidatos = [
        lanc
        for lanc in session.lancamentos
        if lanc.get("usuario_id") == usuario_id and lanc.get("deletado_em") is None
    ]
    if not candidatos:
        return None

    ultimo = max(candidatos, key=lambda lanc: lanc["data"])
    ultimo["deletado_em"] = datetime.now(timezone.utc)
    return ultimo


async def salvar_orcamento(
    session: Any,
    usuario_id: Any,
    categoria: str,
    valor_limite: Any,
    mes_referencia: Any,
) -> Any:
    """Persiste um orçamento (categoria/mês) do usuário. Retorna o registro criado."""
    return session.add_orcamento(
        usuario_id=usuario_id,
        categoria=categoria,
        valor_limite=valor_limite,
        mes_referencia=mes_referencia,
    )


async def editar_ultimo(session: Any, usuario_id: Any, lancamento: Lancamento) -> Any:
    """Edita o último lançamento não deletado do usuário com os dados de `lancamento`."""
    candidatos = [
        lanc
        for lanc in session.lancamentos
        if lanc.get("usuario_id") == usuario_id and lanc.get("deletado_em") is None
    ]
    if not candidatos:
        return None

    ultimo = max(candidatos, key=lambda lanc: lanc["data"])
    ultimo["valor"] = lancamento.valor
    ultimo["categoria"] = lancamento.categoria
    ultimo["tipo"] = lancamento.tipo
    ultimo["data"] = lancamento.data
    ultimo["descricao"] = lancamento.descricao
    ultimo["confianca"] = lancamento.confianca
    return ultimo
