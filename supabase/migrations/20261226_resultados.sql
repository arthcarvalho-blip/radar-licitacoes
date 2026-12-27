-- Vencedores e preços homologados dos editais encerrados (fonte: PNCP). Só a função `radar` lê e grava.
-- ni_fornecedor guarda o CPF/CNPJ como veio; toda saída mascara o CPF.
create table if not exists radar.coleta_resultados (
  numero_controle text primary key,
  cnpj_orgao text, ano int, sequencial int, uf text, orgao_nome text, setor text,
  encerramento timestamptz,
  tentativas int not null default 0,
  ultima_tentativa timestamptz,
  ultimo_status text,
  proximo_em timestamptz,
  prioridade smallint not null default 0, -- 0 = dia a dia (rota salvar); 1 a 4 = histórico, na ordem de supabase/backfill_resultados.sql
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);

create table if not exists radar.resultados (
  id bigserial primary key,
  chave text unique not null, -- md5(numero_controle|numero_item|ni_fornecedor|data_resultado|ordem_classificacao_srp)
  numero_controle text, cnpj_orgao text, ano int, sequencial int, uf text, orgao_nome text,
  numero_item int, descricao_item text, unidade_medida text,
  quantidade_homologada numeric(18,4), valor_unitario_homologado numeric(18,4), valor_total_homologado numeric(18,4), percentual_desconto numeric(8,2),
  ni_fornecedor text, tipo_pessoa text, nome_fornecedor text, porte_fornecedor text, natureza_juridica text, localidade_fornecedor text,
  data_resultado date, situacao text, data_cancelamento date, motivo_cancelamento text, ordem_classificacao_srp text,
  setores text[] not null default '{}',
  criado_em timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);

create index if not exists resultados_numero_controle_idx on radar.resultados (numero_controle);
create index if not exists resultados_orgao_data_idx on radar.resultados (cnpj_orgao, data_resultado desc);
create index if not exists resultados_fornecedor_idx on radar.resultados (ni_fornecedor);
create index if not exists resultados_setores_idx on radar.resultados using gin (setores);
create index if not exists coleta_resultados_proximo_idx on radar.coleta_resultados (proximo_em) where proximo_em is not null;
create index if not exists coleta_resultados_setor_idx on radar.coleta_resultados (setor);

-- fechado para os papéis públicos da API (a função conecta como dona das tabelas)
alter table radar.coleta_resultados enable row level security;
alter table radar.resultados enable row level security;
revoke all on radar.coleta_resultados, radar.resultados from public;
revoke all on sequence radar.resultados_id_seq from public;
do $$ declare p text; begin
  foreach p in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = p) then
      execute format('revoke all on radar.coleta_resultados, radar.resultados from %I', p);
      execute format('revoke all on sequence radar.resultados_id_seq from %I', p);
    end if;
  end loop;
end $$;
