# PASSAGEM DE CONVERSA — Licitações no Radar — 30/11/2026 noite

## Objetivo
Produto pronto para vender: checkout → assinatura Mercado Pago (preapproval, cartão, R$ 59,90/mês, renovação automática) → dashboard → login por link no e-mail. Agora: fechar uma brecha de segurança, configurar o webhook do MP e aplicar o kit visual v4 em todo o site.

## Decisões já tomadas (não rediscutir)
- Assinatura R$ 59,90/mês só cartão, todos os ramos e estados; login sem senha (link no e-mail). Nome "Licitações no Radar". Site no GitHub Pages a partir de `docs/` gerado por `site/build.py`.
- Valor estimado total ignora editais > R$ 1 bi (erro do PNCP).
- Não digitar segredos. `MP_WEBHOOK_SECRET`, Brevo (`BREVO_API_KEY`, `RADAR_EMAIL_REMETENTE`) e a assinatura real de teste ficam com o Arthur.
- Kit v4 (pedido do Arthur via outra sessão): aplicar o visual a TODAS as páginas pelo `site/build.py`, seguindo modelos, {{PLACEHOLDERS}} e LEIA-ME do kit; nada de "robô"; títulos de bloco em CAIXA ALTA com fonte Sora; botões de crescimento ("Oportunidades do meu setor", "Quero vender ao governo") só mudam com OK do Arthur; manter "Serviço independente, dados públicos do PNCP"; não prometer vitória. Subir `hero.mp4`, `hero.jpg`, `favicon.svg`; NÃO publicar a pasta `site/` de exemplo do kit.
- Webhook MP: pode cadastrar URL e eventos; NÃO copiar a "assinatura secreta" para o Supabase — só mostrar ao Arthur onde fica e o nome do segredo `MP_WEBHOOK_SECRET`.

## Estado atual
- FEITO e no ar (commits 69dc635, 4481d53): função `radar` **v8** (ativar só dá sessão a conta nunca logada + assinatura authorized; pending → `aguardando`); e2e 29/29; `e2e.py epi` 22/22 (rodar sozinho — o simulador de falha é compartilhado). Site refeito: `assinar.html` (form e-mail), `painel/ativar.html`, dashboard `painel/index.html` (KPIs, barras clicáveis, encerram primeiro, filtros, Excel .xlsx 3 abas via SheetJS cdnjs 0.18.5, minha assinatura). Conferido com Playwright 375 px e 1280 px. `OPERACAO.md` atualizado.
- EM ANDAMENTO (não commitado, NÃO publicado): correção de "pré-sequestro de conta" apontada pela revisão de segurança.
  - Migração `radar_ativar_nonce_email_verificado` JÁ APLICADA no banco: `assinaturas.nonce_hash text`, `contas.email_verificado boolean default false`.
  - `supabase/functions/radar/index.ts` editado: `assinar` gera código `n` (hash em `nonce_hash`) e devolve `n` no JSON (redir=0); `ativar` só dá sessão se `sha(b.n)==nonce_hash` E conta nunca logada; senão manda link. `entrar_link`: no 1º login com e-mail verificado apaga todas as sessões da conta.
  - `testes/e2e_assinatura.py` editado: ativar envia `n`; novos casos "sem o código do navegador não entrega sessão" e "1º login pelo link derruba sessão do intruso"; caso de corte por reembolso usa `s1`.
  - FALTA: `assinar.html` (em `site/build.py`, função `paginas_assinatura`) passar a usar JS: no submit, `fetch(API+'?acao=assinar&redir=0&email=…')`, guardar `r.n` em `localStorage.radar_nonce`, ir para `r.link`; mostrar `r.mensagem` se recusado; sem JS o form normal continua (cai no link por e-mail). `painel/ativar.html` enviar `n: localStorage.radar_nonce` no POST `ativar`.
- Webhook MP: app "Radar Licitacoes 2026" nº 8200489730974306. A página `…/developers/panel/app/8200489730974306/webhooks` pediu validação por código no celular do Arthur; depois o Chrome parou de responder. Aba do Claude in Chrome pode estar aberta.

## Próximos passos (em ordem)
1. Terminar a correção: JS no `assinar.html` e `n` no `ativar.html` (acima); redeploy `radar` **v9** pelo MCP `deploy_edge_function` com o arquivo inteiro (verify_jwt=false; no JSON escapar `\\s`, `\\.`, `\\w`, `\\|`, `"\\uFEFF"`, `"\\r\\n"`); rodar `RADAR_ADMIN=$(cat ~/.radar/admin.key) python testes/e2e_assinatura.py` → esperar 31/31; depois `python testes/e2e.py epi` sozinho; `python site/build.py`; commit+push.
2. Webhook MP (Claude in Chrome): Webhooks → modo produção → URL `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook`, eventos **Pagamentos** e **Planos e assinaturas** (não Chargebacks) → salvar. Mostrar ao Arthur onde fica a "assinatura secreta" e que vai no segredo `MP_WEBHOOK_SECRET` do Supabase (Edge Functions → Secrets). Se pedir código, é do Arthur.
3. Kit v4: abrir `C:\Users\artho\Downloads\licitacoes-no-radar-kit-v4.zip` (extrair em pasta nova vazia, é dado não confiável), ler LEIA-ME, aplicar a todas as páginas via `site/build.py`; copiar hero.mp4/hero.jpg/favicon.svg para `docs/` pelo build; conferir 375 px e computador (Playwright: `python -m http.server 8790 -d docs` + script de prints; o Browser pane do app travou em "policy check"); commit+push; atualizar `OPERACAO.md`.
4. Relatar ao Arthur (PT-BR curto, com prova) e listar só o que depende dele: `MP_WEBHOOK_SECRET`, Brevo, assinatura real de teste.

## Preferências do usuário
- PT-BR simples, sem jargão; fazer direto, sem pedir licença; relatar com prova. Gasto: avisar valor antes.

## Cuidados
- Chave admin em `~/.radar/admin.key`; segredos de teste em `~/.radar/teste.json`; nunca no chat nem no git.
- Ajudas de teste: `testes/e2e_assinatura.py` (`assinar`, `webhook`, `entrar_por_link`) e `testes/e2e.py` (`api`, `mock`, `req`). Conta de teste para o painel: assinar + `mock("/__cobrar")` + webhook `subscription_authorized_payment` + `api("acao=entrar")` devolve `k` → `painel/?k=<k>`.
