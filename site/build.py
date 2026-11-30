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
PRECO = "R$ 59,90/mês"  # assinatura: 30 dias de acesso ao painel, todos os ramos e estados (Arthur, 30/11)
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
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=Sora:wght@600;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style></head>
<body><header><div class=in><a class=logo href="{BASE}/"><i>R</i>Licitações no Radar</a><nav><a href="{BASE}/como-funciona.html">Como funciona</a><a href="{BASE}/regras.html">Regras e reembolso</a></nav></div></header>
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


def botao(ramo, uf): return f'<a class=cta href="{BASE}/assinar.html?ramo={ramo}&uf={uf}">Ver todos os editais — {PRECO}</a>'
TRUST = "<div class=trust><span>Fonte oficial: PNCP</span><span>Cada edital conferido no registro oficial</span><span>Acesso na hora</span><span>Reembolso em até 7 dias</span></div>"


def hero(titulo, sub, ramo, uf, linhas):
    total = sum(l["valor_estimado"] for l in linhas)
    curto = sum(1 for l in linhas if prazo(l["fim_propostas"], HOJE_ISO))
    return (f"<section class=hero><h1>{titulo}</h1><p class=mu>{sub}</p><div class=stats>"
            f"<div class=stat><b>{len(linhas)}</b><span>editais abertos</span></div>"
            f"<div class=stat><b>{e(brl(total))}</b><span>em valor estimado</span></div>"
            f"<div class=stat><b>{curto}</b><span>encerram em até 7 dias</span></div></div>{botao(ramo, uf)}{TRUST}</section>")


def bloco_compra(ramo, uf, n, valor_total):
    return f"""<div class=box><h2 style="margin-top:0">Lista completa: {n} editais de {e(CAT[ramo]['nome'].lower())} em {e(UFN[uf])}</h2>
<p>No painel do assinante: órgão, município, modalidade, valor estimado (soma {e(brl(valor_total))}),
abertura e encerramento das propostas, objeto completo e link oficial de cada edital, com filtro por estado e download para Excel.
A assinatura vale para <b>todos os ramos e estados</b>, atualizados todo dia de manhã.</p>
<p><b>{PRECO}</b> no cartão de crédito pelo Mercado Pago, com renovação automática todo mês. Cancele quando quiser pelo painel.</p>{botao(ramo, uf)}
<p class=mu>Reembolso em até 7 dias pelo próprio painel.</p></div>"""


FORM_CSS = """<style>[hidden]{display:none!important}.f{display:grid;gap:10px;max-width:420px}.f input,.f select,.flt input,.flt select{font:inherit;padding:10px 12px;border:1px solid var(--li);border-radius:10px;background:#fff;width:100%}
.f label{display:grid;gap:4px;font-weight:600;font-size:.92rem}
.av{border:1px solid #f1c79b;background:var(--warn2);color:#7a3a06;border-radius:12px;padding:12px 16px;margin:14px 0}
.pre{display:grid;grid-template-columns:1.3fr 1fr;gap:20px;align-items:start}.preco{font:800 2.4rem/1.1 Sora,Inter,sans-serif;letter-spacing:-.03em}.preco small{font-size:1rem;color:var(--mu);font-weight:600}
.inc{list-style:none;padding:0;margin:12px 0}.inc li{padding:4px 0}.inc li:before{content:"✓ ";color:var(--ac);font-weight:800}
.flt{display:grid;grid-template-columns:1fr 1fr 2fr 1fr;gap:8px;margin:10px 0}.sec{background:#fff;border:1px solid var(--ac);color:var(--ac);box-shadow:none}.sec:hover{background:var(--ac2)}
details{background:var(--card);border:1px solid var(--li);border-radius:12px;padding:12px 16px;margin:8px 0}summary{font-weight:600;cursor:pointer}
.tt{font:700 .8rem/1.3 Sora,Inter,sans-serif;letter-spacing:.09em;text-transform:uppercase;color:var(--mu);margin:28px 0 10px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0}
.kpi{background:var(--card);border:1px solid var(--li);border-radius:14px;padding:14px 16px}.kpi b{display:block;white-space:nowrap;font:800 1.6rem/1.15 Sora,Inter,sans-serif;letter-spacing:-.02em;color:var(--hd)}.kpi span{font-size:.82rem;color:var(--mu)}
.kpi.dest{background:var(--hd);border-color:var(--hd)}.kpi.dest b{color:#2fd19a}.kpi.dest span{color:#cfe9df}
.duas{display:grid;grid-template-columns:1fr 1fr;gap:14px}.pn{background:var(--card);border:1px solid var(--li);border-radius:14px;padding:10px 12px}
.bar{display:grid;grid-template-columns:minmax(0,9.5rem) 1fr 2.6rem;align-items:center;gap:10px;width:100%;background:none;border:0;padding:6px;font:inherit;font-size:.88rem;color:var(--tx);cursor:pointer;border-radius:8px;text-align:left}
.bar:hover,.bar.on{background:var(--ac2)}.bar.on span{font-weight:700}.bar span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.bar i{display:block;height:10px;border-radius:5px;background:var(--ac);min-width:3px}.bar b{text-align:right}
.urg{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px}.urg a{display:block;background:var(--warn2);border:1px solid #f1c79b;border-radius:12px;padding:12px 14px;text-decoration:none;color:var(--tx);font-size:.88rem}.urg a b{display:block;color:var(--warn)}
.acoes{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0 14px}.acoes .cta{padding:10px 16px;font-size:.95rem}
.kv{display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid var(--li);padding:9px 0}.kv span{color:var(--mu)}.kv b{text-align:right}
.ed .lk{line-height:1.9}.cab{display:flex;justify-content:space-between;align-items:end;gap:12px;flex-wrap:wrap}
@media(max-width:720px){.pre,.flt,.duas{grid-template-columns:1fr}.kpi b{font-size:1.45rem}}</style>"""


