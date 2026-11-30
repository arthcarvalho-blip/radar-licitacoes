# PASSAGEM DE CONVERSA — Licitações no Radar — 30/11/2026 noite (kit v4 no ar, 7 setores)

## Objetivo
Deixar o site pronto para vender: assinatura R$ 59,90/mês com renovação automática no cartão (Mercado Pago), dashboard do assinante, login por link no e-mail.

## Decisões já tomadas (não rediscutir)
- Assinatura automática no cartão (MP preapproval), R$ 59,90/mês, todos os ramos e estados; login por link no e-mail, sem senha. Nome "Licitações no Radar".
- Regras do kit v4: nada de "robô"; títulos de bloco em CAIXA ALTA com Sora; botões de crescimento só mudam com OK do Arthur; "Serviço independente, dados públicos do PNCP".
- Setor com queda do PNCP numa página da busca é publicado mesmo assim (cada linha conferida); fica marcado `busca_incompleta` (commit 1a7192a).
- Não digitar segredos. Ao deixar tarefa para o Arthur: mandar **link direto de cada tela + passo a passo completo**.

## Estado atual
- Feito e no ar: função `radar` v10 (segurança do ativar), 31 testes da assinatura ok; webhook MP configurado (app 8200489730974306, Pagamentos + Planos e assinaturas); kit v4 em todas as páginas (commit 84aaafb); 7 setores publicados (limpeza, EPI, escritório, alimentos, construção, uniformes, mobiliário) — commit 1a7192a. Informática ficou fora: as duas buscas dela falharam na 1ª página (0 editais).
- Site: https://arthcarvalho-blip.github.io/radar-licitacoes/ ; gerador `gerador/gerar.py`; site `site/build.py` (modelos do kit em `site/kit/`).
- Com o Arthur (já recebeu o passo a passo com links): copiar "Assinatura secreta" do MP para `MP_WEBHOOK_SECRET` no Supabase e testar "Simular notificação"; conta Brevo + `BREVO_API_KEY` e `RADAR_EMAIL_REMETENTE`; 1 assinatura real de teste + reembolso. Quando ele disser "feito", conferir no banco (`radar.eventos` com id `real:%`, `radar.registro` tipos `venda_assinatura`, `email_confirmacao`, `reembolso`, `webhook_rejeitado`).

## Próximos passos (em ordem)
1. **Corrigir a tela `assinar.html` (print do Arthur):** no bloco do topo, o título (h1) e o cartão de preço estão com texto branco/quase invisível sobre fundo branco ("R$ 59,90", lista ✓ de vantagens, rótulo "Seu e-mail"). Deixar no contraste do kit (texto escuro no cartão claro, ou fundo escuro do hero). Trocar "Todos os ramos à venda (3 hoje)" para contar certo (hoje 7). Conferir em 375 px e 1280 px (servidor local `python -m http.server 8790 -d docs` + Playwright ou Browser pane) e comparar dashboard e ativação também. Commit e push.
2. Rodar de novo só informática: `RADAR_URL=... RADAR_ADMIN=$(cat ~/.radar/admin.key) FORCAR=1 python gerador/gerar.py informatica` em segundo plano (demora ~20 min); se der editais, `python site/build.py`, commit e push.
3. Quando o Arthur disser "feito": conferir os registros acima e relatar.

## Preferências do usuário
- PT-BR simples, sem jargão; fazer direto e até o fim, sem pedir licença; relatar com prova; mandar links diretos e passo a passo completo do que ficar com ele. Gasto: avisar valor antes.

## Cuidados
- Chave admin `~/.radar/admin.key`; segredos de teste `~/.radar/teste.json`; nunca no chat nem no git.
- Deploy de função pelo MCP exige o arquivo inteiro (verify_jwt=false).
