-- Histórico: põe na fila os editais encerrados desde 30/11/2026 que já passaram pelos relatórios. Rodar à mão, uma vez; repetir não duplica.
-- Ordem pedida: 1 = alimentos e uniformes de MG; 2 = alimentos e uniformes no resto do Brasil; 3 = mobiliário; 4 = os outros 5 setores.
-- Edital em mais de um setor fica com a melhor prioridade. O que já está na fila não muda.
with l as (
  select x->>'id' id, x->>'uf' uf, x->>'orgao' orgao, r.ramo, r.gerado, x->>'fim_propostas' fim,
    case when r.ramo in ('alimentos', 'uniformes') then case when x->>'uf' = 'MG' then 1 else 2 end when r.ramo = 'mobiliario' then 3 else 4 end p
  from radar.relatorios r, jsonb_array_elements(r.linhas) x
  where x->>'id' ~ '^\d{14}-1-\d{1,9}/\d{4}$' and x->>'fim_propostas' ~ '^\d{4}-\d\d-\d\dT\d\d:\d\d'
), prazo as ( -- vale o prazo do relatório mais novo: pode ter sido prorrogado
  select distinct on (id) id, (left(fim, 16) || ':00-03:00')::timestamptz encerramento from l order by id, gerado desc
), e as (
  select distinct on (id) * from l join prazo using (id) order by id, p, ramo, gerado desc
)
insert into radar.coleta_resultados (numero_controle, cnpj_orgao, ano, sequencial, uf, orgao_nome, setor, encerramento, proximo_em, prioridade)
select id, left(id, 14), right(id, 4)::int, split_part(split_part(id, '-', 3), '/', 1)::int, uf, orgao, ramo, encerramento, now(), p
from e where encerramento >= '2026-11-30T00:00-03:00' and encerramento <= now()
on conflict (numero_controle) do nothing;
