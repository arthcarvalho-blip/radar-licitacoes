# Radar de Licitações

Editais abertos no PNCP por ramo e estado, conferidos no registro oficial, vendidos como **assinatura de R$ 59,90 por mês**, renovada no cartão pelo Mercado Pago, com painel de filtros e download em Excel. Há também o **plano anual no PIX, R$ 597,00**: pagamento único pelo Asaas, 365 dias de acesso, sem renovação. A planilha avulsa saiu do site.

- `gerador/` — robô diário (GitHub Actions) que busca no PNCP, confere cada edital no registro oficial e envia ao servidor.
- `site/` — gera as páginas (GitHub Pages, pasta `docs/`) com prévia grátis e botão de compra.
- `supabase/functions/radar` — venda, conferência do pagamento na API do Mercado Pago, entrega, correção, reembolso, painel.
- `supabase/functions/radar-asaas` — plano anual no PIX (Asaas): cria a cobrança, recebe o aviso, libera o acesso e reconcilia. Chaves e configuração em `OPERACAO.md`, "Plano anual no PIX".
- `supabase/migrations/` — mudanças do banco (esquema `radar`), em ordem de data.
- `supabase/functions/radar-mpmock` — simulador do Mercado Pago, só para testes (ambiente `teste`).
- `testes/pagamento_local.py` — testes do pagamento na própria máquina (Postgres e Deno locais; Mercado Pago, Asaas e e-mail simulados; `--so-asaas` roda só o PIX anual; nada vai para o servidor publicado).
- `testes/e2e.py` e `testes/e2e_assinatura.py` — testes ponta a ponta contra o servidor publicado, em ambiente de teste. `radar.py` — status, pausar, retomar.

## Robôs sem IA (GitHub Actions)
- `radar-diario` (`diario.yml`): gera, confere e publica todo dia.
- `asaas-reconciliar` (`asaas-reconciliar.yml`): 8h40 e 20h40 de Brasília, relê no Asaas os PIX anuais pendentes e libera os pagos cujo aviso se perdeu.
- `testes` (`testes.yml`): a cada push e PR, compila o Python, roda `testes/ritmo.py`, `financeiro/modelo.py` e `testes/vigia_teste.py`, monta o site e confere as páginas (`.github/scripts/verificar_site.py`).
- `vigia-radar` (`vigia-radar.yml`): 10h30 e 16h30 de Brasília, confere se cada ramo tem relatório com menos de 30 h, vendável e com editais, se o site responde e se as vendas estão pausadas no servidor; mantém a issue `radar-vigia` aberta só enquanto houver problema.
- `prs-parados` (`prs-parados.yml`): 8h, lista na issue `prs-parados` os PRs prontos e verdes parados há 2 dias ou mais.
