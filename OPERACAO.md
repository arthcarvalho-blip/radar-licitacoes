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
6. **Custo por venda:** taxa do MP (~R$ 0,63 em média, hipótese) + perda esperada com reembolso (R$ 1,45 a 5%). Aquisição R$ 0 em dinheiro.
7. **Intervenção humana:** criar a conta do Mercado Pago e colar o token uma vez; sacar o dinheiro quando quiser; exceções que as regras não cobrem (nenhuma prevista). Ver "Depende de você".

## 3. Oferta

- **Fonte aceita:** só o PNCP. Ramos do catálogo: limpeza, EPI, escritório/expediente, gêneros alimentícios, construção, informática, uniformes, mobiliário.
- **O comprador informa:** ramo e estado (ou Brasil), escolhendo a página. Nada mais.
- **Entrega:** CSV (abre no Excel) com id PNCP, órgão, UF, município, modalidade, valor estimado, abertura e encerramento das propostas, objeto, link PNCP, link do sistema de origem.
- **Limites:** 1 ramo × 1 estado (ou BR) por compra, versão do dia. Sem análise de edital, sem outros sites.
- **Preço e prazo:** R$ 29,00, download imediato após aprovação.
- **Custo máximo de execução:** R$ 0 por venda (sem IA, sem API paga). Pausa automática com 20 erros/hora.
- **Qualidade (objetiva):** cada linha relida no registro oficial da compra; entra só com órgão, UF, objeto, link e prazo de propostas ainda aberto. O ramo só vai à venda se ≥80% dos editais achados tiverem registro oficial lido e a busca não tiver falhado.
- **Correção:** 1 por compra; troca para a versão mais nova do dia seguinte. Se a nova vier vazia, estorno automático.
- **Reembolso:** automático, a pedido, em até 7 dias; automático também se a entrega falhar.
- **Recusa antes de cobrar:** ramo fora do catálogo, UF inválida, relatório com mais de 36 h, estado sem edital aberto, vendas pausadas.
