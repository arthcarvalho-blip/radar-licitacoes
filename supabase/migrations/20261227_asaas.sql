-- Plano anual no PIX pelo Asaas: pagamento único, 365 dias de acesso. É um pedido como os outros, sem tabela paralela:
-- gateway='asaas', tipo='anual_pix', valor_centavos=59700, payment_id = id da cobrança no Asaas (pay_...).
-- payment_id, eventos.tipo e registro.tipo já são text sem limite de tamanho (conferido em 26/12/2026): nada a mudar neles.
alter table radar.pedidos add column if not exists gateway text not null default 'mp';
alter table radar.pedidos drop constraint if exists pedidos_gateway_check;
alter table radar.pedidos add constraint pedidos_gateway_check check (gateway in ('mp','asaas'));

-- 'pendente' é novo: no Mercado Pago o pedido só nasce depois do pagamento; no PIX ele nasce junto com o QR Code.
alter table radar.pedidos drop constraint if exists pedidos_estado_check;
alter table radar.pedidos add constraint pedidos_estado_check
  check (estado in ('pendente','pago','entregue','corrigido','reembolsado','falhou','ativo','recusado'));
