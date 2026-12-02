# Guia de Ferramentas — passo a passo operacional

> Como criar, configurar e gerenciar cada serviço do projeto.
> Arquitetura e decisões: [ARQUITETURA.md](ARQUITETURA.md).

**Índice**
1. [Telegram — criar e gerenciar o bot](#1-telegram)
2. [Supabase — banco de dados](#2-supabase)
3. [Hospedagem](#3-hospedagem) — [A. Render](#3a-render-recomendado-para-a-v1) · [B. Oracle Cloud](#3b-oracle-cloud-free-tier-always-on)
4. [Ambiente local — uv e Python](#4-ambiente-local--uv)
5. [Alembic — migrações](#5-alembic--migrações)
6. [Transcrição de áudio](#6-transcrição-de-áudio)
7. [LLM — Claude Haiku](#7-llm--claude-haiku-fallback)
8. [GitHub Actions — CI e cron](#8-github-actions--ci-e-cron)
9. [Sentry — monitoramento](#9-sentry--monitoramento)
10. [Metabase / Streamlit — dashboard](#10-dashboard-v4)
11. [MCP do Supabase (desenvolvimento)](#11-mcp-do-supabase)
12. [Tabela de segredos](#12-tabela-de-segredos)
13. [Checklist de setup inicial](#13-checklist-de-setup-inicial)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Telegram

### 1.1 Criar o bot
1. No Telegram, abra conversa com **@BotFather**.
2. `/newbot` → escolha um nome (exibição) e um username (precisa terminar em `bot`,
   ex.: `meu_financas_bot`).
3. Ele devolve o **token**: `123456789:AAH...`. Guarde — é `TELEGRAM_BOT_TOKEN`.
   Esse token dá controle total do bot: nunca commite.

### 1.2 Descobrir o seu `chat_id`
Mande qualquer mensagem para o seu bot e depois:
```bash
curl "https://api.telegram.org/bot<SEU_TOKEN>/getUpdates"
```
Procure `"chat":{"id":123456789`. Esse número é `TELEGRAM_ALLOWED_CHAT_IDS`.

### 1.3 Configurações úteis no BotFather
| Comando | Para quê |
|---|---|
| `/setdescription` | Texto que aparece antes do primeiro /start |
| `/setcommands` | Menu de comandos (cole a lista abaixo) |
| `/setprivacy` → Disable | Só necessário se for usar o bot em grupo |
| `/setuserpic` | Foto do bot |

Lista para o `/setcommands`:
```
resumo - Resumo de gastos do mês
desfazer - Apaga o último lançamento
categorias - Lista as categorias
orcamento - Define teto por categoria
exportar - Exporta CSV do período
```

### 1.4 Registrar o webhook
Depois de ter a URL do host (§3):
```bash
curl -X POST "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d "url=https://SEU-APP.onrender.com/webhook" \
  -d "secret_token=<UMA_STRING_ALEATORIA_LONGA>" \
  -d "drop_pending_updates=true"
```
Gere o `secret_token` com:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
No backend, rejeite qualquer request cujo header
`X-Telegram-Bot-Api-Secret-Token` não bata com ele.

### 1.5 Comandos de gerenciamento do dia a dia
```bash
# Ver estado do webhook (URL, último erro, fila pendente)
curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"

# Remover o webhook (necessário para testar com polling local)
curl "https://api.telegram.org/bot<TOKEN>/deleteWebhook"

# Testar se o token está vivo
curl "https://api.telegram.org/bot<TOKEN>/getMe"
```

> ⚠️ **Webhook e polling são mutuamente exclusivos.** Para desenvolver localmente
> com polling, remova o webhook antes; ao voltar para produção, registre de novo.
> Alternativa: crie um **segundo bot** (`meu_financas_dev_bot`) só para desenvolvimento.

### 1.6 Limites
- 30 mensagens/segundo — irrelevante para uso pessoal.
- Download de arquivo (áudio) pelo bot: até 20 MB.
- Áudio chega em formato **OGG/Opus** — o `ffmpeg` precisa estar disponível para
  converter antes da transcrição.

---

## 2. Supabase

### 2.1 Criar o projeto
1. [supabase.com](https://supabase.com) → login com GitHub.
2. **New project**. Região: **South America (São Paulo)** — menor latência.
3. Defina a senha do Postgres e **guarde-a**: ela vai na connection string.
4. Aguarde ~2 min de provisionamento.

### 2.2 Onde ficam as credenciais
**Project Settings → API**
| Chave | Uso |
|---|---|
| `Project URL` | `SUPABASE_URL` |
| `anon public` | Só para frontend com RLS. Não usada na v1. |
| `service_role` | **Backend apenas.** Ignora RLS. Tratar como senha-mestra. |

**Project Settings → Database → Connection string**
- Use a **Connection pooling** (porta `6543`, modo *Transaction*) para o backend —
  serverless/serviço que dorme abre e fecha conexões o tempo todo.
- Use a **direta** (porta `5432`) para o **Alembic**, que precisa de sessão estável.

```
# Aplicação (pooler)
DATABASE_URL=postgresql+asyncpg://postgres.<ref>:<senha>@aws-0-sa-east-1.pooler.supabase.com:6543/postgres

# Alembic (conexão direta)
ALEMBIC_DATABASE_URL=postgresql+psycopg://postgres.<ref>:<senha>@aws-0-sa-east-1.pooler.supabase.com:5432/postgres
```
> Se a senha tiver caracteres especiais (`@`, `#`, `/`), faça URL-encode.

### 2.3 Rodar SQL
**SQL Editor** no painel. Cole o DDL da §5 do ARQUITETURA.md para a criação inicial —
depois disso, **toda mudança passa a ser feita pelo Alembic**, nunca mais na mão.

### 2.4 Seed de categorias
```sql
insert into categorias (usuario_id, nome, emoji, tipo) values
  ('<seu-uuid>', 'Alimentação', '🍔', 'despesa'),
  ('<seu-uuid>', 'Mercado',     '🍒', 'despesa'),
  ('<seu-uuid>', 'Transporte',  '🚗', 'despesa'),
  ('<seu-uuid>', 'Moradia',     '🏠', 'despesa'),
  ('<seu-uuid>', 'Saúde',       '💊', 'despesa'),
  ('<seu-uuid>', 'Lazer',       '🎬', 'despesa'),
  ('<seu-uuid>', 'Assinaturas', '📺', 'despesa'),
  ('<seu-uuid>', 'Outros',      '📦', 'despesa'),
  ('<seu-uuid>', 'Salário',     '💼', 'receita');
```
E os aliases — é o que faz o parser funcionar bem:
```sql
insert into categoria_aliases (categoria_id, alias) values
  (1,'comida'),(1,'lanche'),(1,'ifood'),(1,'restaurante'),(1,'almoço'),(1,'jantar'),
  (2,'mercado'),(2,'supermercado'),(2,'feira'),(2,'compras'),
  (3,'uber'),(3,'99'),(3,'gasolina'),(3,'ônibus'),(3,'metrô'),(3,'combustível'),
  (4,'aluguel'),(4,'condomínio'),(4,'luz'),(4,'água'),(4,'internet'),
  (5,'farmácia'),(5,'remédio'),(5,'médico'),(5,'dentista'),
  (6,'cinema'),(6,'bar'),(6,'show'),(6,'viagem'),
  (7,'netflix'),(7,'spotify'),(7,'assinatura');
```

### 2.5 Backups
- Free tier: backup diário, retenção de **7 dias** (Database → Backups).
- Isso é pouco para dado financeiro. Faça um dump próprio no cron semanal:
```bash
pg_dump "$ALEMBIC_DATABASE_URL" --no-owner --clean > backup_$(date +%F).sql
```

### 2.6 RLS — Row Level Security
Ligue em **todas** as tabelas, mesmo sendo uso pessoal:
```sql
alter table lancamentos enable row level security;
alter table categorias  enable row level security;
alter table orcamentos  enable row level security;
alter table usuarios    enable row level security;
```
Com RLS ligado e nenhuma policy, a chave `anon` não lê nada — que é exatamente o
desejado enquanto não existe frontend. O backend usa `service_role`, que ignora RLS.
Ao chegar na v4 com dashboard, crie policies do tipo:
```sql
create policy "dono lê os próprios lançamentos" on lancamentos
  for select using (usuario_id = auth.uid());
```

### 2.7 Limites do free tier
| Recurso | Limite |
|---|---|
| Banco | 500 MB (dá para ~1 milhão de lançamentos) |
| Storage | 1 GB |
| Egress | 5 GB/mês |
| **Pausa por inatividade** | **projeto pausa após 7 dias sem requisição** |

> ⚠️ A pausa por inatividade é a pegadinha do Supabase free. O cron de keep-alive
> da §8 resolve os dois problemas de uma vez (Render dormindo + Supabase pausando),
> já que o `/health` toca no banco.

---

## 3. Hospedagem

### Resposta direta: **Render na v1, Oracle Cloud depois.**

**Fly.io saiu da disputa** — o free tier com 3 VMs foi encerrado para contas novas
em out/2024. Hoje é trial com crédito e depois cobrança (~US$ 2–5/mês). Se o objetivo
é custo zero, não serve.

| | Render Free | Oracle Cloud Free |
|---|---|---|
| Custo | R$ 0 | R$ 0, permanente |
| Deploy | `git push` | SSH + Docker |
| Dorme? | Sim, após 15 min | Não |
| Cold start | 30–50 s | — |
| RAM | 512 MB | até 24 GB (ARM) |
| Roda faster-whisper local? | Não | Sim, folgado |
| Tempo de setup | ~10 min | ~1 h |

---

### 3A. Render (recomendado para a v1)

**Criar o serviço**
1. [render.com](https://render.com) → login com GitHub.
2. **New → Web Service** → conecte o repositório `Finance-App`.
3. Configure:
   - **Runtime:** Python 3
   - **Build Command:** `pip install uv && uv sync --frozen`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free
   - **Region:** Oregon (a mais estável no free)
4. **Environment → Add Environment Variable** — cole todas as chaves da §12.
5. **Create Web Service**. Ao final você tem `https://seu-app.onrender.com`.
6. Registre o webhook do Telegram com essa URL (§1.4).

**Detalhes que importam**
- Render injeta a variável `$PORT`. **Use ela**, não uma porta fixa.
- Precisa existir um endpoint `GET /health` retornando 200 — é o health check e o
  alvo do keep-alive.
- Deploy automático a cada push na branch configurada.
- Logs: aba **Logs** (tempo real). **Events** mostra o histórico de deploys.
- **Filesystem é efêmero.** Nada de SQLite ou arquivos locais persistentes — tudo
  vai para o Supabase.
- Free tier: 750 h/mês por conta e build limitado. Suficiente para um serviço.

**Rollback:** aba **Events** → escolha um deploy anterior → *Rollback*.

---

### 3B. Oracle Cloud Free Tier (always-on)

Use quando o cold start incomodar ou na hora de rodar o Whisper local.

**Criar a VM**
1. [oracle.com/cloud/free](https://www.oracle.com/cloud/free) → conta (pede cartão
   para verificação, mas **Always Free não cobra**; mantenha a conta em modo Free).
2. **Compute → Instances → Create Instance**
   - Image: **Ubuntu 22.04**
   - Shape: **VM.Standard.A1.Flex** (ARM) — pegue 2 OCPU / 12 GB
   - Marque que é **Always Free eligible**
   - Baixe a chave SSH (só aparece uma vez)
3. **Networking → Security List** → libere as portas de entrada **80** e **443**.
4. Dentro da VM, o firewall do Ubuntu também bloqueia por padrão:
```bash
sudo iptables -I INPUT -p tcp --dport 80  -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

**Subir a aplicação**
```bash
ssh -i chave.key ubuntu@<IP_PUBLICO>
sudo apt update && sudo apt install -y docker.io docker-compose-v2 ffmpeg
sudo usermod -aG docker $USER && newgrp docker
git clone <seu-repo> && cd Finance-App
cp .env.example .env && nano .env      # preencha os segredos
docker compose up -d
```

**HTTPS** (o Telegram exige HTTPS válido no webhook): use **Caddy**, que resolve
Let's Encrypt sozinho. `Caddyfile`:
```
seu-dominio.com {
    reverse_proxy app:8000
}
```
Sem domínio próprio, use um gratuito do DuckDNS.

**Regra de ouro do Oracle Free:** se a instância ficar ociosa demais a Oracle pode
recuperá-la. Um serviço rodando de verdade não é afetado.

---

## 4. Ambiente local — uv

**Instalar** (Windows PowerShell):
```bash
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Iniciar o projeto**
```bash
uv init --python 3.12
uv add fastapi uvicorn[standard] python-telegram-bot sqlalchemy alembic asyncpg psycopg[binary] pydantic-settings python-dateutil matplotlib
uv add --dev pytest pytest-asyncio ruff
```

**Comandos do dia a dia**
| Comando | O que faz |
|---|---|
| `uv sync` | Instala exatamente o que está no lockfile |
| `uv add <pkg>` | Adiciona dependência e atualiza o lock |
| `uv remove <pkg>` | Remove |
| `uv run <cmd>` | Roda dentro do venv sem ativar nada |
| `uv lock --upgrade` | Atualiza versões |

**Rodar local**
```bash
uv run uvicorn app.main:app --reload
uv run pytest
uv run ruff check --fix .
```

**`ffmpeg`** (necessário para áudio) — Windows: `winget install ffmpeg`.

---

## 5. Alembic — migrações

**Configurar**
```bash
uv run alembic init -t async alembic
```
Em `alembic/env.py`, leia a URL da env var e importe o `Base` dos models — nunca
deixe a URL escrita no `alembic.ini`.

**Ciclo de trabalho**
```bash
# 1. altere app/db/models.py
# 2. gere a migração
uv run alembic revision --autogenerate -m "adiciona tabela orcamentos"
# 3. LEIA o arquivo gerado em alembic/versions/ — o autogenerate erra
# 4. aplique
uv run alembic upgrade head
```

| Comando | Uso |
|---|---|
| `alembic current` | Em qual revisão o banco está |
| `alembic history` | Histórico |
| `alembic downgrade -1` | Volta uma migração |

**Em produção:** rode `alembic upgrade head` no start do container, ou como um
job manual antes do deploy. Nunca aplique DDL na mão pelo painel do Supabase depois
que o Alembic estiver ativo — isso dessincroniza o histórico.

---

## 6. Transcrição de áudio

### Opção A — faster-whisper (local, grátis, privado)
```bash
uv add faster-whisper
```
```python
from faster_whisper import WhisperModel
model = WhisperModel("small", device="cpu", compute_type="int8")
segments, _ = model.transcribe("audio.ogg", language="pt")
texto = " ".join(s.text for s in segments)
```
- Modelo `small`: ~460 MB, bom português, ~1 s por 5 s de áudio em CPU decente.
- `base`: mais rápido, erra mais números. `medium`: melhor, mas pesado.
- **Não cabe no Render free** (512 MB de RAM). Use no Oracle ou local.

### Opção B — Groq (nuvem, free tier, muito rápido)
1. [console.groq.com](https://console.groq.com) → **API Keys → Create**.
2. Guarde como `GROQ_API_KEY`.
```python
from groq import Groq
client = Groq()
with open("audio.ogg","rb") as f:
    r = client.audio.transcriptions.create(
        file=("audio.ogg", f.read()),
        model="whisper-large-v3-turbo",
        language="pt",
    )
texto = r.text
```
- Free tier com limite diário generoso para uso pessoal.
- Latência muito baixa. **Ressalva:** o áudio sai da sua máquina.

**Recomendação:** Groq enquanto estiver no Render; faster-whisper ao migrar para
o Oracle. Mantenha as duas atrás da mesma interface em `app/core/stt.py` e troque
por env var (`STT_BACKEND=groq|local`).

---

## 7. LLM — Claude Haiku (fallback)

1. [console.anthropic.com](https://console.anthropic.com) → **API Keys**.
2. Guarde como `ANTHROPIC_API_KEY`. Coloque um **limite de gasto** na conta.
3. `uv add anthropic`

**Sempre com tool use — nunca texto livre:**
```python
TOOL = {
    "name": "registrar_lancamento",
    "description": "Extrai um lançamento financeiro da frase do usuário.",
    "input_schema": {
        "type": "object",
        "properties": {
            "valor":     {"type": "number"},
            "categoria": {"type": "string", "enum": CATEGORIAS_DO_BANCO},
            "data":      {"type": "string", "format": "date"},
            "descricao": {"type": "string"},
            "tipo":      {"type": "string", "enum": ["despesa", "receita"]},
        },
        "required": ["valor", "categoria", "tipo"],
    },
}

resp = client.messages.create(
    model="claude-haiku-4-5-20251001",
    max_tokens=512,
    tools=[TOOL],
    tool_choice={"type": "tool", "name": "registrar_lancamento"},
    messages=[{"role": "user", "content": texto}],
)
```
`tool_choice` forçado garante que a resposta venha estruturada, sempre.

**Custo esperado:** com o parser resolvendo a maioria, o LLM é chamado poucas vezes
por dia. Ordem de centavos por mês.

**Alternativa 100% gratuita:** Gemini Flash ([aistudio.google.com](https://aistudio.google.com)),
com free tier e function calling equivalente.

---

## 8. GitHub Actions — CI e cron

### 8.1 CI — `.github/workflows/ci.yml`
```yaml
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync --frozen
      - run: uv run ruff check .
      - run: uv run pytest
```

### 8.2 Keep-alive — `.github/workflows/keepalive.yml`
Resolve o Render dormindo **e** o Supabase pausando.
```yaml
name: Keep alive
on:
  schedule:
    - cron: '*/14 10-23,0-2 * * *'   # UTC ≈ 7h–23h de Brasília
  workflow_dispatch:
jobs:
  ping:
    runs-on: ubuntu-latest
    steps:
      - run: curl -fsS "${{ secrets.APP_URL }}/health"
```
> O cron do GitHub Actions atrasa alguns minutos em horários de pico — tudo bem aqui.
> O `/health` deve fazer um `SELECT 1` no banco, para o Supabase também contar
> como ativo.

### 8.3 Resumo semanal — `.github/workflows/resumo.yml`
```yaml
on:
  schedule:
    - cron: '0 23 * * 0'   # domingo 20h de Brasília
jobs:
  resumo:
    runs-on: ubuntu-latest
    steps:
      - run: |
          curl -fsS -X POST "${{ secrets.APP_URL }}/jobs/resumo-semanal" \
               -H "X-Job-Token: ${{ secrets.JOB_TOKEN }}"
```
Proteja essa rota com o `JOB_TOKEN` — senão qualquer um dispara.

**Secrets do GitHub:** repositório → *Settings → Secrets and variables → Actions*.

---

## 9. Sentry — monitoramento

1. [sentry.io](https://sentry.io) → conta free (5k eventos/mês).
2. **Create Project → Python / FastAPI** → copie o DSN.
3. `uv add sentry-sdk`
```python
import sentry_sdk
sentry_sdk.init(dsn=SENTRY_DSN, traces_sample_rate=0.1, environment=ENV)
```
4. Ative alerta por e-mail em qualquer novo tipo de erro.

Sem isso, um bug no parser faz o bot ficar mudo e você só descobre dias depois.

---

## 10. Dashboard (v4)

### Streamlit — mais simples
```bash
uv add streamlit pandas
uv run streamlit run dashboard.py
```
Deploy gratuito em [share.streamlit.io](https://share.streamlit.io).
**Proteja com senha** (`st.secrets` + tela de login) — nunca deixe público.

### Metabase — mais poderoso, zero código
```yaml
# docker-compose.yml
services:
  metabase:
    image: metabase/metabase:latest
    ports: ["3000:3000"]
    environment:
      MB_DB_TYPE: postgres
      MB_DB_CONNECTION_URI: ${DATABASE_URL}
```
Rode no Oracle. Conecte ao Supabase com um usuário Postgres **somente leitura**:
```sql
create user metabase_ro with password '...';
grant connect on database postgres to metabase_ro;
grant usage on schema public to metabase_ro;
grant select on all tables in schema public to metabase_ro;
```

---

## 11. MCP do Supabase

Para o assistente de código consultar e migrar o banco direto, durante o desenvolvimento.

1. No Supabase: **Account → Access Tokens → Generate new token**.
2. `.mcp.json` na raiz do projeto:
```json
{
  "mcpServers": {
    "supabase": {
      "command": "npx",
      "args": ["-y", "@supabase/mcp-server-supabase@latest",
               "--read-only", "--project-ref=<SEU_PROJECT_REF>"],
      "env": { "SUPABASE_ACCESS_TOKEN": "<TOKEN>" }
    }
  }
}
```
3. Adicione `.mcp.json` ao `.gitignore` (contém token) e versione um
   `.mcp.json.example` sem valores.

> Mantenha `--read-only` no dia a dia. Só remova para uma migração específica,
> e devolva depois.

---

## 12. Tabela de segredos

`.env.example` (versionado, **sem valores**):

| Variável | Onde obter | Onde vive em produção |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | @BotFather | env var do host |
| `TELEGRAM_WEBHOOK_SECRET` | `secrets.token_urlsafe(32)` | env var do host |
| `TELEGRAM_ALLOWED_CHAT_IDS` | `getUpdates` (§1.2) | env var do host |
| `DATABASE_URL` | Supabase → Database (pooler, 6543) | env var do host |
| `ALEMBIC_DATABASE_URL` | Supabase → Database (direta, 5432) | local / CI |
| `SUPABASE_URL` | Supabase → API | env var do host |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase → API | env var do host — **nunca no frontend** |
| `GROQ_API_KEY` | console.groq.com | env var do host |
| `ANTHROPIC_API_KEY` | console.anthropic.com | env var do host |
| `SENTRY_DSN` | sentry.io | env var do host |
| `JOB_TOKEN` | você gera | host + GitHub Secrets |
| `DASHBOARD_URL` | URL do app no Streamlit | env var do host |
| `DASHBOARD_TOKEN_SECRET` | `secrets.token_urlsafe(32)` | env var do host + secrets do Streamlit (`[auth] token_secret`) |
| `TZ` | `America/Sao_Paulo` | env var do host |

**Regras**
- `.env` no `.gitignore` desde o primeiro commit.
- Se vazar alguma chave: revogue **antes** de corrigir o código. Todas as acima são
  rotacionáveis pelo painel de origem.
- Nada de segredo em log. Cuidado com `print(settings)`.

---

## 13. Checklist de setup inicial

```
[ ] Bot criado no BotFather, token guardado
[ ] chat_id descoberto via getUpdates
[ ] Projeto Supabase criado (região São Paulo)
[ ] DDL inicial rodado no SQL Editor
[ ] Seed de categorias e aliases inserido
[ ] RLS habilitado em todas as tabelas
[ ] Repositório no GitHub com .gitignore (.env, .mcp.json)
[ ] uv init + dependências instaladas
[ ] Alembic inicializado e primeira revisão aplicada
[ ] App rodando local (uv run uvicorn ... --reload)
[ ] Teste local com polling (webhook removido)
[ ] Web Service criado no Render + env vars preenchidas
[ ] GET /health respondendo 200 em produção
[ ] setWebhook registrado com secret_token
[ ] getWebhookInfo sem erros e com fila zerada
[ ] Workflow de keep-alive ativo
[ ] Sentry recebendo eventos
[ ] Primeiro gasto real registrado 🎉
```

---

## 14. Troubleshooting

| Sintoma | Causa provável | Solução |
|---|---|---|
| Bot não responde | Webhook não registrado ou com erro | `getWebhookInfo` → veja `last_error_message` |
| Primeira mensagem demora ~40 s | Cold start do Render | Esperado. Ative o keep-alive (§8.2) |
| `409 Conflict` do Telegram | Webhook e polling ativos ao mesmo tempo | `deleteWebhook` antes de rodar local |
| Gasto duplicado | Timeout no webhook → Telegram reentregou | Responda 200 na hora, processe em background + tabela `telegram_updates` |
| `too many connections` no Postgres | Usando a conexão direta na app | Troque para o pooler (porta 6543) |
| Supabase "project paused" | 7 dias sem requisição | Retome no painel; garanta o keep-alive |
| Valor gravado errado | `float` em vez de `numeric` | Corrija a coluna e o tipo em Python (`Decimal`) |
| Data um dia adiantada | Timezone | Converta UTC → `America/Sao_Paulo` na borda |
| Áudio falha ao transcrever | `ffmpeg` ausente | Instale no host (`apt install ffmpeg`) |
| Deploy quebrou no Render | Lockfile desatualizado | `uv lock` e commit; confira o Build Command |
