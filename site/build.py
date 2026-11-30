"""Monta o site estático (GitHub Pages) a partir de saida/<ramo>.json.
Uma página por ramo e por ramo+UF com editais abertos de verdade (prévia grátis útil), sitemap e IndexNow.
Uso: python site/build.py  -> docs/
"""
import datetime as dt, html, json, os, shutil, sys

RAIZ = os.path.join(os.path.dirname(__file__), "..")
CAT = json.load(open(os.path.join(RAIZ, "gerador", "catalogo.json"), encoding="utf-8"))
DOCS = os.path.join(RAIZ, "docs")
BASE = "https://arthcarvalho-blip.github.io/radar-licitacoes"
API = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar"
PRECO = "R$ 29,00"
INDEXNOW = "8d1c2f0a6b7e4c39a5f1e2d3c4b5a697"  # chave pública do IndexNow (Bing/Yandex), não é segredo
UFN = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo",
       "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba",
       "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
       "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins", "BR": "todo o Brasil"}
e = html.escape

CSS = """:root{--bg:#fff;--tx:#1d2330;--mu:#5b6475;--li:#e3e6ec;--ac:#0b6b4f;--ac2:#e8f4ef}
@media (prefers-color-scheme:dark){:root{--bg:#12151b;--tx:#e8eaef;--mu:#a3abba;--li:#2a303b;--ac:#4fc79c;--ac2:#18302a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:860px;margin:0 auto;padding:24px 16px 64px}a{color:var(--ac)}h1{font-size:1.7rem;line-height:1.25;margin:.2em 0 .4em}
.mu{color:var(--mu)}.cta{display:inline-block;background:var(--ac);color:var(--bg);padding:12px 18px;border-radius:8px;text-decoration:none;font-weight:600;border:0;cursor:pointer;font-size:1rem}
.box{border:1px solid var(--li);border-radius:10px;padding:14px 16px;margin:14px 0;background:var(--ac2)}
table{width:100%;border-collapse:collapse;font-size:.92rem}td,th{border-bottom:1px solid var(--li);padding:8px 6px;text-align:left;vertical-align:top}
.tabela{overflow-x:auto}nav a{margin-right:10px;white-space:nowrap}ul.ufs{columns:3;padding-left:18px}@media(max-width:560px){ul.ufs{columns:2}}
footer{margin-top:40px;font-size:.85rem;color:var(--mu)}"""


def pagina(titulo, desc, corpo, caminho):
    url = f"{BASE}/{caminho}".replace("/index.html", "/")
    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}"><style>{CSS}</style></head>
<body><main><nav><a href="{BASE}/">Radar de Licitações</a><a href="{BASE}/como-funciona.html">Como funciona</a><a href="{BASE}/regras.html">Regras e reembolso</a></nav>
{corpo}<footer>Dados públicos do PNCP (Portal Nacional de Contratações Públicas), conferidos com o registro oficial de cada compra.
Serviço independente, sem vínculo com o governo. Dúvidas: veja <a href="{BASE}/regras.html">regras</a>.</footer></main></body></html>"""
    p = os.path.join(DOCS, caminho); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(doc); return url


def fmt_data(s): return f"{s[8:10]}/{s[5:7]}/{s[:4]} {s[11:16]}".strip() if s else "—"
def brl(v): return ("R$ {:,.2f}".format(v).replace(",", "X").replace(".", ",").replace("X", ".")) if v else "não informado"


def tabela(linhas, n=10):
    tr = "".join(f"<tr><td>{e(fmt_data(l['fim_propostas']))}</td><td>{e(l['orgao'] or '')}<br><span class=mu>{e(l['municipio'] or '')}/{e(l['uf'])}</span></td>"
                 f"<td>{e(l['objeto'][:220])}</td><td><a href=\"{e(l['link'])}\" rel=nofollow>ver no PNCP</a></td></tr>" for l in linhas[:n])
    return f"<div class=tabela><table><tr><th>Propostas até</th><th>Órgão</th><th>Objeto</th><th>Fonte</th></tr>{tr}</table></div>"


def bloco_compra(ramo, uf, n, valor_total):
    return f"""<div class=box><b>Planilha completa: {n} editais abertos</b> de {e(CAT[ramo]['nome'].lower())} em {e(UFN[uf])}, com valor estimado
