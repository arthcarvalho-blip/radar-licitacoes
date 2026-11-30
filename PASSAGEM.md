# PASSAGEM DE CONVERSA — Licitações no Radar: assinatura automática + dashboard — 30/11/2026 ~21h BRT

## Objetivo
Deixar o produto pronto para trazer clientes: checkout bonito → assinatura no Mercado Pago com **renovação automática no cartão** → acesso a um **dashboard** (mesmo visual do site, números de impacto, filtros, botão Baixar Excel) → login por **link no e-mail**. Reembolso/chargeback cortam o acesso na hora.

## Decisões já tomadas (não rediscutir) — Arthur, 30/11
- **Assinatura automática** (Mercado Pago "Assinaturas"/preapproval, só cartão): R$ 59,90/mês (`radar.config.preco_assinatura_centavos=5990`), cobra todo mês até o cliente cancelar. Todos os ramos e estados. O site deve dizer que a renovação é automática. Pix fica fora.
- **Login por link no e-mail, sem senha** (e-mail informado no checkout = e-mail da conta).
- Nome novo: **"Licitações no Radar"**; domínio pretendido licitacoesnoradar.com.br (não registrado; seguir no GitHub Pages `https://arthcarvalho-blip.github.io/radar-licitacoes/`).
- Kit visual v4 (`licitacoes-no-radar-kit-v4.zip`: modelos com {{PLACEHOLDERS}}, hero.mp4/jpg, favicon, cartao-edital.html, grades-itens.html, LEIA-ME.md) — o Arthur vai salvar em `C:\Users\artho\Downloads`. Ainda NÃO estava lá. Regras do kit: nada de "robô" no site; títulos de bloco em CAIXA ALTA com fonte Sora; não prometer vitória; manter "Serviço independente, dados públicos do PNCP"; botões curtos de crescimento ("Oportunidades do meu setor", "Quero vender ao governo") — não mudar sem o Arthur.
- O total de valor estimado ignora editais acima de R$ 1 bi (há um erro do PNCP de R$ 893 bi que distorce).
- Não digitar segredos (token MP, segredo do webhook, chave Brevo): o Arthur cola no painel do Supabase.

## Estado atual
- FEITO e no ar (Supabase `sxezivabvpxklaiwkxgy`, esquema `radar`):
  - Migração `radar_assinatura_recorrente`: `contas.senha_hash` opcional; tabelas `assinaturas(conta_id, ambiente, ref, preapproval_id, status, proximo_pagamento)` e `links_acesso(token_hash, conta_id, expira, usado)`; `pedidos.assinatura_id`; preço 5990.
  - Função `radar` **v7** e `radar-mpmock` **v5** (deploy pelo MCP com o arquivo inteiro; CLI sem login). Rotas: `assinar` (GET `?email=`; cria preapproval pending, redireciona ao `init_point`; back_url `painel/ativar.html`), `ativar` (POST `{preapproval_id}`, dá sessão 1 vez), `entrar` (POST `{email}` → link por e-mail; resposta igual exista ou não a conta; em teste devolve `k`), `entrar_link` (POST `{k}` → sessão), `sair`, `conta` (traz `renovacao{status,proximo_pagamento}` e pagamentos com `pode_reembolsar`), `dados`, `cancelar` (cancela no MP; acesso segue até o fim do mês pago), `reembolso_assinatura` (estorna + cancela renovação), `reconciliar` (admin). Acesso = pagamento approved com janela própria (data + 30 + 3 dias). Webhook trata `payment`, `subscription_preapproval`, `subscription_authorized_payment`.
  - Teste `testes/e2e_assinatura.py`: **25/26** contra a v7. A falha ("minha conta mostra renovação automática") **já está corrigida no arquivo local** (`supabase/functions/radar/index.ts`, aviso `subscription_authorized_payment` chama `sincronizarAssinatura(ap.preapproval_id)`), MAS **falta o redeploy** (v8). Commit 682854e.
  - Site no ar: `assinar.html`, `painel/ativar.html`, `painel/index.html` ainda do modelo ANTIGO (pagamento avulso + e-mail/senha). Precisam ser refeitos. `diario.yml` já tem o passo `reconciliar`.
- Arquivos: `site/build.py` (`PRECO` linha 12; `FORM_CSS` + `paginas_assinatura(dados)` linhas ~109–229; textos antigos com "Pix", "senha", "Sem renovação automática" nas linhas 105, 123–139, 142–224, 266–282), `supabase/functions/radar/index.ts`, `supabase/functions/radar-mpmock/index.ts`, `testes/e2e_assinatura.py`, `OPERACAO.md`. Prévia local: `.claude/launch.json` nome `docs` (porta 8765, não versionado).

