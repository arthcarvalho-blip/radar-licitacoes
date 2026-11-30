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

CSS = """:root{--bg:#f5f7fb;--card:#fff;--tx:#141a26;--mu:#5d6779;--li:#e2e7ef;--ac:#0a6e50;--ac-h:#085a41;--ac2:#e9f6f0;--hd:#0c2b22;--warn:#b4530b;--warn2:#fff2e5}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.6 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--ac)}h1{font-size:clamp(1.5rem,4vw,2.1rem);line-height:1.2;margin:0 0 .4em;letter-spacing:-.02em}h2{font-size:1.25rem;margin:1.8em 0 .6em;letter-spacing:-.01em}
header{background:var(--hd);color:#fff}header .in{max-width:960px;margin:0 auto;padding:14px 16px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.logo{color:#fff;text-decoration:none;font-weight:800;font-size:1.1rem;display:flex;align-items:center;gap:8px}.logo i{width:26px;height:26px;border-radius:7px;background:#2fd19a;display:inline-grid;place-items:center;font-style:normal;color:var(--hd);font-size:.95rem}
header nav{margin-left:auto;display:flex;gap:16px}header nav a{color:#cfe9df;text-decoration:none;font-size:.92rem}header nav a:hover{color:#fff}
main{max-width:960px;margin:0 auto;padding:28px 16px 64px}.mu{color:var(--mu)}
.hero{background:var(--card);border:1px solid var(--li);border-radius:16px;padding:24px;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin:14px 0 18px}.stat{background:var(--bg);border:1px solid var(--li);border-radius:10px;padding:8px 14px}.stat b{display:block;font-size:1.2rem}.stat span{font-size:.8rem;color:var(--mu)}
.cta{display:inline-block;background:var(--ac);color:#fff;padding:13px 22px;border-radius:10px;text-decoration:none;font-weight:700;border:0;cursor:pointer;font-size:1rem;box-shadow:0 2px 6px rgba(10,110,80,.25)}.cta:hover{background:var(--ac-h)}
.trust{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:12px;font-size:.85rem;color:var(--mu)}.trust span:before{content:"✓ ";color:var(--ac);font-weight:700}
.box{border:1px solid #bfe3d4;border-radius:14px;padding:18px 20px;margin:22px 0;background:var(--ac2)}
.lista{display:grid;gap:10px}.ed{background:var(--card);border:1px solid var(--li);border-radius:12px;padding:14px 16px;display:grid;grid-template-columns:120px 1fr auto;gap:6px 16px;align-items:start}
.ed .pz{font-weight:700}.ed .pz small{display:block;font-weight:600;font-size:.75rem;color:var(--warn);background:var(--warn2);border-radius:6px;padding:1px 6px;width:max-content;margin-top:3px}
.ed .og{font-weight:600}.ed .ob{grid-column:2;font-size:.92rem;color:#2c3445}.ed .lk{grid-row:1/3;grid-column:3;font-size:.88rem;white-space:nowrap}
@media(max-width:640px){.ed{grid-template-columns:1fr}.ed .ob,.ed .lk{grid-column:1;grid-row:auto}}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;padding:0;list-style:none}.grade li a{display:flex;justify-content:space-between;background:var(--card);border:1px solid var(--li);border-radius:10px;padding:10px 12px;text-decoration:none;color:var(--tx)}.grade li a:hover{border-color:var(--ac)}.grade li a b{color:var(--ac)}
.borrao{position:relative}.borrao:after{content:"";position:absolute;inset:auto 0 0 0;height:90px;background:linear-gradient(transparent,var(--bg))}
footer{max-width:960px;margin:0 auto;padding:0 16px 40px;font-size:.85rem;color:var(--mu)}"""


def nome_proprio(s):
    """Órgãos vêm em MAIÚSCULAS do PNCP; deixa legível sem mexer em siglas curtas."""
    if not s or s != s.upper(): return s or ""
    peq = {"DE", "DA", "DO", "DAS", "DOS", "E", "EM"}
    return " ".join(w.lower() if w in peq and i else (w if len(w) <= 3 and w not in peq else w.title()) for i, w in enumerate(s.split()))


def prazo(fim, hoje_iso):
    """Selo de urgência: 'encerra hoje/amanhã/em N dias'."""
    try: d = (dt.date.fromisoformat(fim[:10]) - dt.date.fromisoformat(hoje_iso)).days
    except ValueError: return ""
    return "encerra hoje" if d <= 0 else "encerra amanhã" if d == 1 else f"em {d} dias" if d <= 7 else ""


def pagina(titulo, desc, corpo, caminho):
    url = f"{BASE}/{caminho}".replace("/index.html", "/")
    doc = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(titulo)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(url)}"><meta name="theme-color" content="#0c2b22">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body><header><div class=in><a class=logo href="{BASE}/"><i>R</i>Radar de Licitações</a><nav><a href="{BASE}/como-funciona.html">Como funciona</a><a href="{BASE}/regras.html">Regras e reembolso</a></nav></div></header>
