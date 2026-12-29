-- Acompanhamento de cada visita (29/12/2026): uma linha por página aberta, sem nome, e-mail, IP nem identificação do aparelho.
-- visita = código sorteado que vive só na aba do navegador. Quem escreve é a função radar-jornada; quem lê é radar.relatorio_jornadas.
create table if not exists radar.jornadas (
  pv text primary key, visita text not null, n int not null default 1, seq int not null default 0,
  quando timestamptz not null default now(), atualizado timestamptz not null default now(),
  pagina text not null, origem text not null default 'direto', midia text, campanha text, anuncio text, posicao text, ref_site text,
  antes text, voltou boolean not null default false,
  aparelho text, sistema text, app text, largura int, robo boolean not null default false,
  carregou boolean not null default false, lcp int, tempo int not null default 0, fundo int not null default 0, toques int not null default 0,
  secao text, secoes jsonb not null default '[]', cliques jsonb not null default '[]', passos jsonb not null default '[]',
  campo text, erro text, erro_js text, saida text);
create index if not exists jornadas_quando on radar.jornadas (quando);
create index if not exists jornadas_visita on radar.jornadas (visita);
-- Venda por anúncio: liga o número da assinatura (mp:...) ou do pedido PIX (pix:...) ao anúncio, sem apontar para a visita.
create table if not exists radar.vendas_origem (
  ref text primary key, quando timestamptz not null default now(), origem text, midia text, campanha text, anuncio text, posicao text, aparelho text);
alter table radar.jornadas enable row level security;
alter table radar.vendas_origem enable row level security;
revoke all on radar.jornadas, radar.vendas_origem from public;

-- Passo mais longe de uma página: 1 abriu, 2 ficou (10 s ou mexeu), 3 viu o preço, 4 abriu a assinatura, 5 começou a preencher, 6 enviou, 7 chegou ao pagamento, 8 pagou.
create or replace function radar.jornada_passo(pagina text, tempo int, toques int, passos jsonb) returns int language sql immutable set search_path = '' as $$
  select case when passos ? 'pago' then 8 when passos ? 'pagamento' then 7 when passos ? 'envio' then 6 when passos ? 'campo' then 5
    when pagina ~ '^/(assinar|pix-30)' then 4 when passos ? 'preco' then 3 when tempo >= 10 or toques > 0 then 2 else 1 end $$;

create or replace function radar.relatorio_jornadas(p_de timestamptz, p_ate timestamptz, p_origem text default null, p_anuncio text default null,
  p_aparelho text default null, p_pagina text default null) returns jsonb language sql stable set search_path = '' as $$
with pv0 as materialized (
  select j.*, radar.jornada_passo(j.pagina, j.tempo, j.toques, j.passos) passo, row_number() over (partition by j.visita order by j.n desc, j.quando desc) = 1 foi_a_ultima from radar.jornadas j where j.quando >= p_de and j.quando < p_ate),
v0 as materialized (
  select visita, bool_or(robo) robo, min(quando) quando, max(atualizado) fim, count(*)::int paginas, sum(tempo)::int tempo, max(fundo) fundo, sum(toques)::int toques,
    sum(jsonb_array_length(cliques))::int cliques, bool_or(carregou) carregou, bool_or(voltou) voltou,
    (array_agg(pagina order by n, quando))[1] entrada, (array_agg(pagina order by n desc, quando desc))[1] ultima,
    (array_agg(secao order by n desc, quando desc))[1] parou, (array_agg(saida order by n desc, quando desc))[1] saida,
    (array_agg(origem order by n, quando))[1] origem, (array_agg(campanha order by n, quando))[1] campanha, (array_agg(anuncio order by n, quando))[1] anuncio,
    (array_agg(posicao order by n, quando))[1] posicao, (array_agg(antes order by n, quando))[1] antes,
    (array_agg(aparelho order by n, quando))[1] aparelho, (array_agg(sistema order by n, quando))[1] sistema, (array_agg(app order by n, quando))[1] app,
    greatest(max(passo), case when count(*) > 1 then 2 else 1 end) passo,
    (array_agg(campo order by n desc, quando desc) filter (where campo is not null))[1] campo, (array_agg(erro order by n desc, quando desc) filter (where erro is not null))[1] erro
  from pv0 group by visita),
