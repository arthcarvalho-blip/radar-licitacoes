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

## Domínio próprio licitacoesnoradar.com.br (em andamento)
- FEITO (30/11 ~21h BRT): no Registro.br (DNS do próprio Registro.br, servidores b.sec.dns.br/c.sec.dns.br), zona com 4 registros A em `licitacoesnoradar.com.br` → 185.199.108.153, .109.153, .110.153, .111.153 e CNAME `www` → `arthcarvalho-blip.github.io`. Conferido publicado no servidor autoritativo.
- FALTA (fazer antes do passo 1 abaixo):
  a. `site/build.py`: `BASE = "https://licitacoesnoradar.com.br"` e gravar `docs/CNAME` com `licitacoesnoradar.com.br` (o build apaga `docs/` a cada execução, então o CNAME tem de ser escrito pelo build). Conferir links absolutos, `robots.txt`, `sitemap.xml`, canonical e o favicon (usa BASE).
  b. GitHub Pages: domínio próprio `licitacoesnoradar.com.br` (`gh api -X PUT repos/arthcarvalho-blip/radar-licitacoes/pages -f cname=licitacoesnoradar.com.br`) e, quando o certificado sair, ligar "Enforce HTTPS" (`-F https_enforced=true`). Conferir https://licitacoesnoradar.com.br e https://www.licitacoesnoradar.com.br.
  c. Função `radar`: usa `RADAR_SITE` (padrão github.io/radar-licitacoes) nos back_url do MP e nos links do e-mail. Criar o segredo/variável `RADAR_SITE=https://licitacoesnoradar.com.br` no Supabase (não é segredo; pode usar `create_edge_function_secret` do MCP) e conferir CORS/origem se a função restringir. O endereço antigo github.io redireciona para o domínio.
  d. Atualizar `OPERACAO.md`; commit e push; relatar ao Arthur com prova (site abrindo no domínio com cadeado).

## Próximos passos (em ordem)
1. Arthur faz a assinatura real de teste: https://arthcarvalho-blip.github.io/radar-licitacoes/assinar.html (e-mail dele, cartão dele, R$ 59,90) → entra direto no painel → em aba anônima pede link de acesso pelo e-mail (deve chegar de contato@) → pede reembolso no painel.
2. Quando ele disser "feito": conferir no banco (SQL via MCP Supabase, projeto `sxezivabvpxklaiwkxgy`): `radar.registro` ambiente real, tipos `checkout_assinatura`, `venda_assinatura`, `link_pedido` (resultado `enviado` = ok; `falhou_XXX` = problema no Brevo; `email_nao_configurado` = segredo faltando), `reembolso`, `webhook_rejeitado`; `radar.eventos` id `real:%`; `radar.assinaturas` ambiente real. Colunas: registro(id, quando, ambiente, tipo, detalhe, custo_centavos); eventos(id, tipo, corpo, recebido, processado).
3. Relatar ao Arthur em PT-BR curto com prova; se tudo ok, dizer que pode começar a vender.

## Preferências do usuário
- PT-BR simples, sem jargão; fazer direto e até o fim; relatar com prova; mandar links diretos e passo a passo completo do que ficar com ele. Gasto: avisar valor antes.

## Cuidados
- Chave admin `~/.radar/admin.key`; segredos de teste `~/.radar/teste.json`; nunca no chat nem no git.
- Deploy de função pelo MCP exige o arquivo inteiro (verify_jwt=false).
- Tradução automática do Chrome quebra o painel do Supabase (pedir "Mostrar original").
- A chave do Brevo vence em 1 ano ou após 90 dias sem uso.
