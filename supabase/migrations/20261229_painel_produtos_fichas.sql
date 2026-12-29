-- Painel do cliente, etapas 2 a 4: Meus produtos e Resposta do dia, aviso diário, ficha do edital por IA e custo do cliente (conta da sobra).
-- Depende de 20261228_painel_itens.sql. Só a função `radar` lê e grava. Pode rodar mais de uma vez.
create table if not exists radar.perfis (
  conta_id bigint primary key references radar.contas(id) on delete cascade,
  produtos text[] not null,
  ufs text[] not null,
  porte text not null check (porte in ('me_epp', 'maior')),
  aviso boolean not null default false,
  aviso_desde timestamptz, -- só entra no aviso o edital visto depois disto
  aviso_token text not null unique, -- link "parar o aviso" do e-mail; só serve para isso
  atualizado_em timestamptz not null default now()
);

-- Quando o Radar viu cada edital pela primeira vez: é o que diz se ele é novo.
create table if not exists radar.editais_vistos (
  numero_controle text primary key,
  visto_em timestamptz not null default now()
);
insert into radar.editais_vistos (numero_controle, visto_em)
  select l->>'id', min(r.gerado) from radar.relatorios r, jsonb_array_elements(r.linhas) l where l->>'id' is not null group by 1
  on conflict do nothing;

create table if not exists radar.avisos (
  conta_id bigint not null references radar.contas(id) on delete cascade,
  edital_id text not null,
  enviado_em timestamptz not null default now(),
  primary key (conta_id, edital_id)
);

create table if not exists radar.fichas (
  numero_controle text primary key,
  hash text, -- lista de arquivos da última leitura; igual = não gasta IA de novo
  estado text not null check (estado in ('pronta', 'digitalizado', 'sem_arquivo', 'erro')),
  ficha jsonb,
  lida_em timestamptz,
  modelo text,
  custo_usd numeric(10, 5) not null default 0, -- soma de todas as leituras deste edital
  proximo_em timestamptz not null,
  atualizado_em timestamptz not null default now()
);

create table if not exists radar.custos (
  conta_id bigint not null references radar.contas(id) on delete cascade,
  edital_id text not null,
  item int not null,
  custo numeric(14, 4) not null check (custo > 0),
  atualizado_em timestamptz not null default now(),
  primary key (conta_id, edital_id, item)
);

-- Desligados até o Arthur aprovar: a ficha não aparece ao cliente e o aviso só conta, não envia.
insert into radar.config (chave, valor) values ('fichas_liberadas', 'false'), ('avisos_ligados', 'false') on conflict do nothing;

do $$ declare t text; p text; begin
  foreach t in array array['perfis', 'editais_vistos', 'avisos', 'fichas', 'custos'] loop
    execute format('alter table radar.%I enable row level security', t);
    execute format('revoke all on radar.%I from public', t);
    foreach p in array array['anon', 'authenticated'] loop
      if exists (select 1 from pg_roles where rolname = p) then execute format('revoke all on radar.%I from %I', t, p); end if;
    end loop;
  end loop;
end $$;