# Checkout: cria a assinatura por fetch para guardar no navegador o código n (só este navegador recebe sessão direta na volta do MP).
# Sem JS ou se o fetch falhar, o formulário segue normal e o acesso chega por link no e-mail.
ASSINAR_JS = r"""<script>
const API='__API__', $=i=>document.getElementById(i); if(new URLSearchParams(location.search).get('erro'))$('erro').hidden=false;
$('fa').onsubmit=async ev=>{ev.preventDefault(); const b=$('fa').querySelector('button'), em=$('fa').email.value.trim(); b.disabled=true; b.textContent='Abrindo o Mercado Pago…';
  try{const r=await fetch(API+'?acao=assinar&redir=0&email='+encodeURIComponent(em)).then(r=>r.json());
    if(r.ok&&r.link){try{localStorage.setItem('radar_nonce',r.n||'')}catch(e){} location.href=r.link; return}
    $('erro').innerHTML=(r.mensagem||'Não foi possível iniciar agora.').replace(/</g,'&lt;')+' <b>Nada foi cobrado.</b>'; $('erro').hidden=false}
  catch(e){$('fa').submit(); return}
  b.disabled=false; b.textContent='Assinar agora'};
</script>"""


def paginas_assinatura(dados):
    """Checkout (assinar.html), volta do Mercado Pago (painel/ativar.html) e dashboard do assinante (painel/index.html)."""
    todas = sorted((l for v in dados.values() for l in v), key=lambda l: l["fim_propostas"] or "9")
    amostra = [l for l in todas if l["fim_propostas"][:10] > HOJE_ISO][:3] or todas[:3]
    n_ufs = len({l["uf"] for l in todas})
    pagina(f"Assinar — Licitações no Radar — {PRECO}", "Todos os ramos e estados, atualizados todo dia, num painel com filtros e Excel. Renovação automática no cartão, cancele quando quiser.", FORM_CSS + f"""
<div id=erro class=av hidden>Digite um e-mail válido para continuar. <b>Nada foi cobrado.</b></div>
<section class="hero pre"><div><h1>Todas as licitações abertas, num painel só</h1>
<p class=mu>Todo dia de manhã lemos os editais que estão recebendo propostas no PNCP, conferimos cada um no registro oficial e colocamos no seu painel, com filtros e Excel.</p>
<div class=stats><div class=stat><b>{len(todas)}</b><span>editais abertos hoje</span></div><div class=stat><b>{sum(1 for l in todas if prazo(l['fim_propostas'], HOJE_ISO))}</b><span>encerram em até 7 dias</span></div>
<div class=stat><b>{n_ufs}</b><span>estados com editais</span></div></div></div>
<div class=box style="margin:0;background:#fff"><div class=preco>R$ 59,90<small>/mês</small></div><ul class=inc>
<li>Todos os ramos à venda ({len(dados)} hoje) e 27 estados</li><li>Atualização todo dia de manhã</li><li>Painel com filtros por ramo, estado e palavra</li><li>Download para Excel</li><li>Link oficial de cada edital</li></ul>
<form id=fa class=f action="{API}" method=get><input type=hidden name=acao value=assinar>
<label>Seu e-mail (é com ele que você entra)<input name=email type=email required autocomplete=email placeholder="voce@empresa.com.br"></label>
<button class=cta>Assinar agora</button></form>
<p class=mu style="font-size:.85rem;margin:10px 0 0">Pagamento no cartão de crédito pelo Mercado Pago. <b>Renova automaticamente todo mês</b>; cancele quando quiser pelo painel, sem multa. Reembolso do último pagamento em até 7 dias.</p></div></section>
<h2>Exemplos do que está no painel hoje</h2>{tabela(amostra, 3)}<p class=mu>+ {max(len(todas) - len(amostra), 0)} editais no painel do assinante.</p>
<h2>Perguntas frequentes</h2>
<details><summary>Como recebo o acesso?</summary><p>Você cadastra o cartão no Mercado Pago e volta para o nosso site já dentro do painel. Também enviamos um link de acesso para o seu e-mail.</p></details>
<details><summary>Renova sozinho?</summary><p>Sim. A assinatura é cobrada todo mês no mesmo cartão até você cancelar. Para parar, clique em "Cancelar renovação" no painel: nada mais é cobrado e o acesso continua até o fim do mês já pago.</p></details>
<details><summary>Preciso de senha?</summary><p>Não. Para entrar, digite seu e-mail no painel e clique no link que enviamos. Sem senha para lembrar.</p></details>
<details><summary>E se eu não gostar?</summary><p>Peça o reembolso do último pagamento em até 7 dias pelo próprio painel, com um clique. O acesso daquele pagamento termina na hora e a renovação é cancelada.</p></details>
<details><summary>Quais formas de pagamento?</summary><p>Cartão de crédito, pelo Mercado Pago. Pix e boleto não servem para cobrança automática mensal.</p></details>
<details><summary>Já sou assinante</summary><p><a href="{BASE}/painel/">Entre no painel</a> com seu e-mail.</p></details>
""" + ASSINAR_JS.replace("__API__", API), "assinar.html")

    pagina("Ativar assinatura — Licitações no Radar", "Confirmando sua assinatura.", FORM_CSS + r"""<h1>Ativando sua assinatura</h1>
<div id=st class=box>Conferindo sua assinatura no Mercado Pago…</div>
<form id=fl class=f hidden><label>Seu e-mail<input id=le type=email required autocomplete=email></label>
<button class=cta>Enviar link de acesso</button><p id=lm class=mu></p></form>
<script>
const API='__API__', $=i=>document.getElementById(i), pre=new URLSearchParams(location.search).get('preapproval_id')||''; let tent=0;
async function vai(){
  if(!pre){$('st').textContent='Não recebemos o número da assinatura. Se você já assinou, peça um link de acesso abaixo.'; $('fl').hidden=false; return}
  const r=await fetch(API+'?acao=ativar',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({preapproval_id:pre,n:(()=>{try{return localStorage.getItem('radar_nonce')||''}catch(e){return ''}})()})}).then(r=>r.json()).catch(()=>({rede:1,mensagem:'Falha de conexão, tentando de novo…'}));
  if(r.ok&&r.sessao){try{localStorage.setItem('radar_sessao',r.sessao)}catch(e){} $('st').textContent='Tudo certo! Abrindo seu painel…'; location.href='./'; return}
  if(r.ok&&r.ja_ativado){$('st').textContent=r.mensagem; $('fl').hidden=false; return}
  $('st').textContent=r.mensagem||'Aguardando…';
  if((r.aguardando||r.rede||r.motivo==='erro_interno')&&tent++<45) setTimeout(vai,4000); else if(!r.ok) $('fl').hidden=false}
$('fl').onsubmit=async ev=>{ev.preventDefault(); $('lm').textContent='Enviando…';
  const r=await fetch(API+'?acao=entrar',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({email:$('le').value})}).then(r=>r.json()).catch(()=>({mensagem:'Falha de conexão. Tente de novo.'}));
  $('lm').textContent=r.mensagem||''};
vai();
</script>""".replace("__API__", API), "painel/ativar.html")

    pagina("Painel do assinante — Licitações no Radar", "Entre com seu e-mail para ver todas as licitações abertas.", FORM_CSS + r"""
<section id=entrar hidden><h1>Entrar no painel</h1><p class=mu>Sem senha: digite o e-mail da assinatura e enviamos um link de acesso.</p>
<form id=fl class=f><label>E-mail<input id=le type=email required autocomplete=email></label><button class=cta>Receber link de acesso</button><p id=lm class=mu></p></form>
<p class=mu>Ainda não assina? <a href="__BASE__/assinar.html">Assine por __PRECO__</a>.</p></section>
<section id=espera hidden><h1>Quase lá</h1><div class=box id=emsg>Aguardando o Mercado Pago aprovar a primeira cobrança no cartão. Esta página atualiza sozinha.</div></section>
<section id=inativo hidden><h1>Assinatura inativa</h1><div class=av id=im>Sua assinatura não está ativa. Assine para ver os editais.</div>
<a class=cta href="__BASE__/assinar.html">Assinar por __PRECO__</a></section>
<section id=painel hidden><div class=cab><div><h1 style="margin:0">Licitações abertas hoje</h1><p class=mu id=info style="margin:0"></p></div>
<div class=acoes style="margin:0"><button class=cta id=xls>Baixar Excel (.xlsx)</button></div></div>
<div class=kpis><div class="kpi dest"><b id=k1>0</b><span>editais abertos</span></div><div class=kpi><b id=k2>—</b><span>em valor estimado</span></div>
<div class=kpi><b id=k3>0</b><span>encerram em até 7 dias</span></div><div class=kpi><b id=k4>0</b><span>estados</span></div><div class=kpi><b id=k5>0</b><span>órgãos compradores</span></div></div>
<div class=duas><div><div class=tt>Por ramo</div><div class=pn id=br></div></div><div><div class=tt>Estados com mais editais</div><div class=pn id=bu></div></div></div>
<div class=tt>Encerram primeiro</div><div class=urg id=urg></div>
<div class=tt>Todos os editais</div>
<div class=flt><select id=fr aria-label="Ramo"></select><select id=fu aria-label="Estado"></select>
<input id=ft type=search placeholder="Buscar no objeto, órgão ou cidade" aria-label="Buscar"><select id=fo aria-label="Ordenar"><option value=prazo>Encerra primeiro</option><option value=valor>Maior valor</option><option value=orgao>Órgão (A–Z)</option></select></div>
<div class=acoes><span id=cont class=mu></span><button class="cta sec" id=limpa hidden>Limpar filtros</button></div>
<div class=lista id=lst></div><p id=mais hidden><button class="cta sec" id=bm>Mostrar mais</button></p></section>
<section id=conta hidden><div class=tt>Minha assinatura</div><div class=box style="background:#fff;margin-top:0"><div id=cinfo></div><div id=pags></div>
<p class=acoes style="margin-top:14px"><button class="cta sec" id=canc hidden>Cancelar renovação</button> <button class="cta sec" id=sair>Sair</button></p><p id=cm class=mu></p></div></section>
<script>
const API='__API__', $=i=>document.getElementById(i); let ses=''; try{ses=localStorage.getItem('radar_sessao')||''}catch(e){}
let L=[], vis=40, espera=0; const F={r:'',u:'',t:'',o:'prazo'};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url=s=>/^https?:\/\//i.test(s||'')?esc(s):'#';
const norm=s=>String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
const brl=v=>v?Number(v).toLocaleString('pt-BR',{style:'currency',currency:'BRL'}):'não informado';
const curto=v=>{const f=(x,u)=>'R$ '+x.toLocaleString('pt-BR',{maximumFractionDigits:1})+' '+u; return v>=1e9?f(v/1e9,'bi'):v>=1e6?f(v/1e6,'mi'):v>=1e3?f(v/1e3,'mil'):brl(v)};
const dt=s=>s?s.slice(8,10)+'/'+s.slice(5,7)+'/'+s.slice(0,4)+' '+s.slice(11,16):'—', dia=s=>s?new Date(s).toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo'}):'—';
const agoraBR=()=>new Date(Date.now()-3*36e5).toISOString(), dias=f=>Math.round((new Date((f||'9999').slice(0,10))-new Date(agoraBR().slice(0,10)))/864e5);
const PEQ=new Set(['DE','DA','DO','DAS','DOS','E','EM']);
const nome=s=>!s||s!==s.toUpperCase()?s||'':s.split(' ').map((w,i)=>PEQ.has(w)&&i?w.toLowerCase():w.length<=3&&!PEQ.has(w)?w:w.charAt(0)+w.slice(1).toLowerCase()).join(' ');
const chama=(acao,corpo)=>fetch(API+'?acao='+acao,{method:corpo?'POST':'GET',headers:{'content-type':'application/json','x-radar-sessao':ses},body:corpo?JSON.stringify(corpo):undefined}).then(async r=>({st:r.status,...await r.json().catch(()=>({}))})).catch(()=>({st:0,mensagem:'Falha de conexão.'}));
function tela(...ids){for(const s of['entrar','espera','inativo','painel','conta'])$(s).hidden=!ids.includes(s)}
function guarda(){try{ses?localStorage.setItem('radar_sessao',ses):localStorage.removeItem('radar_sessao')}catch(e){}}
function selo(f){const d=dias(f);return d<=0?'encerra hoje':d===1?'encerra amanhã':d<=7?'em '+d+' dias':''}
function filtrados(sem){const t=norm(F.t), ag=agoraBR().slice(0,16);
  const f=L.filter(l=>(sem==='r'||!F.r||l.ramo===F.r)&&(sem==='u'||!F.u||l.uf===F.u)&&(l.fim_propostas||'')>ag&&(!t||l._b.includes(t)));
  if(F.o==='valor')f.sort((a,b)=>(b.valor_estimado||0)-(a.valor_estimado||0)); else if(F.o==='orgao')f.sort((a,b)=>a._o.localeCompare(b._o,'pt-BR'));
  return f}
const somaValor=f=>f.reduce((s,l)=>s+(l.valor_estimado>0&&l.valor_estimado<=1e9?l.valor_estimado:0),0); // ignora erros do PNCP acima de R$ 1 bi
function conta(f,k){const m=new Map(); for(const l of f)m.set(l[k],(m.get(l[k])||0)+1); return [...m].sort((a,b)=>b[1]-a[1])}
function barras(id,campo,pares){const max=Math.max(1,...pares.map(p=>p[2]));
  $(id).innerHTML=pares.map(([k,n,q])=>'<button class="bar'+(F[campo]===k?' on':'')+'" data-c="'+campo+'" data-k="'+esc(k)+'" title="Filtrar por '+esc(n)+'"><span>'+esc(n)+'</span><i style="width:'+(q/max*100).toFixed(1)+'%"></i><b>'+q+'</b></button>').join('')||'<p class=mu>Nada com estes filtros.</p>'}
const card=l=>{const s=selo(l.fim_propostas);return '<div class=ed><div class=pz>'+dt(l.fim_propostas)+(s?'<small>'+s+'</small>':'')+'</div><div><div class=og>'+esc(l._o)+'</div><span class=mu>'+esc(l.municipio)+'/'+esc(l.uf)+' · '+esc(l.nome_ramo)+(l.valor_estimado?' · '+brl(l.valor_estimado):'')+(l.modalidade?' · '+esc(l.modalidade):'')+'</span></div><div class=lk><a href="'+url(l.link)+'" target=_blank rel="noopener nofollow">Ver no PNCP ↗</a>'+(l.link_sistema_origem?'<br><a href="'+url(l.link_sistema_origem)+'" target=_blank rel="noopener nofollow">Enviar proposta ↗</a>':'')+'</div><div class=ob>'+esc(l.objeto)+'</div></div>'};
function desenha(){const f=filtrados();
  $('k1').textContent=f.length.toLocaleString('pt-BR'); $('k2').textContent=curto(somaValor(f)); $('k3').textContent=f.filter(l=>dias(l.fim_propostas)<=7).length;
  $('k4').textContent=new Set(f.map(l=>l.uf)).size; $('k5').textContent=new Set(f.map(l=>l._o)).size.toLocaleString('pt-BR');
  const nr=Object.fromEntries(L.map(l=>[l.ramo,l.nome_ramo]));
  barras('br','r',conta(filtrados('r'),'ramo').map(([k,q])=>[k,nr[k],q])); barras('bu','u',conta(filtrados('u'),'uf').slice(0,10).map(([k,q])=>[k,k,q]));
  const u=[...f].sort((a,b)=>(a.fim_propostas||'9').localeCompare(b.fim_propostas||'9')).slice(0,4);
  $('urg').innerHTML=u.map(l=>'<a href="'+url(l.link)+'" target=_blank rel="noopener nofollow"><b>'+(selo(l.fim_propostas)||dt(l.fim_propostas))+'</b>'+esc(l._o)+' — '+esc(l.municipio)+'/'+esc(l.uf)+'<br><span class=mu>'+esc(l.objeto.slice(0,110))+'</span></a>').join('')||'<p class=mu>Nada com estes filtros.</p>';
  $('cont').textContent=f.length+' editais encontrados'; $('limpa').hidden=!(F.r||F.u||F.t);
  $('lst').innerHTML=f.slice(0,vis).map(card).join(''); $('mais').hidden=f.length<=vis;
  $('fr').value=F.r; $('fu').value=F.u}
function mostraConta(c){const r=c.renovacao, ok=r&&['authorized','pending','paused'].includes(r.status);
  const st=!r?'Sem renovação ativa':{authorized:'Automática, todo mês no cartão',pending:'Aguardando confirmação do cartão',paused:'Pausada'}[r.status]||r.status;
  $('cinfo').innerHTML='<div class=kv><span>E-mail</span><b>'+esc(c.email)+'</b></div><div class=kv><span>Acesso</span><b>'+(c.ativo?'Liberado até '+dia(c.validade):'Sem acesso no momento')+'</b></div><div class=kv><span>Renovação</span><b>'+esc(st)+'</b></div>'
    +(r&&r.status==='authorized'&&r.proximo_pagamento?'<div class=kv><span>Próxima cobrança</span><b>'+dia(r.proximo_pagamento)+' · '+brl(c.preco_centavos/100)+'</b></div>':'');
  const rot=p=>p.estado==='reembolsado'?'reembolsado':{approved:'aprovado',rejected:'recusado',in_mediation:'em disputa',pending:'em análise'}[p.status_pagamento]||p.status_pagamento;
  $('pags').innerHTML=(c.pagamentos||[]).length?'<p class=mu style="margin:14px 0 4px">Pagamentos</p>'+(c.pagamentos.map(p=>'<div class=kv><span>'+dia(p.criado)+' · '+brl(p.valor_centavos/100)+'</span><b>'+esc(rot(p))+(p.pode_reembolsar?' <button class="cta sec" style="padding:4px 10px;font-size:.82rem" data-p="'+esc(p.payment_id)+'">Pedir reembolso</button>':'')+'</b></div>').join('')):'';
  $('canc').hidden=!ok}
async function carrega(){
  if(!ses){tela('entrar');return}
  const [d,c]=await Promise.all([chama('dados'),chama('conta')]);
  if(d.st===401||c.st===401){ses='';guarda();tela('entrar');return}
  if(c.ok)mostraConta(c);
  if(d.st===402){const r=c.renovacao;
    if(r&&['authorized','pending'].includes(r.status)&&espera++<60){tela('espera','conta');setTimeout(carrega,10000);return}
    $('im').textContent=d.mensagem||$('im').textContent; tela('inativo','conta'); return}
  if(!d.ok){tela('entrar'); $('lm').textContent=d.mensagem||'Erro ao carregar. Tente de novo.'; return}
  L=[]; for(const r of d.ramos)for(const l of r.linhas||[]){const o=nome(l.orgao); L.push({...l,ramo:r.ramo,nome_ramo:r.nome,_o:o,_b:norm(l.objeto+' '+o+' '+l.municipio)})}
  L.sort((a,b)=>(a.fim_propostas||'9').localeCompare(b.fim_propostas||'9'));
  const rs=[...new Map(L.map(l=>[l.ramo,l.nome_ramo]))].sort((a,b)=>a[1].localeCompare(b[1],'pt-BR')), us=[...new Set(L.map(l=>l.uf))].sort();
  $('fr').innerHTML='<option value="">Todos os ramos</option>'+rs.map(([k,n])=>'<option value="'+esc(k)+'">'+esc(n)+'</option>').join('');
  $('fu').innerHTML='<option value="">Todos os estados</option>'+us.map(u=>'<option>'+esc(u)+'</option>').join('');
  const g=d.ramos.map(r=>r.gerado).sort().pop(); $('info').textContent='Atualizado em '+(g?new Date(g).toLocaleString('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}):'—')+' · acesso até '+dia(d.validade);
  tela('painel','conta'); desenha()}
$('fl').onsubmit=async ev=>{ev.preventDefault(); $('lm').textContent='Enviando…'; const r=await chama('entrar',{email:$('le').value}); $('lm').textContent=r.mensagem||'Não foi possível enviar.'};
$('fr').oninput=()=>{F.r=$('fr').value;vis=40;desenha()}; $('fu').oninput=()=>{F.u=$('fu').value;vis=40;desenha()};
$('ft').oninput=()=>{F.t=$('ft').value;vis=40;desenha()}; $('fo').oninput=()=>{F.o=$('fo').value;vis=40;desenha()};
for(const id of['br','bu'])$(id).onclick=ev=>{const b=ev.target.closest('.bar'); if(!b)return; const c=b.dataset.c; F[c]=F[c]===b.dataset.k?'':b.dataset.k; vis=40; desenha()};
$('limpa').onclick=()=>{F.r=F.u=F.t='';$('ft').value='';vis=40;desenha()};
$('bm').onclick=()=>{vis+=40;desenha()};
$('xls').onclick=async()=>{const b=$('xls'); b.disabled=true; b.textContent='Gerando…';
  try{
    if(!window.XLSX)await new Promise((ok,no)=>{const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js';s.onload=ok;s.onerror=no;document.head.appendChild(s)});
    const X=XLSX, f=filtrados(), d=s=>{const m=/^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/.exec(s||''); return m?Date.UTC(+m[1],m[2]-1,+m[3],+(m[4]||0),+(m[5]||0))/864e5+25569:null}; // data/hora do edital como série do Excel, sem fuso
    const cab=['Encerramento','Ramo','UF','Município','Órgão','Modalidade','Valor estimado (R$)','Abertura','Objeto','Ver no PNCP','Enviar proposta'];
    const ws=X.utils.aoa_to_sheet([cab,...f.map(l=>[d(l.fim_propostas),l.nome_ramo,l.uf,l.municipio,l._o,l.modalidade,l.valor_estimado||null,d(l.abertura_propostas),l.objeto,l.link?'Abrir':'',l.link_sistema_origem?'Abrir':''])]);
    f.forEach((l,i)=>{const c=n=>ws[X.utils.encode_cell({r:i+1,c:n})];
      for(const n of[0,7])if(c(n))c(n).z='dd/mm/yyyy hh:mm'; if(c(6))c(6).z='#,##0.00';
      if(/^https?:/.test(l.link||''))c(9).l={Target:l.link}; if(/^https?:/.test(l.link_sistema_origem||''))c(10).l={Target:l.link_sistema_origem}});
    ws['!autofilter']={ref:X.utils.encode_range({s:{r:0,c:0},e:{r:Math.max(f.length,1),c:cab.length-1}})};
    ws['!cols']=[16,26,5,22,44,22,18,16,90,12,15].map(w=>({wch:w}));
    const filtro=[F.r&&$('fr').selectedOptions[0].text,F.u,F.t&&'busca: '+F.t].filter(Boolean).join(' · ')||'nenhum (tudo)';
    const rs=X.utils.aoa_to_sheet([['Licitações no Radar — resumo'],['Gerado em',new Date().toLocaleString('pt-BR')],['Filtros',filtro],['Editais',f.length],['Valor estimado (ignora valores acima de R$ 1 bi)',somaValor(f)],[],['Ramo','Editais'],...conta(f,'nome_ramo'),[],['UF','Editais'],...conta(f,'uf')]);
    if(rs.B5)rs.B5.z='#,##0.00'; rs['!cols']=[{wch:48},{wch:20}];
    const cu=X.utils.aoa_to_sheet([['Como usar esta planilha'],['1. Na aba Editais, use as setas do cabeçalho para filtrar por ramo, estado, prazo ou valor.'],['2. Clique em "Abrir" para ver o edital no PNCP ou enviar a proposta no sistema do órgão.'],['3. Antes de enviar proposta, leia o edital oficial: prazos e regras podem mudar.'],['4. A lista é atualizada todo dia de manhã no painel. Baixe de novo para ter a versão mais nova.'],[],['Dados públicos do PNCP. Serviço independente, sem vínculo com o governo.']]);
    cu['!cols']=[{wch:100}];
    const wb=X.utils.book_new(); X.utils.book_append_sheet(wb,ws,'Editais'); X.utils.book_append_sheet(wb,rs,'Resumo'); X.utils.book_append_sheet(wb,cu,'Como usar');
    X.writeFile(wb,'licitacoes-no-radar-'+agoraBR().slice(0,10)+'.xlsx');
  }catch(e){alert('Não foi possível gerar o Excel agora. Tente de novo.')}
  b.disabled=false; b.textContent='Baixar Excel (.xlsx)'};
$('pags').onclick=async ev=>{const p=ev.target.dataset&&ev.target.dataset.p; if(!p)return;
  if(!confirm('Pedir reembolso deste pagamento? O acesso dele termina na hora e a renovação é cancelada.'))return;
  const r=await chama('reembolso_assinatura',{payment_id:p}); $('cm').textContent=r.mensagem||''; carrega()};
$('canc').onclick=async()=>{if(!confirm('Cancelar a renovação automática? Nada mais será cobrado e o acesso continua até o fim do mês já pago.'))return;
  const r=await chama('cancelar',{}); $('cm').textContent=r.mensagem||''; carrega()};
$('sair').onclick=async()=>{await chama('sair',{}); ses=''; guarda(); tela('entrar')};
(async()=>{const k=new URLSearchParams(location.search).get('k');
  if(k){history.replaceState(null,'',location.pathname); const r=await chama('entrar_link',{k});
    if(r.ok){ses=r.sessao;guarda()} else if(!ses){tela('entrar'); $('lm').textContent=r.mensagem||'Link inválido. Peça outro.'; return}}
  carrega()})();
</script>""".replace("__API__", API).replace("__BASE__", BASE).replace("__PRECO__", PRECO), "painel/index.html")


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
<div class=stats><div class=stat><b>{sum(len(v) for v in dados.values())}</b><span>editais abertos hoje</span></div><div class=stat><b>{hoje}</b><span>última atualização</span></div><div class=stat><b>{PRECO}</b><span>todos os ramos e estados</span></div></div>
<a class=cta href="{BASE}/assinar.html">Assinar por {PRECO}</a> <a href="{BASE}/painel/" style="margin-left:12px">Já sou assinante</a>{TRUST}</section>
<h2>Escolha o ramo</h2><ul class=grade>{''.join(itens) or '<li>atualizando…</li>'}</ul>
<div class=box>Os editais que encerram primeiro ficam grátis em cada página. A lista completa de todos os ramos e estados fica no painel do assinante, por <b>{PRECO}</b>, com acesso na hora.</div>"""
    urls.insert(0, pagina("Licitações no Radar — editais abertos por ramo e estado, atualizados todo dia",
                          "Editais recebendo propostas no PNCP por ramo e estado, conferidos com o registro oficial. Lista grátis e planilha completa.", corpo, "index.html"))
    pagina("Como funciona — Licitações no Radar", "Como o relatório é feito, o que vem na planilha e como receber.", f"""<h1>Como funciona</h1>
