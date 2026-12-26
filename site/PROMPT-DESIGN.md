Crie do zero o design completo e extremamente profissional de um site de vendas chamado **Radar de Licitações**. Ele precisa transmitir seriedade, confiança e autoridade, no nível de uma fintech brasileira (Nubank, Stone, Conta Azul). Entregue código pronto, não mockup.

## O produto
- Todo dia de manhã um robô lê os editais de licitação que estão recebendo propostas no PNCP (Portal Nacional de Contratações Públicas, fonte oficial do governo). Ele confere cada edital no registro oficial e monta uma planilha por ramo (EPI, material de escritório, material de construção, limpeza, alimentos, uniformes, informática, mobiliário) e por estado.
- O cliente é um fornecedor MEI ou pequena empresa que vende para prefeituras e órgãos públicos. A dor dele: perder horas no PNCP e perder prazos.
- A oferta: a lista dos editais que encerram primeiro é grátis na página. A planilha completa (Excel) custa {{PRECO}}, em pagamento único no Mercado Pago, com download após a aprovação do pagamento, sem cadastro e reembolso automático em até 7 dias.
- O que entregamos: órgão, município/UF, modalidade, valor estimado, data de abertura e de encerramento das propostas, objeto completo, link oficial do PNCP e link do sistema onde se envia a proposta.
- Não somos do governo. O texto deve dizer "Serviço independente, dados públicos do PNCP".

## Identidade visual (crie)
- Um logo em SVG inline: símbolo de radar/sonar combinado com documento ou check, mais o nome "Radar de Licitações". Versões clara e escura, e favicon SVG.
- Paleta sóbria e confiável. Sugestão: verde-petróleo profundo, um acento verde-esmeralda, neutros quentes e um âmbar para urgência de prazo. Defina tudo em variáveis CSS.
- Tipografia: Inter ou Plus Jakarta Sans (Google Fonts) para títulos fortes e leitura confortável.
- Fotos reais de alta qualidade (Unsplash, licença livre, por URL `https://images.unsplash.com/...`): pequeno empresário brasileiro no escritório, depósito com caixas, pessoa analisando planilha no notebook, prédio público. Use `alt` descritivo, `loading="lazy"` e sobreposição de cor coerente com a paleta.
- Ícones em SVG inline (estilo Lucide). Nenhuma biblioteca JS pesada.

## Animações e interação (só CSS e JS puro, leves)
- Botão principal com brilho deslizante (shine), elevação no hover e foco visível.
- Elementos entram suavemente ao rolar (IntersectionObserver, fade + translate).
- Contadores animados nos números ("384 editais abertos hoje").
- Radar animado no hero: varredura girando e pontos piscando.
- Selo "encerra amanhã" pulsando de leve.
- Respeitar `prefers-reduced-motion`.

## Páginas (4 modelos HTML, cada um completo e autocontido, com o mesmo CSS embutido em `<style>`)
1. **Página inicial**:
   - Hero com headline forte e subtítulo.
   - Números do dia: {{TOTAL_EDITAIS}}, {{DATA}}, {{PRECO}}.
   - CTA "Ver editais do meu ramo".
   - Faixa de confiança: fonte oficial PNCP, conferido um a um, acesso após a aprovação do pagamento, reembolso em 7 dias, pagamento Mercado Pago.
   - "Como funciona" em 3 passos ilustrados.
   - Grade de ramos em cartões com ícone e quantidade: {{GRADE_RAMOS}}.
   - Prévia da planilha: tabela estilizada que imita o Excel.
   - FAQ em acordeão (6 perguntas sobre o que vem, pagamento, reembolso, atualização, se é do governo, formato).
   - CTA final e rodapé.
2. **Página do ramo** (ex.: "Licitações abertas de EPI — 30/11/2026"):
   - Hero com {{TITULO}}, {{SUBTITULO}} e 3 estatísticas: {{N_EDITAIS}} abertos, {{VALOR_TOTAL}} em valor estimado, {{N_URGENTES}} encerram em até 7 dias.
   - Botão de compra {{LINK_COMPRA}}.
   - Grade de estados com contagem: {{GRADE_UFS}}.
   - Lista grátis "Encerram primeiro": {{LISTA_EDITAIS}}, com efeito de desfoque nos últimos itens para mostrar que há mais na planilha.
   - Bloco de compra destacado com o que vem na planilha, preço, garantia e selo Mercado Pago.
   - Na versão celular, botão de compra fixo no rodapé da tela.
3. **Página do ramo + estado**: igual à do ramo, sem a grade de estados, com link "ver outros estados".
4. **Página "Compra indisponível / Seu pedido"**: estado de mensagem com ícone, texto {{MENSAGEM}} e botões.

Forneça também o HTML de **um cartão de edital** separado, para eu repetir em loop, com estes campos: {{PRAZO}} (data/hora), {{SELO}} ("encerra amanhã", opcional), {{ORGAO}}, {{MUNICIPIO_UF}}, {{VALOR}}, {{OBJETO}} (até 220 caracteres) e {{LINK_PNCP}} ("Ver no PNCP ↗").

## Regras técnicas obrigatórias
- HTML + CSS + JS puro, sem framework e sem build. É um site estático no GitHub Pages, gerado por um script Python que troca os `{{PLACEHOLDERS}}`. Mantenha os placeholders exatamente com esses nomes.
- Mobile-first, perfeito em 375 px, sem rolagem lateral. Lighthouse acima de 90 (performance, acessibilidade, SEO). Contraste AA.
- Fundo claro (tema claro fixo).
- SEO: `<title>` {{TITULO_PAGINA}}, meta description {{DESCRICAO}}, canonical {{URL}}, Open Graph e JSON-LD (Organization na inicial; Product com Offer {{PRECO_NUM}} BRL nas páginas de ramo).
- Português do Brasil, texto persuasivo e honesto: sem prometer vitória em licitação, sem depoimentos inventados e sem números falsos.
- Entregue os 4 arquivos HTML completos, o cartão de edital e uma prévia renderizada de cada página.
