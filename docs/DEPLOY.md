# Deploy — checklist rápido

Guia detalhado de cada ferramenta: [FERRAMENTAS.md](FERRAMENTAS.md), especialmente
a [seção 3A (Render)](FERRAMENTAS.md#3a-render-recomendado-para-a-v1) e a
[seção 1.4 (registro do webhook do Telegram)](FERRAMENTAS.md#14-registrar-o-webhook).

Este arquivo não repete aquele conteúdo — é só o passo a passo do primeiro deploy
a partir deste repositório.

## Checklist do primeiro deploy

1. **Supabase pronto** — projeto criado, DDL da §5 do ARQUITETURA.md aplicado,
   `DATABASE_URL` (pooler) e `ALEMBIC_DATABASE_URL` (direta) em mãos.
2. **Segredos em mãos** — gere/colete todas as variáveis de `.env.example`
   (token do Telegram, `TELEGRAM_WEBHOOK_SECRET`, chaves do Supabase, Groq,
   Anthropic, Sentry, `JOB_TOKEN`).
3. **Push do `render.yaml`** — este repo já tem o Blueprint. No painel do Render:
   **New → Blueprint** → conecte o repositório `Finance-App` → o Render lê o
   `render.yaml` e propõe o Web Service `finance-app`.
4. **Preencher as env vars** — todas estão marcadas `sync: false` no blueprint,
   ou seja, o Render não pede valor automaticamente. Vá em
   **Environment → Add Environment Variable** e cole cada uma manualmente.
5. **Criar o serviço** e aguardar o primeiro build. O blueprint usa
   `runtime: docker` (o `Dockerfile` instala o Tesseract para ler foto de cupom).
   Um serviço antigo criado com runtime Python precisa passar para Docker (se o
   painel não permitir, recrie o serviço pelo blueprint).
6. **Confirmar o health check** — acesse `https://SEU-APP.onrender.com/health`,
   deve responder 200.
7. **Registrar o webhook do Telegram** apontando para essa URL — siga
   [FERRAMENTAS.md §1.4](FERRAMENTAS.md#14-registrar-o-webhook).
8. **Configurar os GitHub Actions**:
   - Repositório → **Settings → Secrets and variables → Actions**.
   - Adicione `APP_URL` (ex.: `https://seu-app.onrender.com`) e `JOB_TOKEN`
     (o mesmo valor colocado no Render).
   - Os workflows `keepalive.yml` e `resumo.yml` já estão no repo e passam a
     rodar automaticamente pelo cron.
9. **Testar de ponta a ponta** — mande uma mensagem para o bot no Telegram e
   confirme que o lançamento aparece no Supabase.
10. **Rollback**, se precisar: aba **Events** do Render → escolha um deploy
    anterior → *Rollback*.

## Quando migrar para Oracle Cloud

Siga [FERRAMENTAS.md §3B](FERRAMENTAS.md#3b-oracle-cloud-free-tier-always-on).
O mesmo `Dockerfile` e o `docker-compose.yml` deste repo servem para isso —
não precisa recriar nada, só `git clone` + `docker compose up -d` na VM.
