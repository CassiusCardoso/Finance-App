# supabase_sql/

Scripts SQL para rodar manualmente no **SQL Editor do Supabase** (não são
migrations do Alembic — aquelas vivem em `alembic/` e cuidam do schema via
`app/db/models.py`). Este diretório existe para o setup inicial do projeto
Supabase e para scripts operacionais que não fazem sentido como migration
(seed de dados, RLS, usuário read-only externo).

## Ordem de execução

1. **`01_schema.sql`** — cria as 7 tabelas (`usuarios`, `categorias`,
   `categoria_aliases`, `lancamentos`, `orcamentos`, `telegram_updates`) e o
   índice base de `lancamentos`. Rode uma única vez, num projeto Supabase
   novo e vazio.
2. **`02_seed_categorias.sql`** — insere as categorias padrão (Alimentação,
   Mercado, Transporte, Moradia, Saúde, Lazer, Assinaturas, Outros, Renda)
   com emoji. **Antes de rodar**, crie sua linha em `usuarios` e substitua
   `<SEU_USUARIO_UUID>` pelo uuid retornado.
3. **`03_seed_aliases.sql`** — insere os aliases de categoria (ex.: "mercado",
   "uber", "ifood", "farmacia", "netflix") usados pelo parser determinístico.
   Cobre todos os casos de `tests/test_parser.py`. Também precisa do mesmo
   `<SEU_USUARIO_UUID>` substituído.
4. **`04_rls.sql`** — habilita Row Level Security em todas as tabelas e cria
   as policies "dono só vê o próprio dado" via `auth.uid()`. Rode sempre,
   mesmo em uso pessoal (regra do ARQUITETURA.md §5). O backend usa a
   `service_role` key, que ignora RLS — essas policies protegem qualquer
   acesso futuro via chave `anon`/pública (dashboard, PostgREST, etc.).
5. **`05_indices.sql`** — índices de performance adicionais (busca por
   categoria, alias, orçamento por mês, etc.), além do índice já criado em
   `01_schema.sql`.
6. **`06_usuario_readonly_metabase.sql`** — **NÃO rode agora.** Script
   comentado para quando a v4 (dashboard) for implementada: cria um usuário
   Postgres somente leitura (`metabase_ro`) para o Metabase, conforme
   `docs/FERRAMENTAS.md` §10. Fica aqui só para referência futura.
7. **`07_fix_categoria_acentos.sql`** — correção pontual: rode depois de
   `02`/`03` **somente se** a query de verificação (ver Observações abaixo)
   mostrar que algum nome de categoria ficou sem acento (ex.: "Alimentacao"
   em vez de "Alimentação"). Não é parte do fluxo normal de setup — é um
   patch idempotente para quando o paste no SQL Editor perde acentos.

## Observações

- Todo script usa `create table if not exists` / `on conflict ... do nothing`,
  então é seguro re-rodar sem duplicar dados (exceto o RLS, que falha se a
  policy já existir com o mesmo nome — nesse caso, rode `drop policy` antes
  ou ignore o erro).
- **Cuidado com acentos ao colar no SQL Editor do Supabase**: já aconteceu de
  `02_seed_categorias.sql` e `03_seed_aliases.sql` perderem acentos
  silenciosamente no copy/paste (ex.: "Alimentação" virou "Alimentacao"),
  quebrando o match exato de categoria por nome (`app/db/repo.py::_categoria_id`
  tem um fallback defensivo por normalização para esse caso, mas o ideal é
  corrigir os dados). Depois de rodar `02`/`03`, confira com:
  ```sql
  select nome, encode(nome::bytea, 'hex') from categorias where usuario_id = '<uuid>';
  ```
  Se detectar perda de acento, rode `07_fix_categoria_acentos.sql`.
- Nenhum destes scripts foi executado contra um banco real — não há projeto
  Supabase criado ainda neste momento do projeto. Validação foi apenas
  visual/sintática. Rode-os manualmente no SQL Editor quando o projeto for
  criado.
- Dinheiro sempre em `numeric(12,2)`, nunca `float`. Ver regras invioláveis
  em `docs/ARQUITETURA.md` §5.