(soma {e(brl(valor_total))}), datas de abertura e encerramento, modalidade, objeto completo e link oficial de cada um.<br>
<b>{PRECO}</b>, pagamento único por Pix ou cartão no Mercado Pago. Download na hora, sem cadastro e sem conversa.<br><br>
<a class=cta href="{API}?acao=comprar&ramo={ramo}&uf={uf}" rel=nofollow>Comprar a planilha — {PRECO}</a>
<p class=mu>Se não houver edital aberto no momento da compra, o sistema não cobra. Reembolso automático em até 7 dias.</p></div>"""


def main():
    if os.path.exists(DOCS): shutil.rmtree(DOCS)
    hoje = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m/%Y")
    urls, dados = [], {}
    for ramo in CAT:
        p = os.path.join(RAIZ, "saida", f"{ramo}.json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            if d["conferencia"].get("vendavel"): dados[ramo] = d["linhas"]
    itens = []
    for ramo, linhas in dados.items():
        nome = CAT[ramo]["nome"]; por_uf = {}
        for l in linhas: por_uf.setdefault(l["uf"], []).append(l)
        lis = "".join(f'<li><a href="{BASE}/{ramo}/{uf.lower()}.html">{e(UFN.get(uf, uf))}</a> ({len(v)})</li>' for uf, v in sorted(por_uf.items()))
        corpo = (f"<h1>Licitações abertas de {e(nome.lower())} — {hoje}</h1><p class=mu>{len(linhas)} editais recebendo propostas agora no Brasil, "
                 f"atualizado todo dia de manhã. Escolha o estado ou veja os que encerram primeiro.</p><ul class=ufs>{lis}</ul>"
                 f"<h2>Encerram primeiro</h2>{tabela(linhas)}{bloco_compra(ramo, 'BR', len(linhas), sum(l['valor_estimado'] for l in linhas))}")
        urls.append(pagina(f"Licitações abertas de {nome.lower()} hoje ({hoje}) — {len(linhas)} editais",
                           f"{len(linhas)} editais de {nome.lower()} recebendo propostas no Brasil. Lista grátis dos que encerram primeiro e planilha completa.", corpo, f"{ramo}/index.html"))
        for uf, v in por_uf.items():
            if uf not in UFN: continue
            corpo = (f"<h1>Licitações de {e(nome.lower())} em {e(UFN[uf])} — {hoje}</h1><p class=mu>{len(v)} editais recebendo propostas, "
                     f"conferidos com o registro oficial do PNCP hoje.</p>{tabela(v)}{bloco_compra(ramo, uf, len(v), sum(l['valor_estimado'] for l in v))}"
                     f"<p><a href=\"{BASE}/{ramo}/\">Ver {e(nome.lower())} em outros estados</a></p>")
            urls.append(pagina(f"Licitações de {nome.lower()} em {UFN[uf]} abertas hoje ({hoje})",
                               f"{len(v)} editais de {nome.lower()} em {UFN[uf]} recebendo propostas. Prazo, órgão e link oficial.", corpo, f"{ramo}/{uf.lower()}.html"))
        itens.append(f'<li><a href="{BASE}/{ramo}/">{e(nome)}</a> — {len(linhas)} editais abertos</li>')
    corpo = f"""<h1>Licitações abertas do seu ramo, conferidas e prontas em planilha</h1>
<p>Para fornecedores que vendem para prefeituras, estados e órgãos federais. Todo dia de manhã o robô lê os editais que estão recebendo propostas
no PNCP, confere cada um no registro oficial e monta a lista por ramo e estado.</p><p><b>Atualizado em {hoje}.</b> Ramos disponíveis:</p><ul>{''.join(itens) or '<li>atualizando…</li>'}</ul>
<div class=box>Lista dos que encerram primeiro: grátis em cada página. Planilha completa do ramo e estado: <b>{PRECO}</b>, download na hora.</div>"""
    urls.insert(0, pagina("Radar de Licitações — editais abertos por ramo e estado, atualizados todo dia",
                          "Editais recebendo propostas no PNCP por ramo e estado, conferidos com o registro oficial. Lista grátis e planilha completa.", corpo, "index.html"))
    pagina("Como funciona — Radar de Licitações", "Como o relatório é feito, o que vem na planilha e como receber.", f"""<h1>Como funciona</h1>
<ol><li>Escolha o ramo e o estado. A página mostra quantos editais estão abertos hoje e os que encerram primeiro.</li>
<li>Clique em comprar. O pagamento é feito no Mercado Pago (Pix ou cartão). Não pedimos cadastro.</li>
<li>Ao voltar do pagamento, a página confere o pagamento direto no Mercado Pago e libera o download da planilha (CSV, abre no Excel).</li></ol>
<h2>O que vem na planilha</h2><p>Número de controle PNCP, órgão, UF, município, modalidade, valor estimado, data de abertura e de encerramento das propostas,
objeto completo, link oficial no PNCP e link do sistema onde a proposta é enviada.</p>
<h2>O que não fazemos</h2><p>Não enviamos propostas, não analisamos edital, não garantimos vitória e não buscamos outros sites. Só ramos e estados do catálogo.</p>
<h2>Como conferimos</h2><p>A busca do PNCP só serve para achar o edital. Cada linha é lida no registro oficial da compra (API de consulta do PNCP).
Entra só o que tem órgão, UF, objeto, link e prazo de propostas ainda aberto no momento da geração.</p>""", "como-funciona.html")
    pagina("Regras, correção e reembolso — Radar de Licitações", "Escopo, correção e reembolso automáticos.", f"""<h1>Regras</h1>
