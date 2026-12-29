# Operação — Radar de Licitações (30/11/2026)

Substitui a proposta "Dados prontos sob encomenda" do `RELATORIO-DECISAO-30-11.md`.

## 1. Problemas da proposta anterior e como foram resolvidos

| Problema | Correção |
|---|---|
| Venda dependia de disputar clientes e enviar propostas | Sem propostas. Catálogo fixo com página pública, preço fixo e compra sem conversa. Upwork proíbe automação de propostas; Workana e Fiverr exigem ação pessoal. Esses canais saíram. |
| Nenhuma venda própria | Continua sem venda. A validação comercial só começa quando o pagamento real for ativado (item 8). |
| Feira: 44 de 844 empresas não sustentam "1.000 linhas em 48 h" | A feira saiu da oferta. Só vendemos o que o robô entrega inteiro todo dia: editais do PNCP, fonte oficial com API pública. |
| Contas sem o custo das amostras de propostas perdidas | Não existe amostra sob medida. A prévia grátis é a própria página pública, gerada pelo robô para todos (custo marginal ~0). |
| Preço por linha ignora fontes diferentes | Preço por produto do catálogo (ramo + estado), uma fonte só, custo de execução conhecido. Pedido fora do catálogo é recusado antes de cobrar. |
| Metas arredondadas para baixo (6 × R$ 355 = R$ 96,82/dia útil) | `financeiro/modelo.py` arredonda sempre para cima e testa esse erro. Seriam 7 pedidos. |
| Garantia, saldo liberado e dinheiro na conta misturados | O painel separa faturamento, taxas, retido (liberação futura), liberado para saque e reembolsado, lidos na API do Mercado Pago. Saque para o banco é manual e aparece como "não medido". |

## 2. Caminhos comparados (máx. 3)

| | A. Gig em marketplace (Fiverr/Workana) | B. Base/arquivo em loja digital (Hotmart/Kiwify/Gumroad) | **C. Página própria + Checkout Mercado Pago (escolhido)** |
|---|---|---|---|
| Quem compra | Empresa estrangeira ou PME com pedido sob medida | Comprador de infoproduto | Fornecedor MEI/ME que vende a órgão público |
| Onde procura | No marketplace | Na loja / afiliados | No Google e Bing ("licitação de material de limpeza em SP") |
| Sem anúncio | Ranking do marketplace (novato sem avaliação) | Depende de afiliados | Páginas diárias por ramo e estado, sitemap e IndexNow |
| Sem conversa | Não: pedido sob medida exige troca de mensagens | Sim | Sim |
| Exige você a cada venda | Sim (mensagens e entrega na plataforma) | Não, mas cadastro e KYC uma vez | Não; conta MP e token uma vez |
| Decisão | Recusado | Reserva | Executar |

Respostas do caminho C:
1. **Quem compra:** fornecedor pequeno (MEI/ME) que vende material para prefeituras e órgãos.
2. **Problema:** achar, todo dia, os editais do seu ramo e estado que ainda recebem propostas, com prazo e link, sem passar horas no PNCP.
3. **Onde procura:** buscador (Google/Bing) e o próprio PNCP.
4. **Como acha sem anúncio:** páginas públicas atualizadas todo dia, com a lista grátis dos editais que encerram primeiro. São conteúdo útil, não páginas vazias (política de *scaled content* do Google). Bing é avisado por IndexNow a cada rodada.
5. **Compra e recebe sem conversar:** botão → Mercado Pago (Pix/cartão) → volta ao site → o servidor confere o pagamento na API do MP → download imediato. Correção e reembolso pela página do pedido.
6. **Custo por venda:** taxa do MP (R$ 2,98, 4,98% com recebimento na hora; líquido R$ 56,92) + perda esperada com reembolso (R$ 3,00 a 5%). Aquisição R$ 0 em dinheiro.
7. **Intervenção humana:** criar a conta do Mercado Pago e colar o token uma vez; sacar o dinheiro quando quiser; exceções que as regras não cobrem (nenhuma prevista). Ver "Depende de você".

