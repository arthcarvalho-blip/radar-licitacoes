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

## ATUALIZAÇÃO 01/12/2026 ~11h50 BRT (vale acima do que estiver em conflito)
- Ordem do Arthur: NADA do nome dele nos e-mails. Remetente = "Licitações no Radar" <contato@editaisnoradar.com.br>. Modelo `radar-frio-2` versão 2 publicada (emv_01m8s133rsehqrrh3ypaqke0dv), assinatura "Equipe Licitações no Radar". `gerador/divulgacao.py` já corrigido (remetente e assinatura). O WhatsApp ainda diz "Aqui é o Arthur" (sai do celular dele; confirmar com ele se tira também).
- E-mails de HOJE: 10 agendados no Bird, 14:50–15:26 UTC (11h50–12h26 BRT), chave `radar-frio-2-hoje/<email>`, remetente novo (nutricionale, somalages, kdepis, blusafeepi, maxipapelaria, darlu, liceri, modilac, serramobileexpo, rdpapel). As versões de 02/12 desses 10 foram canceladas.
- A sessão "Pesquisa de empresas para o Radar" (local_267ef682) estava agendando o resto (03/12 em diante, ~16+ já criados com "Arthur —" no remetente e modelo antigo, travado). Mandei recado: cancelar e reagendar com remetente novo, chave `radar-frio-2-v2/<email>`. CONFERIR com `email_list` tag `campanha:radar-frio-2` status scheduled: nenhum agendado pode ter "Arthur" no from nem template_version antigo (emv_01m8r0rjfketbt4qe2md62g458). Total esperado: 77, sem duplicado por e-mail.
- `prospeccao/planilha-envio.xlsx` (gerador `gerador/planilha_envio.py`): aba E-mails (77) e WhatsApp (281: 121 celular, 160 fixo; números com 9 já corrigidos). Os horários da aba E-mails/`agenda.json` foram mexidos por mim e podem não bater com o Bird; refazer a planilha depois de conferir o Bird.
- WhatsApp mais rápido: Arthur perguntou. Opções: (a) planilha com botão (grátis, ~20 s cada); (b) WhatsApp Business API pelo Bird (whatsapp_send): precisa número + modelo aprovado pela Meta, custa por mensagem (categoria marketing BR, conferir preço com a tool `pricing` e AVISAR O VALOR antes); (c) robô no WhatsApp pessoal = risco de banir o número, não fazer.
- Pendente do Arthur: assinatura real de teste (passo 1 acima) e dizer "feito".

## ATUALIZAÇÃO 01/12/2026 ~12h30 BRT (Bird conferido)
- Quem agendou os 77 com "Arthur —" foi a sessão do domínio (local_d95b3524), não a local_267ef682. Ela não mexe mais no Bird; Bird e lista nova ficam com a sessão "assinatura real de teste".
- 67 agendados com "Arthur —" CANCELADOS e reagendados (mesmo dia/hora, modelo radar-frio-2 versão emv_01m8s133rsehqrrh3ypaqke0dv, chave `radar-frio-2-v2/<email>`). Conferido no email_list: 68 scheduled, todos "Licitações no Radar", versão nova, sem duplicado (03/12: 34, 04/12: 26, 07/12: 7, 01/12: 1) + hoje 7 delivered + 2 deferred (maxipapelaria, darlu; servidor deles tentando de novo) = 77.
- `prospeccao/agenda.json` refeito com os horários reais do Bird; `planilha-envio.xlsx` refeita (77 e-mails, 281 WhatsApp).
- Lista nova `prospeccao/contatos-email-whatsapp.csv` (262): ordem do Arthur "não tire os e-mails, só os repetidos e confirme os WhatsApp". 75 já estão nos 77 → fora. Sobra `prospeccao/contatos-novos.csv` (187; 113 com e-mail, 141 com telefone, 137 celular; coluna `tel_ja_na_lista_whatsapp` = 101 já estão na lista antiga). Nenhum agendado ainda.
- Checar WhatsApp: Bird lookup custa US$ 0,005 base + US$ 0,007 "presence" por número (a página não garante que "presence" = WhatsApp). 141 números ≈ US$ 1,70. Esperando OK do Arthur.
- WhatsApp pela API do Bird (marketing BR): US$ 0,0675 por mensagem → 281 ≈ US$ 19 (121 celulares ≈ US$ 8,20). Exige número próprio, verificação na Meta, modelo aprovado e, pela regra da Meta, contato que aceitou receber (lista fria arrisca bloqueio do número).