<ol><li>Veja grátis, em cada página de ramo e estado, quantos editais estão abertos hoje e os que encerram primeiro.</li>
<li>Assine por {PRECO} no cartão de crédito, pelo Mercado Pago. A assinatura renova sozinha todo mês até você cancelar.</li>
<li>Ao voltar do Mercado Pago, você já entra no painel. Depois, é só digitar seu e-mail no painel: enviamos um link de acesso (sem senha).</li>
<li>No painel: todos os ramos e estados, atualizados todo dia de manhã, com filtros e download para Excel.</li></ol>
<h2>O que vem em cada edital</h2><p>Número de controle PNCP, órgão, UF, município, modalidade, valor estimado, data de abertura e de encerramento das propostas,
objeto completo, link oficial no PNCP e link do sistema onde a proposta é enviada.</p>
<h2>O que não fazemos</h2><p>Não enviamos propostas, não analisamos edital, não garantimos vitória e não buscamos outros sites. Só ramos e estados do catálogo.</p>
<h2>Como conferimos</h2><p>A busca do PNCP só serve para achar o edital. Cada linha é lida no registro oficial da compra (API de consulta do PNCP).
Entra só o que tem órgão, UF, objeto, link e prazo de propostas ainda aberto no momento da geração.</p>""", "como-funciona.html")
    pagina("Regras, correção e reembolso — Licitações no Radar", "Escopo, correção e reembolso automáticos.", f"""<h1>Regras</h1>
