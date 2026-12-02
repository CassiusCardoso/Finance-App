"""Handlers python-telegram-bot: /resumo, /desfazer, /categorias e botões
inline de confirmação — ARQUITETURA.md §7.
"""
from __future__ import annotations

import asyncio
import io
import logging
import tempfile
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from telegram import Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from app.bot.keyboards import CB_CANCELAR, CB_CONFIRMAR, CB_EDITAR, teclado_confirmacao
from app.core.cupom import parse_cupom, tem_valor_monetario
from app.core.llm import parse_com_llm
from app.core.multi_parser import parse_multiplos
from app.core.ocr import OcrIndisponivelError, extrair_texto_cupom
from app.core.orcamento import verificar_alertas, definir_orcamento
from app.core.parser import parse_mensagem
from app.core.schemas import Lancamento, TipoLancamento
from app.core.token_dashboard import VALIDADE_SEGUNDOS, gerar_token
from app.config import settings
from app.db.repo import (
    criar_recorrencia,
    desativar_recorrencia,
    desfazer_ultimo,
    editar_ultimo,
    listar_lancamentos,
    listar_orcamentos,
    listar_recorrencias_ativas,
    salvar_lancamento,
)
from app.reports.charts import gerar_grafico_pizza
from app.reports.exportar import gerar_csv
from app.reports.resumo import resumo_por_categoria

logger = logging.getLogger(__name__)

MSG_OCR_INDISPONIVEL = (
    "Leitura de cupom indisponível no momento. Mande o gasto por texto ou áudio."
)
MSG_CUPOM_ILEGIVEL = (
    "Não consegui ler o cupom. Tire outra foto, de frente e com boa luz, "
    "ou mande por texto, ex.: 'gastei 50 no mercado'."
)
MSG_CUPOM_SEM_LANCAMENTO = (
    "Li o cupom, mas não identifiquei o lançamento. "
    "Mande por texto, ex.: 'gastei 50 no mercado'."
)


def _monta_mensagem_confirmacao(
    lancamentos: list[Lancamento],
    texto_transcrito: str | None = None,
    cupom: bool = False,
) -> str:
    """Monta o texto de preview antes da confirmação, suportando 1 ou N
    lançamentos e prefixando a origem (transcrição de áudio ou cupom)."""

    def _linha(lancamento: Lancamento) -> str:
        tipo_label = "Despesa" if lancamento.tipo == TipoLancamento.DESPESA else "Receita"
        linha = (
            f"R$ {lancamento.valor:.2f} · {lancamento.categoria} · {tipo_label} · "
            f"{lancamento.data.strftime('%d/%m')}"
        )
        if lancamento.descricao:
            linha += f" · {lancamento.descricao}"
        return linha

    partes: list[str] = []
    if texto_transcrito:
        partes.append(f'🎙️ Transcrição: "{texto_transcrito}"')
    if cupom:
        partes.append("🧾 Cupom lido")

    if len(lancamentos) == 1:
        partes.append(f"Confirma? {_linha(lancamentos[0])}")
    else:
        partes.append(f"Confirma {len(lancamentos)} lançamentos?")
        for lancamento in lancamentos:
            partes.append(f"• {_linha(lancamento)}")

    return "\n".join(partes)


def _texto_log(texto: str, cupom: bool) -> str:
    """O texto do cupom pode conter dados pessoais (CPF): não vai para o log."""
    return "<cupom>" if cupom else texto


async def _interpretar(
    context: ContextTypes.DEFAULT_TYPE, texto: str, cupom: bool
) -> tuple[list[Lancamento], bool]:
    """Parser determinístico com fallback LLM. Retorna os lançamentos e se
    vieram do parser de múltiplos."""
    aliases = context.bot_data.get("aliases", {})

    # Cupom não passa pelo parser de frases: tem vários números e vírgulas.
    if not cupom:
        multiplos = parse_multiplos(texto, aliases)
        if multiplos is not None:
            return multiplos, True

    lancamento = (parse_cupom if cupom else parse_mensagem)(texto, aliases)
    if lancamento is None:
        lancamento = await _fallback_llm(context, texto, cupom)
    return ([lancamento] if lancamento is not None else []), False


