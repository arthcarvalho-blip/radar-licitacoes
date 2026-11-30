# PASSAGEM — Radar de Licitações (30/11/2026 ~16h)

Operação que substitui "Dados prontos sob encomenda". Detalhes em OPERACAO.md.

## Pronto
- Repo público arthcarvalho-blip/radar-licitacoes; site https://arthcarvalho-blip.github.io/radar-licitacoes/ (68 páginas, IndexNow 202).
- Supabase sxezivabvpxklaiwkxgy, esquema `radar` (isolado do BEC), funções `radar` (venda) e `radar-mpmock` (simulador, só teste). Código em supabase/functions; deploy via MCP deploy_edge_function (conteúdo inteiro do arquivo).
- Workflow radar-diario: cron 09:15 e 11:15 UTC + manual. 1ª rodada manual ok (2h12). Rodada AGENDADA ainda não observada.
- Testes: 22/22 (testes/evidencias-2026-11-30.json); precisão 20/20 (testes/precisao-epi-20-2026-11-30.json).
- Chave admin em ~/.radar/admin.key (hash em radar.config); segredos de teste em ~/.radar/teste.json. `python radar.py status|pausar|retomar|rodar`.
- PNCP derruba conexões deste PC na busca (/api/search); a API de consulta responde.

## Próximo passo
1. 01/12 após 06h15 BRT: conferir se a rodada AGENDADA rodou (`gh run list -R arthcarvalho-blip/radar-licitacoes`) e quantos ramos ficaram vendáveis.
2. Quando Arthur ativar o Mercado Pago: segredos MP_ACCESS_TOKEN e MP_WEBHOOK_SECRET (mcp create_edge_function_secret, ele digita no painel); cadastrar webhook https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook (evento payments) no painel MP; testar compra real de R$ 29 com ele e reembolsar pelo fluxo.
3. Ramos segurados (limpeza, alimentos, uniformes, mobiliário, informática): falha de busca no PNCP. Se repetir, reduzir ritmo/aumentar tentativas só na busca.
4. Botão de compra com vendas fechadas devolve JSON cru; trocar por página amigável se demorar a ativar o MP.
