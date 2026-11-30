# PASSAGEM DE CONVERSA — Radar de Licitações: assinatura R$ 59/mês — 30/11/2026 ~16h30 BRT

## Objetivo
Vender o Radar de Licitações o quanto antes: página de checkout bonita → pagamento no Mercado Pago → e-mail de confirmação com link do painel → login (e-mail + senha) num painel com as licitações diárias. Reembolso ou chargeback cortam o acesso na hora.

## Decisões já tomadas (não rediscutir)
- Preço: **R$ 59 por mês** (Arthur, 30/11). Cada pagamento = 30 dias de acesso, **todos os ramos e estados**. Sem renovação automática: pagar de novo soma 30 dias. Pix ou cartão, sem boleto.
- **Sem domínio por enquanto** (Arthur). O painel fica em `https://arthcarvalho-blip.github.io/radar-licitacoes/painel/`. Quando houver domínio, mudar para um subdomínio.
- O login é **próprio do Radar** (tabelas `radar.contas` e `radar.sessoes`, senha em PBKDF2). Não usa o Supabase Auth, porque o projeto é o mesmo do BEC (`sxezivabvpxklaiwkxgy`, com 5 usuários do BEC no auth): misturar seria risco.
- O acesso é conferido a cada pedido: só vale com pagamento `approved` e dentro da validade. Reembolso, `charged_back` e `in_mediation` derrubam na hora.
- O e-mail de confirmação sai pelo Brevo (plano grátis) **só se** os segredos `BREVO_API_KEY` e `RADAR_EMAIL_REMETENTE` existirem. Sem eles, o código pula o envio (registra `email_nao_configurado`), e o acesso é liberado na própria página de volta.
- Não resolver captcha. Não digitar segredos: o Arthur coloca no painel do Supabase.

## Estado atual
- FEITO (no ar, Supabase):
  - Migrações `radar_assinatura_mensal` e `radar_estado_ativo`: contas, sessões, `pedidos.tipo/conta_id/validade`, estado `ativo`, config `preco_assinatura_centavos=5900`, `dias_assinatura=30`.
  - Função `radar` versão 6, com as rotas novas: `assinar`, `ativar_status`, `ativar`, `login`, `sair`, `conta`, `dados`, `reembolso_assinatura` e `reconciliar` (admin).
  - Função `radar-mpmock` versão 4, com `/__status` para simular chargeback.
  - Código local igual ao publicado: `supabase/functions/radar/index.ts`.
- **Mercado Pago REAL já está ligado:** `acao=assinar&redir=0` devolve um link `mercadopago.com.br`. O `MP_ACCESS_TOKEN` existe. Ainda não conferido: se `MP_WEBHOOK_SECRET` existe e se o webhook está cadastrado no painel do MP.
- Testes: `testes/e2e_assinatura.py` com **21/21** (evidências em `testes/evidencias-assinatura-2026-11-30.json`). Comando: `RADAR_ADMIN=$(cat ~/.radar/admin.key) python testes/e2e_assinatura.py`.
- EM ANDAMENTO (`site/build.py`, editado, NÃO rodado, NÃO commitado):
  - Já trocados: `PRECO="R$ 59/mês"`; botões levam a `assinar.html?ramo=&uf=`; textos da home, do bloco de compra, do "Como funciona" e das regras.
  - FALTA criar, dentro de `main()` (antes do `robots.txt`), três páginas com `pagina()`:
    1. `assinar.html`, o checkout bonito: preço, o que inclui (8 ramos, 27 UFs, atualização diária, filtros, Excel), números do dia (total de editais e valor), 3 editais de amostra, perguntas frequentes (reembolso 7 dias, sem renovação automática, Pix/cartão) e botão `API?acao=assinar`. Se vier `?falhou=1`, mostrar aviso.
    2. `painel/ativar.html`: lê `payment_id`/`collection_id` e `external_reference` da URL e chama `ativar_status` (tenta de novo se estiver pendente). Formulário com e-mail (preenchido com `email_sugerido`) + senha + confirmação → POST `acao=ativar` → guarda a sessão em `localStorage` (`radar_sessao`) → vai para `painel/`.
    3. `painel/index.html`: login (POST `acao=login`). O painel usa `GET acao=dados` com o cabeçalho `x-radar-sessao`: filtros de ramo, UF e texto; esconde edital vencido (`fim_propostas`); ordena pelo prazo; baixa CSV do que estiver filtrado (com BOM, separador `;`). Bloco "Minha conta" (`acao=conta`): validade, pagamentos, botão de reembolso (`reembolso_assinatura`), botão renovar (→ `assinar.html`) e sair. Se der 402 (`sem_acesso`), mostrar "assinatura inativa" com botão de assinar.
  - Ajustar a mensagem `vendas_ainda_fechadas` em `indisponivel.html` (ela usa `PRECO`; conferir o texto).
