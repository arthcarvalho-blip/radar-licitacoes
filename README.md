# Radar de Licitações

Editais abertos no PNCP por ramo e estado, conferidos no registro oficial, vendidos como planilha (R$ 49) com pagamento pelo Mercado Pago e entrega imediata.

- `gerador/` — robô diário (GitHub Actions) que busca no PNCP, confere cada edital no registro oficial e envia ao servidor.
- `site/` — gera as páginas (GitHub Pages, pasta `docs/`) com prévia grátis e botão de compra.
- `supabase/functions/radar` — venda, conferência do pagamento na API do Mercado Pago, entrega, correção, reembolso, painel.
- `supabase/functions/radar-mpmock` — simulador do Mercado Pago, só para testes (ambiente `teste`).
- `testes/e2e.py` — testes ponta a ponta. `radar.py` — status, pausar, retomar.

## Robôs sem IA (GitHub Actions)
- `radar-diario` (`diario.yml`): gera, confere e publica todo dia.
- `testes` (`testes.yml`): a cada push e PR, compila o Python, roda `testes/ritmo.py`, `financeiro/modelo.py` e `testes/vigia_teste.py`, monta o site e confere as páginas (`.github/scripts/verificar_site.py`).
- `vigia-radar` (`vigia-radar.yml`): 10h30 e 16h30 de Brasília, confere se cada ramo tem relatório com menos de 30 h, vendável e com editais, e se o site responde; mantém a issue `radar-vigia` aberta só enquanto houver problema.
- `prs-parados` (`prs-parados.yml`): 8h, lista na issue `prs-parados` os PRs prontos e verdes parados há 2 dias ou mais.
