# PASSAGEM — Radar de Licitações: cartão recusado, painel de acessos, pagamento (01/12/2026)

## Pronto (verificado)
- Mercado Pago ativo em produção: app "Radar Licitacoes 2026" (nº 8200489730974306). Segredos MP_ACCESS_TOKEN e MP_WEBHOOK_SECRET estão salvos no Supabase sxezivabvpxklaiwkxgy. `acao=comprar` cria um checkout real (200).
- Preço R$ 49 (radar.config preco_centavos=4900, site/build.py, financeiro/modelo.py, OPERACAO.md), commit 9fc8397. Pesquisa de mercado: alertas custam R$ 39–45/mês (Alerta Licitação, Atlas Público); não há planilha avulsa concorrente.
- Boleto fora do checkout (payment_methods.excluded_payment_types ticket). Pix não aparece: a conta MP não tem chave Pix (Arthur cadastra no app MP: Seu perfil > Pix > Minhas chaves).
- Site com visual novo publicado (ef671bc). Arthur achou "horrível" e quer refazer do zero: prompt em site/PROMPT-DESIGN.md para a aba de conversa; ele vai trazer 4 modelos HTML com {{PLACEHOLDERS}} para ligar no build.py no mesmo URL.
- Recusa de compra pelo navegador leva a docs/indisponivel.html; e2e 22/22 (`RADAR_ADMIN=$(cat ~/.radar/admin.key) python testes/e2e.py epi`).
- Gerador: retomada por gerado_brt (não mtime); busca PNCP com 6 tentativas (79d1183). Tarefa agendada única "radar-conferir-rodada-01-12" às 10h30 BRT de 01/12 confere as rodadas.
- OUTRAS SESSÕES mexeram na função `radar`: há ação `assinar` e checkout_assinatura (preapproval). O index.ts do repo pode estar mais novo que o desta conversa. Antes de publicar a função de novo, faça `git pull` e publique o arquivo do repo, nunca uma cópia antiga.

## Problema 1: Mercado Pago recusa os cartões do Arthur
- radar.eventos: payment.created 192722289502 (01/12 17:07 UTC, user_id vendedor 3833546168) e subscription_authorized_payment 7034496742. Nenhum radar.pedidos real aprovado.
- Hipótese principal: o pagador é o próprio vendedor (mesma conta, e-mail ou CPF do MP) → cc_rejected_high_risk / "não pode pagar a si mesmo". Conta recém-ativada também aumenta a recusa.
- Para confirmar: ler status e status_detail do pagamento 192722289502 na API do MP (GET /v1/payments/{id}) sem expor o token. Caminho: ação admin na função (ex.: `acao=pagamento&id=` com x-radar-admin) devolvendo só status, status_detail, payment_method_id e payer.id (sem dados sensíveis); ou o painel do MP (Atividade) no Chrome do Arthur. Publicar a partir do index.ts atual do repo.

## Problema 2: painel de acessos após o envio de e-mails/WhatsApp
- O site (GitHub Pages) não tem contagem de acessos. Criar contador próprio e grátis: tabela radar.visitas (página, ramo, uf, utm_source/utm_campaign, referrer, dia, hash do IP+UA do dia, sem IP cru), registrada por `acao=visita` (POST leve) chamado por script no build.py; links de e-mail/WhatsApp com ?utm_source=email|whatsapp&utm_campaign=<data>.
- Painel: artifact/página com visitas por dia, por origem (e-mail, WhatsApp, Google, direto), por página, cliques em "Comprar" (radar.registro checkout) e vendas. Descobrir em PASSAGEM.md e nas outras sessões onde e quando os e-mails e WhatsApp foram enviados, para usar a data como marco.

## Problema 3: alternativa de pagamento se o MP continuar falhando
- Só trocar se, depois do teste com outro pagador, o MP continuar recusando. Candidatos sem mensalidade: Asaas (Pix + cartão, API, webhook) e Stripe BR (cartão + Pix). Manter a regra: confirmar pagamento só pela API do provedor.

## Próximo passo
1. Confirmar o status_detail do pagamento 192722289502 (ação admin ou painel MP). Se a causa for "pagador = vendedor", pedir a outra pessoa para pagar R$ 49 e depois reembolsar pela página do pedido.
2. Montar o contador de visitas e o painel (Problema 2) e entregar o link ao Arthur.
3. Se o MP continuar recusando com outro pagador, implementar o Asaas (Problema 3).
4. Quando o Arthur trouxer os modelos HTML do novo design, ligá-los ao site/build.py e publicar no mesmo URL.

