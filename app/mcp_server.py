"""Servidor MCP que expõe o backend do Finance-App como ferramentas MCP.

Ver docs/ARQUITETURA.md §7 (v5 — Extras opcionais). Isto NÃO é o MCP do
Supabase (docs/FERRAMENTAS.md §11, usado em desenvolvimento) — aqui expomos
o PRÓPRIO backend financeiro como servidor MCP, para que um cliente MCP
(ex.: Claude Desktop) possa consultar gastos e registrar lançamentos.

Não editamos app/db/repo.py (em edição paralela por outro agente). As
funções de consulta/persistência são injetadas pelo chamador, seguindo as
interfaces documentadas abaixo — quando repo.py tiver essas funções, basta
passá-las em `registrar_ferramentas_mcp`.
"""
from __future__ import annotations

from datetime import date
from typing import Callable, Protocol

from app.core.parser import parse_mensagem
from app.core.schemas import Lancamento


class ConsultarGastos(Protocol):
    """Interface esperada de app/db/repo.py (ainda não implementada lá):

        def listar_lancamentos_do_mes(usuario_id: int, mes: date) -> list[Lancamento]: ...
    """

    def __call__(self, usuario_id: int, mes: date) -> list[Lancamento]: ...


class SalvarLancamento(Protocol):
    """Interface esperada de app/db/repo.py (ainda não implementada lá):

        def salvar_lancamento(usuario_id: int, lancamento: Lancamento) -> None: ...
    """

    def __call__(self, usuario_id: int, lancamento: Lancamento) -> None: ...


def _lancamento_para_dict(lancamento: Lancamento) -> dict:
    return {
        "valor": str(lancamento.valor),
        "categoria": lancamento.categoria,
        "tipo": lancamento.tipo.value,
        "data": lancamento.data.isoformat(),
        "descricao": lancamento.descricao,
        "origem": lancamento.origem.value,
        "confianca": lancamento.confianca.value,
    }


def consultar_gastos(
    usuario_id: int,
    mes: date,
    *,
    buscar_lancamentos: ConsultarGastos,
) -> list[dict]:
    """Tool MCP: retorna os lançamentos do usuário em um dado mês, como dicts.

    `buscar_lancamentos` é injetado pelo chamador (ex.: app.db.repo quando
    a função existir lá) para não acoplar este módulo à camada de dados
    em edição paralela.
    """
    lancamentos = buscar_lancamentos(usuario_id, mes)
    return [_lancamento_para_dict(lanc) for lanc in lancamentos]


def registrar_gasto(
    usuario_id: int,
    texto: str,
    *,
    salvar_lancamento: SalvarLancamento,
    aliases: dict[str, str] | None = None,
) -> dict:
    """Tool MCP: interpreta `texto` com o parser existente e persiste o lançamento.

    Levanta ValueError se o parser determinístico não conseguir extrair um
    lançamento válido do texto (nesse caso o cliente MCP deveria pedir para
    o usuário reformular, já que a camada 2 - LLM - não é invocada aqui).
    """
    lancamento = parse_mensagem(texto, aliases=aliases)
    if lancamento is None:
        raise ValueError(f"Não foi possível interpretar o lançamento a partir de: {texto!r}")

    salvar_lancamento(usuario_id, lancamento)
    return _lancamento_para_dict(lancamento)


def registrar_ferramentas_mcp(app_mcp) -> None:
    """Registra as tools MCP no servidor `app_mcp` (instância do SDK `mcp`).

    Uso esperado (quando o SDK oficial `mcp` estiver disponível):

        from mcp.server.fastmcp import FastMCP
        servidor = FastMCP("finance-app")
        registrar_ferramentas_mcp(servidor)
        servidor.run()

    As tools reais precisam de `buscar_lancamentos`/`salvar_lancamento`
    concretas vindas de app.db.repo — que ainda não existem nesse módulo
    (em edição paralela). Por isso este registrador levanta NotImplementedError
    até que essas dependências sejam injetadas via closure pelo integrador.
    """

    def _sem_dependencia(*_args, **_kwargs):
        raise NotImplementedError(
            "registrar_ferramentas_mcp requer buscar_lancamentos/salvar_lancamento "
            "de app.db.repo, injetadas pelo integrador (ver docstring)."
        )

    @app_mcp.tool()
    def mcp_consultar_gastos(usuario_id: int, mes: str) -> list[dict]:
        """Consulta os gastos de um usuário em um mês (formato 'YYYY-MM-DD' ou 'YYYY-MM')."""
        mes_data = date.fromisoformat(mes if len(mes) > 7 else f"{mes}-01")
        return consultar_gastos(usuario_id, mes_data, buscar_lancamentos=_sem_dependencia)

    @app_mcp.tool()
    def mcp_registrar_gasto(usuario_id: int, texto: str) -> dict:
        """Registra um gasto a partir de uma mensagem em texto livre."""
        return registrar_gasto(usuario_id, texto, salvar_lancamento=_sem_dependencia)