async def _fallback_llm(
    context: ContextTypes.DEFAULT_TYPE, texto: str, cupom: bool
) -> Lancamento | None:
    llm_client = context.bot_data.get("llm_client")
    categorias = sorted(set(context.bot_data.get("aliases", {}).values()))
    if llm_client is None or not categorias:
        return None

    logger.info("parser: falhou, tentando fallback LLM | texto=%r", _texto_log(texto, cupom))
    instrucao = (
        "Texto de cupom fiscal lido por OCR. Registre uma única despesa "
        "com o valor total pago e o nome do estabelecimento como descrição. "
        f"Se não houver data no cupom, use {date.today().isoformat()}.\n\n"
        if cupom
        else ""
    )
    try:
        return await parse_com_llm(texto, categorias, llm_client, instrucao=instrucao)
    except Exception:
        logger.exception("fallback LLM: falhou")
        return None


async def _processar_texto_lancamento(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    texto: str,
    *,
    texto_transcrito: str | None = None,
    cupom: bool = False,
) -> None:
    """Núcleo compartilhado por texto, áudio transcrito e cupom lido:
    parser -> fallback LLM -> confirmação com botões."""
    lancamentos, origem_multi = await _interpretar(context, texto, cupom)

    if not lancamentos:
        logger.warning("parser: não entendeu a mensagem | texto=%r", _texto_log(texto, cupom))
        await update.effective_message.reply_text(
            MSG_CUPOM_SEM_LANCAMENTO
            if cupom
            else "Não entendi. Tente reformular, ex.: 'gastei 50 no mercado'."
        )
        return

    logger.info(
        "parser: reconheceu %d lançamento(s) (multi=%s) | %s",
        len(lancamentos),
        origem_multi,
        [
            (l.valor, l.categoria, l.tipo.value, l.data.isoformat(), l.descricao)
            for l in lancamentos
        ],
    )

    context.user_data["lancamento_pendente"] = lancamentos
    await update.effective_message.reply_text(
        _monta_mensagem_confirmacao(lancamentos, texto_transcrito, cupom),
        reply_markup=teclado_confirmacao(),
    )


async def on_texto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mensagem livre (não comando): tenta o parser, cai para o LLM, pede confirmação."""
    texto = update.message.text if update.message else None
    if not texto:
        return
    await _processar_texto_lancamento(update, context, texto)


async def on_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Mensagem de voz/áudio: baixa o arquivo, transcreve (Groq ou local) e
    segue o mesmo fluxo de texto (parser -> LLM -> confirmação)."""
    mensagem = update.message
    voz = mensagem.voice or mensagem.audio if mensagem else None
    if voz is None:
        return

    stt_backend = context.bot_data.get("stt_backend")
    stt_client = context.bot_data.get("stt_client")
    if stt_backend is None or stt_client is None:
        await mensagem.reply_text(
            "Transcrição de áudio não configurada. Tente mandar por texto."
        )
        return

    arquivo = await context.bot.get_file(voz.file_id)
    with tempfile.TemporaryDirectory() as tmp:
        caminho = str(Path(tmp) / "audio.ogg")
        await arquivo.download_to_drive(caminho)
        try:
            texto = await asyncio.to_thread(stt_backend, caminho, stt_client)
        except Exception:
            await mensagem.reply_text(
                "Não consegui transcrever o áudio. Tente de novo ou mande por texto."
            )
            return

    if not texto or not texto.strip():
        await mensagem.reply_text("Não entendi o áudio. Tente de novo ou mande por texto.")
        return

    await _processar_texto_lancamento(update, context, texto, texto_transcrito=texto)


