"""Repositório de acesso a dados (SQLAlchemy) — ARQUITETURA.md §5/§8.

Idempotência de update_id do Telegram, gravação de lançamento e soft delete.

Estas funções funcionam tanto com uma AsyncSession real (SQLAlchemy) quanto
com a `FakeSession` usada nos testes (ver tests/conftest.py), que expõe:
  - session.updates_processados: set[int]
  - session.lancamentos: list[dict]
  - session.add_lancamento(**kwargs) -> dict

Quando `session` é uma AsyncSession real (sem esses atributos de teste),
cada função executa a query correspondente contra o Postgres via SQLAlchemy.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.core.parser import _sem_acento
from app.core.recorrencia import Recorrencia
from app.core.schemas import Lancamento
from app.db.models import Categoria, CategoriaAlias, Lancamento as LancamentoORM, Orcamento as OrcamentoORM
from app.db.models import Recorrencia as RecorrenciaORM
from app.db.models import TelegramUpdate, Usuario

logger = logging.getLogger(__name__)


def _e_fake(session: Any) -> bool:
    return hasattr(session, "updates_processados")


async def get_or_create_usuario(session: Any, telegram_id: int, nome: str = "") -> Any:
    """Busca o usuário pelo telegram_id; cria se não existir. Retorna o id (uuid ou o próprio objeto no fake)."""
    if _e_fake(session):
        usuario = session.usuarios_por_telegram_id.get(telegram_id)  # type: ignore[attr-defined]
        if usuario is None:
            usuario = session.add_usuario(telegram_id=telegram_id, nome=nome)  # type: ignore[attr-defined]
        return usuario["id"]

    result = await session.execute(select(Usuario).where(Usuario.telegram_id == telegram_id))
    usuario = result.scalar_one_or_none()
    if usuario is None:
        usuario = Usuario(telegram_id=telegram_id, nome=nome or str(telegram_id))
        session.add(usuario)
        await session.commit()
        await session.refresh(usuario)
    return usuario.id


async def carregar_aliases(session: Any, usuario_id: Any) -> dict[str, str]:
    """Carrega {alias: categoria_nome} do banco para montar o parser determinístico."""
    if _e_fake(session):
        return dict(getattr(session, "aliases", {}))

    result = await session.execute(
        select(CategoriaAlias.alias, Categoria.nome)
        .join(Categoria, Categoria.id == CategoriaAlias.categoria_id)
        .where(Categoria.usuario_id == usuario_id)
    )
    return {alias: nome for alias, nome in result.all()}


async def _categoria_id(session: Any, usuario_id: Any, nome: str) -> int | None:
    result = await session.execute(
        select(Categoria.id).where(Categoria.usuario_id == usuario_id, Categoria.nome == nome)
    )
    categoria_id = result.scalar_one_or_none()
    if categoria_id is not None:
        return categoria_id

    # Match exato falhou — tenta de novo ignorando acento/maiúsculas, pois o
    # nome digitado (ex.: "/orcamento Alimentação") pode ter acento mesmo
    # quando o nome gravado no banco não tem (ou vice-versa).
    result = await session.execute(
        select(Categoria.id, Categoria.nome).where(Categoria.usuario_id == usuario_id)
    )
    nome_normalizado = _sem_acento(nome).lower()
    for categoria_id_candidato, nome_candidato in result.all():
        if _sem_acento(nome_candidato).lower() == nome_normalizado:
            return categoria_id_candidato

    logger.warning(
        "_categoria_id: %r não encontrada (nem por match exato nem normalizado) "
        "para usuario_id=%s — caindo para 'Outros'",
        nome,
        usuario_id,
    )
    result = await session.execute(
        select(Categoria.id).where(Categoria.usuario_id == usuario_id, Categoria.nome == "Outros")
    )
    return result.scalar_one_or_none()


async def ja_processado(session: Any, update_id: int) -> bool:
    """True se `update_id` já está registrado em telegram_updates."""
    if _e_fake(session):
        return update_id in session.updates_processados

    result = await session.execute(
        select(TelegramUpdate).where(TelegramUpdate.update_id == update_id)
    )
    return result.scalar_one_or_none() is not None


async def marcar_processado(session: Any, update_id: int) -> None:
    """Registra `update_id` em telegram_updates (idempotência)."""
    if _e_fake(session):
        session.updates_processados.add(update_id)
        return

    session.add(TelegramUpdate(update_id=update_id))
    await session.commit()


async def salvar_lancamento(session: Any, usuario_id: Any, lancamento: Lancamento) -> Any:
    """Persiste um Lancamento confirmado. Retorna o registro criado."""
    if _e_fake(session):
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

    categoria_id = await _categoria_id(session, usuario_id, lancamento.categoria)
    registro = LancamentoORM(
        usuario_id=usuario_id,
        categoria_id=categoria_id,
        valor=lancamento.valor,
        tipo=lancamento.tipo.value,
        descricao=lancamento.descricao,
        data=lancamento.data,
        origem=lancamento.origem.value,
        texto_bruto=lancamento.texto_bruto,
        confianca=lancamento.confianca.value,
    )
    session.add(registro)
    await session.commit()
    await session.refresh(registro)
    return registro


def _ordenar_candidatos_mais_recente_primeiro(candidatos: list[dict]) -> list[dict]:
    """Ordena lançamentos fake por data desc; empates (mesmo dia) desempatam pela
    ordem de inserção na lista (o mais recentemente inserido primeiro).
    """
    # Reverter primeiro para que, entre lançamentos com a mesma `data`, o sort
    # estável abaixo preserve "inserido por último vem primeiro".
    invertidos = list(reversed(candidatos))
    return sorted(invertidos, key=lambda lanc: lanc["data"], reverse=True)


async def desfazer_ultimo(session: Any, usuario_id: Any, posicao: int = 1) -> Any:
    """Soft delete (`deletado_em`) do lançamento na posição `posicao` (1 = mais
    recente, 2 = segundo mais recente, etc.) não deletado do usuário.
    """
    if posicao < 1:
        return None

    if _e_fake(session):
        candidatos = [
            lanc
            for lanc in session.lancamentos
            if lanc.get("usuario_id") == usuario_id and lanc.get("deletado_em") is None
        ]
        if not candidatos:
            return None
        ordenados = _ordenar_candidatos_mais_recente_primeiro(candidatos)
        if posicao > len(ordenados):
            return None
        alvo = ordenados[posicao - 1]
        alvo["deletado_em"] = datetime.now(timezone.utc)
        return alvo

    result = await session.execute(
        select(LancamentoORM)
        .where(LancamentoORM.usuario_id == usuario_id, LancamentoORM.deletado_em.is_(None))
        .order_by(LancamentoORM.criado_em.desc())
        .limit(1)
        .offset(posicao - 1)
    )
    alvo = result.scalar_one_or_none()
    if alvo is None:
        return None
    alvo.deletado_em = datetime.now(timezone.utc)
    await session.commit()
    return alvo


async def salvar_orcamento(
    session: Any,
    usuario_id: Any,
    categoria: str,
    valor_limite: Any,
    mes_referencia: Any,
) -> Any:
    """Persiste um orçamento (categoria/mês) do usuário. Retorna o registro criado."""
    if _e_fake(session):
        return session.add_orcamento(
            usuario_id=usuario_id,
            categoria=categoria,
            valor_limite=valor_limite,
            mes_referencia=mes_referencia,
        )

    categoria_id = await _categoria_id(session, usuario_id, categoria)
    result = await session.execute(
        select(OrcamentoORM).where(
            OrcamentoORM.usuario_id == usuario_id,
            OrcamentoORM.categoria_id == categoria_id,
            OrcamentoORM.mes_referencia == mes_referencia,
        )
    )
    existente = result.scalar_one_or_none()
    if existente is not None:
        existente.valor_limite = valor_limite
        await session.commit()
        return existente

    registro = OrcamentoORM(
        usuario_id=usuario_id,
        categoria_id=categoria_id,
        valor_limite=valor_limite,
        mes_referencia=mes_referencia,
    )
    session.add(registro)
    await session.commit()
    await session.refresh(registro)
    return registro


async def listar_lancamentos(session: Any, usuario_id: Any) -> list[dict]:
    """Lista os lançamentos do usuário como dicts (data/categoria/tipo/valor/descricao/deletado_em),
    formato esperado por app/reports/resumo.py e app/reports/exportar.py."""
    if _e_fake(session):
        return [lanc for lanc in session.lancamentos if lanc.get("usuario_id") == usuario_id]

    result = await session.execute(
        select(LancamentoORM, Categoria.nome)
        .join(Categoria, Categoria.id == LancamentoORM.categoria_id)
        .where(LancamentoORM.usuario_id == usuario_id)
    )
    return [
        {
            "data": lanc.data,
            "categoria": nome,
            "tipo": lanc.tipo,
            "valor": lanc.valor,
            "descricao": lanc.descricao,
            "deletado_em": lanc.deletado_em,
            "origem": lanc.origem,
        }
        for lanc, nome in result.all()
    ]


async def listar_orcamentos(session: Any, usuario_id: Any, mes_referencia: Any) -> dict[str, Any]:
    """Lista {categoria: valor_limite} dos orçamentos do usuário no mês de referência."""
    if _e_fake(session):
        return {
            orc["categoria"]: orc["valor_limite"]
            for orc in session.orcamentos
            if orc.get("usuario_id") == usuario_id and orc.get("mes_referencia") == mes_referencia
        }

    result = await session.execute(
        select(Categoria.nome, OrcamentoORM.valor_limite)
        .join(Categoria, Categoria.id == OrcamentoORM.categoria_id)
        .where(
            OrcamentoORM.usuario_id == usuario_id,
            OrcamentoORM.mes_referencia == mes_referencia,
        )
    )
    return {nome: valor_limite for nome, valor_limite in result.all()}


async def editar_ultimo(session: Any, usuario_id: Any, lancamento: Lancamento, posicao: int = 1) -> Any:
    """Edita o lançamento na posição `posicao` (1 = mais recente, 2 = segundo
    mais recente, etc.) não deletado do usuário com os dados de `lancamento`.
    """
    if posicao < 1:
        return None

    if _e_fake(session):
        candidatos = [
            lanc
            for lanc in session.lancamentos
            if lanc.get("usuario_id") == usuario_id and lanc.get("deletado_em") is None
        ]
        if not candidatos:
            return None
        ordenados = _ordenar_candidatos_mais_recente_primeiro(candidatos)
        if posicao > len(ordenados):
            return None
        alvo = ordenados[posicao - 1]
        alvo["valor"] = lancamento.valor
        alvo["categoria"] = lancamento.categoria
        alvo["tipo"] = lancamento.tipo
        alvo["data"] = lancamento.data
        alvo["descricao"] = lancamento.descricao
        alvo["confianca"] = lancamento.confianca
        return alvo

    result = await session.execute(
        select(LancamentoORM)
        .where(LancamentoORM.usuario_id == usuario_id, LancamentoORM.deletado_em.is_(None))
        .order_by(LancamentoORM.criado_em.desc())
        .limit(1)
        .offset(posicao - 1)
    )
    alvo = result.scalar_one_or_none()
    if alvo is None:
        return None

    alvo.valor = lancamento.valor
    alvo.categoria_id = await _categoria_id(session, usuario_id, lancamento.categoria)
    alvo.tipo = lancamento.tipo.value
    alvo.data = lancamento.data
    alvo.descricao = lancamento.descricao
    alvo.confianca = lancamento.confianca.value
    await session.commit()
    return alvo


async def criar_recorrencia(
    session: Any,
    usuario_id: Any,
    categoria: str,
    valor: Any,
    dia_do_mes: int,
    descricao: str | None = None,
) -> Any:
    """Cadastra uma nova recorrência (aluguel, assinatura etc.) para o usuário."""
    if _e_fake(session):
        return session.add_recorrencia(
            usuario_id=usuario_id,
            categoria=categoria,
            valor=valor,
            dia_do_mes=dia_do_mes,
            descricao=descricao,
            ativa=True,
        )

    registro = RecorrenciaORM(
        usuario_id=usuario_id,
        categoria=categoria,
        valor=valor,
        dia_do_mes=dia_do_mes,
        descricao=descricao,
        ativa=True,
    )
    session.add(registro)
    await session.commit()
    await session.refresh(registro)
    return registro


async def listar_recorrencias_ativas(session: Any, usuario_id: Any) -> list[Recorrencia]:
    """Lista as recorrências ativas do usuário como instâncias do Pydantic `Recorrencia`."""
    if _e_fake(session):
        return [
            Recorrencia(
                categoria=rec["categoria"],
                valor=rec["valor"],
                dia_do_mes=rec["dia_do_mes"],
                descricao=rec.get("descricao"),
            )
            for rec in session.recorrencias
            if rec.get("usuario_id") == usuario_id and rec.get("ativa", True)
        ]

    result = await session.execute(
        select(RecorrenciaORM).where(
            RecorrenciaORM.usuario_id == usuario_id, RecorrenciaORM.ativa.is_(True)
        )
    )
    return [
        Recorrencia(
            categoria=rec.categoria,
            valor=rec.valor,
            dia_do_mes=rec.dia_do_mes,
            descricao=rec.descricao,
        )
        for rec in result.scalars().all()
    ]


async def desativar_recorrencia(session: Any, usuario_id: Any, categoria: str) -> bool:
    """Marca `ativa=False` na recorrência da categoria informada. True se achou e desativou."""
    if _e_fake(session):
        encontrada = False
        for rec in session.recorrencias:
            if (
                rec.get("usuario_id") == usuario_id
                and rec.get("categoria") == categoria
                and rec.get("ativa", True)
            ):
                rec["ativa"] = False
                encontrada = True
        return encontrada

    result = await session.execute(
        select(RecorrenciaORM).where(
            RecorrenciaORM.usuario_id == usuario_id,
            RecorrenciaORM.categoria == categoria,
            RecorrenciaORM.ativa.is_(True),
        )
    )
    registros = result.scalars().all()
    if not registros:
        return False
    for registro in registros:
        registro.ativa = False
    await session.commit()
    return True