<main>{corpo}</main><footer>Dados públicos do PNCP (Portal Nacional de Contratações Públicas), conferidos com o registro oficial de cada compra.
Serviço independente, sem vínculo com o governo. Dúvidas: veja <a href="{BASE}/regras.html">regras</a>.</footer></body></html>"""
    p = os.path.join(DOCS, caminho); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(doc); return url


def fmt_data(s): return f"{s[8:10]}/{s[5:7]}/{s[:4]} {s[11:16]}".strip() if s else "—"
def brl(v): return ("R$ {:,.2f}".format(v).replace(",", "X").replace(".", ",").replace("X", ".")) if v else "não informado"


HOJE_ISO = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()


def tabela(linhas, n=10):
    def card(l):
        selo = prazo(l["fim_propostas"], HOJE_ISO)
        return (f"<div class=ed><div class=pz>{e(fmt_data(l['fim_propostas']))}{f'<small>{selo}</small>' if selo else ''}</div>"
                f"<div><div class=og>{e(nome_proprio(l['orgao']))}</div><span class=mu>{e(l['municipio'] or '')}/{e(l['uf'])}"
                f"{' · ' + e(brl(l['valor_estimado'])) if l['valor_estimado'] else ''}</span></div>"
                f"<a class=lk href=\"{e(l['link'])}\" rel=nofollow>Ver no PNCP ↗</a><div class=ob>{e(l['objeto'][:220])}</div></div>")
    resto = len(linhas) - n
    return (f"<div class=\"lista{' borrao' if resto > 0 else ''}\">{''.join(card(l) for l in linhas[:n])}</div>"
            + (f"<p class=mu>+ {resto} editais na planilha completa.</p>" if resto > 0 else ""))


def botao(ramo, uf): return f'<a class=cta href="{API}?acao=comprar&ramo={ramo}&uf={uf}" rel=nofollow>Baixar planilha completa — {PRECO}</a>'
TRUST = "<div class=trust><span>Fonte oficial: PNCP</span><span>Cada edital conferido no registro oficial</span><span>Download na hora</span><span>Reembolso em até 7 dias</span></div>"


def hero(titulo, sub, ramo, uf, linhas):
    total = sum(l["valor_estimado"] for l in linhas)
    curto = sum(1 for l in linhas if prazo(l["fim_propostas"], HOJE_ISO))
    return (f"<section class=hero><h1>{titulo}</h1><p class=mu>{sub}</p><div class=stats>"
            f"<div class=stat><b>{len(linhas)}</b><span>editais abertos</span></div>"
            f"<div class=stat><b>{e(brl(total))}</b><span>em valor estimado</span></div>"
            f"<div class=stat><b>{curto}</b><span>encerram em até 7 dias</span></div></div>{botao(ramo, uf)}{TRUST}</section>")


def bloco_compra(ramo, uf, n, valor_total):
    return f"""<div class=box><h2 style="margin-top:0">Planilha completa: {n} editais</h2>
<p>{e(CAT[ramo]['nome'])} em {e(UFN[uf])}: órgão, município, modalidade, valor estimado (soma {e(brl(valor_total))}),
abertura e encerramento das propostas, objeto completo e link oficial de cada edital. Abre no Excel.</p>
<p><b>{PRECO}</b>, pagamento único no Mercado Pago. Sem cadastro, sem assinatura.</p>{botao(ramo, uf)}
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
        lis = "".join(f'<li><a href="{BASE}/{ramo}/{uf.lower()}.html">{e(UFN.get(uf, uf))} <b>{len(v)}</b></a></li>' for uf, v in sorted(por_uf.items()))
        corpo = (hero(f"Licitações abertas de {e(nome)} — {hoje}", "Editais recebendo propostas agora em todo o Brasil, atualizados todo dia de manhã.", ramo, "BR", linhas)
                 + f"<h2>Escolha o estado</h2><ul class=grade>{lis}</ul>"
                 f"<h2>Encerram primeiro</h2>{tabela(linhas)}{bloco_compra(ramo, 'BR', len(linhas), sum(l['valor_estimado'] for l in linhas))}")
        urls.append(pagina(f"Licitações abertas de {nome.lower()} hoje ({hoje}) — {len(linhas)} editais",
                           f"{len(linhas)} editais de {nome.lower()} recebendo propostas no Brasil. Lista grátis dos que encerram primeiro e planilha completa.", corpo, f"{ramo}/index.html"))
        for uf, v in por_uf.items():
            if uf not in UFN: continue
            corpo = (hero(f"Licitações de {e(nome)} em {e(UFN[uf])} — {hoje}", "Editais recebendo propostas, conferidos com o registro oficial do PNCP hoje.", ramo, uf, v)
                     + f"<h2>Encerram primeiro (grátis)</h2>{tabela(v)}{bloco_compra(ramo, uf, len(v), sum(l['valor_estimado'] for l in v))}"
                     f"<p><a href=\"{BASE}/{ramo}/\">Ver {e(nome.lower())} em outros estados</a></p>")
            urls.append(pagina(f"Licitações de {nome.lower()} em {UFN[uf]} abertas hoje ({hoje})",
                               f"{len(v)} editais de {nome.lower()} em {UFN[uf]} recebendo propostas. Prazo, órgão e link oficial.", corpo, f"{ramo}/{uf.lower()}.html"))
        itens.append(f'<li><a href="{BASE}/{ramo}/">{e(nome)} <b>{len(linhas)}</b></a></li>')
    corpo = f"""<section class=hero><h1>Licitações abertas do seu ramo, conferidas e prontas em planilha</h1>
<p class=mu>Para fornecedores que vendem para prefeituras, estados e órgãos federais. Todo dia de manhã lemos os editais que estão recebendo
propostas no PNCP, conferimos cada um no registro oficial e montamos a lista por ramo e estado.</p>
<div class=stats><div class=stat><b>{sum(len(v) for v in dados.values())}</b><span>editais abertos hoje</span></div><div class=stat><b>{hoje}</b><span>última atualização</span></div><div class=stat><b>{PRECO}</b><span>por planilha</span></div></div>{TRUST}</section>
<h2>Escolha o ramo</h2><ul class=grade>{''.join(itens) or '<li>atualizando…</li>'}</ul>
<div class=box>Os editais que encerram primeiro ficam grátis em cada página. A planilha completa do ramo e estado custa <b>{PRECO}</b>, com download na hora.</div>"""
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
