-- Pedido PIX cancelado sem pagamento (conferência): fica 'expirado'.
alter table radar.pedidos drop constraint if exists pedidos_estado_check;
alter table radar.pedidos add constraint pedidos_estado_check
  check (estado in ('pendente','pago','entregue','corrigido','reembolsado','falhou','ativo','recusado','expirado'));