async def on_foto(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Foto de cupom fiscal (ou imagem enviada como arquivo): baixa, roda o OCR
    e segue o mesmo fluxo de confirmação."""
    mensagem = update.message
    if mensagem is None:
        return
    # `photo` vem em vários tamanhos, do menor para o maior.
    imagem = mensagem.photo[-1] if mensagem.photo else mensagem.document
    if imagem is None:
        return

    try:
        arquivo = await context.bot.get_file(imagem.file_id)
        with tempfile.TemporaryDirectory() as tmp:
            caminho = str(Path(tmp) / "cupom")
            await arquivo.download_to_drive(caminho)
            texto = await asyncio.to_thread(extrair_texto_cupom, caminho)
    except OcrIndisponivelError:
        logger.exception("ocr: indisponível")
        await mensagem.reply_text(MSG_OCR_INDISPONIVEL)
        return
    except Exception:
        logger.exception("ocr: falhou ao ler o cupom")
        await mensagem.reply_text(MSG_CUPOM_ILEGIVEL)
        return

    # Sem nenhum valor legível, não chama o LLM (ele inventaria um).
    if not tem_valor_monetario(texto):
        await mensagem.reply_text(MSG_CUPOM_ILEGIVEL)
        return

    await _processar_texto_lancamento(update, context, texto, cupom=True)


async def cmd_resumo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/resumo — agrupa gastos do mês atual por categoria e responde em texto."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")
    lancamentos = await listar_lancamentos(session, usuario_id) if session is not None else []
    hoje = date.today()

    resultado = resumo_por_categoria(lancamentos, date(hoje.year, hoje.month, 1))
    if not resultado:
        texto = "Nenhum lançamento neste mês ainda."
    else:
        linhas = [f"{categoria}: R$ {valor:.2f}" for categoria, valor in resultado.items()]
        texto = "Resumo do mês:\n" + "\n".join(linhas)

    await update.message.reply_text(texto)

    grafico = gerar_grafico_pizza(resultado)
    if grafico is not None:
        await update.message.reply_photo(photo=io.BytesIO(grafico))


def _extrair_posicao(args: list[str]) -> tuple[int, list[str]]:
    """Extrai a posição de um comando, se o primeiro token for `#N` (N >= 1).

    Retorna (posicao, args_restantes). Sem prefixo `#`, retorna (1, args)
    inalterado — preserva 100% o comportamento anterior (edita/desfaz sempre
    o mais recente).
    """
    if args and args[0].startswith("#") and args[0][1:].isdigit():
        posicao = int(args[0][1:])
        if posicao >= 1:
            return posicao, args[1:]
    return 1, args


async def cmd_desfazer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/desfazer — soft delete do último lançamento do usuário.

    /desfazer #2 desfaz o segundo lançamento mais recente (útil quando um
    lote com múltiplos gastos foi confirmado de uma vez).
    """
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    posicao, _ = _extrair_posicao(list(context.args) if context.args else [])

    desfeito = await desfazer_ultimo(session, usuario_id, posicao)
    if desfeito is None:
        await update.message.reply_text("Nada para desfazer.")
    elif posicao == 1:
        await update.message.reply_text("Último lançamento desfeito.")
    else:
        await update.message.reply_text(f"Lançamento #{posicao} desfeito.")


async def cmd_editar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/editar <texto> — reinterpreta <texto> e substitui o último lançamento não deletado.

    /editar #2 <texto> edita o segundo lançamento mais recente (útil quando um
    lote com múltiplos gastos foi confirmado de uma vez).
    """
    session = context.bot_data.get("session")
    aliases = context.bot_data.get("aliases", {})
    usuario_id = context.bot_data.get("usuario_id")

    posicao, args_restantes = _extrair_posicao(list(context.args) if context.args else [])
    texto = " ".join(args_restantes)
    if not texto.strip():
        await update.message.reply_text(
            "Use: /editar <novo lançamento> ou /editar #2 <novo lançamento>, "
            "ex.: /editar 45 de uber"
        )
        return

    novo_lancamento = parse_mensagem(texto, aliases)
    if novo_lancamento is None:
        await update.message.reply_text(
            "Não entendi o novo lançamento. Tente reformular."
        )
        return

    editado = await editar_ultimo(session, usuario_id, novo_lancamento, posicao)
    if editado is None:
        await update.message.reply_text("Nada para editar.")
    else:
        prefixo = "Atualizado" if posicao == 1 else f"Atualizado (#{posicao})"
        await update.message.reply_text(
            f"{prefixo}: R$ {novo_lancamento.valor:.2f} · {novo_lancamento.categoria}"
        )


async def cmd_categorias(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/categorias — lista as categorias/aliases disponíveis."""
    aliases = context.bot_data.get("aliases", {})
    if not aliases:
        await update.message.reply_text("Nenhuma categoria configurada.")
        return

    categorias = sorted(set(aliases.values()))
    await update.message.reply_text("Categorias:\n" + "\n".join(f"- {c}" for c in categorias))


