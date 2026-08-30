-- =============================================================
-- 07_recorrencias.sql
-- Tabela de lançamentos recorrentes (aluguel, assinaturas etc.).
-- Rode manualmente no SQL Editor do Supabase (schema public).
-- =============================================================

create table if not exists recorrencias (
    id serial primary key,
    usuario_id uuid not null references usuarios(id) on delete cascade,
    categoria text not null,
    valor numeric(12, 2) not null,
    dia_do_mes integer not null,
    descricao text,
    ativa boolean not null default true,
    criado_em timestamptz not null default now(),
    constraint ck_recorrencias_dia_do_mes check (dia_do_mes >= 1 and dia_do_mes <= 31)
);

create index if not exists ix_recorrencias_usuario_ativa on recorrencias (usuario_id, ativa);
