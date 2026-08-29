-- =============================================================
-- 01_schema.sql — DDL completo do Finance-App
-- Fonte: docs/ARQUITETURA.md §5 "Modelo de dados"
-- Rode no SQL Editor do Supabase, no schema `public`, uma única vez.
-- =============================================================

-- extensão necessária para gen_random_uuid()
create extension if not exists pgcrypto;

-- usuarios: quem pode usar o bot
create table if not exists usuarios (
  id            uuid primary key default gen_random_uuid(),
  telegram_id   bigint unique not null,
  nome          text not null,
  timezone      text not null default 'America/Sao_Paulo',
  ativo         boolean not null default true,
  criado_em     timestamptz not null default now()
);

-- categorias: tabela, NUNCA string livre
create table if not exists categorias (
  id          serial primary key,
  usuario_id  uuid references usuarios(id) on delete cascade,
  nome        text not null,
  emoji       text,
  tipo        text not null check (tipo in ('despesa','receita')),
  ativa       boolean not null default true,
  unique (usuario_id, nome)
);

-- categoria_aliases: "comida", "mercado", "ifood" -> Alimentação
create table if not exists categoria_aliases (
  id           serial primary key,
  categoria_id int references categorias(id) on delete cascade,
  alias        text not null,
  unique (categoria_id, alias)
);

-- lancamentos: o coração do sistema
create table if not exists lancamentos (
  id            uuid primary key default gen_random_uuid(),
  usuario_id    uuid not null references usuarios(id) on delete cascade,
  categoria_id  int  not null references categorias(id),
  valor         numeric(12,2) not null check (valor > 0),
  tipo          text not null check (tipo in ('despesa','receita')),
  descricao     text,
  data          date not null,                  -- data do gasto (tz do usuário)
  origem        text not null,                  -- 'texto' | 'audio' | 'manual'
  texto_bruto   text,                            -- o que foi dito/escrito
  confianca     text,                            -- 'parser' | 'llm'
  criado_em     timestamptz not null default now(),
  deletado_em   timestamptz                      -- soft delete p/ /desfazer
);
create index if not exists lancamentos_usuario_data_idx on lancamentos (usuario_id, data desc);

-- orcamentos: teto por categoria/mês
create table if not exists orcamentos (
  id             serial primary key,
  usuario_id     uuid not null references usuarios(id) on delete cascade,
  categoria_id   int  not null references categorias(id),
  valor_limite   numeric(12,2) not null,
  mes_referencia date not null,                  -- sempre dia 1
  unique (usuario_id, categoria_id, mes_referencia)
);

-- telegram_updates: idempotência — o Telegram reentrega updates
create table if not exists telegram_updates (
  update_id     bigint primary key,
  processado_em timestamptz not null default now()
);

-- =============================================================
-- Regras invioláveis (ARQUITETURA.md §5):
-- 1. numeric(12,2) para dinheiro. Nunca float/real/double precision.
-- 2. timestamptz sempre em UTC no banco; conversão para
--    America/Sao_Paulo acontece na aplicação, na borda.
-- 3. Soft delete (deletado_em) em lancamentos — /desfazer nunca destrói dado.
-- 4. RLS ligado em todas as tabelas (ver 04_rls.sql).
-- 5. texto_bruto guardado sempre.
-- =============================================================