async def cmd_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/dashboard — manda o link do dashboard web, com autologin temporário
    se DASHBOARD_TOKEN_SECRET estiver configurado."""
    if not settings.DASHBOARD_URL:
        await update.message.reply_text(
            "Dashboard ainda não configurado (falta DASHBOARD_URL)."
        )
        return

    url = settings.DASHBOARD_URL
    aviso = ""
    usuario_id = context.bot_data.get("usuario_id")
    if settings.DASHBOARD_TOKEN_SECRET and usuario_id:
        separador = "&" if "?" in url else "?"
        url += f"{separador}token={gerar_token(usuario_id, settings.DASHBOARD_TOKEN_SECRET)}"
        aviso = f"\nO link expira em {VALIDADE_SEGUNDOS // 60} minutos."

    await update.message.reply_text(f"📊 Seu dashboard: {url}{aviso}")


async def cmd_orcamento(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/orcamento <categoria> <valor> — define o orçamento mensal de uma categoria."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "Use: /orcamento <categoria> <valor>, ex.: /orcamento Alimentação 500"
        )
        return

    *categoria_partes, valor_bruto = context.args
    categoria = " ".join(categoria_partes)

    try:
        valor_limite = Decimal(valor_bruto.replace(",", "."))
    except InvalidOperation:
        await update.message.reply_text("Valor inválido. Use um número, ex.: 500 ou 500.00")
        return

    if valor_limite <= 0:
        await update.message.reply_text("O valor do orçamento deve ser positivo.")
        return

    hoje = date.today()
    mes_referencia = date(hoje.year, hoje.month, 1)

    registro = await definir_orcamento(session, usuario_id, categoria, valor_limite, mes_referencia)
    categoria_id_salva = getattr(registro, "categoria_id", None)
    logger.info(
        "/orcamento: categoria=%r valor_limite=%s mes_referencia=%s usuario_id=%s "
        "categoria_id_salva=%s",
        categoria,
        valor_limite,
        mes_referencia,
        usuario_id,
        categoria_id_salva,
    )
    await update.message.reply_text(
        f"Orçamento definido: {categoria} · R$ {valor_limite:.2f}/mês"
    )


async def cmd_recorrencia(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/recorrencia <categoria> <valor> <dia_do_mes> [descrição] — cadastra um
    lançamento recorrente mensal (aluguel, assinatura etc.)."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    if not context.args or len(context.args) < 3:
        await update.message.reply_text(
            "Use: /recorrencia <categoria> <valor> <dia_do_mes> [descrição], "
            "ex.: /recorrencia Moradia 1200 5 aluguel apê"
        )
        return

    categoria, valor_bruto, dia_bruto, *descricao_partes = context.args
    descricao = " ".join(descricao_partes) if descricao_partes else None

    try:
        valor = Decimal(valor_bruto.replace(",", "."))
    except InvalidOperation:
        await update.message.reply_text("Valor inválido. Use um número, ex.: 1200 ou 1200.00")
        return

    if valor <= 0:
        await update.message.reply_text("O valor da recorrência deve ser positivo.")
        return

    try:
        dia_do_mes = int(dia_bruto)
    except ValueError:
        await update.message.reply_text("Dia do mês inválido. Use um número entre 1 e 31.")
        return

    if not 1 <= dia_do_mes <= 31:
        await update.message.reply_text("Dia do mês deve estar entre 1 e 31.")
        return

    await criar_recorrencia(session, usuario_id, categoria, valor, dia_do_mes, descricao)
    logger.info(
        "/recorrencia: categoria=%r valor=%s dia_do_mes=%s usuario_id=%s",
        categoria,
        valor,
        dia_do_mes,
        usuario_id,
    )
    await update.message.reply_text(
        f"Recorrência cadastrada: {categoria} · R$ {valor:.2f} · todo dia {dia_do_mes}"
    )


async def cmd_recorrencias(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/recorrencias — lista as recorrências ativas do usuário."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    recorrencias = await listar_recorrencias_ativas(session, usuario_id) if session is not None else []
    if not recorrencias:
        await update.message.reply_text("Nenhuma recorrência cadastrada.")
        return

    linhas = [
        f"{rec.categoria}: R$ {rec.valor:.2f} · todo dia {rec.dia_do_mes}" for rec in recorrencias
    ]
    await update.message.reply_text("Recorrências ativas:\n" + "\n".join(linhas))


async def cmd_removerrecorrencia(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/removerrecorrencia <categoria> — desativa (soft) a recorrência da categoria."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")

    categoria = " ".join(context.args) if context.args else ""
    if not categoria.strip():
        await update.message.reply_text(
            "Use: /removerrecorrencia <categoria>, ex.: /removerrecorrencia Moradia"
        )
        return

    removida = await desativar_recorrencia(session, usuario_id, categoria)
    if removida:
        await update.message.reply_text(f"Recorrência de {categoria} removida.")
    else:
        await update.message.reply_text(f"Nenhuma recorrência ativa encontrada para {categoria}.")


async def cmd_exportar(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/exportar — gera um CSV do mês atual (por padrão) e envia como documento."""
    session = context.bot_data.get("session")
    usuario_id = context.bot_data.get("usuario_id")
    lancamentos = await listar_lancamentos(session, usuario_id) if session is not None else []
    hoje = date.today()

    do_mes = [
        lanc
        for lanc in lancamentos
        if lanc.get("deletado_em") is None
        and lanc["data"].year == hoje.year
        and lanc["data"].month == hoje.month
    ]

    csv_texto = gerar_csv(do_mes)
    arquivo = io.BytesIO(csv_texto.encode("utf-8"))
    arquivo.name = f"lancamentos_{hoje.year}-{hoje.month:02d}.csv"

    await update.message.reply_document(document=arquivo, filename=arquivo.name)


