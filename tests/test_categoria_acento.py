"""Teste de regressão para app.db.repo._categoria_id (fallback por normalização de acento).

Contexto: categorias foram seedadas em produção sem acento (ex.: "Alimentacao")
enquanto o parser/usuário usa a forma acentuada ("Alimentação"), e vice-versa
pode acontecer também. `_categoria_id` já tem um fallback defensivo que, quando
o match exato falha, busca todas as categorias do usuário e compara ignorando
acento/maiúsculas (ver app/db/repo.py).

`_categoria_id` sempre chama `session.execute(select(...))` e não tem um atalho
"fake" (o `_e_fake` só é usado pelas outras funções do módulo para desviar para
a FakeSession de tests/conftest.py). Por isso, para testar o fallback de verdade
aqui, criamos um double mínimo de `session.execute` que devolve objetos com
`.scalar_one_or_none()` e `.all()` — o suficiente para os dois caminhos que
`_categoria_id` percorre (match exato e depois varredura normalizada), sem
depender de um banco real nem duplicar a suíte de integração com Postgres.
"""
from __future__ import annotations

import pytest

from app.db.repo import _categoria_id


class _FakeResult:
    """Imita o objeto Result do SQLAlchemy o suficiente para _categoria_id."""

    def __init__(self, scalar_value=None, rows=None):
        self._scalar_value = scalar_value
        self._rows = rows or []

    def scalar_one_or_none(self):
        return self._scalar_value

    def all(self):
        return self._rows


class _FakeSessionSemFake:
    """Session sem os atributos de `_e_fake` (não tem `updates_processados`),
    então `_categoria_id` sempre entra no caminho real de `session.execute`.

    `categorias` simula as linhas de `categorias` no banco: lista de
    (id, nome) para um único usuario_id.
    """

    def __init__(self, categorias: list[tuple[int, str]]):
        self.categorias = categorias

    async def execute(self, stmt):
        # Primeira chamada de _categoria_id: match exato por nome.
        # Não temos acesso fácil ao texto do WHERE compilado sem parsear o
        # stmt do SQLAlchemy, então simulamos o comportamento do banco real
        # inspecionando os parâmetros compilados da cláusula WHERE.
        compiled = stmt.compile()
        params = compiled.params
        nome_exato = params.get("nome_1")

        if nome_exato is not None:
            # Query de match exato: select(Categoria.id).where(nome == nome_exato)
            for categoria_id, nome in self.categorias:
                if nome == nome_exato:
                    return _FakeResult(scalar_value=categoria_id)
            return _FakeResult(scalar_value=None)

        # Query sem filtro de nome: select(Categoria.id, Categoria.nome).where(usuario_id==...)
        # usada tanto para a varredura normalizada quanto (com nome="Outros")
        # não se aplica aqui pois "Outros" também tem nome_1; então esse ramo
        # só é atingido pela query de varredura (sem nome_1).
        return _FakeResult(rows=list(self.categorias))


@pytest.mark.asyncio
async def test_categoria_id_encontra_categoria_sem_acento_ao_digitar_com_acento():
    """Usuário digita "Alimentação" (com acento), mas o banco tem "Alimentacao"
    (sem acento) — caso real do bug encontrado em produção."""
    session = _FakeSessionSemFake(categorias=[(1, "Alimentacao"), (2, "Outros")])

    categoria_id = await _categoria_id(session, usuario_id="user-1", nome="Alimentação")

    assert categoria_id == 1


@pytest.mark.asyncio
async def test_categoria_id_encontra_categoria_com_acento_ao_digitar_sem_acento():
    """Caso inverso: banco tem a forma correta acentuada ("Saúde"), usuário
    digita sem acento ("Saude")."""
    session = _FakeSessionSemFake(categorias=[(3, "Saúde"), (2, "Outros")])

    categoria_id = await _categoria_id(session, usuario_id="user-1", nome="Saude")

    assert categoria_id == 3


@pytest.mark.asyncio
async def test_categoria_id_match_exato_tem_prioridade_sobre_normalizado():
    """Se já existe match exato, o fallback normalizado nem precisa ser usado."""
    session = _FakeSessionSemFake(categorias=[(1, "Alimentação"), (2, "Outros")])

    categoria_id = await _categoria_id(session, usuario_id="user-1", nome="Alimentação")

    assert categoria_id == 1


@pytest.mark.asyncio
async def test_categoria_id_cai_para_outros_quando_nao_encontra_nem_normalizado():
    session = _FakeSessionSemFake(categorias=[(2, "Outros")])

    categoria_id = await _categoria_id(session, usuario_id="user-1", nome="CategoriaInexistente")

    assert categoria_id == 2
