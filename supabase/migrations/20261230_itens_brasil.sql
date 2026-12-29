-- Itens de todos os setores e estados: palavras de cada item já separadas, para a Resposta do dia não reler o texto inteiro a cada acesso.
-- Aplicar ANTES de publicar a função `radar`. Pode rodar mais de uma vez. Linha antiga fica nula e a função usa `itens`.
alter table radar.edital_itens add column if not exists busca jsonb;
