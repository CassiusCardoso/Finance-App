"""Fixtures compartilhadas da suíte de testes.

Convenções para os Agentes 2/3:
- CHAT_ID_AUTORIZADO / CHAT_ID_NAO_AUTORIZADO: ids fixos para testes de guard.
- categorias_aliases: dict alias(minusculo, sem acento) -> nome canônico da categoria.
- FakeSession: sessão de banco fake in-memory usada no lugar de uma sessão
  SQLAlchemy real; guarda listas em memória para lançamentos e updates.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

CHAT_ID_AUTORIZADO = 111111
CHAT_ID_NAO_AUTORIZADO = 999999
WHITELIST = [CHAT_ID_AUTORIZADO]

USUARIO_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture
def whitelist() -> list[int]:
    return list(WHITELIST)


@pytest.fixture
def categorias_aliases() -> dict[str, str]:
    """Alias (minúsculo, sem acento) -> categoria canônica.

    Segue o modelo categoria_aliases de ARQUITETURA.md §5.
    """
    return {
        "mercado": "Alimentação",
        "supermercado": "Alimentação",
        "ifood": "Alimentação",
        "restaurante": "Alimentação",
        "lanche": "Alimentação",
        "padaria": "Alimentação",
        "farmacia": "Saúde",
        "remedio": "Saúde",
        "uber": "Transporte",
        "99": "Transporte",
        "gasolina": "Transporte",
        "combustivel": "Transporte",
        "onibus": "Transporte",
        "netflix": "Assinaturas",
        "spotify": "Assinaturas",
        "aluguel": "Moradia",
        "luz": "Moradia",
        "agua": "Moradia",
        "internet": "Moradia",
        "salario": "Renda",
        "salário": "Renda",
    }


@pytest.fixture
def hoje() -> date:
    return date(2026, 8, 29)


@pytest.fixture
def ontem(hoje) -> date:
    return hoje - timedelta(days=1)


class FakeSession:
    """Sessão de banco fake in-memory: substitui AsyncSession do SQLAlchemy nos testes."""

    def __init__(self) -> None:
        self.updates_processados: set[int] = set()
        self.lancamentos: list[dict] = []
        self.orcamentos: list[dict] = []
        self.recorrencias: list[dict] = []

    def add_lancamento(self, **kwargs) -> dict:
        registro = {"deletado_em": None, **kwargs}
        self.lancamentos.append(registro)
        return registro

    def add_orcamento(self, **kwargs) -> dict:
        registro = dict(kwargs)
        self.orcamentos.append(registro)
        return registro

    def add_recorrencia(self, **kwargs) -> dict:
        registro = {"ativa": True, "descricao": None, **kwargs}
        self.recorrencias.append(registro)
        return registro


@pytest.fixture
def fake_session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def lancamentos_exemplo(hoje) -> list[dict]:
    """Lançamentos de exemplo para testes de /resumo, cobrindo múltiplas
    categorias e um item soft-deletado (deve ser ignorado no agrupamento).
    """
    return [
        {"categoria": "Alimentação", "valor": Decimal("50.00"), "data": hoje, "deletado_em": None},
        {"categoria": "Alimentação", "valor": Decimal("30.00"), "data": hoje, "deletado_em": None},
        {"categoria": "Transporte", "valor": Decimal("20.00"), "data": hoje, "deletado_em": None},
        {
            "categoria": "Moradia",
            "valor": Decimal("999.00"),
            "data": hoje,
            "deletado_em": hoje,
        },  # soft-deleted, deve ser ignorado
        {
            "categoria": "Alimentação",
            "valor": Decimal("15.00"),
            "data": date(2026, 7, 15),
            "deletado_em": None,
        },  # mês diferente, deve ser ignorado
    ]