<ul><li><b>Preço:</b> {PRECO} por planilha (um ramo e um estado, ou o Brasil todo). Pagamento único, sem assinatura.</li>
<li><b>Prazo:</b> download imediato após a aprovação do pagamento. Pix costuma aprovar em segundos.</li>
<li><b>Sem edital, sem cobrança:</b> se o ramo/estado não tiver edital aberto ou o relatório do dia não estiver pronto, o botão de compra recusa antes de cobrar.</li>
<li><b>Correção:</b> uma por compra. Se um edital da sua planilha já tiver encerrado ou estiver errado, use "pedir correção" na página do pedido: o link passa a baixar a versão mais nova (gerada todo dia às 9h).</li>
<li><b>Reembolso:</b> automático, a pedido, em até 7 dias da compra, pela página do pedido. Também estornamos sozinhos se a entrega falhar.</li>
<li><b>Dados:</b> públicos, do PNCP. Guardamos só o número do pagamento e um código irreversível do e-mail do pagador (para evitar fraude).</li></ul>""", "regras.html")
    pagina("Seu pedido — Radar de Licitações", "Download e pedido.", """<h1>Seu pedido</h1><div id=st class=box>Conferindo o pagamento no Mercado Pago…</div>
<div id=acoes hidden><p><a id=dl class=cta href=#>Baixar planilha</a></p><p class=mu>Guarde esta página: o link vale para baixar de novo.</p>
<p><button class=cta id=cor>Pedir correção</button> <button class=cta id=ree>Pedir reembolso</button></p><p id=msg></p></div>
<script>
const API=%r, q=new URLSearchParams(location.search); let tok=q.get('t'), tent=0;
const st=document.getElementById('st'), ac=document.getElementById('acoes');
function mostra(t){tok=t; history.replaceState(null,'','?t='+t); try{localStorage.setItem('radar_ultimo',t)}catch(e){}
  document.getElementById('dl').href=API+'?acao=baixar&t='+t; st.textContent='Pagamento confirmado. Sua planilha está pronta.'; ac.hidden=false;}
async function confere(){const pid=q.get('payment_id')||q.get('collection_id'); if(!pid){st.textContent='Sem número de pagamento. Se você pagou, use o link "Voltar ao site" do Mercado Pago.';return}
  const r=await fetch(API+'?acao=entrega&payment_id='+encodeURIComponent(pid)+'&external_reference='+encodeURIComponent(q.get('external_reference')||'')).then(r=>r.json()).catch(()=>({mensagem:'Falha de conexão, tentando de novo…'}));
  if(r.ok) return mostra(r.token); st.textContent=r.mensagem||'Aguardando…';
  if((r.motivo||'').match(/pending|in_process|nao_encontrado|ocupado|erro_interno/) && tent++<24) setTimeout(confere,5000);}
async function pede(acao){const m=prompt(acao==='reembolso'?'Motivo (opcional):':'O que está errado? (opcional)')||'';
  const r=await fetch(API+'?acao='+acao,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({t:tok,motivo:m})}).then(r=>r.json());
  document.getElementById('msg').textContent=r.mensagem||'';}
document.getElementById('cor').onclick=()=>pede('corrigir'); document.getElementById('ree').onclick=()=>pede('reembolso');
if(tok) mostra(tok); else confere();
</script>""" % API, "obrigado.html")
    # destino do botão "Comprar" quando a função recusa antes de cobrar (vendas fechadas, ramo sem edital etc.)
    pagina("Compra indisponível — Radar de Licitações", "Compra indisponível no momento. Nada foi cobrado.", f"""<h1>Compra indisponível agora</h1>
<div class=box><p id=m>Esta compra não pode ser feita agora.</p><p><b>Nada foi cobrado.</b></p></div>
<p>A lista grátis dos editais continua na página do ramo, atualizada todo dia. <a id=volta class=cta href="{BASE}/">Ver os editais</a></p>
<p class=mu>Veja também <a href="{BASE}/regras.html">regras, correção e reembolso</a>.</p>
<script>
const q=new URLSearchParams(location.search), M={{vendas_ainda_fechadas:'O pagamento online ainda está sendo ativado. Volte em breve: a planilha completa estará à venda por {PRECO}.',
 vendas_pausadas:'As vendas estão pausadas por alguns minutos para manutenção. Tente de novo mais tarde.'}};
const t=M[q.get('motivo')]||q.get('m'); if(t) document.getElementById('m').textContent=t;
const r=q.get('ramo')||'', u=(q.get('uf')||'').toLowerCase();
if(/^[a-z]+$/.test(r)) document.getElementById('volta').href='{BASE}/'+r+'/'+(/^[a-z]{{2}}$/.test(u)&&u!=='br'?u+'.html':'');
</script>""", "indisponivel.html")
    open(os.path.join(DOCS, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    open(os.path.join(DOCS, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        "".join(f"<url><loc>{e(u)}</loc><changefreq>daily</changefreq></url>" for u in urls) + "</urlset>")
    open(os.path.join(DOCS, f"{INDEXNOW}.txt"), "w").write(INDEXNOW)
    open(os.path.join(DOCS, ".nojekyll"), "w").write("")
    json.dump(urls, open(os.path.join(RAIZ, "saida", "urls.json"), "w"))
    print(f"{len(urls)} páginas; ramos vendáveis: {list(dados)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
