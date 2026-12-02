# Arquitetura — Assistente Financeira Pessoal

> Documento vivo. Atualize sempre que uma decisão mudar.
> Companheiro: [FERRAMENTAS.md](FERRAMENTAS.md) — passo a passo operacional de cada serviço.

---

## 1. Objetivo

Registrar gastos pessoais em segundos, por texto ou áudio no Telegram, e conseguir
enxergar para onde o dinheiro está indo sem abrir planilha.

**Critério de sucesso da v1:** mandar "gastei 50 no mercado" e ver o gasto registrado
em menos de 3 segundos, com confirmação. Se isso não for mais rápido que abrir uma
planilha, o projeto falhou.

### Não-objetivos (explícitos)
- Não é multiusuário/SaaS. É de uso pessoal (você + no máximo família).
- Não faz open banking / integração bancária automática na v1.
- Não dá conselho de investimento. Só registra e mostra.

---

## 2. Princípios de design

| Princípio | Consequência prática |
|---|---|
| **Custo zero** | Só ferramentas com free tier real e permanente. |
| **Determinístico antes de IA** | Regex resolve ~70% dos casos. LLM é fallback, não caminho principal. |
| **Nunca gravar sem confirmar** | Todo lançamento passa por botão de confirmação. |
| **Dinheiro é sagrado** | `NUMERIC(12,2)`, nunca `float`. Nunca parsear texto livre de LLM para valor. |
| **Entregar valor a cada semana** | v1 útil sozinha. Dashboard é v4, não v1. |

---

## 3. Visão geral da arquitetura

```
                    ┌──────────────────┐
                    │       VOCÊ       │
                    │  (Telegram app)  │
                    └────────┬─────────┘
                             │ texto ou áudio
                             ▼
              ┌──────────────────────────────┐
              │      TELEGRAM BOT API        │
              │   (webhook → seu backend)    │
              └──────────────┬───────────────┘
                             │ HTTPS POST /webhook
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │            BACKEND — FastAPI (Python 3.12)             │
  │                                                        │
  │  1. Guard: chat_id na whitelist?      → senão 200 e sai │
  │  2. Idempotência: update_id já visto? → senão 200 e sai │
  │  3. É áudio? → STT (faster-whisper/Groq) → texto        │
  │  4. PARSER determinístico (regex)                       │
  │       └─ falhou? → LLM fallback (tool use, JSON)        │
  │  5. Monta Lancamento (Pydantic) → pede confirmação      │
  │  6. Confirmado → grava no Postgres                      │
  │  7. Comandos: /resumo /desfazer /categorias /orcamento  │
  └───────────────┬────────────────────────────────────────┘
                  │ SQLAlchemy + Alembic
                  ▼
  ┌────────────────────────────────────────────────────────┐
  │            SUPABASE (PostgreSQL gerenciado)            │
  │   usuarios · categorias · lancamentos · orcamentos     │
  │   telegram_updates (idempotência)                      │
  │   Row Level Security ativado em todas as tabelas       │
  └───────────────┬────────────────────────────────────────┘
                  │
                  ▼
  ┌────────────────────────────────────────────────────────┐
  │  APRESENTAÇÃO (evolui por versão)                      │
  │  v1: texto no chat                                     │
  │  v2: gráfico PNG (matplotlib) enviado no chat          │
  │  v3: alertas e resumo semanal automático               │
  │  v4: Metabase / Streamlit lendo o Supabase             │
  │  v5: React + Vercel (só se realmente fizer falta)      │
  └────────────────────────────────────────────────────────┘
```

### Por que webhook e não polling

Polling exige um processo rodando 24/7 — o que os free tiers não dão de graça.
Com **webhook**, o Telegram faz um `POST` na sua URL; o Render acorda o serviço,
processa e volta a dormir. Custo: um cold start de ~30–50 s na primeira mensagem
depois de um período parado. É o preço do "grátis de verdade". A seção 9 explica
como mitigar e quando migrar.

---

## 4. Stack — decisões e justificativas

