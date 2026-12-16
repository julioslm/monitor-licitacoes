-- Raio de busca editável pelo painel (cadeado). O coletor lê este valor a cada execução.
create table if not exists configuracao (
  chave text primary key,
  valor numeric not null,
  atualizado_em timestamptz not null default now(),
  atualizado_por text
);

alter table configuracao enable row level security;

drop policy if exists dono_select on configuracao;
create policy dono_select on configuracao for select using (eh_dono());

insert into configuracao (chave, valor, atualizado_por)
values ('raio_km', 250, 'instalação')
on conflict (chave) do nothing;

-- Alteração só por esta função: exige ser dono e limita o raio a 10–600 km.
create or replace function definir_raio(p_km numeric) returns numeric
language plpgsql security definer set search_path = public as $$
begin
  if not eh_dono() then
    raise exception 'sem permissão';
  end if;
  if p_km is null or p_km < 10 or p_km > 600 then
    raise exception 'raio deve ficar entre 10 e 600 km';
  end if;
  insert into configuracao (chave, valor, atualizado_em, atualizado_por)
  values ('raio_km', round(p_km), now(), auth.jwt() ->> 'email')
  on conflict (chave) do update
    set valor = excluded.valor, atualizado_em = excluded.atualizado_em,
        atualizado_por = excluded.atualizado_por;
  return round(p_km);
end;
$$;

revoke execute on function definir_raio(numeric) from public, anon;
grant execute on function definir_raio(numeric) to authenticated;
