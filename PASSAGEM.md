# PASSAGEM DE CONVERSA — Licitações no Radar — 30/11/2026 ~20h30 (BRT)

## Objetivo
Começar a vender a assinatura (R$ 59,90/mês no cartão, Mercado Pago preapproval, renovação automática, painel com login por link no e-mail). Falta só a prova final: 1 assinatura real de teste feita pelo Arthur.

## Decisões já tomadas (não rediscutir)
- Assinatura só cartão, todos os ramos e estados; login sem senha (link no e-mail). Site no GitHub Pages a partir de `docs/` gerado por `site/build.py`.
- Visual = kit v4 (modelos em `site/kit/`); texto do kit corrigido para assinatura mensal (`CORRECOES` no build.py). Botões de crescimento só mudam com OK do Arthur. Nada de "robô". "Serviço independente, dados públicos do PNCP".
- Remetente de e-mail: `contato@carvalhomarketing.com.br` (Brevo, domínio autenticado com DKIM + DMARC; caixa de entrada fica no Zoho; SPF só Zoho, não precisa mexer).
- Não digitar segredos; avisar valor antes de gastar.

## Estado atual (tudo verificado)
- Site: kit v4 em todas as páginas; favicon (logo na aba) corrigido (commit eeab273); contraste da tela assinar corrigido (9d8c4c6); 8 setores no ar.
- Supabase segredos (todos salvos e conferidos): `MP_ACCESS_TOKEN`; `MP_WEBHOOK_SECRET` ("Simular notificação" do MP de produção às 23:01 UTC foi aceito: evento `real:...` em `radar.eventos`, sem `webhook_rejeitado`; o 404 "Payment not found" depois é normal, id falso 123456); `BREVO_API_KEY` (chave restrita: só E-mails transacionais); `RADAR_EMAIL_REMETENTE` (digest confere com `contato@carvalhomarketing.com.br`).
- Banco: nenhuma assinatura real ainda (`radar.assinaturas` ambiente real = 0 às 23:24 UTC).
- Brevo: conferir se o Arthur verificou o telefone (faixa roxa no topo do app.brevo.com); sem isso o Brevo não envia.

## Domínio próprio licitacoesnoradar.com.br (pronto)
- FEITO (30/11 ~21h BRT): no Registro.br (DNS do próprio Registro.br, servidores b.sec.dns.br/c.sec.dns.br), zona com 4 registros A em `licitacoesnoradar.com.br` → 185.199.108.153, .109.153, .110.153, .111.153 e CNAME `www` → `arthcarvalho-blip.github.io`. Conferido publicado no servidor autoritativo.
- FEITO (30/11 ~22h BRT): `site/build.py` com BASE no domínio e `docs/CNAME`; GitHub Pages com domínio próprio e HTTPS obrigatório (certificado aprovado, vence 28/02/2027, renova sozinho); www e github.io redirecionam. Função: padrão `const SITE` no index.ts trocado para o domínio (segredo RADAR_SITE recusado no painel; não é necessário). O deploy dessa linha fica com a sessão "Radar: assinatura real de teste (cont.)", que já editava o index.ts.

## Próximos passos (em ordem)
1. Arthur faz a assinatura real de teste: https://licitacoesnoradar.com.br/assinar.html (e-mail dele, cartão dele, R$ 59,90) → entra direto no painel → em aba anônima pede link de acesso pelo e-mail (deve chegar de contato@) → pede reembolso no painel.
2. Quando ele disser "feito": conferir no banco (SQL via MCP Supabase, projeto `sxezivabvpxklaiwkxgy`): `radar.registro` ambiente real, tipos `checkout_assinatura`, `venda_assinatura`, `link_pedido` (resultado `enviado` = ok; `falhou_XXX` = problema no Brevo; `email_nao_configurado` = segredo faltando), `reembolso`, `webhook_rejeitado`; `radar.eventos` id `real:%`; `radar.assinaturas` ambiente real. Colunas: registro(id, quando, ambiente, tipo, detalhe, custo_centavos); eventos(id, tipo, corpo, recebido, processado).
3. Relatar ao Arthur em PT-BR curto com prova; se tudo ok, dizer que pode começar a vender.

