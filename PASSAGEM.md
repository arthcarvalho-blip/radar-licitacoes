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
2. Quando Arthur ativar o Mercado Pago: segredos MP_ACCESS_TOKEN e MP_WEBHOOK_SECRET (mcp create_edge_function_secret, ele digita no painel); cadastrar webhook https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook (evento payments) no painel MP; testar compra real de R$ 49 com ele e reembolsar pelo fluxo.
3. FEITO 30/11 13h: busca com 6 tentativas (antes 4) e 5 s entre páginas. Causa: todos os 7 erros foram "Remote end closed connection" no /api/search; os 404 do registro oficial (≤11%) não seguram ramo. Conferir na rodada de 01/12 se os 5 ramos saem vendáveis.
   Bug corrigido junto: a retomada usava o mtime do arquivo, que no Actions é a hora do checkout. A rodada de 01/12 pularia EPI, escritório e construção com dados de 30/11. Agora usa `gerado_brt`.
4. FEITO 30/11 13h: clique em "Comprar" recusado vai para docs/indisponivel.html ("Nada foi cobrado" + volta à lista). A API sem Accept text/html segue em JSON. e2e 22/22 (rodar com `epi`; o padrão `mobiliario` não tem relatório).

## Atualização 30/11 ~17h (Mercado Pago)
- Tentei criar a aplicação MP pelo navegador embutido: formulário preenchido (Checkout Pro, API de Preferences, nome "Radar Licitacoes PNCP"; "Radar de Licitacoes" já existia na conta), mas o reCAPTCHA não carregou e a criação não concluiu. Não resolver CAPTCHA.
- Arthur está fazendo no Chrome dele: criar app, ativar credenciais de produção, webhook `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook` (só Pagamentos), e salvar MP_ACCESS_TOKEN e MP_WEBHOOK_SECRET em Supabase > Edge Functions > Secrets.
- Aviso do MP: "API de Preferences será descontinuada em breve". O código usa /checkout/preferences; planejar migração para API de Orders quando houver data.
- Quando Arthur disser "segredos prontos": redeploy NÃO é necessário (segredos entram como env); conferir `python radar.py status`, abrir uma página de ramo, comprar R$ 49 real com ele e reembolsar pela página do pedido.
