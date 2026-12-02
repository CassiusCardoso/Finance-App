# Finance-App — Assistente financeira pessoal no Telegram

Registre um gasto em segundos mandando **texto, áudio ou foto do cupom** para um bot no Telegram. O app entende a mensagem, pede confirmação e grava no Postgres. Resumos, gráficos, orçamentos com alerta e um dashboard mostram para onde o dinheiro está indo, sem abrir planilha.

> "gastei 50 no mercado" → lançamento registrado em menos de 3 segundos, com botão de confirmação.

## Destaques

- **Determinístico antes de IA:** um parser com regex resolve a maioria das mensagens. O LLM (Claude Haiku via tool use, saída em JSON validada com Pydantic) só entra quando o parser falha.
- **Áudio:** transcrição com Whisper (Groq) antes do parser.
- **Foto do cupom fiscal:** OCR com Tesseract extrai o texto do cupom, que segue para o parser.
- **Servidor MCP:** expõe as ferramentas `consultar_gastos` e `registrar_gasto` para que um assistente de IA consulte e registre gastos.
- **Vários lançamentos numa mensagem**, recorrências automáticas, importação de extrato CSV e exportação.
- **Orçamento por categoria** com alerta ao estourar e resumo semanal automático.
- **Dashboard Streamlit** com login, filtros e gráficos lendo o Supabase.
- **Dinheiro é sagrado:** `NUMERIC(12,2)` no banco, nunca `float`; nada é gravado sem confirmação.
- **Segurança:** whitelist de `chat_id`, idempotência por `update_id` e Row Level Security em todas as tabelas.
- **143 testes** (pytest), escritos em TDD.

## Arquitetura

```
Telegram (texto / áudio / foto)
        │  webhook
        ▼
FastAPI ── guard (whitelist) ── idempotência
   │
   ├─ áudio → Whisper (Groq) → texto
   ├─ foto  → OCR (Tesseract)
   ├─ parser regex ──falhou──► LLM fallback (Claude, tool use)
   └─ confirmação → SQLAlchemy/Alembic → Supabase (Postgres + RLS)
                                              │
                       MCP server ◄───────────┼──────────► Dashboard Streamlit
```

Detalhes e decisões em [docs/ARQUITETURA.md](docs/ARQUITETURA.md).

## Stack

Python 3.12 · FastAPI · python-telegram-bot · SQLAlchemy + Alembic · PostgreSQL (Supabase) · Pydantic · Claude (Anthropic) · Whisper (Groq) · Tesseract OCR · MCP · Streamlit · matplotlib · Sentry · Docker · Render · GitHub Actions · pytest

## Comandos do bot

`/resumo` · `/orcamento` · `/categorias` · `/editar` · `/desfazer` · `/recorrencia` · `/recorrencias` · `/removerrecorrencia` · `/exportar` · `/dashboard`

## Rodar localmente

```bash
cp .env.example .env      # preencha tokens e DATABASE_URL
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
uv run pytest
```

Deploy, variáveis de ambiente e configuração do Supabase: [docs/DEPLOY.md](docs/DEPLOY.md) e [docs/FERRAMENTAS.md](docs/FERRAMENTAS.md). Dashboard: [docs/DASHBOARD.md](docs/DASHBOARD.md).