async def on_callback_confirmacao(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Trata os botões [✅ Confirmar] [✏️ Editar] [❌ Cancelar] do preview.

    `lancamento_pendente` é removido (pop) logo de cara para que um segundo
    clique no mesmo botão (double-tap, ou reenvio do callback pelo Telegram)
    seja tratado como no-op em vez de tentar salvar/editar de novo.
    """
    query = update.callback_query
    await query.answer()

    lancamentos = context.user_data.pop("lancamento_pendente", None)

    if query.data == CB_CONFIRMAR:
        if lancamentos:
            session = context.bot_data.get("session")
            usuario_id = context.bot_data.get("usuario_id")
            if session is not None:
                for lancamento in lancamentos:
                    registro = await salvar_lancamento(session, usuario_id, lancamento)
                    logger.info(
                        "salvou lançamento: categoria=%r valor=%s tipo=%s categoria_id=%s",
                        lancamento.categoria,
                        lancamento.valor,
                        lancamento.tipo.value,
                        getattr(registro, "categoria_id", None),
                    )

            if len(lancamentos) == 1:
                texto = "Registrado."
            else:
                texto = f"Registrado ({len(lancamentos)} lançamentos)."

            if session is not None:
                hoje = date.today()
                mes_referencia = date(hoje.year, hoje.month, 1)
                todos_lancamentos = await listar_lancamentos(session, usuario_id)
                despesas_do_mes = [
                    lanc
                    for lanc in todos_lancamentos
                    if lanc.get("tipo") in (TipoLancamento.DESPESA, TipoLancamento.DESPESA.value)
                ]
                gastos_por_categoria = resumo_por_categoria(despesas_do_mes, mes_referencia)
                orcamentos = await listar_orcamentos(session, usuario_id, mes_referencia)
                alertas = verificar_alertas(gastos_por_categoria, orcamentos)
                logger.info(
                    "alerta orcamento: usuario_id=%s mes_referencia=%s "
                    "gastos_por_categoria=%s orcamentos=%s alertas=%s",
                    usuario_id,
                    mes_referencia,
                    gastos_por_categoria,
                    orcamentos,
                    alertas,
                )
                for alerta in alertas:
                    emoji = "🚨" if alerta["nivel"] == "estourado" else "⚠️"
                    texto += (
                        f"\n{emoji} {alerta['categoria']}: {alerta['percentual']:.0f}% "
                        "do orçamento"
                    )
        else:
            texto = "Esse lançamento já foi processado."
    elif query.data == CB_EDITAR:
        texto = "Ok, envie o lançamento corrigido."
    elif query.data == CB_CANCELAR:
        texto = "Cancelado."
    else:
        return

    try:
        await query.edit_message_text(texto)
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


__all__ = [
    "cmd_resumo",
    "cmd_desfazer",
    "cmd_editar",
    "cmd_categorias",
    "cmd_dashboard",
    "cmd_orcamento",
    "cmd_recorrencia",
    "cmd_recorrencias",
    "cmd_removerrecorrencia",
    "cmd_exportar",
    "on_callback_confirmacao",
    "on_texto",
    "on_audio",
    "on_foto",
    "teclado_confirmacao",
]
