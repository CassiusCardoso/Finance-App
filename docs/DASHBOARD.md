# Dashboard (v4)

Dashboard de referência em Streamlit, lendo direto do Supabase. É a opção
"gratuita e simples de hospedar" mencionada em ARQUITETURA.md §7 e
FERRAMENTAS.md §10. A alternativa Metabase (self-hosted via Docker) é
melhor a longo prazo, mas é infraestrutura — não implementada aqui, só
documentada abaixo.

## Rodar localmente

```bash
cd dashboard
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# edite secrets.toml com usuário, hash de senha e DATABASE_URL reais
streamlit run app.py
```

Gerar o hash da senha (nunca guarde a senha em texto puro):

```bash
python -c "import hashlib; print(hashlib.sha256('sua_senha_aqui'.encode()).hexdigest())"
```

## Deploy gratuito em share.streamlit.io

1. Suba o repositório no GitHub (pode ser o mesmo repo do bot).
2. Em https://share.streamlit.io, conecte a conta GitHub e crie um novo app
   apontando para `dashboard/app.py` como entrypoint.
3. Em "Advanced settings" → "Secrets", cole o conteúdo do seu
   `secrets.toml` local (com valores reais). O Streamlit Cloud injeta isso
   como `st.secrets` em runtime — não é preciso commitar o arquivo.
4. Defina o Python version / `requirements.txt` como `dashboard/requirements.txt`
   se o serviço pedir o caminho explícito.
5. Deploy. Cada push no branch configurado atualiza o app automaticamente.

## Conectar no Supabase com o usuário read-only

Use exclusivamente o usuário criado em
`supabase_sql/06_usuario_readonly_metabase.sql` — nunca a connection string
de admin/service role no dashboard público. A string de conexão vai em
`secrets.toml` → `[database] url`, formato:

```
postgresql://usuario_readonly:senha@host:5432/postgres
```

Pegue host/porta/nome do banco no painel do Supabase (Project Settings →
Database). Ative "Connection pooling" (porta 6543, modo transaction) se o
plano gratuito do Supabase estiver limitando conexões diretas.

Em `secrets.toml` → `[app] usuario_id`, use o **UUID** da linha em
`usuarios.id` (não o `telegram_id`) — veja
`dashboard/.streamlit/secrets.toml.example`.

## Link de acesso pelo bot (`/dashboard`)

1. O bot gera um token assinado (HMAC-SHA256) com o `usuario_id` e validade de
   **15 minutos**: `DASHBOARD_URL?token=usuario_id.expira.assinatura`.
2. O dashboard (`token_acesso.py`) só aceita token com assinatura válida, não
   expirado e do mesmo `[app] usuario_id`. Fora disso, mostra a tela de login.
3. Depois de autenticada, a sessão aberta no navegador continua válida até
   fechar ou clicar em "Sair".

Configuração (mesmo segredo nos dois lados):

| Onde | Chave |
|---|---|
| Bot (Render) | `DASHBOARD_URL` e `DASHBOARD_TOKEN_SECRET` |
| Dashboard (secrets do Streamlit) | `[auth] token_secret` |

Gere o segredo com
`python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Sem o segredo, o bot manda só a URL e o acesso é por usuário e senha.

As antigas `DASHBOARD_AUTO_LOGIN_TOKEN` e `[auth] auto_login_token` não são mais
usadas: apague as duas.

## Aviso de segurança

**Nunca deixe o dashboard publicado sem autenticação.** Mesmo usando um
usuário Postgres read-only, os dados são financeiros e pessoais. A tela de
login em `app.py`:

- Compara a senha digitada com um **hash SHA-256** guardado em
  `st.secrets`, nunca com a senha em texto puro no código-fonte.
- Não implementa rate limiting nem múltiplos usuários — é suficiente para
  uso pessoal/família, não para um serviço multiusuário.
- Se o app ficar público na URL do Streamlit Cloud, qualquer pessoa com o
  link consegue chegar na tela de login (mas não nos dados sem a senha).
  Trate a URL como semi-secreta mesmo assim.

Para mais segurança, considere restringir por IP (não disponível no free
tier do Streamlit Cloud) ou migrar para o Metabase self-hosted, que suporta
autenticação mais robusta e controle de acesso por grupo.