## Próximos passos (em ordem)
0. **Segurança (crítico, antes de abrir vendas):** `ativar` hoje dá sessão para a conta do e-mail digitado no checkout — quem digitar o e-mail de outra pessoa entra na conta dela. Corrigir em `rotaAssinatura`: em `assinar`, marcar na assinatura se a conta foi criada agora (ex.: coluna `conta_nova boolean`) e, se a conta já existia, apagar as sessões antigas dela (`delete from radar.sessoes where conta_id=...`); em `ativar`, só dar sessão se `conta_nova` e status `authorized`; senão responder "enviamos um link para seu e-mail" (chamar `linkDeAcesso` + `avisarPorEmail`). Adicionar caso no e2e.
1. Redeploy da função `radar` (v8) com o arquivo local inteiro; rodar `RADAR_ADMIN=$(cat ~/.radar/admin.key) python testes/e2e_assinatura.py` → esperar 26/26. Rodar `python testes/e2e.py epi` em segundo plano (compra avulsa antiga não pode quebrar).
2. Refazer em `site/build.py`: `PRECO="R$ 59,90/mês"`; marca "Licitações no Radar"; textos com renovação automática no cartão e cancelamento pelo painel, sem Pix/senha.
   - `assinar.html`: checkout bonito com campo de e-mail → `GET {API}?acao=assinar&email=...`; aviso `?erro=email`.
   - `painel/ativar.html`: lê `preapproval_id`, POST `ativar`, guarda `radar_sessao` no localStorage, vai para `painel/`; se `ja_ativado`, mostra "pedir link".
   - `painel/index.html` = **dashboard** no visual do site: cartões grandes (editais abertos, valor estimado "R$ X mi/bi" sem outliers > R$ 1 bi, encerram em 7 dias, estados, órgãos), barras por ramo e top estados (clicáveis = filtro), "Encerram primeiro", lista com filtros (ramo, UF, texto, ordenar), links "Ver no PNCP" e "Enviar proposta" (`link_sistema_origem`), botão **Baixar Excel (.xlsx)** via SheetJS cdnjs `xlsx/0.18.5` (abas Editais com autofiltro e links, Resumo, Como usar); "Minha assinatura": status, próxima cobrança, cancelar renovação, reembolso, sair. Login: e-mail → `entrar`; `?k=` → `entrar_link`. Estado "aguardando 1ª cobrança" (402 com assinatura) re-tenta a cada 10 s.
   - Conferir no Browser pane (375 px e computador) com conta de teste: `api("acao=assinar&redir=0&email=...")` + `mock("/__cobrar",{preapproval_id})` + webhook `subscription_authorized_payment` + `entrar` (teste devolve `k`) → abrir `painel/?k=<k>` (ajudas em `testes/e2e_assinatura.py`).
3. Commit e push; atualizar `OPERACAO.md`.
4. Mercado Pago (o Arthur deixou o painel do MP aberto e autorizou fazer as configurações): "Suas integrações" → aplicação → Webhooks (produção): URL `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook`, eventos **Pagamentos** e **Planos e assinaturas** (não marcar Chargebacks: manda outro tipo de id). O Arthur copia a "assinatura secreta" para o segredo `MP_WEBHOOK_SECRET` no Supabase (não digitar segredo por ele).
5. Pendências do Arthur: (a) `MP_WEBHOOK_SECRET`; (b) e-mail: conta Brevo grátis + segredos `BREVO_API_KEY` e `RADAR_EMAIL_REMETENTE` (sem isso o link de login não chega; o brief sugeria Bird, decisão dele); (c) 1 assinatura real de R$ 59,90 no cartão dele + cancelar/reembolsar pelo painel; (d) salvar o kit v4 em Downloads.
6. Depois: aplicar o kit v4 (modelos e placeholders `{{TOTAL_VALOR}}`, `{{N_ESTADOS}}`, `{{API_URL}}`…); domínio quando o Arthur decidir.

## Preferências do usuário
- Português (BR), simples, sem jargão; fazer direto, sem pedir licença; relatar com prova (testes, prints).
- Gasto: informar o valor antes. Não comprar domínio sem ok.
- Panorama dos projetos: `C:\Users\artho\Downloads\PROJETOS.md`.

## Não incluir / cuidados
- Chave admin em `~/.radar/admin.key`; token do simulador e segredo do webhook de teste em `~/.radar/teste.json`; segredos do MP só no Supabase.
- Deploy pelo MCP exige o arquivo inteiro; no CSV use `"\uFEFF"` (escape), nunca o caractere literal.
- Contas de teste `teste-…@exemplo.invalid` ficam em `radar.contas` (inofensivas).

## Atualização — 30/11/2026 noite (commit 69dc635)
- Passos 0–3 FEITOS: `ativar` só dá sessão a conta que nunca entrou e com assinatura `authorized` (pending → "aguardando"; conta já usada → link no e-mail). Não apagamos sessões antigas no `assinar` (seria um jeito de derrubar o login de outra pessoa). Função `radar` **v8** no ar; `e2e_assinatura.py` 29/29; `e2e.py epi` 22/22 (rodar sozinho: o simulador de falha é compartilhado).
- Site refeito (`site/build.py`): assinar.html com e-mail, painel/ativar.html, dashboard painel/index.html com Excel .xlsx (3 abas). Conferido com Playwright em 375 px e 1280 px (sem rolagem lateral, sem erro de JS). O Browser pane do app travou em "policy check"; usar `scratchpad/prints.py` (Playwright) como alternativa.
- Passo 4 PENDENTE: o painel do MP pediu validação por código no celular do Arthur antes de abrir Webhooks (app "Radar Licitacoes 2026", nº 8200489730974306). Depois da validação: Webhooks → modo produção → URL `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook`, eventos Pagamentos + Planos e assinaturas → salvar → copiar a assinatura secreta para `MP_WEBHOOK_SECRET` no Supabase.