- Arquivos: `site/build.py`, `supabase/functions/radar/index.ts`, `supabase/functions/radar-mpmock/index.ts`, `testes/e2e_assinatura.py`. Repositório: `arthcarvalho-blip/radar-licitacoes` (branch main; o site é publicado de `docs/` pelo GitHub Pages).

## Próximos passos (em ordem)
1. Criar as 3 páginas acima em `site/build.py`. Rodar `python site/build.py`. Conferir no Browser pane (abrir `docs/*.html` localmente ou depois do push), no celular (375 px) e no computador.
2. Testar o fluxo no navegador com o simulador. O `ativar` real exige pagamento real; o painel dá para testar com uma conta de teste criada pelo `e2e_assinatura.py` (ambiente teste) ou com chamadas `?teste=1` + chave de admin.
3. Rodar o teste antigo `testes/e2e.py epi` em segundo plano, para garantir que a compra avulsa não quebrou.
4. Workflow `.github/workflows/diario.yml`: adicionar um passo diário `curl -X POST "$RADAR_URL?acao=reconciliar" -H "x-radar-admin: $RADAR_ADMIN"` (o segredo `RADAR_ADMIN` já existe).
5. Commit e push (o site sai no ar pelo Pages). Atualizar `OPERACAO.md` (preço R$ 59/mês, assinatura) e esta passagem.
6. Conferir com o Arthur: (a) `MP_WEBHOOK_SECRET` está salvo e o webhook está cadastrado em `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook` (evento Pagamentos); (b) criar conta grátis no Brevo, validar o e-mail remetente e salvar `BREVO_API_KEY` e `RADAR_EMAIL_REMETENTE` nos segredos das funções do Supabase; (c) fazer 1 compra real de R$ 59 com ele e reembolsar pelo painel.
7. Pendente para depois: "esqueci minha senha" (precisa do e-mail funcionando); migrar da API Preferences (vai ser descontinuada) para Orders; domínio e subdomínio quando o Arthur decidir.
8. Ainda pendente da passagem anterior: conferir em 01/12 a rodada AGENDADA (`gh run list -R arthcarvalho-blip/radar-licitacoes`) e quais ramos saíram vendáveis. Em 30/11 eram vendáveis construção, EPI e escritório; não vendáveis alimentos, informática, limpeza, mobiliário e uniformes.

## Preferências do usuário
- Português (BR), simples, sem jargão; fazer direto e relatar com prova (testes, prints).
- Gasto: informar o valor antes. Não comprar domínio sem ok.
- Contexto geral dos projetos: `C:\Users\artho\Downloads\PROJETOS.md`.

## Não incluir / cuidados
- Chave admin em `~/.radar/admin.key`; segredos do simulador em `~/.radar/teste.json`; os segredos do MP ficam só no Supabase.
- O `deploy_edge_function` do MCP exige o conteúdo inteiro do arquivo. Use `"\uFEFF"` (escape) no CSV, nunca o caractere literal.
- Ficou 1 conta órfã de teste (`teste-…@exemplo.invalid`) em `radar.contas`. É inofensiva; a limpeza via migração foi recusada.