Pendências do Arthur (só ele): cadastrar a chave Pix no MP; fazer o teste com outro pagador; trazer os modelos do design.

## ATUALIZAÇÃO 01/12/2026 ~14h30 BRT (sessão de pagamento, cont.)
- Função `radar` v17 publicada a partir do repo (pull feito; v16 = commit a9a0aa5). Novas ações: `consultar_mp` (admin; devolve só status/status_detail/método, nunca dado pessoal nem token), `visita` (pública, contador do site) e `acessos` (painel; chave só de leitura, hash em radar.config `painel_sha`, chave em `~/.radar/painel.key`).
- Problema 1 CONFIRMADO: pagamento 192722289502 = `rejected / cc_rejected_high_risk` (antifraude do MP), Mastercard crédito, R$ 59,90 da assinatura; authorized_payment 7034496742 = recycling → assinatura dd14a2ed… cancelada pelo MP. NÃO é "pagador = vendedor" (payer ≠ collector). O cartão é válido: validação de R$ 0 (192593404540, card_validation) foi aprovada em 30/11. Causa típica: conta vendedora nova + compra do próprio dono (mesmo aparelho/rede/dados da conta vendedora). Teste certo: outra pessoa, em outro aparelho/rede, logada na conta MP dela.
- Problema 2 FEITO: tabela radar.visitas (pagina, origem, ref, visitante = hash de IP+navegador+dia com sal; sem IP cru). Script `RASTRO` em site/build.py vai em todas as páginas do kit (sendBeacon). Origem = utm_source, senão site de onde veio (busca/social/email/whatsapp/outro site), senão "direto"; guardada na aba. Links novos: e-mail `?utm_source=email` (gerador/divulgacao.py), WhatsApp `?utm_source=whatsapp` (gerador/whatsapp_diario.py acrescenta no button_url). Os 159 e-mails JÁ agendados no Bird não têm a marca: chegam como "direto". Painel: https://licitacoesnoradar.com.br/acessos.html#k=<conteúdo de ~/.radar/painel.key> (marcos de envio no próprio HTML, `site/acessos.html`). 1 visita de teste (página /teste-painel, origem teste) ficou na tabela (o DELETE foi recusado pela permissão); apagar quando puder.

## ATUALIZAÇÃO 01/12/2026 ~21h BRT — e-mails do Bird no painel
- Função `radar` v18: ação admin `emails_bird` (grava o estado de cada e-mail frio em radar.emails_bird: id, campanha, ramo, uf, link, para_hash, enviado, status, entregues, aberturas, cliques; sem endereço) e `acessos` devolve `email` (por dia e por ramo/UF). Painel acessos.html ganhou o bloco "E-mail (Bird)".
- Robô sem IA `gerador/cliques_bird.py` (só leitura no Bird; não mexe nos agendados). Autoteste: `python gerador/cliques_bird.py --teste`. Log em prospeccao/cliques-bird-log.txt.
- BLOQUEIOS: (1) a chave ~/.radar/bird.key NÃO tem o escopo `emails:read` (Bird E02035). O robô usa ~/.radar/bird-email.key se existir. (2) A criação da tarefa do Windows "Radar cliques e-mail" (de hora em hora) foi recusada pela permissão do Claude; falta criar.
- Carga inicial feita uma vez com os dados reais lidos pelo conector do Bird (mesma função `linha()` do robô): 10 enviados/entregues da campanha radar-frio-2 em 01/12, 1 aberto (informática/RS), 0 cliques. Os outros 2 "entregues" do Bird são testes internos (campanha teste/sem campanha) e ficam fora.
- 02/12: tarefa do Windows "Radar cliques e-mail" CRIADA (schtasks, de hora em hora). Criar a chave do Bird pelo Claude foi recusado pela permissão: Arthur cria em app.bird.com > Settings > API keys (escopo emails:read) e salva em C:\Users\artho\.radar\bird-email.key. Até lá o robô para com InsufficientScope (log em prospeccao/cliques-bird-log.txt). DELETE das 3 visitas de teste recusado de novo.
- 02/12 11h52: chave emails:read salva em ~/.radar/bird-email.key; robô rodou: 54 enviados, 53 entregues, 23 abertos, 1 clicado. A chave apareceu num erro dentro da conversa do Claude: recomendado trocar. Robô agora recusa arquivo que não seja só a chave.