v as materialized (
  select * from v0 where not robo and (p_origem is null or origem = p_origem) and (p_anuncio is null or coalesce(anuncio, '') = p_anuncio)
    and (p_aparelho is null or aparelho = p_aparelho) and (p_pagina is null or exists (select 1 from pv0 where pv0.visita = v0.visita and pv0.pagina = p_pagina))),
pv as materialized (select pv0.* from pv0 where visita in (select visita from v)),
foco as (select coalesce(p_pagina, (select pagina from pv group by 1 order by count(*) desc, 1 limit 1)) pagina),
pf as materialized (select pv.* from pv join foco using (pagina)),
vendas as materialized (
  select o.*, p.valor_centavos from radar.vendas_origem o join lateral (
    select p.valor_centavos, p.criado from radar.pedidos p left join radar.assinaturas a on a.id = p.assinatura_id
    where p.ambiente = 'real' and p.status_pagamento = 'approved' and ((o.ref = 'pix:' || p.id) or (o.ref = 'mp:' || a.preapproval_id)) order by p.criado limit 1) p on true
  where o.quando >= p_de and o.quando < p_ate and (p_origem is null or o.origem = p_origem) and (p_anuncio is null or coalesce(o.anuncio, '') = p_anuncio) and (p_aparelho is null or o.aparelho = p_aparelho)),
ga as (select origem, campanha, anuncio, count(*)::int visitas, count(*) filter (where passo >= 2)::int ficou, count(*) filter (where passo >= 3)::int preco, count(*) filter (where passo >= 4)::int assinar,
    count(*) filter (where passo >= 6)::int envio, count(*) filter (where passo >= 7)::int pagamento, percentile_disc(0.5) within group (order by tempo) tempo, percentile_disc(0.5) within group (order by fundo) fundo from v group by 1,2,3),
