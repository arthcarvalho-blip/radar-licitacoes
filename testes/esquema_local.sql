-- Cópia do esquema radar (conferido no Supabase em 26/12/2026), só para testes/pagamento_local.py.
create schema radar;
create table radar.config (chave text primary key, valor jsonb not null, atualizado timestamptz default now());
create table radar.contas (id bigserial primary key, email text not null unique, senha_hash text, criado timestamptz not null default now(), ultimo_login timestamptz, email_verificado boolean not null default false);
create table radar.assinaturas (id bigserial primary key, conta_id bigint not null references radar.contas(id), ambiente text not null default 'real', ref text not null unique,
  preapproval_id text unique, status text not null default 'criada', proximo_pagamento timestamptz, criado timestamptz not null default now(), atualizado timestamptz not null default now(), nonce_hash text);
create table radar.pedidos (id bigserial primary key, ambiente text not null default 'real' check (ambiente in ('real','teste')), payment_id text not null unique, ramo text not null, uf text not null,
  valor_centavos int, taxa_centavos int, liquido_centavos int, status_pagamento text, liberacao timestamptz, payer_email_hash text, token uuid not null default gen_random_uuid() unique,
  estado text not null default 'pago' check (estado in ('pago','entregue','corrigido','reembolsado','falhou','ativo','recusado')), relatorio_gerado timestamptz, downloads int not null default 0,
  correcoes int not null default 0, tentativas int not null default 0, criado timestamptz default now(), atualizado timestamptz default now(), ref text, tipo text not null default 'planilha',
  conta_id bigint references radar.contas(id), validade timestamptz, assinatura_id bigint references radar.assinaturas(id));
create table radar.eventos (id text primary key, tipo text, corpo jsonb, recebido timestamptz default now(), processado boolean default false);
create table radar.registro (id bigserial primary key, quando timestamptz default now(), ambiente text default 'real', tipo text not null, detalhe jsonb, custo_centavos int default 0);
create table radar.relatorios (ramo text not null, gerado timestamptz not null default date_trunc('milliseconds', now()), linhas jsonb not null, chamadas int, erros text[], conferencia jsonb, primary key (ramo, gerado));
create table radar.sessoes (token_hash text primary key, conta_id bigint not null references radar.contas(id) on delete cascade, criado timestamptz not null default now(), expira timestamptz not null);
create table radar.links_acesso (token_hash text primary key, conta_id bigint not null references radar.contas(id), expira timestamptz not null, usado boolean not null default false, criado timestamptz not null default now());
create table radar.mp_mock (id text primary key, corpo jsonb not null);
insert into radar.config (chave, valor) values ('pausado','false'),('max_erros_hora','20'),('preco_centavos','2900'),('preco_assinatura_centavos','5990'),('dias_assinatura','30');
