-- =============================================================
-- 04_rls.sql — Row Level Security
-- ARQUITETURA.md §5 regra 4: "RLS ligado em todas as tabelas,
-- mesmo sendo uso pessoal." Ver também FERRAMENTAS.md §2.6.
--
-- IMPORTANTE: o backend (FastAPI) conecta usando a service_role key
-- do Supabase, que IGNORA RLS por padrão. Essas policies protegem
-- contra qualquer acesso futuro via chave anon/pública (ex.: dashboard
-- do v4, PostgREST direto, etc.) — não afetam o funcionamento do bot.
-- =============================================================

alter table usuarios            enable row level security;
alter table categorias          enable row level security;
alter table categoria_aliases   enable row level security;
alter table lancamentos         enable row level security;
alter table orcamentos          enable row level security;
alter table telegram_updates    enable row level security;

-- usuarios: cada usuário só enxerga a própria linha
create policy "usuarios_select_own" on usuarios
  for select using (id = auth.uid());

create policy "usuarios_update_own" on usuarios
  for update using (id = auth.uid());

-- categorias: dono só vê/mexe nas próprias categorias
create policy "categorias_select_own" on categorias
  for select using (usuario_id = auth.uid());

create policy "categorias_insert_own" on categorias
  for insert with check (usuario_id = auth.uid());

create policy "categorias_update_own" on categorias
  for update using (usuario_id = auth.uid());

create policy "categorias_delete_own" on categorias
  for delete using (usuario_id = auth.uid());

-- categoria_aliases: acesso via join com categorias do dono
create policy "categoria_aliases_select_own" on categoria_aliases
  for select using (
    exists (
      select 1 from categorias c
      where c.id = categoria_aliases.categoria_id
        and c.usuario_id = auth.uid()
    )
  );

create policy "categoria_aliases_insert_own" on categoria_aliases
  for insert with check (
    exists (
      select 1 from categorias c
      where c.id = categoria_aliases.categoria_id
        and c.usuario_id = auth.uid()
    )
  );

-- lancamentos: dono só vê/mexe nos próprios lançamentos
create policy "lancamentos_select_own" on lancamentos
  for select using (usuario_id = auth.uid());

create policy "lancamentos_insert_own" on lancamentos
  for insert with check (usuario_id = auth.uid());

create policy "lancamentos_update_own" on lancamentos
  for update using (usuario_id = auth.uid());

-- soft delete é um UPDATE (deletado_em), então não precisa de policy de delete físico.
-- Se quiser permitir hard delete pelo dono, descomente:
-- create policy "lancamentos_delete_own" on lancamentos
--   for delete using (usuario_id = auth.uid());

-- orcamentos: dono só vê/mexe nos próprios orçamentos
create policy "orcamentos_select_own" on orcamentos
  for select using (usuario_id = auth.uid());

create policy "orcamentos_insert_own" on orcamentos
  for insert with check (usuario_id = auth.uid());

create policy "orcamentos_update_own" on orcamentos
  for update using (usuario_id = auth.uid());

create policy "orcamentos_delete_own" on orcamentos
  for delete using (usuario_id = auth.uid());

-- telegram_updates: tabela puramente interna de idempotência do backend.
-- Não é vinculada a usuario_id, então nenhuma policy para anon/authenticated
-- é criada — só a service_role (que ignora RLS) deve tocar nela.