## 3. Oferta

- **Fonte aceita:** só o PNCP. Ramos do catálogo: limpeza, EPI, escritório/expediente, gêneros alimentícios, construção, informática, uniformes, mobiliário.
- **O comprador informa:** ramo e estado (ou Brasil), escolhendo a página. Nada mais.
- **Entrega:** CSV (abre no Excel) com id PNCP, órgão, UF, município, modalidade, valor estimado, abertura e encerramento das propostas, objeto, link PNCP, link do sistema de origem.
- **Limites:** 1 ramo × 1 estado (ou BR) por compra, versão do dia. Sem análise de edital, sem outros sites.
- **Preço e prazo (desde 30/11/2026):** assinatura **R$ 59,90/mês com renovação automática no cartão** (Mercado Pago "Assinaturas"/preapproval; Pix não serve para cobrança recorrente), todos os ramos e estados. Cancela pelo painel quando quiser: nada mais é cobrado e o acesso segue até o fim do mês pago. Compra avulsa da planilha (R$ 49) segue no código, mas o site só oferece a assinatura.
- **Acesso sem senha:** `assinar.html` pede o e-mail → `acao=assinar` cria a assinatura no MP → cartão no MP → volta em `painel/ativar.html?preapproval_id=…` → `acao=ativar`. Sessão direta **só para conta que nunca entrou** (marcação atômica em `contas.ultimo_login`); conta já usada recebe link no e-mail — quem digita o e-mail de outra pessoa no checkout não entra na conta dela. Depois: e-mail no `painel/` → link de uso único (30 min) → sessão de 30 dias. O e-mail sai pela Brevo (segredos `BREVO_API_KEY` e `RADAR_EMAIL_REMETENTE`); sem eles o link não chega.
- **Painel (`painel/index.html`):** números do dia (editais, valor estimado sem valores acima de R$ 1 bi, encerram em 7 dias, estados, órgãos), barras por ramo e estado (clicáveis = filtro), "encerram primeiro", lista com filtros e ordenação, links "Ver no PNCP" e "Enviar proposta", **Baixar Excel (.xlsx)** com abas Editais (filtro e links), Resumo e Como usar; "Minha assinatura" com próxima cobrança, cancelar renovação, reembolso e sair.
- **Webhook do MP (produção):** `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar?acao=webhook`, eventos Pagamentos e Planos e assinaturas; segredo em `MP_WEBHOOK_SECRET` no Supabase.
- **Corte de acesso:** reembolso pelo painel, chargeback ou disputa derrubam na hora (acesso conferido a cada pedido; robô `reconciliar` diário no `diario.yml`).
- **Custo máximo de execução:** R$ 0 por venda (sem IA, sem API paga). Pausa automática com 20 erros/hora.
- **Qualidade (objetiva):** cada linha relida no registro oficial da compra; entra só com órgão, UF, objeto, link e prazo de propostas ainda aberto. O ramo só vai à venda se ≥80% dos editais achados tiverem registro oficial lido. Rodada com busca incompleta não substitui uma lista completa de menos de 72 h; sem lista completa para manter, a parcial é publicada e fica marcada (ver "Coleta completa ou marcada").
- **Correção:** 1 por compra; troca para a versão mais nova do dia seguinte. Se a nova vier vazia, estorno automático.
- **Reembolso:** automático, a pedido, em até 7 dias; automático também se a entrega falhar.
- **Recusa antes de cobrar:** ramo fora do catálogo, UF inválida, relatório com mais de 36 h, estado sem edital aberto, vendas pausadas.

### Plano anual no PIX pelo Asaas (26/12/2026)

R$ 597,00, pagamento único, 365 dias a partir da confirmação, sem renovação. Trilho paralelo ao Mercado Pago: função `radar-asaas`, pedidos em `radar.pedidos` com `gateway='asaas'` e `tipo='anual_pix'` (migrações `supabase/migrations/20261227_asaas*.sql`). O acesso é conferido na função `radar`, como na assinatura.

