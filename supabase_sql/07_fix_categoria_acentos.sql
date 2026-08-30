-- =============================================================
-- 07_fix_categoria_acentos.sql — corrige acentos perdidos no seed
--
-- Bug encontrado em produção: ao colar 02_seed_categorias.sql /
-- 03_seed_aliases.sql no editor SQL do Supabase, os acentos de alguns
-- nomes/aliases foram perdidos silenciosamente (ex.: "Alimentação"
-- virou "Alimentacao", "farmácia" virou "farmacia"). Isso fazia
-- `/orcamento Alimentação 50` não encontrar a categoria por match
-- exato (ver app/db/repo.py::_categoria_id, que já tem um fallback
-- defensivo por normalização — este script corrige a causa raiz nos
-- dados, para o sistema não depender só do fallback).
--
-- Script idempotente: só faz UPDATE ... WHERE nome/alias = '<forma sem
-- acento>', então rodar 2x não duplica nada nem dá erro (a segunda vez
-- simplesmente não encontra mais linhas para atualizar).
--
-- Rode isso manualmente no Supabase SQL Editor após conferir com a
-- query abaixo quais categorias/aliases estão sem acento.
-- =============================================================

-- Categorias: só "Alimentacao" e "Saude" têm forma acentuada distinta
-- da não-acentuada (Mercado, Transporte, Moradia, Lazer, Assinaturas,
-- Outros, Renda não têm acento mesmo com a grafia correta).
update categorias set nome = 'Alimentação' where nome = 'Alimentacao';
update categorias set nome = 'Saúde' where nome = 'Saude';

-- Aliases: 03_seed_aliases.sql já semeia DE PROPÓSITO as duas formas
-- (com e sem acento) para quase todos os aliases -- ex.: 'onibus' E
-- 'ônibus', 'farmacia' E 'farmácia' -- exatamente para tolerar o
-- usuário digitando sem acento. Então, ao contrário das categorias
-- acima, aqui não há um par "único correto" para corrigir via UPDATE:
-- se ambas as formas já existem, um UPDATE colidiria com a constraint
-- unique (categoria_id, alias) da forma que já está correta.
--
-- Ainda assim, confira manualmente (com a query abaixo) se alguma
-- variante ACENTUADA sumiu (ficou só a forma sem acento) -- nesse caso
-- rode um INSERT pontual (não UPDATE) trazendo de volta a forma que
-- falta, usando 03_seed_aliases.sql como referência do texto exato
-- (ex.: se só existir 'agua' e não existir 'água' para a categoria
-- Moradia, insira 'água' também).

-- Query de verificação (rode depois para confirmar que os acentos estão
-- ok — bytes hexadecimais diferentes entre "a" comum e "á"/"ã"/etc.
-- indicam que o acento sobreviveu):
-- select nome, encode(nome::bytea, 'hex') from categorias where usuario_id = '<uuid>';
-- select alias, encode(alias::bytea, 'hex') from categoria_aliases ca
--   join categorias c on c.id = ca.categoria_id where c.usuario_id = '<uuid>';
