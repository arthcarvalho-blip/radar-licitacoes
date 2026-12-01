# Estratégia de divulgação — Licitações no Radar (30/11/2026)

Meta: primeira venda (R$ 59,90/mês) o quanto antes, gastando o mínimo até ela acontecer.

## 1. Para quem mandar
Empresas que **já vendem para o governo** nos 8 ramos do site (limpeza, EPI, escritório, alimentos, construção, informática, uniformes, mobiliário).
Quem já ganhou contrato público sabe o valor de achar edital cedo. É o cliente mais quente que existe.

- Fonte: lista da sessão "Pesquisa de empresas para o Radar" (PNCP: CNPJ, ramo, cidade/UF, nº de contratos, valor somado). Pelo menos 30 por ramo.
- Contato: telefone e e-mail públicos do CNPJ (cadastro da Receita, dado aberto).
- Ordem de prioridade: quem tem **mais contratos** e está em UF com **mais editais abertos hoje** no site.

## 2. O gancho
Cada empresa recebe o link da **página do ramo + estado dela**, que já existe no site e mostra editais reais abertos hoje:
`https://licitacoesnoradar.com.br/{ramo}/{uf}.html` (ex.: `/limpeza/sp.html`).

A mensagem não fala do produto, fala do **dinheiro na mesa dela hoje**: "tem 37 editais de limpeza abertos em SP agora, 9 fecham esta semana".

## 3. Canais, em ordem

### Fase 1 — sem custo, já (até a 1ª venda)
1. **WhatsApp manual (principal).** Pequena e média empresa no Brasil responde WhatsApp, não e-mail. 20 a 30 mensagens/dia, do celular do Arthur, uma a uma (disparo automático faz o WhatsApp bloquear o número).
2. **E-mail manual**, 20 a 30/dia, para quem não tem celular na lista. **Nunca** pelo Brevo: os termos dele proíbem lista sem opt-in, e se a conta cair, o login dos assinantes cai junto.
3. **Grupos e comunidades de licitantes** (Facebook, LinkedIn, Telegram): 1 post útil por grupo com a página do ramo, sem spam.

Ritmo: 50 contatos/dia ≈ 1.000 em 4 semanas. Estimativa (não garantida) para contato frio B2B bem segmentado: 1% a 3% compram → 10 a 30 vendas no mês. Se em 300 contatos não sair nenhuma venda, o problema é a mensagem ou o preço: muda-se antes de continuar.

### Fase 2 — escala (só depois da 1ª venda e com OK do Arthur para gastar)
Domínio separado + caixas Google Workspace + ferramenta de envio frio com aquecimento (mesmo desenho já pesquisado para o Beleza em Conta em `prospeccao-convite/PLANO-CONVITE.md`, ~R$ 400/mês).

## 4. Mensagens prontas

### WhatsApp (1ª mensagem)
> Bom dia! Aqui é o Arthur, do Licitações no Radar. Vi que a {EMPRESA} já fornece {RAMO} para órgãos públicos.
> Hoje tem **{N} editais de {RAMO} abertos em {UF}**, {M} fecham nos próximos 7 dias. Separei aqui: {LINK}
> Se fizer sentido, o painel completo com todos os estados sai R$ 59,90/mês, cancela quando quiser. Se não tiver interesse, é só me avisar que não mando mais.

### WhatsApp (lembrete, 3 dias depois, só se não respondeu)
> Oi! Só para não passar: hoje entraram mais editais de {RAMO} em {UF}: {LINK}. Qualquer dúvida estou por aqui.

(Parar depois do lembrete. Nunca uma 3ª mensagem.)

### E-mail
**Assunto:** {N} editais de {RAMO} abertos em {UF} hoje
> Olá, equipe da {EMPRESA}.
>
> Vi no Portal Nacional de Contratações Públicas que vocês já fornecem {RAMO} para o governo. Hoje há **{N} editais de {RAMO} abertos em {UF}**, {M} encerram nos próximos 7 dias:
> {LINK}
>
> O Licitações no Radar confere todo dia de manhã os editais novos do PNCP e coloca num painel com filtro por ramo, estado e palavra, e download em Excel. R$ 59,90/mês, cancela quando quiser, reembolso em 7 dias.
>
> Arthur — Licitações no Radar
> Escrevo porque o contato da empresa é público e o assunto é do ramo de vocês. Não quer receber mais? Responda "sair" e não mando mais nada.

## 5. Regras
- **LGPD:** contato de empresa, assunto do negócio dela, mensagem única + 1 lembrete, saída na hora. É legítimo interesse B2B (bem mais firme que e-mail pessoal). Quem pedir para sair vai para uma lista de bloqueio e nunca mais recebe. Não é parecer jurídico.
- Nada de "robô", nada de promessa de ganhar licitação. "Serviço independente, dados públicos do PNCP".
- Anotar cada contato na planilha: data, canal, respondeu, comprou, pediu para sair.

## 6. Medição
- Vendas: `radar.registro` tipo `venda_assinatura` (ambiente real).
- Revisão semanal: contatos feitos, respostas, vendas.

## 7. Próximas tarefas
1. Receber a lista da sessão de pesquisa (CSV).
2. Juntar telefone/e-mail públicos de cada CNPJ e o nº de editais abertos do ramo/UF → planilha de envio com a mensagem já preenchida por empresa, com botão que abre o WhatsApp com o texto pronto (o Arthur só clica e envia).
3. Arthur começa com 20 a 30 WhatsApps/dia.
