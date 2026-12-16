-- Notificações no computador (Web Push): aparelhos que ativaram alertas no painel.

create table push_inscricoes (
  endpoint text primary key,
  p256dh text not null,
  auth text not null,
  email text,
  criado_em timestamptz not null default now()
);

-- Sem políticas: o painel só grava pelas funções abaixo; o coletor usa a chave de serviço.
alter table push_inscricoes enable row level security;

create function registrar_push(p_endpoint text, p_p256dh text, p_auth text)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not eh_dono() then
    raise exception 'sem permissão';
  end if;
  insert into push_inscricoes (endpoint, p256dh, auth, email)
  values (p_endpoint, p_p256dh, p_auth, auth.jwt() ->> 'email')
  on conflict (endpoint) do update
    set p256dh = excluded.p256dh, auth = excluded.auth, email = excluded.email;
end $$;

create function remover_push(p_endpoint text)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not eh_dono() then
    raise exception 'sem permissão';
  end if;
  delete from push_inscricoes where endpoint = p_endpoint;
end $$;

revoke execute on function registrar_push(text, text, text) from public, anon;
revoke execute on function remover_push(text) from public, anon;
grant execute on function registrar_push(text, text, text) to authenticated;
grant execute on function remover_push(text) to authenticated;