**30 dias no PIX (29/12/2026, OK do Arthur):** R$ 59,90, pagamento único, 30 dias, sem renovação, `tipo='mes_pix'`. Mesma função, com `plano: "mes"` em `criar_pix`. Página `pix-30-dias.html`, fora do sitemap: só tem link na tela de cartão recusado e no aviso de quem volta do Mercado Pago sem concluir. Quem já tem acesso recebe 409. Reembolso como no anual: estorno no painel do Asaas.

**Segredos no Supabase** (Edge Functions > Secrets; digitados por quem é dono da conta, nunca no repositório nem em conversa):

| Nome | Valor |
|---|---|
| `ASAAS_BASE_URL` | sandbox `https://api-sandbox.asaas.com/v3`; produção `https://api.asaas.com/v3` |
| `ASAAS_API_KEY` | chave de API da mesma conta (sandbox começa com `$aact_hmlg_`, produção com `$aact_prod_`) |
| `ASAAS_WEBHOOK_TOKEN` | texto aleatório de 32 a 255 caracteres, sem espaço, diferente da chave de API |
| `ASAAS_USER_AGENT` | nome mandado ao Asaas em cada chamada; sem ele vai `LicitacoesNoRadar/1.0` |
| `ASAAS_VALOR_TESTE_CENTAVOS` | só durante o teste real (`500` = R$ 5,00). Enquanto existir, `criar_pix` só aceita a chave de admin e o público recebe "em teste". Apagar para vender a R$ 597,00 |

**Conta Asaas:** cadastrar uma chave Pix. Sem ela o QR Code só vale até 23h59 do mesmo dia.

**Webhook** (painel do Asaas > Integrações > Webhooks > criar):
- URL: `https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-asaas?acao=webhook`
- Versão da API: v3. Ativo: sim. Fila de sincronização ativa: sim. Tipo de envio: sequencial.
- Token de autenticação: o mesmo texto de `ASAAS_WEBHOOK_TOKEN`. O Asaas o manda no cabeçalho `asaas-access-token`; diferente disso a função responde 401.
- Eventos: `PAYMENT_RECEIVED`, `PAYMENT_CONFIRMED`, `PAYMENT_REFUNDED`, `PAYMENT_PARTIALLY_REFUNDED`, `PAYMENT_CHARGEBACK_REQUESTED`, `PAYMENT_CHARGEBACK_DISPUTE`, `PAYMENT_AWAITING_CHARGEBACK_REVERSAL`.
- O Asaas espera 10 s pela resposta e pausa a fila depois de 15 falhas seguidas. Se pausar, reativar nessa mesma tela; o `asaas-reconciliar` cobre os pagamentos perdidos.

**Conta dividida:** a mesma conta Asaas atende a PriorIA, e cada webhook recebe os eventos da conta inteira. As cobranças do Radar saem com `externalReference` = `radar:<pedido>`; o Radar grava em `radar.eventos` as que não são dele e responde 200, sem reler a API e sem contar erro. O webhook da PriorIA precisa ignorar as que começam com `radar:` antes da primeira cobrança paga.

**Rotas** (`?acao=`): `criar_pix` (POST), `webhook` (POST), `status` (GET, `pedido_id` e `token`); com `x-radar-admin`: `reconciliar`, `consultar&pedido_id=` (o que o Asaas diz da cobrança: status, valores e estornos), `cancelar_teste&pedido_id=` (POST; apaga cobrança de teste não paga e marca `expirado`) e, só no sandbox, `simular_pagamento&payment_id=pay_…`.

**Sandbox:** com a URL de sandbox, `criar_pix` exige a chave de admin e o site responde "ainda está em teste": ninguém ganha acesso com dinheiro de mentira. `valor` (R$ 5,00 a R$ 597,00) só vale com a chave de admin.

