-- =============================================================
-- 05_indices.sql — índices de performance adicionais
-- (além do índice lancamentos(usuario_id, data desc) já criado
-- em 01_schema.sql)
-- =============================================================

-- lancamentos: consultas de /resumo excluem soft-deleted; índice parcial ajuda
create index if not exists lancamentos_usuario_data_ativos_idx
  on lancamentos (usuario_id, data desc)
  where deletado_em is null;

-- lancamentos: busca por categoria dentro de um usuário (ex.: total por categoria)
create index if not exists lancamentos_usuario_categoria_idx
  on lancamentos (usuario_id, categoria_id);

-- categorias: lookup por usuario_id (join constante em quase toda query)
create index if not exists categorias_usuario_idx
  on categorias (usuario_id)
  where ativa = true;

-- categoria_aliases: o parser faz lookup por alias com muita frequência
create index if not exists categoria_aliases_alias_idx
  on categoria_aliases (alias);

-- orcamentos: lookup por usuario + mes_referencia (alertas de 80%/100%)
create index if not exists orcamentos_usuario_mes_idx
  on orcamentos (usuario_id, mes_referencia);

-- usuarios: lookup pelo webhook do Telegram é sempre por telegram_id
-- (já coberto pelo unique constraint, que cria índice automaticamente —
-- nenhuma ação extra necessária, listado aqui só para documentação)