<ul><li><b>Preço:</b> {PRECO}. Assinatura mensal com todos os ramos e estados. <b>Renovação automática:</b> cobrada todo mês no mesmo cartão até você cancelar. Cancele quando quiser pelo painel, sem multa: nada mais é cobrado e o acesso continua até o fim do mês já pago.</li>
<li><b>Prazo:</b> acesso imediato após a aprovação da cobrança no cartão.</li>
<li><b>Atualização:</b> todo dia de manhã. Entram só editais com prazo de proposta ainda aberto, conferidos no registro oficial.</li>
<li><b>Reembolso:</b> a pedido, em até 7 dias de cada pagamento, pelo próprio painel. <b>O acesso daquele pagamento termina no momento do reembolso</b> e a renovação é cancelada.</li>
<li><b>Contestação no cartão (chargeback) ou disputa:</b> o acesso é suspenso automaticamente enquanto o pagamento não estiver aprovado.</li>
<li><b>Dados:</b> públicos, do PNCP. Da sua conta guardamos o e-mail de acesso e os números da assinatura e dos pagamentos. Não há senha: o acesso é por link enviado ao seu e-mail. Os dados do cartão ficam só no Mercado Pago.</li></ul>""", "regras.html")
    pagina("Seu pedido — Licitações no Radar", "Download e pedido.", """<h1>Seu pedido</h1><div id=st class=box>Conferindo o pagamento no Mercado Pago…</div>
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
    pagina("Compra indisponível — Licitações no Radar", "Compra indisponível no momento. Nada foi cobrado.", f"""<h1>Compra indisponível agora</h1>
<div class=box><p id=m>Esta compra não pode ser feita agora.</p><p><b>Nada foi cobrado.</b></p></div>
<p>A lista grátis dos editais continua na página do ramo, atualizada todo dia. <a id=volta class=cta href="{BASE}/">Ver os editais</a></p>
<p class=mu>Veja também <a href="{BASE}/regras.html">regras, correção e reembolso</a>.</p>
<script>
const q=new URLSearchParams(location.search), M={{vendas_ainda_fechadas:'O pagamento online ainda está sendo ativado. Volte em breve: a assinatura do painel estará disponível por {PRECO}.',
 vendas_pausadas:'As vendas estão pausadas por alguns minutos para manutenção. Tente de novo mais tarde.'}};
const t=M[q.get('motivo')]||q.get('m'); if(t) document.getElementById('m').textContent=t;
const r=q.get('ramo')||'', u=(q.get('uf')||'').toLowerCase();
if(/^[a-z]+$/.test(r)) document.getElementById('volta').href='{BASE}/'+r+'/'+(/^[a-z]{{2}}$/.test(u)&&u!=='br'?u+'.html':'');
</script>""", "indisponivel.html")
    paginas_assinatura(dados)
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
