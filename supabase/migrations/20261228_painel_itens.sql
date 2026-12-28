-- Painel do cliente, 1ª etapa: itens do edital com o selo ME/EPP, "Vou disputar"/"Não serve" e convite de teste sem cartão.
-- Só a função `radar` lê e grava. Pode rodar mais de uma vez.
create table if not exists radar.edital_itens (
  numero_controle text primary key,
  ramo text not null,
  itens jsonb, -- null = ainda sem itens; numa falha fica o que já havia
  selo text check (selo in ('todo', 'em_parte', 'aberto')), -- null = o órgão não informou o suficiente
  n_itens int,
  status text not null,
  consultado timestamptz, -- última leitura boa no PNCP
  proximo_em timestamptz not null,
  atualizado_em timestamptz not null default now()
);

create table if not exists radar.marcas (
  conta_id bigint not null references radar.contas(id) on delete cascade,
  edital_id text not null,
  marca text not null check (marca in ('vou_disputar', 'nao_serve')),
  motivo text check (motivo in ('produto', 'distancia', 'valor', 'prazo', 'documentos', 'outro')),
  atualizado_em timestamptz not null default now(),
  primary key (conta_id, edital_id)
);

-- Um convite por conta. O link vale até o fim do teste e pode ser aberto em mais de um aparelho.
create table if not exists radar.testes (
  conta_id bigint primary key references radar.contas(id) on delete cascade,
  token_hash text not null unique,
  rotulo text, -- como reconhecer a empresa (ex.: id em radar.fornecedores)
  ramos text[] not null,
  ufs text[] not null default '{}', -- só o filtro com que o painel abre
  fim timestamptz not null,
  primeiro_acesso timestamptz,
  criado_em timestamptz not null default now()
);

alter table radar.contas alter column email drop not null; -- convite pode não ter e-mail

alter table radar.edital_itens enable row level security;
alter table radar.marcas enable row level security;
alter table radar.testes enable row level security;
revoke all on radar.edital_itens, radar.marcas, radar.testes from public;
do $$ declare p text; begin
  foreach p in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = p) then
      execute format('revoke all on radar.edital_itens, radar.marcas, radar.testes from %I', p);
    end if;
  end loop;
end $$;