| Camada | Escolha | Por que essa e não outra |
|---|---|---|
| Interface | **Telegram Bot API** | Grátis, sem aprovação, áudio nativo. WhatsApp Cloud API exige Meta Business e tem janela de 24 h. |
| Bot lib | **python-telegram-bot v21** (async) | ~27k ⭐, padrão de fato, `ConversationHandler` e botões inline prontos. |
| API | **FastAPI + Pydantic v2** | Validação do schema de lançamento sai de graça; async nativo casa com o bot. |
| Transcrição | **faster-whisper** (local) · **Groq whisper-large-v3-turbo** (nuvem) | Ambos gratuitos. Local = privacidade total; Groq = latência baixíssima e não pesa no host. |
| LLM (fallback) | **Claude Haiku 4.5** via *tool use* | Saída JSON garantida por schema. Alternativa grátis: Gemini Flash. |
| Banco | **Supabase** (Postgres + RLS) | Free tier real, auth e API REST inclusas, backup automático. |
| ORM | **SQLAlchemy 2.0** + **Alembic** | O schema *vai* mudar; migração versionada não é opcional. |
| Deps | **uv** (Astral) | Substitui pip/venv/poetry; muito mais rápido, lockfile determinístico. |
| Host | **Render** (free, webhook) → **Oracle Cloud Free Tier** (always-on) | Ver seção 9. |
| Agendamento | **GitHub Actions** (cron) na v1 → APScheduler quando houver always-on | Free tier do Render não roda cron confiável. |
| Dashboard | **Metabase** ou **Streamlit** | Dashboard em ~50 linhas em vez de um projeto React inteiro. |
| Observabilidade | **Sentry** (free) + `structlog` | Bot que falha em silêncio é pior que bot que não existe. |

### Sobre Fly.io
O plano gratuito com 3 VMs foi **encerrado para contas novas** (out/2024) — hoje
entra-se por trial com crédito e depois é pago (~US$ 2–5/mês). Continua ótimo
tecnicamente, mas não atende à restrição "grátis". Fora da v1.

### Sobre MCP
MCP **não faz parte da arquitetura de runtime**. Ele entra em dois pontos:
- **Durante o desenvolvimento**: o MCP oficial do Supabase permite ao assistente
  criar tabelas e rodar queries direto, sem copiar/colar SQL.
- **Como bônus (v5)**: expor o seu backend como servidor MCP (`registrar_gasto`,
  `consultar_gastos`) para conversar com as finanças pelo Claude Desktop.

---

## 5. Modelo de dados

```sql
-- usuarios: quem pode usar o bot
create table usuarios (
  id            uuid primary key default gen_random_uuid(),
  telegram_id   bigint unique not null,
  nome          text not null,
  timezone      text not null default 'America/Sao_Paulo',
  ativo         boolean not null default true,
  criado_em     timestamptz not null default now()
);

-- categorias: tabela, NUNCA string livre
create table categorias (
  id          serial primary key,
  usuario_id  uuid references usuarios(id) on delete cascade,
  nome        text not null,
  emoji       text,
  tipo        text not null check (tipo in ('despesa','receita')),
  ativa       boolean not null default true,
  unique (usuario_id, nome)
);

-- aliases: "comida", "mercado", "ifood" -> Alimentação
create table categoria_aliases (
  id           serial primary key,
  categoria_id int references categorias(id) on delete cascade,
  alias        text not null,
  unique (categoria_id, alias)
);

-- lancamentos: o coração do sistema
create table lancamentos (
  id            uuid primary key default gen_random_uuid(),
  usuario_id    uuid not null references usuarios(id) on delete cascade,
  categoria_id  int  not null references categorias(id),
  valor         numeric(12,2) not null check (valor > 0),
  tipo          text not null check (tipo in ('despesa','receita')),
  descricao     text,
  data          date not null,                  -- data do gasto (tz do usuário)
  origem        text not null,                  -- 'texto' | 'audio' | 'manual'
  texto_bruto   text,                           -- o que foi dito/escrito
  confianca     text,                           -- 'parser' | 'llm'
  criado_em     timestamptz not null default now(),
  deletado_em   timestamptz                     -- soft delete p/ /desfazer
);
create index on lancamentos (usuario_id, data desc);

-- orcamentos: teto por categoria/mês
create table orcamentos (
  id             serial primary key,
  usuario_id     uuid not null references usuarios(id) on delete cascade,
  categoria_id   int  not null references categorias(id),
  valor_limite   numeric(12,2) not null,
  mes_referencia date not null,                 -- sempre dia 1
  unique (usuario_id, categoria_id, mes_referencia)
);

-- idempotência: o Telegram reentrega updates
create table telegram_updates (
  update_id     bigint primary key,
  processado_em timestamptz not null default now()
);
```