## ATUALIZAÇÃO 01/12/2026 ~13h30 BRT
- Arthur: (1) WhatsApp assina "Equipe Licitações no Radar", sem o nome dele: `gerador/divulgacao.py` corrigido, `prospeccao/whatsapp.html` refeito = 282 antigos + 18 novos da lista nova (300; planilha 299 válidos). (2) "pode gastar" na checagem de WhatsApp (~US$ 1,70 por 141 números), MAS o Bird recusou: E22001 "Insufficient balance" (carteira sem saldo, nada cobrado). Arthur precisa pôr saldo no Bird (Billing); números em `prospeccao/fones-novos.txt`; chamar lookup_phone_number com type ["presence"], chave `radar-lookup/<numero>`. (3) "use o limite grátis todos os dias": 50 e-mails por dia.
- 92 e-mails novos (Gmail/Hotmail mantidos por ordem do Arthur; 17 da lista sem edital aberto na UF hoje ficaram fora) agendados com chave `radar-frio-2-v2/<email>` (`prospeccao/agenda-novos.json`, resultado em `agenda-novos-resultado.json`). Bird conferido: 159 scheduled (02/12: 50, 03/12: 50, 04/12: 50, 07/12: 9), todos "Licitações no Radar", versão emv_01m8s133rsehqrrh3ypaqke0dv, sem duplicado + 10 de hoje = 169. `agenda.json` = 169; `planilha-envio.xlsx` = 169 e-mails / 299 WhatsApp.
- Próximo: 07/12 tem só 9 → sobra 41 vagas/dia a partir de 07/12 para lista nova que chegar.
- (~14h BRT) Arthur pôs saldo no Bird. Lookup "presence" dos 141 telefones da lista nova feito (`prospeccao/fones-lookup.csv`): 136 celular, 4 fixo, 1 desconhecido; 107 linha ativa, 34 sem resposta. ATENÇÃO: isso mostra linha ativa na operadora, NÃO se tem WhatsApp (o Bird não tem checagem de WhatsApp). Planilha aba WhatsApp ganhou coluna "Linha (Bird)" (119 casaram com a planilha).

## ATUALIZAÇÃO 01/12/2026 ~13h50 BRT — WhatsApp pelo Bird
- Arthur não quer clicar um por um. O Bird já tem o WhatsApp dele conectado (coexistência com o app Business): wan_01m75rzxh6ermsh92931m636ph, número fora do repositório, WABA 198799051695778, limite tier_2k.
- Modelo de marketing `radar_editais_ramo` (wat_01m8s7x409e9nsjqhma57db0r3, versão wav_01m8s7x40bfaes202314m4kqzp) enviado para a Meta às 16:45 UTC, status pending. Variáveis: empresa, ramo, editais, uf, button_url (ex.: `alimentos/sp.html`); assinado "Equipe Licitações no Radar"; botões "Ver editais de hoje" e "Não quero receber".
- Lista pronta: `prospeccao/whatsapp-envio.json` (299; 137 celulares, 90 com linha ativa). Preço BR marketing US$ 0,0675/mensagem: 137 celulares ≈ US$ 9,25. NÃO ENVIAR sem OK do Arthur ao valor. Enviar com whatsapp_send (template slug radar_editais_ramo, from o número dele), ativos primeiro, espaçado.
- ORDEM DO ARTHUR (01/12 ~14h): WhatsApp no máximo 30 por dia (30 hoje, 30 amanhã...), NUNCA tudo de uma vez (risco de bloquear o número dele). Modelo ainda pending na Meta às 16:5x UTC; nada enviado. Ele perguntou por opção mais barata (aguardando resposta dele).
- DECIDIDO: WhatsApp pelo Bird, 30/dia. Robô sem IA `gerador/whatsapp_diario.py` (só celular, só dia útil, espaçado 1–2,5 min, para em erro de chave/modelo ou 3 erros seguidos; estado `prospeccao/whatsapp-enviados.json`, log `prospeccao/whatsapp-log.txt`). Tarefa do Windows "Radar WhatsApp 30 por dia": diária 9h, repete de hora em hora até ~17h30 (cada rodada completa o que falta para 30). Falta: Arthur criar chave de API no Bird (escopo WhatsApp escrita) e salvar em `C:\Users\artho\.radar\bird.key`; e a Meta aprovar o modelo (pending). Sem os dois, o robô só registra no log e não envia.
- (01/12 ~14h15) Arthur escolheu B: WhatsApp GRÁTIS, ele mesmo clica 30 por dia na planilha (`prospeccao/planilha-envio.xlsx`, aba WhatsApp, linha ativa primeiro) ou em `prospeccao/whatsapp.html`. Tarefa do Windows "Radar WhatsApp 30 por dia" DESATIVADA (schtasks /DISABLE); robô `whatsapp_diario.py` fica guardado, sem chave. Modelo na Meta pode ficar pendente, não custa nada. Nenhum plano do Bird zera o custo: a taxa da Meta (US$ 0,0625/marketing BR) vale em todos; planos só dão desconto na parte do Bird.
- (01/12 ~14h30) Arthur criou e salvou a chave do Bird (`~/.radar/bird.key`, bk_us1_, escopo WhatsApp escrita; testada com GET 200, nada enviado). Envio automático RELIGADO: tarefa "Radar WhatsApp 30 por dia" ATIVA. Robô agora para a rodada sem marcar contato em qualquer recusa (ex.: modelo ainda pendente na Meta) e tenta na hora seguinte. Custo aprovado pelo Arthur: 30/dia, ~US$ 2/dia, 137 celulares (~US$ 9,25).