**Reembolso do anual:** o cliente escreve para contato@editaisnoradar.com.br em até 7 dias; estornar a cobrança no painel do Asaas. O aviso `PAYMENT_REFUNDED` corta o acesso sozinho. A taxa não volta, e o estorno integral pode falhar por saldo. Estorno parcial (`PAYMENT_PARTIALLY_REFUNDED`) corta o acesso quando devolve tudo o que entrou (valor menos taxa); menos que isso, o acesso continua.

**Entrar em produção:** trocar os três segredos pelos de produção, criar o webhook na conta de produção, pôr `ASAAS_VALOR_TESTE_CENTAVOS=500`, fazer uma compra real de R$ 5,00 com `python testes/pix_real.py` (no PC que tem a chave de admin) e apagar essa variável antes de publicar no site.

**Teste e conferência:** pedido com valor diferente de R$ 597,00 nasce com `ambiente='teste'` e fica fora de receita e de vendas. Para conferir o valor em produção sem pagar: `criar_pix` com a chave de admin e `{"conferencia_de": "<pedido já existente>"}` usa o mesmo cliente e cobra R$ 597,00; depois, `cancelar_teste`.

**Medido em 26/12/2026:** PIX de R$ 5,00 pago teve taxa de R$ 0,79. O estorno feito no painel pede um código por SMS a quem é dono da conta.

**Fica para depois:** cartão pelo Asaas e botão de reembolso do anual no painel.

## 4. Fluxo implementado

1. **Oferta e dúvidas:** páginas por ramo e por ramo+estado (`docs/`, GitHub Pages), com "Como funciona" e "Regras" (perguntas comuns).
2. **Dados do comprador:** só a escolha da página (ramo + estado). O e-mail vem do Mercado Pago e é guardado só como hash.
3. **Viabilidade antes de cobrar:** `acao=comprar` recusa ramo fora do catálogo, UF inválida, relatório com mais de 36 h, estado sem edital e vendas pausadas.
4. **Preço e condições:** em `assinar.html` e no checkout do MP (R$ 59,90/mês, renovação automática).
5. **Pagamento:** confirmado só pela API do Mercado Pago (`GET /v1/payments/{id}`). A entrega exige o `external_reference` com código aleatório que só volta para quem pagou. Comprovante enviado pelo comprador não vale nada.
6. **Processamento:** o relatório já está pronto (gerado de manhã), então não há fila de processamento por pedido.
7. **Qualidade:** conferida na geração; o ramo só entra à venda se passar no critério.
8. **Entrega:** link de download imediato (CSV); entrega repetida devolve o mesmo link.
9. **Correções:** 1 por pedido, troca para a versão nova; reembolso automático em até 7 dias.
10. **Registro:** tabelas `radar.pedidos`, `radar.registro` (vendas, erros, reembolsos, custos), `radar.eventos` (webhooks) e `radar.relatorios`.

Continuidade: fila com estado salvo no Postgres; retomada por ramo no gerador (ramo pronto há pouco não é refeito, salvo se saiu incompleto: 12 h por padrão, 4 h no disparo manual e 18 h no cron); tentativas limitadas com espera crescente (busca do PNCP 6×, consulta oficial 8×, envio ao servidor 3×, Mercado Pago 3×); `payment_id` único e estorno com chave idempotente; uma rodada por vez (`concurrency` do Actions); 30 pedidos por minuto no máximo; pausa automática com 20 erros reais por hora. Consulta e parada: `python radar.py status | pausar | retomar | rodar`.

Causas da demo anterior corrigidas: perda de trabalho (a feira só gravava no fim; aqui cada ramo é salvo e enviado assim que termina) e processo duplicado (dois processos da feira rodando juntos; aqui o `concurrency` do GitHub impede duas rodadas).

### Listas fora do repositório (29/12/2026)