### Regras invioláveis
1. **`numeric(12,2)`** para dinheiro. Nunca `float`/`real`/`double precision`.
2. **`timestamptz` sempre em UTC** no banco; conversão para `America/Sao_Paulo`
   acontece na aplicação, na borda.
3. **Soft delete** (`deletado_em`) em `lancamentos` — `/desfazer` nunca destrói dado.
4. **RLS ligado** em todas as tabelas, mesmo sendo uso pessoal. Ver FERRAMENTAS.md §2.6.
5. `texto_bruto` guardado sempre — é o que permite depurar transcrição ruim depois.

---

## 6. Pipeline de entrada (o núcleo do sistema)

```
mensagem
   │
   ├─ áudio? ──► STT ──► texto
   ├─ foto?  ──► OCR (Tesseract) ──► parser de cupom (total + categoria),
   │             no lugar da camada 1; se falhar, camada 2. Sem nenhum valor
   │             legível, o bot pede outra foto e não chama o LLM.
   │
   ▼
┌───────────────────────────────────────────────────┐
│ CAMADA 1 — PARSER DETERMINÍSTICO (~70% dos casos) │
│  regex de valor: 50 | 50,00 | R$50 | 1.250,30     │
│  regex de data:  hoje | ontem | dia 12 | 12/08    │
│  categoria: match em categoria_aliases            │
│  → confianca = 'parser'                           │
└───────────────┬───────────────────────────────────┘
                │ falhou (sem valor OU sem categoria)
                ▼
┌───────────────────────────────────────────────────┐
│ CAMADA 2 — LLM FALLBACK                           │
│  Claude Haiku 4.5, tool use com JSON Schema:      │
│    { valor: number, categoria: enum[...],         │
│      data: string(date), descricao: string,       │
│      tipo: 'despesa' | 'receita' }                │
│  categoria é ENUM das categorias reais do banco   │
│  → confianca = 'llm'                              │
└───────────────┬───────────────────────────────────┘
                │
                ▼
┌───────────────────────────────────────────────────┐
│ VALIDAÇÃO PYDANTIC + CONFIRMAÇÃO NO CHAT          │
│  R$ 50,00 · 🍔 Alimentação · 29/08                │
│  [✅ Confirmar]  [✏️ Editar]  [❌ Cancelar]          │
└───────────────┬───────────────────────────────────┘
                │ ✅
                ▼
            INSERT em lancamentos
```