gv as (select origem, campanha, anuncio, count(*)::int vendas, sum(valor_centavos)::int valor from vendas group by 1,2,3)
select jsonb_build_object(
  'resumo', (select jsonb_build_object('visitas', count(*), 'paginas', coalesce(sum(paginas), 0), 'tempo', percentile_disc(0.5) within group (order by tempo), 'fundo', percentile_disc(0.5) within group (order by fundo),
      'sairam_logo', count(*) filter (where passo = 1), 'nao_carregou', count(*) filter (where not carregou and entrada not like '/painel/%' and entrada not like '/obrigado%'), 'voltaram', count(*) filter (where voltou), 'cliques', coalesce(sum(cliques), 0)) from v)
    || jsonb_build_object('robos', (select count(*) from v0 where robo), 'vendas', (select count(*) from vendas), 'valor', (select coalesce(sum(valor_centavos), 0) from vendas),
      'vendas_total', (select count(*) from radar.pedidos where ambiente = 'real' and status_pagamento = 'approved' and tipo in ('assinatura', 'anual_pix', 'mes_pix') and criado >= p_de and criado < p_ate)),
  -- sinais e alertas do funil combinado em 29/12: cada um é uma visita, não um clique
  'sinais', (select jsonb_build_object('entraram', count(distinct visita) filter (where pagina !~ '^/(assinar|pix-30)' and pagina not like '/painel/%'), 'lista', count(distinct visita) filter (where passos ? 'lista'), 'edital', count(distinct visita) filter (where cl.edital), 'assinar', count(distinct visita) filter (where cl.assinar),
      'chegou', count(distinct visita) filter (where pagina ~ '^/(assinar|pix-30)'), 'mensal', count(distinct visita) filter (where passos ? 'mensal'), 'anual', count(distinct visita) filter (where passos ? 'anual'), 'mes', count(distinct visita) filter (where passos ? 'mes'),
      'iniciou', count(distinct visita) filter (where passos ? 'pagamento'), 'r25', count(distinct visita) filter (where n = 1 and fundo >= 25), 'r50', count(distinct visita) filter (where n = 1 and fundo >= 50), 'r75', count(distinct visita) filter (where n = 1 and fundo >= 75))
    from pv cross join lateral (select coalesce(bool_or(c->>'d' ~ '^/(alimentos|limpeza|epi|escritorio|construcao|informatica|uniformes|mobiliario)/' or c->>'d' = 'estado' or c->>'d' like '%gov.br'), false) edital, coalesce(bool_or(c->>'d' ~ '^/(assinar|pix-30)'), false) assinar from jsonb_array_elements(pv.cliques) c) cl),
  'pagamentos', (select coalesce(jsonb_agg(x order by x.quando desc), '[]') from (
      select o.quando, o.origem, o.campanha, o.anuncio, o.aparelho, case when o.ref like 'pix:%' then coalesce(p.tipo, 'pix') else 'mp' end tipo, coalesce(p.status_pagamento, a.status, 'iniciado') situacao, p.valor_centavos valor,
        case when p.status_pagamento = 'approved' then (select round(extract(epoch from min(s.criado) - p.atualizado) / 60)::int from radar.sessoes s where s.conta_id = coalesce(p.conta_id, a.conta_id) and s.criado >= p.criado) end entrou_min,
        p.status_pagamento = 'approved' and now() - p.criado > interval '1 hour' da_para_julgar
      from radar.vendas_origem o left join radar.assinaturas a on o.ref = 'mp:' || a.preapproval_id
        left join lateral (select * from radar.pedidos p where p.ambiente = 'real' and (o.ref = 'pix:' || p.id or p.assinatura_id = a.id) order by (p.status_pagamento = 'approved') desc, p.criado desc limit 1) p on true
      where o.quando >= p_de and o.quando < p_ate and (p_origem is null or o.origem = p_origem) and (p_anuncio is null or coalesce(o.anuncio, '') = p_anuncio) and (p_aparelho is null or o.aparelho = p_aparelho) order by 1 desc limit 60) x),
  'passos', (select jsonb_agg(jsonb_build_object('passo', k, 'n', (select count(*) from v where passo >= k)) order by k) from generate_series(1, 8) k),
  'dias', (select coalesce(jsonb_agg(x order by x.dia), '[]') from (select (quando at time zone 'America/Sao_Paulo')::date::text dia, count(*)::int visitas, count(*) filter (where passo >= 4)::int assinar from v group by 1) x),
  'horas', (select coalesce(jsonb_agg(x order by x.hora), '[]') from (select extract(hour from quando at time zone 'America/Sao_Paulo')::int hora, count(*)::int visitas from v group by 1) x),
  'anuncios', (select coalesce(jsonb_agg(x order by x.visitas desc, x.vendas desc), '[]') from (
      select coalesce(ga.origem, gv.origem) origem, coalesce(ga.campanha, gv.campanha) campanha, coalesce(ga.anuncio, gv.anuncio) anuncio, coalesce(visitas, 0) visitas, ficou, preco, assinar, envio, pagamento, tempo, fundo, coalesce(vendas, 0) vendas, coalesce(valor, 0) valor
      from ga full join gv on ga.origem = gv.origem and ga.campanha is not distinct from gv.campanha and ga.anuncio is not distinct from gv.anuncio order by visitas desc limit 60) x),
  'posicoes', (select coalesce(jsonb_agg(x order by x.visitas desc), '[]') from (select posicao, count(*)::int visitas, count(*) filter (where passo >= 2)::int ficou, count(*) filter (where passo >= 4)::int assinar, count(*) filter (where passo >= 7)::int pagamento from v where posicao is not null group by 1 order by 2 desc limit 15) x),
  'aparelhos', (select coalesce(jsonb_agg(x order by x.visitas desc), '[]') from (select aparelho, sistema, app, count(*)::int visitas, count(*) filter (where passo >= 2)::int ficou, count(*) filter (where passo >= 4)::int assinar, count(*) filter (where passo >= 7)::int pagamento,
      percentile_disc(0.5) within group (order by tempo) tempo from v group by 1,2,3 order by 4 desc limit 20) x),
  'velocidade', (select coalesce(jsonb_agg(x), '[]') from (select aparelho, count(*)::int n, percentile_disc(0.75) within group (order by lcp) lcp from pv where lcp > 0 group by 1) x),
  'paginas', (select coalesce(jsonb_agg(x order by x.vistas desc), '[]') from (select pagina, count(*)::int vistas, count(distinct visita)::int visitas, count(*) filter (where n = 1)::int entradas, count(*) filter (where n = 1 and foi_a_ultima)::int so_ela,
      count(*) filter (where foi_a_ultima)::int saidas, percentile_disc(0.5) within group (order by tempo) tempo, percentile_disc(0.5) within group (order by fundo) fundo from pv group by 1 order by 2 desc limit 40) x),
  'foco', (select jsonb_build_object('pagina', (select pagina from foco), 'vistas', (select count(*) from pf), 'medidas', (select count(*) from pf where carregou),
      'fundo', (select jsonb_agg(jsonb_build_object('ate', k, 'n', (select count(*) from pf where carregou and fundo >= k)) order by k) from generate_series(10, 100, 10) k),
      'secoes', (select coalesce(jsonb_agg(x order by x.ordem), '[]') from (
          select max(s.e->>0) secao, avg(s.i)::float ordem, count(distinct pf.pv)::int viram, percentile_disc(0.5) within group (order by (s.e->>1)::int) tempo,
            count(distinct pf.pv) filter (where pf.secao = s.e->>0 and pf.foi_a_ultima)::int parou
          from pf cross join lateral jsonb_array_elements(pf.secoes) with ordinality s(e, i) group by regexp_replace(s.e->>0, '[0-9][0-9.,]*', '#', 'g') order by 3 desc limit 40) x),
      'cliques', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (
          select max(c->>'o') o, max(c->>'d') destino, coalesce((c->>'m')::boolean, false) morto, count(*)::int n, count(distinct pf.pv)::int pessoas
          from pf cross join lateral jsonb_array_elements(pf.cliques) c group by regexp_replace(c->>'o', '[0-9][0-9.,]*', '#', 'g'), 3 order by 4 desc limit 40) x))),
  'saidas', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (select ultima pagina, coalesce(parou, '(antes de carregar)') secao, count(*)::int n from v group by 1, 2 order by 3 desc limit 25) x),
  'destinos', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (select coalesce(saida, 'fechou ou voltou') destino, count(*)::int n from v group by 1 order by 2 desc limit 15) x),
  'campos', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (select campo, count(*)::int n from v where passo = 5 and campo is not null group by 1 order by 2 desc limit 15) x),
  'erros', (select coalesce(jsonb_agg(x order by x.n desc), '[]') from (select pagina, coalesce(erro, 'Falha na página: ' || erro_js) erro, count(*)::int n from pv where erro is not null or erro_js is not null group by 1, 2 order by 3 desc limit 15) x),
  'visitas', (select coalesce(jsonb_agg(x order by x.quando desc), '[]') from (
      select v.quando, v.origem, v.campanha, v.anuncio, v.posicao, v.antes, v.voltou, v.aparelho, v.sistema, v.app, v.passo, v.tempo, v.saida, v.campo, v.erro,
        (select jsonb_agg(jsonb_build_object('p', pv.pagina, 't', pv.tempo, 'f', pv.fundo, 's', pv.secao, 'c', pv.cliques, 'k', pv.carregou) order by pv.n, pv.quando) from pv where pv.visita = v.visita) paginas
      from v order by v.quando desc limit 80) x),
  'opcoes', jsonb_build_object('origens', (select coalesce(jsonb_agg(distinct origem), '[]') from v0 where not robo), 'anuncios', (select coalesce(jsonb_agg(distinct anuncio) filter (where anuncio is not null), '[]') from v0 where not robo),
      'aparelhos', (select coalesce(jsonb_agg(distinct aparelho), '[]') from v0 where not robo), 'paginas', (select coalesce(jsonb_agg(pagina order by n desc), '[]') from (select pagina, count(*) n from pv0 where not robo group by 1 order by 2 desc limit 60) x))
) $$;
revoke all on function radar.relatorio_jornadas(timestamptz, timestamptz, text, text, text, text) from public;
revoke all on function radar.jornada_passo(text, int, int, jsonb) from public;
-- A política de privacidade promete apagar em 180 dias: limpeza diária às 4h de Brasília (só onde existe pg_cron).
do $c$ begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.schedule('radar-jornadas-limpeza', '0 7 * * *', $s$delete from radar.jornadas where quando < now() - interval '180 days'$s$);
  end if;
end $c$;