O repositório é público, e `saida/<ramo>.json` traz a lista inteira que o assinante paga. Por isso as listas ficam só no banco (`radar.relatorios`); no repositório entram só `saida/saude.json` e `saida/operacao.json`, que têm contagens. O `.gitignore` e o workflow `testes` seguram isso.

- `radar-diario`: baixa as listas valendo (`gerador/listas.py`, rota de administrador `relatorio`), coleta, envia ao banco e monta o site. Se o servidor não responder, a rodada para e o site fica como estava.
- Publicar mudança em `site/`: push no `main` (só `site/`, sem `docs/`) e rodar o workflow `publicar-site`. Ele remonta `docs/` com as listas do servidor, sem coletar nada.
- `site/build.py` sem as listas para antes de apagar `docs/`. No PC, `python radar.py listas` baixa todas para `saida/`. Os testes usam listas inventadas (`testes/listas_exemplo.py`).

### Coleta completa ou marcada (26/12/2026)

A busca do PNCP informa em `total` quantos editais existem para o termo. O robô compara com o que coletou e anota em `saida/saude.json`, por ramo:

| Campo | Significado | O que acontece com a lista |
|---|---|---|
| `busca_incompleta`, com `motivo` e `paginas_falhas` | Página perdida depois das tentativas, ou coletados abaixo do `total` | A rodada é descartada e a lista completa anterior continua, com a hora original, por até 72 h (`rodada_descartada`). Se a anterior também era parcial, fica a que tem mais editais abertos (contando os `excluidos`), pelo mesmo limite. Sem anterior, a parcial é publicada e marcada |
| `teto_paginas` | O termo tem mais editais do que `MAX_PAGINAS` × 100 | Substitui a anterior e fica marcada |
| `envio_ok` | `false`: as 3 tentativas de envio falharam; `null`: não houve envio | O painel segue com a versão anterior e a próxima rodada reenvia |
| `buscas` | `total` e `coletados` de cada termo | |
| `termos_removidos` | Expressões tiradas da busca de propósito (`termos_removidos` no catálogo). Alimentos: "alimentos", 3.337 editais em 26/12, passa do teto de 15 páginas | Nada; o vigia não avisa |
| `com_sinal`, `sem_sinal`, `excluidos`, `total` | Só em alimentos, uniformes e mobiliário: editais com palavra do setor no objeto, sem nenhuma, e retirados. `total` = com + sem | `excluidos` não entram. `sem_sinal` entram marcados com `setor_sinal: "baixo"`; acima de 40% o vigia avisa (`VIGIA_SEM_SINAL_PCT`). Em alimentos e uniformes (`exige_sinal` no catálogo) os sem sinal saem da lista: `sem_sinal` diz quantos saíram, `sem_sinal_fora` é `true`, `total` = com sinal e o vigia não avisa |

- `gerado_brt` é a hora da lista que está valendo; `rodada_brt`, a da última tentativa.
- Página que falha não encerra o termo: as seguintes são buscadas. Só depois de 3 seguidas sem resposta o termo para, e as restantes contam como perdidas.
- O PNCP derruba parte das conexões vindas do GitHub e aceita a seguinte (medido em 27/12/2026). Cada página tem até 20 tentativas, a cada 5 s; nenhuma começa depois de 2 min na mesma página (pior caso, com a última travada: 2 min 40 s); a que mesmo assim faltar ganha outra chance no fim do termo.
- `MAX_PAGINAS` (variável de ambiente): padrão 15, mínimo 5 (em 26/12 uniformes tinha 1.286 editais e alimentos 1.194). Para mudar sem editar código: GitHub > Settings > Secrets and variables > Actions > Variables > `MAX_PAGINAS`. Rodada acima de 320 min: baixar para 12.
- `tempo_s` é o tempo do ramo e `tempo_rodada_s`, o total da rodada em que ele foi coletado. O vigia avisa acima de 280 min, sem cortar nada.
- Trava de tempo: aos 320 min (`LIMITE_COLETA_MIN`) a coleta para de pedir ao PNCP e publica o que tem. Setor pela metade ou nem começado sai com `busca_incompleta: true` e o `motivo` no `saude.json`, e a lista anterior continua pelas regras acima. Esse setor é o primeiro da rodada seguinte. O limite do GitHub é 350 min e, se fosse atingido, nada seria publicado.
- Falha de envio não derruba os outros ramos nem o site. O reenvio usa a mesma hora de geração e a rota `salvar` atualiza a mesma linha (`ramo` + `gerado`).
- Cada edital é consultado uma vez por rodada, mesmo aparecendo em vários ramos.
- Reconciliação que falha não para a rodada: aparece como erro no Actions e em `saida/operacao.json`.
- O `vigia-radar` abre a issue para todos esses casos.
- Limite conhecido: o servidor recusa a compra avulsa com relatório de mais de 36 h, mesmo que o site ainda mostre a lista mantida. As páginas mostram a data da própria lista (`gerado_brt`).