**Por que o parser vem primeiro:** custa 0 ms e R$ 0,00, nunca alucina um valor,
e cobre a esmagadora maioria das frases reais ("gastei 50 no mercado").
O LLM só existe para o que o regex não pega ("paguei a parcela do dentista e ainda
comprei um lanche depois").

**Por que tool use e não texto livre:** um LLM devolvendo texto para você parsear
com regex é o pior dos dois mundos. Com JSON Schema, a estrutura é garantida pelo
próprio modelo.

**Por que confirmação humana sempre:** transcrição de áudio confunde "cento e
cinquenta" com "cento e cinco". Um toque em ✅ custa menos que uma auditoria depois.

---

## 7. Roadmap por versão

### v1 — "Já é útil" (Semana 1)

**Escopo**
- Bot no Telegram, webhook no Render
- Whitelist de `chat_id` (só você)
- Entrada por **texto**
- Parser determinístico (sem LLM ainda)
- Botões de confirmação
- `/resumo` — mês atual, por categoria, em texto
- `/desfazer` — soft delete do último lançamento
- Tabelas + Alembic + seed de categorias

**Fluxo**
```
Você: gastei 50 no mercado
Bot:  Confirma?  R$ 50,00 · 🍒 Mercado · 29/08
      [✅] [✏️] [❌]
Você: [✅]
Bot:  Registrado. Mercado no mês: R$ 480,00

Você: /resumo
Bot:  📊 Agosto/2026 — total R$ 1.230,00
      🍔 Alimentação  R$ 450  (37%)
      🚗 Transporte   R$ 200  (16%)
      🏠 Moradia      R$ 580  (47%)
```

**Pronto quando:** você usa por 3 dias seguidos sem abrir o código.

---

### v2 — "Áudio e inteligência" (Semana 2)

**Adiciona**
- Transcrição de áudio (faster-whisper local, ou Groq se o host apertar)
- LLM fallback com tool use quando o parser falha
- `/editar` no último lançamento
- Múltiplos gastos numa frase ("50 no mercado e 30 de uber")
- Sentry para erros
- Testes do parser (pytest, tabela de ~30 frases reais suas)

**Fluxo**
```
Você: [áudio 4s] "gastei cinquenta reais no mercado e trinta de uber"
Bot:  🎙️ Entendi 2 lançamentos:
      1. R$ 50,00 · 🍒 Mercado
      2. R$ 30,00 · 🚗 Transporte
      [✅ Confirmar tudo] [✏️ Editar] [❌ Cancelar]
```

---

### v3 — "Enxergar e controlar" (Semana 3)

**Adiciona**
- Gráfico PNG (matplotlib) enviado no chat: pizza por categoria + linha do mês
- `/orcamento Alimentação 600` — teto por categoria
- Alerta automático ao ultrapassar 80% e 100% do teto
- Resumo semanal automático (domingo 20h) via cron do GitHub Actions
- `/exportar` — CSV do período enviado no chat

**Fluxo**
```
[domingo 20h, automático]
Bot: 📅 Semana de 24–30/08
     Total: R$ 420,00 (−12% vs. semana passada)
     ⚠️ Alimentação em 87% do orçamento (R$ 520 / R$ 600)
     [grafico.png]
```

---

### v4 — "Dashboard" (só se fizer falta)

**Adiciona**
- **Metabase** (Docker) ou **Streamlit** apontando para o Supabase
- Auth: Supabase Auth + RLS por `usuario_id`. **Link público sem auth está proibido** —
  é vazamento de dado financeiro.
- Filtros por período/categoria, comparativo mês a mês

Só migre para React + Vercel se o Metabase/Streamlit provar ser limitante.
Na prática, quase nunca prova.

---

### v5 — Extras opcionais
- Servidor MCP do próprio backend → conversar com as finanças no Claude Desktop
- Foto de cupom fiscal → OCR (Tesseract) ou modelo com visão
- Recorrências (aluguel, assinaturas) lançadas automaticamente
- Importação de extrato CSV do banco

---

### Acesso ao dashboard pelo bot
`/dashboard` manda um link com token assinado (HMAC com `DASHBOARD_TOKEN_SECRET`),
contendo o `usuario_id` e expirando em 15 minutos. Geração em
`app/core/token_dashboard.py`, validação em `dashboard/token_acesso.py`.
Detalhes em [DASHBOARD.md](DASHBOARD.md).

---

## 8. Estrutura de pastas

```
Finance-App/
├── docs/
│   ├── ARQUITETURA.md          ← este arquivo
│   └── FERRAMENTAS.md          ← passo a passo operacional
├── app/
│   ├── main.py                 # FastAPI: /webhook e /health
│   ├── config.py               # Settings via pydantic-settings
│   ├── bot/
│   │   ├── handlers.py         # comandos e mensagens
│   │   ├── keyboards.py        # botões inline
│   │   └── guards.py           # whitelist + idempotência
│   ├── core/
│   │   ├── parser.py           # camada 1 — regex
│   │   ├── llm.py              # camada 2 — tool use
│   │   ├── stt.py              # transcrição
│   │   └── schemas.py          # Pydantic (Lancamento, etc.)
│   ├── db/
│   │   ├── models.py           # SQLAlchemy
│   │   ├── session.py
│   │   └── repo.py             # queries (nada de SQL espalhado)
│   └── reports/
│       ├── resumo.py
│       └── charts.py           # matplotlib → PNG
├── alembic/
│   └── versions/
├── tests/
│   └── test_parser.py          # tabela de frases reais
├── .github/workflows/
│   ├── ci.yml                  # lint + testes
│   └── cron.yml                # resumo semanal + keep-alive
├── .env.example
├── pyproject.toml              # uv
└── README.md
```

---

## 9. Hospedagem — a decisão

**Recomendação: Render (free) na v1 → Oracle Cloud Free Tier a partir da v2/v3.**

| Opção | Custo real | Always-on | Esforço | Veredito |
|---|---|---|---|---|
| **Render Free** | R$ 0 | ❌ dorme após 15 min | ⭐ trivial (git push) | **Comece aqui.** O webhook acorda o serviço. |
| **Oracle Cloud Free** | R$ 0 permanente | ✅ sim | ⭐⭐⭐ VM + Docker + proxy | **Destino final.** Até 4 vCPU ARM e 24 GB RAM, de graça, sem prazo. |
| Fly.io | ~US$ 2–5/mês | ✅ | ⭐⭐ | Deixou de ter free tier para contas novas. Fora. |
| Railway | US$ 5 de crédito, depois pago | ✅ | ⭐⭐ | Ótimo, mas não é grátis. |

**Por que não começar direto no Oracle:** você gastaria o primeiro dia configurando
servidor em vez de escrevendo o parser. O Render coloca a v1 no ar em 10 minutos.

**A limitação do Render, em números:** o serviço dorme após 15 min sem requisição.
A próxima mensagem no Telegram acorda — mas com **30–50 s de espera**. Mitigações:
1. Cron do GitHub Actions dando `GET /health` a cada ~14 min **apenas em horário de
   uso** (ex. 7h–23h) — mantém acordado sem estourar as 750 h/mês do free tier.
2. Responder ao webhook **imediatamente com 200** e processar em `BackgroundTasks`,
   para o Telegram nunca dar timeout e reentregar o mesmo update.

**Gatilho de migração para o Oracle:** quando o cold start te irritar, ou quando
quiser rodar o faster-whisper local — que precisa de RAM que o free do Render não
tem. O passo a passo está em FERRAMENTAS.md §3B.

---

## 10. Segurança

| Risco | Mitigação |
|---|---|
| Bot é público por padrão | **Whitelist de `chat_id`** via env var. Qualquer outro chat: ignora e responde 200. |
| Webhook chamado por terceiros | `secret_token` no `setWebhook`; validar o header `X-Telegram-Bot-Api-Secret-Token` a cada request. |
| Vazamento de dados financeiros | RLS no Supabase; **nunca** dashboard com link público sem auth. |
| Segredos no Git | `.env` no `.gitignore`; segredos só em env vars do host. `.env.example` sem valores. |
| Update duplicado → gasto duplicado | Tabela `telegram_updates` com `update_id` como PK. |
| Áudio enviado a terceiros | Preferir faster-whisper local. Ao usar Groq/OpenAI, saiba que o áudio sai da sua máquina. |
| `SERVICE_ROLE_KEY` do Supabase | Só no backend, nunca no frontend. Ela ignora RLS. |

---

## 11. Riscos e armadilhas conhecidas

1. **Escopo do dashboard.** É o buraco onde esse tipo de projeto morre: 80% do
   esforço, 5% do uso. Segure até a v4.
2. **Timezone.** Áudio enviado 23h50 lançado no dia seguinte. Fixe a tz do usuário
   e converta na borda.
3. **Categorias virando lixo.** "Alimentação", "alimentacao" e "comida" como três
   linhas distintas. Por isso `categorias` + `categoria_aliases` são tabelas.
4. **Confiar no LLM para o valor.** O parser pega primeiro; o LLM sempre passa por
   confirmação humana.
5. **Cold start.** Ver §9.
6. **Não testar o parser.** `tests/test_parser.py` com 30 frases reais suas é o
   teste mais valioso do projeto. Escreva junto com o parser, não depois.
7. **Migrar sem Alembic.** Você vai mudar o schema na semana 2. Sem migração
   versionada, isso vira `DROP TABLE` e perda de dados.

---

## 12. Definição de pronto (por versão)

- [ ] **v1** — 3 dias de uso real sem tocar no código
- [ ] **v2** — 10 áudios seguidos interpretados corretamente
- [ ] **v3** — um alerta de orçamento disparou sozinho e foi útil
- [ ] **v4** — você abriu o dashboard por vontade própria, duas semanas seguidas
