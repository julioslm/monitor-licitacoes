-- Monitor de Licitações - esquema inicial.

create table donos (email text primary key);
-- APÓS O DEPLOY, no SQL editor (nunca commitar e-mail no repositório):
--   insert into donos (email) values ('seu-email@exemplo.com');

create table oportunidades (
  id_controle text primary key,
  cnpj text not null,
  ano int not null,
  sequencial int not null,
  orgao text,
  municipio_ibge text,
  municipio_nome text,
  municipio_exibicao text,
  dist_km double precision,
  regional boolean not null default false,
  modalidade text,
  objeto text,
  valor_estimado double precision,
  data_publicacao timestamptz,
  data_abertura timestamptz,
  data_encerramento timestamptz,
  situacao text,
  link_origem text,
  fonte text not null default 'PNCP',
  categorias text[] not null default '{}',
  relevancia int,
  resumo_ia jsonb,
  aderencia_pct int,
  aderencia_faixa text,
  status text not null default 'Novo'
    check (status in ('Novo','Interesse','Proposta enviada','Ganho','Perdido',
                      'Descartado','Descartado auto','Encerrado')),
  anotacoes text not null default '',
  alertado_em timestamptz,
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);
create index oportunidades_status_idx on oportunidades (status);
create index oportunidades_encerramento_idx on oportunidades (data_encerramento);

create table execucoes (
  id bigint generated always as identity primary key,
  tipo text not null,
  inicio timestamptz not null,
  fim timestamptz,
  encontrados int not null default 0,
  novos int not null default 0,
  erros jsonb not null default '[]'
);

create table envios (
  id bigint generated always as identity primary key,
  tipo text not null,
  enviado_em timestamptz not null default now(),
  qtd int not null default 0
);
create index envios_tipo_idx on envios (tipo, enviado_em desc);

create function set_atualizado_em() returns trigger language plpgsql as $$
begin
  new.atualizado_em = now();
  return new;
end $$;

create trigger oportunidades_atualizado_em
  before update on oportunidades
  for each row execute function set_atualizado_em();

-- RLS: só e-mails em `donos`. A chave de serviço (coletor) ignora RLS.
-- Sem políticas de insert/delete: o cliente do painel não cria nem apaga.
alter table donos enable row level security;  -- sem política: inacessível ao cliente
alter table oportunidades enable row level security;
alter table execucoes enable row level security;
alter table envios enable row level security;

create function eh_dono() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from donos where email = (auth.jwt() ->> 'email'));
$$;

create policy dono_select on oportunidades for select using (eh_dono());
create policy dono_update on oportunidades for update using (eh_dono()) with check (eh_dono());
create policy dono_select on execucoes for select using (eh_dono());
create policy dono_select on envios for select using (eh_dono());
