# Radar de Licitações

Editais abertos no PNCP por ramo e estado, conferidos no registro oficial, vendidos como planilha (R$ 49) com pagamento pelo Mercado Pago e entrega imediata.

- `gerador/` — robô diário (GitHub Actions) que busca no PNCP, confere cada edital no registro oficial e envia ao servidor.
- `site/` — gera as páginas (GitHub Pages, pasta `docs/`) com prévia grátis e botão de compra.
- `supabase/functions/radar` — venda, conferência do pagamento na API do Mercado Pago, entrega, correção, reembolso, painel.
- `supabase/functions/radar-mpmock` — simulador do Mercado Pago, só para testes (ambiente `teste`).
- `testes/e2e.py` — testes ponta a ponta. `radar.py` — status, pausar, retomar.
