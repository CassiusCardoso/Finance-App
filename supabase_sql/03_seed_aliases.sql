-- =============================================================
-- 03_seed_aliases.sql — aliases de categoria
-- Rode DEPOIS de 02_seed_categorias.sql (mesmo usuario_id).
--
-- >>> ATENÇÃO ACENTOS: assim como em 02_seed_categorias.sql, colar
-- >>> este SQL no editor do Supabase já perdeu acentos silenciosamente
-- >>> (ex.: "farmácia" virou "farmacia"). Depois de rodar este seed,
-- >>> CONFIRA com a query abaixo:
-- >>>   select alias, encode(alias::bytea, 'hex') from categoria_aliases ca
-- >>>     join categorias c on c.id = ca.categoria_id where c.usuario_id = '<uuid>';
-- >>> Se algum alias acentuado (ex.: 'ônibus', 'farmácia', 'água')
-- >>> não aparecer, veja supabase_sql/07_fix_categoria_acentos.sql.
--
-- Cobre todos os aliases exercitados em tests/test_parser.py
-- (mercado, uber, ifood, farmacia, netflix, spotify, etc.) para que
-- o parser determinístico reconheça exatamente as mesmas frases dos testes.
-- =============================================================

-- Alimentação
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('mercado'),
  ('supermercado'),
  ('ifood'),
  ('lanche'),
  ('padaria'),
  ('restaurante'),
  ('comida'),
  ('almoco'),
  ('almoço'),
  ('janta'),
  ('jantar')
) as a(alias) on true
where c.nome = 'Alimentação' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Transporte
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('uber'),
  ('99'),
  ('gasolina'),
  ('onibus'),
  ('ônibus'),
  ('metro'),
  ('metrô'),
  ('taxi'),
  ('táxi'),
  ('combustivel'),
  ('combustível')
) as a(alias) on true
where c.nome = 'Transporte' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Moradia
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('aluguel'),
  ('luz'),
  ('agua'),
  ('água'),
  ('internet'),
  ('condominio'),
  ('condomínio'),
  ('gas'),
  ('gás')
) as a(alias) on true
where c.nome = 'Moradia' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Saúde
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('farmacia'),
  ('farmácia'),
  ('remedio'),
  ('remédio'),
  ('medico'),
  ('médico'),
  ('dentista'),
  ('plano de saude'),
  ('plano de saúde')
) as a(alias) on true
where c.nome = 'Saúde' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Assinaturas
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('netflix'),
  ('spotify'),
  ('amazon prime'),
  ('disney'),
  ('disney+'),
  ('youtube premium'),
  ('assinatura')
) as a(alias) on true
where c.nome = 'Assinaturas' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Lazer
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('cinema'),
  ('bar'),
  ('role'),
  ('rolê'),
  ('show'),
  ('viagem')
) as a(alias) on true
where c.nome = 'Lazer' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Renda (receita)
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('salario'),
  ('salário'),
  ('renda'),
  ('freela'),
  ('freelance'),
  ('pagamento')
) as a(alias) on true
where c.nome = 'Renda' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- Outros
insert into categoria_aliases (categoria_id, alias)
select c.id, a.alias
from categorias c
join (values
  ('outros'),
  ('diversos')
) as a(alias) on true
where c.nome = 'Outros' and c.usuario_id = '<SEU_USUARIO_UUID>'
on conflict (categoria_id, alias) do nothing;

-- =============================================================
-- Checklist de cobertura vs. tests/test_parser.py (CASOS_VALIDOS):
-- mercado, supermercado, uber, ifood, farmacia/farmácia, netflix,
-- spotify, gasolina, onibus, lanche, padaria, restaurante,
-- remedio, aluguel, luz, agua, internet, salario, "99" (corrida)
-- -> todos cobertos acima.
-- =============================================================
