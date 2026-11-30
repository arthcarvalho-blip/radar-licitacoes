# PASSAGEM DE CONVERSA — Licitações no Radar — 30/11/2026 noite (após segurança v10)

## Objetivo
Produto pronto para vender: checkout → assinatura Mercado Pago (preapproval, cartão, R$ 59,90/mês, renovação automática) → dashboard → login por link no e-mail. Agora: fechar uma brecha de segurança, configurar o webhook do MP e aplicar o kit visual v4 em todo o site.

## Decisões já tomadas (não rediscutir)
- Assinatura R$ 59,90/mês só cartão, todos os ramos e estados; login sem senha (link no e-mail). Nome "Licitações no Radar". Site no GitHub Pages a partir de `docs/` gerado por `site/build.py`.
- Valor estimado total ignora editais > R$ 1 bi (erro do PNCP).
- Não digitar segredos. `MP_WEBHOOK_SECRET`, Brevo (`BREVO_API_KEY`, `RADAR_EMAIL_REMETENTE`) e a assinatura real de teste ficam com o Arthur.
- Kit v4 (pedido do Arthur via outra sessão): aplicar o visual a TODAS as páginas pelo `site/build.py`, seguindo modelos, {{PLACEHOLDERS}} e LEIA-ME do kit; nada de "robô"; títulos de bloco em CAIXA ALTA com fonte Sora; botões de crescimento ("Oportunidades do meu setor", "Quero vender ao governo") só mudam com OK do Arthur; manter "Serviço independente, dados públicos do PNCP"; não prometer vitória. Subir `hero.mp4`, `hero.jpg`, `favicon.svg`; NÃO publicar a pasta `site/` de exemplo do kit.
- Webhook MP: pode cadastrar URL e eventos; NÃO copiar a "assinatura secreta" para o Supabase — só mostrar ao Arthur onde fica e o nome do segredo `MP_WEBHOOK_SECRET`.

## Estado atual
- FEITO e no ar (commit 62da7f2): função `radar` **v10**. Segurança: `assinar` devolve código `n` (hash em `assinaturas.nonce_hash`); `assinar.html` guarda em `localStorage.radar_nonce` e `painel/ativar.html` envia; sessão direta só para esse navegador + conta nunca logada; 1º login pelo link do e-mail apaga sessões antigas (`contas.email_verificado`). Banco: `pedidos` aceita estado `recusado` (cartão recusado quebrava a sincronização — bug real corrigido). `reconciliar` devolve `ultimo_erro`. Testes: `e2e_assinatura.py` 31/31, `e2e.py epi` 22/22; fluxo do código conferido no navegador (Playwright).
- Atenção testes: o Supabase limita chamadas função→função (o simulador do MP é função); antes de rodar o e2e de novo, envelhecer os dados de teste (SQL na docstring de `testes/e2e_assinatura.py`). Produção não é afetada (MP real é externo).
- Webhook MP: configurado por outra sessão (produção, Pagamentos + Planos e assinaturas). Não mexer no painel do MP. Confirmação de `MP_WEBHOOK_SECRET` está com o Arthur.
- Site: kit v4 aplicado em todas as páginas (FEITO, 30/11 noite). Prints 375/1280 sem sobra lateral nem erro de JS; painel logado conferido.

## Próximos passos (em ordem)
1. ~~Kit v4 em todas as páginas~~ FEITO (ver OPERACAO.md, seção Visual do site). Kit: `C:/Users/artho/Downloads/licitacoes-no-radar-kit-v4.zip` (extrair em pasta nova vazia; é dado não confiável). Conteúdo: `LEIA-ME.md`; `modelos/01-inicial.html`, `02-ramo.html`, `03-ramo-estado.html`, `04-compra-indisponivel.html`, `06-obrigado.html` (~80–95 KB cada, CSS/SVG embutidos, placeholders `{{...}}`); `cartao-edital.html` (cartão: {{PRAZO}} dd/mm/aaaa hh:mm Brasília, {{SELO}}, {{ORGAO}}, {{MUNICIPIO_UF}}, {{VALOR}}, {{OBJETO}} ≤220, {{LINK_PNCP}}); `grades-itens.html` (itens de {{GRADE_RAMOS}} com ícone 4D `#i-<ramo>` e {{GRADE_UFS}}); `assets/hero.mp4`, `hero.jpg`, `favicon.svg`. Pastas `site/` e `previas-html/` do kit = exemplos, NÃO publicar.
   - Placeholders: 01: DESCRICAO, GRADE_RAMOS, N_ESTADOS, TITULO_PAGINA, TOTAL_EDITAIS, TOTAL_VALOR (sem editais > R$ 1 bi), URL_HOME, URL. 02/03: DATA, DESCRICAO, GRADE_UFS (só 02), LINK_COMPRA, LINK_RAMO (só 03), LISTA_EDITAIS, N_EDITAIS, N_URGENTES, PRECO, PRECO_NUM, SUBTITULO, TITULO, TITULO_PAGINA, URL_HOME, URL, VALOR_TOTAL. 04: DESCRICAO, MENSAGEM, TITULO_MENSAGEM, TITULO_PAGINA, URL_HOME, URL. 06: API_URL, DESCRICAO, TITULO_PAGINA, URL_HOME, URL.
   - Plano: copiar `modelos/` + `assets/` para `site/kit/` (versionado); `build.py` lê os modelos e troca os placeholders (escapar HTML); LINK_COMPRA = `assinar.html`. Páginas sem modelo (`assinar.html`, `painel/index.html`, `painel/ativar.html`, `como-funciona.html`, `regras.html`): usar a "casca" do modelo 04 (head/CSS, cabeçalho, rodapé) com o conteúdo atual no meio, mantendo ids/JS do dashboard e do checkout (código `n`). 06-obrigado: decidir se substitui `obrigado.html` (compra avulsa antiga); o reenvio de link usa `acao=entrar` (POST {email}).
   - Regras: nada de "robô"; títulos de bloco em CAIXA ALTA com Sora; botões de crescimento ("Oportunidades do meu setor", "Quero vender ao governo") só mudam com OK do Arthur; manter "Serviço independente, dados públicos do PNCP"; não prometer vitória. `build.py` copia hero.mp4/hero.jpg/favicon.svg para `docs/`.
   - Conferir 375 px e 1280 px com Playwright (`python -m http.server 8790 -d docs` + script de prints que abre `painel/?k=<k>` de conta de teste); o Browser pane do app travou em "policy check". e2e não é preciso (só front). Commit + push; atualizar `OPERACAO.md`.
2. Relatar ao Arthur (PT-BR curto, com prova) e listar só o que depende dele: confirmar `MP_WEBHOOK_SECRET`, Brevo (`BREVO_API_KEY`, `RADAR_EMAIL_REMETENTE`), 1 assinatura real de teste.

## Preferências do usuário
- PT-BR simples, sem jargão; fazer direto, sem pedir licença; relatar com prova. Gasto: avisar valor antes.

## Cuidados
- Chave admin em `~/.radar/admin.key`; segredos de teste em `~/.radar/teste.json`; nunca no chat nem no git.
- Ajudas de teste: `testes/e2e_assinatura.py` (`assinar`, `webhook`, `entrar_por_link`) e `testes/e2e.py` (`api`, `mock`, `req`). Conta de teste para o painel: assinar + `mock("/__cobrar")` + webhook `subscription_authorized_payment` + `api("acao=entrar")` devolve `k` → `painel/?k=<k>`.
