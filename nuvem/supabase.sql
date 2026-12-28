-- Banco do Analisador CS2 no Supabase. Cole tudo em SQL Editor > New query > Run. Pode rodar de novo sem perder dados.
-- Uma linha por partida, sessão de treino, gravação ou modo marcado; o conteúdo é montado por motor/historico.py.
create table if not exists public.registros (
  usuario uuid not null default auth.uid() references auth.users (id) on delete cascade,
  tipo text not null check (tipo in ('partida', 'sessao', 'gravacao', 'modo')),
  jogador text not null check (jogador ~ '^[0-9]{1,20}$'),
  chave text not null check (length(chave) <= 300),
  dados jsonb not null check (octet_length(dados::text) <= 20000),
  primary key (usuario, tipo, jogador, chave)
);

-- cada conta só enxerga e só altera as próprias linhas
alter table public.registros enable row level security;
revoke all on table public.registros from anon, authenticated;
grant select, insert, update on table public.registros to authenticated;

drop policy if exists "ler os proprios" on public.registros;
create policy "ler os proprios" on public.registros for select to authenticated
  using ((select auth.uid()) = usuario);
drop policy if exists "criar os proprios" on public.registros;
create policy "criar os proprios" on public.registros for insert to authenticated
  with check ((select auth.uid()) = usuario);
drop policy if exists "alterar os proprios" on public.registros;
create policy "alterar os proprios" on public.registros for update to authenticated
  using ((select auth.uid()) = usuario) with check ((select auth.uid()) = usuario);