## Preferências do usuário
- PT-BR simples, sem jargão; fazer direto e até o fim; relatar com prova; mandar links diretos e passo a passo completo do que ficar com ele. Gasto: avisar valor antes.

## Cuidados
- Chave admin `~/.radar/admin.key`; segredos de teste `~/.radar/teste.json`; nunca no chat nem no git.
- Deploy de função pelo MCP exige o arquivo inteiro (verify_jwt=false).
- Tradução automática do Chrome quebra o painel do Supabase (pedir "Mostrar original").
- A chave do Brevo vence em 1 ano ou após 90 dias sem uso.

## Divulgação (atualizado 01/12/2026 ~0h BRT)
- Estratégia em `ESTRATEGIA-DIVULGACAO.md`. Lista: `prospeccao/empresas-radar.csv` (337, separador `;`, e-mails já filtrados: nada de Gmail/contador/nome de pessoa). Gerador: `python gerador/divulgacao.py prospeccao/empresas-radar.csv` → `prospeccao/whatsapp.html` (296 botões), `emails.csv`, `agenda.json` (80 e-mails, 10/15/20/25/10 por dia útil, 9h BRT de 01/12 a 07/12). `prospeccao/bloqueio.txt` = quem não recebe (e-mail ou domínio). Commit 4ec05df.
- Bird: domínio `editaisnoradar.com.br` VERIFICADO (envio, DKIM, DMARC, medição de cliques/aberturas; remetente e respostas = contato@editaisnoradar.com.br (ordem do Arthur 01/12); caixa no Bird mbx_01m8qrv12wetjtq4ssz3v68j7h RECEBENDO (Receiving ligado 00:36; teste 00:37 chegou, message_count 1). Conta Bird = arthorius_war@hotmail.com, workspace ws_01m75qdaqxe9j8rzjhvfxa1e2y; respostas: https://bird.com/dashboard/w/ws_01m75qdaqxe9j8rzjhvfxa1e2y). Modelo publicado `radar-frio-2` (copy nova aprovada pelo Arthur 01/12: assunto com nome curto + prazo, link grátis antes da oferta, pergunta final; marketing, link de saída do Bird). `radar-frio-1` aposentado.
- Os 8 agendados com o remetente antigo foram CANCELADOS. Nenhum e-mail frio agendado agora; os 77 estão em `agenda.json` (02/12 a 08/12; 5 inexistentes bloqueados em bloqueio.txt após verificação, `prospeccao/verificacao.csv`) já com o remetente novo (datas a partir de 01/12 9h: se passar da hora, rodar o gerador de novo). `agenda.json` já sai no formato de envio com modelo `radar-frio-2` e idempotency_key `radar-frio-2/<email>` em cada item. 1 teste enviado para contato@carvalhomarketing.com.br.
- WhatsApp: 282 botões (telefone repetido/contador fica fora, commit d3849d7).
- DECIDIDO (01/12 ~0h40): Arthur escolheu (a), menor risco de bloqueio (envio espaçado). Ele vai criar `.claude/settings.json` no projeto com `{"permissions":{"allow":["mcp__0844a5df-dc36-43bc-ba9b-7038dc647a93__email_send"]}}` (Claude não pode mexer nas próprias permissões). Quando ele disser "feito": conferir o arquivo, rodar o gerador de novo se as datas da agenda já passaram, e agendar os 80 com `email_send` (idempotency_key `radar-frio-2/<email>`), conforme `agenda.json`.
- Verificação da lista (e-mail existe/domínio aceita tudo/telefone válido) rodando na sessão "Radar: assinatura real de teste (cont.)"; nada é enviado.
- Bird grátis: 50/dia, 1.000/mês, custo R$ 0.