### Vencedores e preços homologados (26/12/2026)

`salvar` põe na fila `radar.coleta_resultados` os editais que encerram em até 2 dias. O workflow `resultados` (13h10 e 20h10 de Brasília) roda `gerador/resultados.py`, que consulta no PNCP os já encerrados e grava todas as linhas em `radar.resultados`. Só admin consulta: `?acao=resultados_consulta&setor=&uf=&cnpj_orgao=&limite=`.

| `ultimo_status` | Significado | Próxima tentativa |
|---|---|---|
| `coletado` | Ao menos uma linha gravada | Nenhuma |
| `sem_resultado` | Há itens, nenhum com resultado | 2 dias |
| `sem_itens` | O PNCP não devolveu itens | 3 dias |
| `erro` | O PNCP não respondeu, ou um valor não coube no campo | 1 dia |

- Depois de 20 tentativas o edital sai da fila com o último status.
- Histórico: `supabase/backfill_resultados.sql` põe na fila os encerrados desde 30/11 (`prioridade` 1 a 4) e o workflow `resultados-backfill` (16h10 e 23h10) coleta, até 500 chamadas por rodada (termina o edital em andamento), sem tomar a vez do dia a dia.
- A coleta não começa, ou para, se o `radar-diario` estiver rodando: os dois usam o PNCP, e pedidos simultâneos dão 429.
- Falha desta coleta fica no `radar.registro` como `resultados_falhou` ou `fila_resultados_falhou` e não conta para a pausa automática das vendas.
- `ni_fornecedor` fica inteiro no banco. O CPF sai mascarado em toda resposta, inclusive dentro do nome, e o log não mostra fornecedor.
- Limite conhecido: edital com parte dos itens homologada já vira `coletado`; os itens homologados depois não são buscados.
- Testes: `python testes/teste_resultados.py` (sem rede) e `python testes/resultados_local.py` (Postgres e Deno locais; `--real ID` consulta o PNCP).

## 5. Provas (30/11/2026)

