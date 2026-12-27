# Licitações no Radar — v4 (claro, formal, enxuto)
Mudanças: tema claro e formal, sem planeta/partículas, menos texto, fotos todas reais, mock de planilha animado, ícones 4D, contagem regressiva real nos editais. Nenhuma menção a robô.
Placeholders: iguais aos da v1 + {{URL_HOME}}, {{LINK_RAMO}}, {{TITULO_MENSAGEM}}. {{PRAZO}} deve vir como dd/mm/aaaa hh:mm (Brasília) para a contagem funcionar.
Itens das grades: veja grades-itens.html (ícone 4D opcional).
Não verificado: Lighthouse (não rodou neste ambiente). Fontes: Google Fonts; fotos: Unsplash.

## v4.1 — novidades
- Preço de exemplo: R$ 59,90 (o valor real vem do placeholder {{PRECO}} / {{PRECO_NUM}}).
- Home: novos placeholders {{TOTAL_VALOR}} (soma do valor estimado de todos os editais abertos) e {{N_ESTADOS}}.
- Nova página obrigado.html (modelo 06-obrigado.html): placeholder {{API_URL}} para o reenvio do link de acesso (ainda a implementar no backend).
- Objetos ilustrados por ramo (capacete, camisa, notebook, parede, balde, cesta, pasta, cadeira) embutidos no CSS/SVG, sem imagens externas.

## v4.2
- Hero com vídeo (assets/hero.mp4 + assets/hero.jpg, publicar junto do site). Vídeo gerado por IA: não é de pessoas reais.
- Faixa de números em dourado sobre azul-marinho; o preço saiu dos números (fica só nos botões e na página do ramo).
- Painel "Minha área" ilustrado na seção Como funciona (exemplo, sem dados reais).

## v4.3
- Primeiro bloco: fundo azul-marinho com brilho dourado, título em serifa (Fraunces, via Google Fonts; cai para Georgia se não carregar), título começa em "Editais abertos...".
- Faixa de números mais discreta (cartões claros, detalhe dourado) e com contagem animada em todos os números (aceita prefixo/sufixo como "R$ ... mi").

## v5 — visual premium (27/12/2026)
- `premium.css`: camada única de estilo, somada ao fim do CSS de todas as páginas por `PREMIUM` em `site/build.py`. Só azul-marinho e dourado, ícones de traço único, varredura de radar no topo e nos planos.
- Página inicial: bloco `#planos` depois de "Antes de comprar". Economia no ano e valor por mês são calculados dos dois preços em `site/build.py`; não escrever à mão.
- `fornecedores.html` (projeto vizinho) mantém as próprias cores.
