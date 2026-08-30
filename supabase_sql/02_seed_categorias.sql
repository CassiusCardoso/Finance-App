-- =============================================================
-- 02_seed_categorias.sql — categorias padrão + emojis
-- Rode DEPOIS de 01_schema.sql.
--
-- >>> ATENÇÃO ACENTOS: já aconteceu de colar este SQL no editor do
-- >>> Supabase e os acentos ("ã", "ç", "ú"...) serem perdidos
-- >>> silenciosamente (ex.: "Alimentação" virou "Alimentacao"), o que
-- >>> quebra o match exato de categoria por nome. Depois de rodar este
-- >>> seed, CONFIRA com a query abaixo (compare os bytes hex de "ã"/"ç"
-- >>> etc. com o esperado em UTF-8; se vier tudo ASCII puro, os acentos
-- >>> se perderam):
-- >>>   select nome, encode(nome::bytea, 'hex') from categorias where usuario_id = '<uuid>';
-- >>> Se detectar perda de acento, use supabase_sql/07_fix_categoria_acentos.sql.
--
-- >>> SUBSTITUA <SEU_USUARIO_UUID> pelo id real da linha em `usuarios`
-- >>> (crie o usuário primeiro, ex.:
-- >>>   insert into usuarios (telegram_id, nome) values (123456789, 'Cassius')
-- >>>   returning id;
-- >>> e copie o uuid retornado para todo lugar abaixo)
-- =============================================================

insert into categorias (usuario_id, nome, emoji, tipo) values
  ('<SEU_USUARIO_UUID>', 'Alimentação',  '🍔', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Mercado',      '🛒', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Transporte',   '🚗', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Moradia',      '🏠', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Saúde',        '💊', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Lazer',        '🎮', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Assinaturas',  '📺', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Outros',       '📦', 'despesa'),
  ('<SEU_USUARIO_UUID>', 'Renda',        '💰', 'receita')
on conflict (usuario_id, nome) do nothing;

-- Nota: docs/ARQUITETURA.md fala em "Salário" como categoria de receita,
-- mas tests/test_parser.py usa "Renda" ("recebi 3000 de salario" -> categoria "Renda").
-- Mantemos "Renda" como categoria real e "salario"/"salário" como alias (ver 03_seed_aliases.sql)
-- para o parser e os testes ficarem consistentes.