- **Entrega real:** rodada completa no GitHub Actions ([run 46419653088](https://github.com/arthcarvalho-blip/radar-licitacoes/actions/runs/46419653088)), 2h12 para 8 ramos, custo R$ 0.
  - À venda: EPI 190 editais (191 achados, 1 sem registro oficial), escritório 120/121, construção 74/77.
  - Segurados pelo critério de qualidade: limpeza, alimentos, uniformes, mobiliário e informática, por falha de busca no PNCP (conexão cortada) ou >0 erros de busca. (Regra daquele dia; a atual está em "Coleta completa ou marcada".)
- **Precisão:** 20 linhas sorteadas do relatório de EPI comparadas com o registro oficial do PNCP: 20/20 idênticas em órgão, UF, prazo, valor e objeto (`testes/precisao-epi-20-2026-11-30.json`).
- **Completude:** 99,5% dos editais achados na busca entram (190/191). Limite: a busca é por termos; um edital escrito com outras palavras não aparece.
- **Testes do fluxo (ambiente de teste, pagamento simulado):** 22/22 passaram (`testes/evidencias-2026-11-30.json`). Cobrem pagamento aprovado, recusado e pendente; pedido fora do escopo; dados incompletos; número de pagamento sem a referência secreta; falha do provedor com retomada; entrega repetida; webhook válido, repetido e falso; correção; reembolso sem estorno duplo; estorno automático quando não há o que entregar; painel.
- **Testes da assinatura (30/11/2026, função `radar` v8):** 29/29 passaram (`testes/evidencias-assinatura-2026-11-30.json`): checkout, volta do MP aguardando o cartão, sessão só para conta nova, e-mail de outra pessoa no checkout não entra, link de acesso de uso único, cobrança mensal automática, cancelamento, reembolso, chargeback, disputa, robô de reconciliação, webhook falso.
- **Bug achado e corrigido nos testes:** precisão de data (microssegundos) impedia o download; corrigido no banco.

## 6. Dinheiro

`financeiro/modelo.py` (hipóteses nomeadas no arquivo). Margem variável R$ 53,92 por mês de assinatura (R$ 59,90 − taxa MP R$ 2,98 − perda esperada com reembolso R$ 3,00).

| Meta líquida | Base 22 dias úteis | Base 30 dias corridos |
|---|---|---|
| R$ 100/dia (MEI) | 43 vendas/mês (2,0 por dia útil) | 58 vendas/mês (1,9 por dia) |
| R$ 500/dia (MEI) | 206 vendas/mês (9,4 por dia útil) | 280 vendas/mês (9,3 por dia) |

Pessoa física sem CNPJ, no pior caso do carnê-leão (27,5%): R$ 100/dia exige 2,6 vendas por dia nas duas bases.

O painel separa: faturamento, taxas, **retido** (liberação futura), **liberado para saque** e reembolsado. O saque para o banco é manual e não é medido.

Gasto até agora: R$ 0 em serviços (GitHub público, função dentro do plano Supabase já pago). Não está incluído o custo de uso do Claude nesta sessão.

## 7. Situação

- **Funcionamento técnico:** sim (22/22 testes, entrega real medida).
- **Operação disponível:** **não ainda.** As páginas estão no ar e indexáveis, mas o botão de compra responde "pagamento ainda não ativado" até o token real do Mercado Pago ser configurado.
- **Validação comercial:** nenhuma venda até agora.

## Visual do site (kit v4, 30/11/2026)
- Modelos em `site/kit/modelos/` (01 início, 02 ramo, 03 ramo+estado, 04 indisponível); `site/build.py` troca os `{{...}}` e copia `site/kit/assets/` (hero.mp4, hero.jpg, favicon.svg) para `docs/assets/`.
- Páginas sem modelo (assinar, painel, ativar, como funciona, regras, obrigado) usam a "casca" do modelo 04 com o conteúdo próprio no meio.
- O texto do kit falava em "pagamento único, sem mensalidade"; `CORRECOES` no `build.py` troca por assinatura mensal. Botões de crescimento ficam como no kit (mudam só com OK do Arthur).
- O modelo 06-obrigado não é usado: `obrigado.html` continua servindo os links de compras avulsas antigas.

## Domínio próprio (30/11/2026)
- Site em https://licitacoesnoradar.com.br (GitHub Pages, cadeado Let's Encrypt até 28/02/2027, renova sozinho; "Enforce HTTPS" ligado). `www` e o endereço antigo `arthcarvalho-blip.github.io/radar-licitacoes` redirecionam para o domínio.
- DNS no Registro.br: 4 registros A → 185.199.108-111.153 e CNAME `www` → `arthcarvalho-blip.github.io`.
- `site/build.py`: `BASE` é o domínio e o build grava `docs/CNAME` (não apagar: sem ele o GitHub desliga o domínio).
- Função `radar`: endereço padrão do site (linha `const SITE`) é o domínio; o segredo `RADAR_SITE` não existe e não é necessário.
