-- Cadastro fácil de usuários pelo painel (tela "👥 Usuários").
-- Quem já tem acesso autoriza um e-mail; a pessoa cria a própria senha em "Primeiro acesso".
-- E-mails não autorizados não conseguem criar conta.

create or replace function listar_donos() returns table (email text, tem_conta boolean)
language sql stable security definer set search_path = public as $$
  select d.email, exists (select 1 from auth.users u where lower(u.email) = lower(d.email))
  from donos d
  where eh_dono()
  order by d.email;
$$;

create or replace function adicionar_dono(p_email text) returns void
language plpgsql security definer set search_path = public as $$
declare
  e text := lower(trim(p_email));
begin
  if not eh_dono() then raise exception 'sem permissão'; end if;
  if e !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then raise exception 'e-mail inválido'; end if;
  insert into donos (email) values (e) on conflict do nothing;
end;
$$;

create or replace function remover_dono(p_email text) returns void
language plpgsql security definer set search_path = public as $$
declare
  e text := lower(trim(p_email));
begin
  if not eh_dono() then raise exception 'sem permissão'; end if;
  if e = lower(auth.jwt() ->> 'email') then raise exception 'você não pode remover o próprio acesso'; end if;
  delete from donos where lower(email) = e;
  delete from auth.users where lower(email) = e;  -- encerra a conta e as sessões dessa pessoa
end;
$$;

revoke execute on function listar_donos() from public, anon;
revoke execute on function adicionar_dono(text) from public, anon;
revoke execute on function remover_dono(text) from public, anon;
grant execute on function listar_donos() to authenticated;
grant execute on function adicionar_dono(text) to authenticated;
grant execute on function remover_dono(text) to authenticated;

-- Só e-mails autorizados podem criar conta ("Primeiro acesso").
create or replace function bloquear_cadastro_nao_autorizado() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not exists (select 1 from public.donos where lower(email) = lower(new.email)) then
    raise exception 'e-mail não autorizado';
  end if;
  return new;
end;
$$;

drop trigger if exists so_autorizados on auth.users;
create trigger so_autorizados before insert on auth.users
  for each row execute function bloquear_cadastro_nao_autorizado();

-- eh_dono() sem diferença de maiúsculas/minúsculas
create or replace function eh_dono() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from donos where lower(email) = lower(auth.jwt() ->> 'email'));
$$;
