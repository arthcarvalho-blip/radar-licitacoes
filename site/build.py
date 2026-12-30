"""Monta o site estático (GitHub Pages) a partir de saida/<ramo>.json.
Uma página por ramo e por ramo+UF com editais abertos de verdade (prévia grátis útil), sitemap e IndexNow.
Uso: python site/build.py  -> docs/
"""
import datetime as dt, hashlib, html, json, math, os, re, shutil, sys, unicodedata

RAIZ = os.path.join(os.path.dirname(__file__), "..")
CAT = json.load(open(os.path.join(RAIZ, "gerador", "catalogo.json"), encoding="utf-8"))
DOCS = os.path.join(RAIZ, "docs")
BASE = "https://licitacoesnoradar.com.br"
API = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar"
PRECO_NUM = "59.90"  # único lugar do preço no site; o valor cobrado vem de radar.config preco_assinatura_centavos
PRECO_REAIS, PRECO_CENT = PRECO_NUM.split(".")
PRECO = f"R$ {PRECO_REAIS},{PRECO_CENT}/mês"  # assinatura: 30 dias de acesso ao painel, todos os ramos e estados (Arthur, 30/11)
ANUAL = "R$ 597"  # plano anual no PIX: pagamento único, 12 meses; o valor cobrado é ANO.preco em supabase/functions/radar-asaas/index.ts
API_PIX = API + "-asaas"
ANUAL_CENT, MES_CENT = int(ANUAL[3:].replace(".", "")) * 100, int(PRECO_REAIS + PRECO_CENT)
def reais(cent): return f"R$ {cent // 100},{cent % 100:02d}"  # contas do bloco de planos: saem dos dois preços acima, nunca escritas à mão
# Regra de apresentação (Arthur, 28/12): o número grande do anual é o valor por mês; o total vem menor, ao lado. Mensal primeiro, anual em destaque.
ANUAL_MES, ECONOMIA = reais(ANUAL_CENT // 12), reais(12 * MES_CENT - ANUAL_CENT)
ANUAL_REAIS, ANUAL_CENTS = ANUAL_MES[3:].split(",")
ANUAL_DIA, MES_DIA = reais(round(ANUAL_CENT / 365)), reais(round(MES_CENT / 30))
ANUAL_CURTO = f"{ANUAL_MES}/mês no anual ({ANUAL} no PIX, 12 meses)"
CONTA_ANO = f"No mensal, 12 meses dão {reais(12 * MES_CENT)}. No anual: {ANUAL}. Economia de {ECONOMIA} — dois meses."  # mudou preço: conferir "dois meses"
QUAL_PLANO = "Quer testar? Mensal. Quer o ano inteiro pelo menor valor por mês? Anual."
DIFERENCA = (f"O mensal custa {PRECO} no cartão, todo mês, e você cancela quando quiser. O anual sai por {ANUAL_MES}/mês: {ANUAL} à vista no PIX, pagamento único, 12 meses de acesso, "
             f"sem cobrança todo mês. {CONTA_ANO} O acesso é o mesmo nos dois: todos os ramos, os 27 estados e o download para Excel. {QUAL_PLANO}")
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


def norm_nome(t): return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
ACENTOS = {norm_nome(w): w for w in """Município Municípios São Câmara Fundação Educação Associação Saúde Administração Colégio Penitenciária Consórcio Serviço Serviços Água Águas
 Exército Assistência Autônomo Ciência Ciências Região Ministério Ceará Justiça Público Pública Públicos Públicas Goiás José País Aeronáutica Segurança Médio Comunitária Gestão Espírito Maranhão
 Previdência Polícia Multifinalitário Imóveis Trânsito Agência João Piauí Inovação Esperança Conceição Agropecuária Extensão Superintendência Sustentável Regulação Química Física Licitações
 Infância Adolescência Criança Guimarães Policlínica Técnico Tecnológico Tecnológica Científico Científica Perícia Indústria Comércio Agrícola Habitação Comunicação Informação Matemática
 Eletrônica Elétrica Elétricas Energética Logística Histórico Artístico Amazônia Rondônia Paraíba Pará Amapá Brasília Florianópolis Goiânia Belém Vitória Antônio Sebastião Inês Luís Três
 Repressão Divisão Estância Turística Hidráulica Econômico Econômica Orçamento Finanças Obstetrícia Odontologia Fonoaudiologia Contábeis Instituição Patrimônio Eleições Conservação
 Reabilitação Alimentação Nutrição Ação Ações Promoção Proteção Participação Construção Operações Aviação Navegação Doação Fé Fábrica Botânico Zoológico Jurídico Jurídica Judiciário Legislação Clínicas Integração Glória Custódia""".split()}
SIGLAS = set("UF CEM FME FMS FMAS SAAE CIS CIM IF SP MG RS PR SC RJ ES BA SE AL PE PB RN CE PI MA TO GO MT MS DF RO AC AM RR PA AP SA S/A EBSERH DNIT UFJF SENAC SENAI SESI SESC SEBRAE EMBRAPA IFAL ITEP UO ESP CETESB PRODESP ARCON AMAJE CISI IBGE INSS FUNAI IBAMA ICMBIO II III IV".split())
LIGACOES = {"DE", "DA", "DO", "DAS", "DOS", "E", "EM", "A", "O", "AO", "AOS", "AS", "NA", "NO", "PARA", "COM", "POR"}


def nome_proprio(s, municipio=""):
    """Órgãos vêm em MAIÚSCULAS e sem acento do PNCP. Só para exibir: maiúscula por palavra, siglas como estão, acento das palavras conhecidas e
    nome da cidade como o próprio PNCP escreve no campo município. O dado gravado não muda."""
    if not s or s != s.upper(): return s or ""
    s = re.sub(r"\bDO PARA\b", "DO PARÁ", s)
    def palavra(w, i):
        n = norm_nome(w).upper()
        if w in LIGACOES and i: return w.lower()
        if "/" in w and w != "S/A": return "/".join(palavra(x, i) for x in w.split("/"))
        if n.strip("().,") in SIGLAS or any(c.isdigit() for c in w) or not re.search("[AEIOUY]", n) and n.strip(".,") not in ("DR", "DRS", "STR"): return w
        return re.sub(r"[^\W\d_]+", lambda m: ACENTOS.get(norm_nome(m[0]), m[0].capitalize()), w)
    r = " ".join(palavra(w, i) for i, w in enumerate(s.split()))
    if municipio:
        a, b = norm_nome(r), norm_nome(municipio)
        k = re.search(rf"\b{re.escape(b)}\b", a) if len(a) == len(r) and len(b) == len(municipio) else None
        if k: r = r[:k.start()] + municipio + r[k.end():]
    return r


def cortar(t, n):
    """Corta em palavra inteira, com reticências."""
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,-–") + "…"


def prazo(fim, hoje_iso):
    """Selo de urgência (até 7 dias). O texto traz a data; quem troca por 'hoje/amanhã/em N dias' é o navegador (DATA_JS), no dia da visita."""
    try: d = (dt.date.fromisoformat(fim[:10]) - dt.date.fromisoformat(hoje_iso)).days
    except ValueError: return ""
    return "prazo encerrado" if d < 0 else f"encerra em {fim[8:10]}/{fim[5:7]}" if d <= 7 else ""


KIT = os.path.join(os.path.dirname(__file__), "kit")
PREMIUM = open(os.path.join(KIT, "premium.css"), encoding="utf-8").read()  # visual v5 (27/12): camada única de estilo, vale para todas as páginas
CHECKOUT_CSS = "<style>" + open(os.path.join(KIT, "checkout.css"), encoding="utf-8").read() + "</style>"  # só nas telas de pagamento
MOVIMENTO_CSS, MOVIMENTO_JS, RODAPE = (open(os.path.join(KIT, f), encoding="utf-8").read() for f in ("movimento.css", "movimento.js", "rodape.html"))  # movimento e rodapé (28/12)
CONTATO = "contato@editaisnoradar.com.br"  # caixa de contato do serviço, a mesma dos e-mails de divulgação
REEMBOLSO = (f'Vale para qualquer plano, mensal ou anual: você tem até 7 dias depois do pagamento para pedir, sem explicar o motivo. No mensal, peça com um clique na Área do assinante. '
             f'No anual no PIX, peça por <a href="mailto:{CONTATO}">{CONTATO}</a>. Veja a <a href="{BASE}/regras.html#reembolso">política de reembolso</a>.')  # texto único do reembolso: FAQ da página inicial e de assinar.html; a regra completa fica em regras.html
EMPRESA = "Holistica Carvalho Marketing Empresarial, CNPJ 36.770.541/0001-46"  # dado pelo Arthur em 28/12/2026; discreto: última linha do rodapé (kit/rodape.html), privacidade e termos
COMO_PAGA = 'O mensal é cobrado no cartão de crédito, pelo Mercado Pago, e você cancela na Área do assinante, em "Cancelar renovação".'
PIX_PORQUE = "O anual vem no PIX porque o pagamento único libera acesso sem cobrança mensal."
MUNICIPIOS_PNCP = ("5.468", "5.571")  # municípios que já publicaram no PNCP, de quantos existem (conferido em 26/12/2026; é a conta dos 98,2% do rodapé)
# O texto do kit v4 foi escrito para compra avulsa; o produto é assinatura mensal. Corrige só fatos (botões de crescimento ficam como estão).
CORRECOES = [
    ("<span>Paga uma vez e recebe a lista completa.</span>", "<span>Assine e veja a lista completa no seu painel.</span>"),
    ("Você recebe tudo num arquivo Excel, já organizado por ramo e por estado.", "Tudo fica na Área do assinante, com filtro por ramo e estado e download para Excel."),
    ("O pagamento é único e feito pelo Mercado Pago. Não pedimos cadastro: depois que o pagamento é confirmado, o download da planilha é liberado.",
     "O mensal é cobrado no cartão de crédito, pelo Mercado Pago. O anual é pago no PIX, pelo Asaas. Não há boleto. Depois da aprovação, você entra na Área do assinante por um link enviado ao seu e-mail, sem senha."),
    ("Em planilha Excel (.xlsx), que abre também", "Na Área do assinante, com filtros, e em planilha Excel (.xlsx) para baixar, que abre também"),
    ("Arquivo Excel (.xlsx), sem cadastro e sem mensalidade.", "Painel com todos os ramos e estados e download para Excel (.xlsx)."),
    ("<small>pagamento único, sem mensalidade</small>", f"<small style=\"letter-spacing:0;line-height:1.4\">renovação automática, cancele quando quiser. Ou {ANUAL_CURTO}</small>"),
    ("<span>pagamento único · reembolso em 7 dias</span>", "<span>cancele quando quiser</span>"),
    # plano anual no PIX: FAQ da página inicial (o rodapé fica em kit/rodape.html)
    ('<details><summary>Como funciona o reembolso?<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-chevron"/></svg></summary>',
     '<details><summary>Qual a diferença entre mensal e anual?<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-chevron"/></svg></summary>'
     f'<div class="ans"><p>{DIFERENCA}</p></div></details>'
     '<details><summary>Como funciona o reembolso?<svg class="ico" aria-hidden="true" focusable="false"><use href="#i-chevron"/></svg></summary>'),
    # cabeçalho: área do assinante a um clique
    ('</nav><a class="btn btn--sm header-cta"', '<a href="{{URL_HOME}}fornecedores.html">Para fornecedores</a><a href="{{URL_HOME}}painel/">Área do assinante</a></nav><a class="btn btn--sm header-cta"'),
    # títulos de bloco: CAIXA ALTA (já no kit) com Sora
    ("</style>", 'h2,h3,h4{font-family:Sora,"Plus Jakarta Sans",system-ui,sans-serif}' + re.sub(r"/\*.*?\*/\n?", "", PREMIUM + MOVIMENTO_CSS, flags=re.S) + "</style>"),
]
HTML_CRU = {"REEMBOLSO", "GRADE_RAMOS", "GRADE_UFS", "OPCOES_UF", "LISTA_EDITAIS", "MENSAGEM", "ABERTOS", "AMOSTRA_HOME", "RADAR", "PONTOS", "FAIXA_UF", "ACENTOS", "SIGLAS", "LIGACOES"}  # já montados aqui, com escape feito


def pontos(*lugares):
    """Pontos que acendem quando a varredura do radar passa: (ângulo a partir do alto, distância do centro em %). A volta leva 11 s e começa em 62 graus."""
    return "".join(f'<i class="pt" style="left:{50 + r * math.sin(math.radians(a)):.1f}%;top:{50 - r * math.cos(math.radians(a)):.1f}%;--t:{(a - 62) % 360 / 360 * 11 - 11:.2f}s"></i>' for a, r in lugares)
PONTOS = f'<span class="pts" aria-hidden="true">{pontos((20, 44), (75, 47), (118, 45), (165, 43), (212, 46), (262, 47), (300, 44), (342, 40))}</span>'
RADAR = f'<div class="radar" aria-hidden="true">{pontos((25, 32), (80, 21), (140, 38), (195, 26), (238, 41), (275, 30), (318, 37), (350, 18))}</div>'


def faixa_uf(linhas):
    """Faixa da página inicial: editais abertos por estado, cada edital uma vez. A segunda cópia só fecha a volta da animação."""
    n = {}
    for l in linhas:
        if l["uf"] in UFN and l["uf"] != "BR": n[l["uf"]] = n.get(l["uf"], 0) + 1
    li = '<li class="fx-t">Editais abertos por estado</li>' + "".join(f'<li>{e(UFN[u])} <b>{q}</b></li>' for u, q in sorted(n.items(), key=lambda x: -x[1]))
    return f'<div class="faixa-uf" role="region" aria-label="Editais abertos por estado" tabindex="0"><div class="fx"><ul>{li}</ul><ul aria-hidden="true">{li}</ul></div></div>'


def kit(modelo, caminho, extra="", main=None, indexar=None, refs=None, **v):
    """Preenche um modelo do kit v4. main= troca o <main> (casca para páginas sem modelo); extra vai antes de </body>;
    refs = [(ramo, gerado_brt)] dos relatórios mostrados na página: liga a faixa de aviso e os textos de data."""
    s = open(os.path.join(KIT, "modelos", modelo), encoding="utf-8").read()
    s = s.replace("<!--RODAPE-->", RODAPE)
    if modelo == "05-painel.html": s = s.replace("<!--DATA-->", DATA_JS)  # o painel tem estilo próprio, sem as camadas do site
    else:
        for a, b in CORRECOES: s = s.replace(a, b, 1 if a == "</style>" else -1)
    if main is not None:
        i, f = s.index('<main id="conteudo"'), s.index("</main>") + 7
        s = s[:i] + f'<main id="conteudo" class="casca"><div class="wrap">{main}</div></main>' + s[f:]
    if indexar: s = s.replace('<meta name="robots" content="noindex,nofollow">', '<meta name="robots" content="index,follow">')
    url = f"{BASE}/{caminho}".replace("/index.html", "/")
    v.update(URL=url, URL_HOME=f"{BASE}/", CONTATO=CONTATO, EMPRESA=EMPRESA, PRECO_RODAPE=PRECO, ANUAL_MES_RODAPE=f"{ANUAL_MES}/mês", ANUAL_RODAPE=ANUAL, RADAR=RADAR, PONTOS=PONTOS)
    for k, x in v.items(): s = s.replace("{{" + k + "}}", str(x) if k in HTML_CRU else e(str(x)))
    falta = set(re.findall(r"\{\{[A-Z_]+\}\}", s))
    assert not falta, f"{caminho}: placeholders sem valor {falta}"
    # o ícone embutido do kit tem aspas cruas dentro do href e o navegador o ignora: usa o arquivo publicado
    s = re.sub(r'<link rel="icon"[^\n]*>', f'<link rel="icon" type="image/svg+xml" href="{BASE}/favicon.svg">', s)
    # a folha das fontes não segura a primeira imagem da página: o texto sai na fonte do aparelho e troca em seguida
    s = re.sub(r'<link rel="stylesheet" (href="https://fonts\.googleapis[^>]*)>', r"""<link rel="stylesheet" \1 media="print" onload="this.media='all'"><noscript><link rel="stylesheet" \1></noscript>""", s)
    if refs:
        s = re.sub(r"<body[^>]*>", lambda m: m[0] + faixa(refs), s, count=1)
        extra = DATA_JS + f"<script>radarData({json.dumps(refs, ensure_ascii=False)})</script>" + extra
    if caminho == "index.html": s = s.replace("</head>", META_DOMINIO + "</head>", 1)
    s = s.replace("</head>", f"<script>{JORNADA_INICIO}</script>" + (JORNADA if tem_jornada(caminho) else "") + "</head>", 1)
    s = s.replace("</body>", f"<script>{MOVIMENTO_JS}</script>" + RASTRO + (PIXEL if tem_pixel(caminho) else "") + MP_APARELHO + extra + "</body>")
    p = os.path.join(DOCS, caminho); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(s); return url


# Páginas sem modelo no kit usam a casca do modelo 04 (cabeçalho, estilo, rodapé) com o conteúdo próprio no meio.
CASCA_CSS = ("<style>.casca{--mu:var(--mut);--li:var(--line);--ac:var(--bl);--ac-h:var(--bl-d);--ac2:#e8efff;--hd:var(--navy);--warn:#b4530b;--warn2:#fff2e5;padding-block:36px 64px}"
    ".casca .wrap{max-width:960px}.casca h1{margin:0 0 .5em}.casca h2{font-size:1.05rem;letter-spacing:.06em;margin:1.8em 0 .6em}.casca p,.casca ul,.casca ol{margin:0 0 .8em}.casca li{margin:.3em 0}.mu{color:var(--mu)}"
    + "".join(l.replace(".hero", ".caixa") + "\n" for l in CSS.split("\n") if l.startswith((".hero", ".stats", ".cta", ".trust", ".box", ".lista", ".ed", "@media", ".grade", ".borrao")))
    + ".casca .cta{border-radius:999px;min-height:48px;padding:12px 24px;background:var(--bl);box-shadow:0 8px 20px -10px rgba(31,94,255,.6)}.casca .cta:hover{background:var(--bl-d);color:#fff}</style>")
# Contador próprio de visitas (painel acessos.html): origem = utm_source ou site de onde veio, guardada na aba para as páginas seguintes.
# Quem abriu o painel neste navegador (o dono) não é contado.
RASTRO = ("<script>(function(){try{if(localStorage.getItem('radar_eu'))return;var q=new URLSearchParams(location.search),h='';"
    "try{h=document.referrer?new URL(document.referrer).hostname:''}catch(e){}"
    "var x=h&&h!==location.hostname?(/google|bing|duckduckgo|yahoo/.test(h)?'busca':/whatsapp/.test(h)?'whatsapp':/facebook|instagram|linkedin|t\\.co/.test(h)?'social':/mail|outlook|live\\.com/.test(h)?'email':'outro site'):'';"
    "var o=q.get('utm_source')||x||sessionStorage.getItem('radar_o')||'direto';sessionStorage.setItem('radar_o',o);"
    f"navigator.sendBeacon('{API}?acao=visita',new Blob([JSON.stringify({{p:location.pathname,o:o,r:h}})],{{type:'text/plain'}}))}}catch(e){{}}}})()</script>")
# Identificador do aparelho para o antifraude do Mercado Pago: cria window.MP_DEVICE_SESSION_ID. Async: não atrasa a página e, se falhar, nada para.
MP_APARELHO = '<script src="https://www.mercadopago.com/v2/security.js" view="checkout" async></script>'
FECHADAS = ("painel/", "obrigado", "indisponivel", "pix-30-dias.html")
# Acompanhamento de cada visita (29/12, relatorio.html): a chegada sai do <head>, antes de a página terminar de abrir; o resto (tempo, rolagem, cliques,
# passo do pagamento) vem num arquivo com defer, que não segura a página. No painel e no pedido só a chegada é contada. Para desligar: tirar as duas linhas em kit().
API_JORNADA = API + "-jornada"
JORNADA_INICIO = open(os.path.join(KIT, "jornada-inicio.js"), encoding="utf-8").read().replace("__JORNADA__", API_JORNADA).strip()
JORNADA_JS = open(os.path.join(KIT, "jornada.js"), encoding="utf-8").read()
JORNADA = f'<script src="/assets/jornada.js?v={hashlib.sha256(JORNADA_JS.encode()).hexdigest()[:8]}" defer></script>'
VISITAS_JS = r"""
<script>(function(){var b=document.getElementById('mudar-visitas'),t=document.getElementById('estado-visitas'),f=function(){var d=false;try{d=!!localStorage.getItem('radar_eu')}catch(e){}t.textContent=d?'Desligado neste navegador.':'';b.textContent=d?'Voltar a anotar':'Não anotar minhas visitas neste navegador'};
b.onclick=function(){try{if(localStorage.getItem('radar_eu'))localStorage.removeItem('radar_eu');else{localStorage.setItem('radar_eu','1');localStorage.removeItem('radar_anuncio');sessionStorage.removeItem('radar_j')}}catch(e){}f()};f()})()</script>"""  # botão da página de privacidade: quem desliga não é contado
def tem_jornada(caminho): return caminho in ("painel/ativar.html", "pix-30-dias.html") or not caminho.startswith(FECHADAS)
# Meta (29/12): verificação do domínio na página inicial e pixel só para quem veio de anúncio e aceitou. Fora: painel e pedido (têm link de acesso no endereço) e fornecedores (projeto Elo).
META_DOMINIO = '<meta name="facebook-domain-verification" content="b9zysjjya7s7yn25zncbbvqyygbi7o">'
PIXEL = ("<style>#medicao{position:fixed;left:12px;right:12px;bottom:12px;z-index:90;max-width:560px;margin:0 auto;background:#fff;color:#141a26;border:1px solid #dbe2ee;border-radius:14px;padding:10px 12px;display:flex;align-items:center;gap:10px;box-shadow:0 12px 32px -8px rgba(11,23,51,.35);font:13px/1.35 Inter,system-ui,sans-serif}"
    "#medicao[hidden]{display:none}#medicao p{margin:0;flex:1;color:inherit}#medicao a{color:#1f5eff}#medicao div{display:flex;gap:8px}#medicao button{min-height:44px;padding:0 12px;font:700 13px Inter,system-ui,sans-serif;border:1.5px solid #1f5eff;border-radius:999px;background:#fff;color:#1f5eff;cursor:pointer}</style>"
    "<script>" + open(os.path.join(KIT, "pixel.js"), encoding="utf-8").read() + "</script>")
def tem_pixel(caminho): return caminho == "painel/ativar.html" or not caminho.startswith(FECHADAS + ("fornecedores",))


def pagina(titulo, desc, corpo, caminho, refs=None):
    corpo = corpo.replace('class="hero', 'class="caixa').replace("class=hero", "class=caixa")  # .hero do kit pinta o título de branco
    return kit("04-compra-indisponivel.html", caminho, main=CASCA_CSS + corpo, indexar=not caminho.startswith(FECHADAS), refs=refs,
               TITULO_PAGINA=titulo, DESCRICAO=desc)


def fmt_data(s): return f"{s[8:10]}/{s[5:7]}/{s[:4]} {s[11:16]}".strip() if s else "—"
def brl(v): return ("R$ {:,.2f}".format(v).replace(",", "X").replace(".", ",").replace("X", ".")) if v else "não informado"


# Data honesta (26/12): a data dos dados é SEMPRE a do relatório (conferencia.gerado_brt, hora de Brasília). O relógio só serve para comparar.
# O HTML sai com a data escrita ("em DD/MM/AAAA"), que nunca vira mentira. "Hoje" e a faixa de aviso são decididos no navegador, no dia da
# visita (DATA_JS): a página fica no ar mesmo quando a coleta para, então conferir só na montagem não basta (01 a 07/12).
AGORA_BRT = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m-%dT%H:%M")
HOJE_ISO = AGORA_BRT[:10]


def dia_br(g): return f"{g[8:10]}/{g[5:7]}/{g[:4]}"
def data_ref(refs): return min(g for _, g in refs)  # vários ramos na página: vale o mais antigo, para nunca prometer atualidade a mais


def abertos(rotulo, refs):
    """'Editais abertos em DD/MM/AAAA'; o navegador troca por 'hoje (DD/MM/AAAA)' só se todos os relatórios da página forem do dia."""
    return f'<span data-abertos="{e(rotulo)}">{e(rotulo)}{" em " + dia_br(data_ref(refs)) if refs else ""}</span>'


def atualizado(refs):
    if not refs: return "Editais conferidos no PNCP"
    g = max(g for _, g in refs)  # última coleta; se algum ramo ficou para trás, a faixa diz qual
    return f"Atualizado em {dia_br(g)} às {g[11:16]}"


def faixa(refs):
    """Faixa de aviso no topo. Mesma regra do DATA_JS, para quem abre sem JavaScript."""
    velhos = [(n, g) for n, g in refs if g[:10] < HOJE_ISO]
    if not velhos: return '<div id="faixa-data" role="status" hidden></div>'
    g = data_ref(velhos); horas = (dt.datetime.fromisoformat(AGORA_BRT) - dt.datetime.fromisoformat(g)).total_seconds() / 3600
    quem = "" if len(velhos) == len(refs) else " de " + ", ".join(n for n, _ in velhos)
    return (f'<div id="faixa-data" role="status" style="{FAIXA_CSS}{FAIXA_48H if horas > 48 else ""}">'
            + (f"Última atualização{e(quem)}: {dia_br(g)} — a coleta de hoje ainda não chegou" if horas > 48 else
               f"Dados de {dia_br(g)[:5]}{e(quem)} — " + ("próxima atualização às 6h10" if AGORA_BRT[11:] < "06:10" else "atualização em andamento")) + "</div>")


FAIXA_CSS = "position:relative;z-index:61;background:#e6ecf4;color:#33475f;border-bottom:1px solid #c5d0de;padding:10px 16px;text-align:center;font-weight:600;font-size:.95rem;"
FAIXA_48H = "background:#ffe48a;color:#b00020;font-weight:800;font-size:1.05rem;border-bottom:3px solid #b00020;"
DATA_JS = """<script>
function radarData(refs){
  if(!refs.length)return;
  const agora=new Date().toLocaleString('sv-SE',{timeZone:'America/Sao_Paulo'}).replace(' ','T').slice(0,16), hoje=agora.slice(0,10);
  const br=g=>g.slice(8,10)+'/'+g.slice(5,7)+'/'+g.slice(0,4), antigo=l=>l.map(r=>r[1]).sort()[0];
  const ref=antigo(refs), dia=br(ref), velhos=refs.filter(r=>r[1].slice(0,10)<hoje), quando=velhos.length?' em '+dia:' hoje ('+dia+')';
  document.querySelectorAll('[data-abertos]').forEach(x=>{x.textContent=x.dataset.abertos+quando});
  if(!velhos.length)document.title=document.title.replace(' em '+dia,quando);
  document.querySelectorAll('[data-fim]').forEach(x=>{const d=Math.round((Date.parse(x.dataset.fim)-Date.parse(hoje))/864e5);
    x.textContent=d<0?'prazo encerrado':d===0?'encerra hoje':d===1?'encerra amanhã':'em '+d+' dias'});
  const f=document.getElementById('faixa-data'); if(!f)return;
  f.hidden=!velhos.length; if(!velhos.length)return;
  const g=antigo(velhos), horas=(Date.parse(agora+'Z')-Date.parse(g.slice(0,16)+'Z'))/36e5;
  f.style.cssText='__CSS__'+(horas>48?'__48H__':'');
  const quem=velhos.length<refs.length?' de '+velhos.map(r=>r[0]).join(', '):'';
  f.textContent=horas>48?'Última atualização'+quem+': '+br(g)+' — a coleta de hoje ainda não chegou'
    :'Dados de '+br(g).slice(0,5)+quem+' — '+(agora.slice(11)<'06:10'?'próxima atualização às 6h10':'atualização em andamento')}
</script>""".replace("__CSS__", FAIXA_CSS).replace("__48H__", FAIXA_48H)


def tabela(linhas, n=10):
    def card(l):
        selo = prazo(l["fim_propostas"], HOJE_ISO); fim = e(l["fim_propostas"][:10])
        return (f"<div class=ed><div class=pz>{e(fmt_data(l['fim_propostas']))}{f'<small data-fim={fim}>{selo}</small>' if selo else ''}</div>"
                f"<div><div class=og>{e(nome_proprio(l['orgao'], l['municipio']))}</div><span class=mu>{e(l['municipio'] or '')}/{e(l['uf'])}"
                f"{' · ' + e(brl(l['valor_estimado'])) if l['valor_estimado'] else ''}</span></div>"
                f"<a class=lk href=\"{e(l['link'])}\" rel=nofollow>Ver no PNCP ↗</a><div class=ob>{e(l['objeto'][:220])}</div></div>")
    resto = len(linhas) - n
    return (f"<div class=\"lista{' borrao' if resto > 0 else ''}\">{''.join(card(l) for l in linhas[:n])}</div>"
            + (f"<p class=mu>+ {resto} editais na planilha completa.</p>" if resto > 0 else ""))


def soma(linhas): return sum(l["valor_estimado"] for l in linhas if 0 < (l["valor_estimado"] or 0) <= 1e9)  # acima de R$ 1 bi é erro do PNCP
def unicos(dados):  # o mesmo edital pode estar em mais de um ramo; nos totais ele conta uma vez
    return list({l["id"]: l for v in dados.values() for l in v}.values())
def ancora(refs, linhas):
    """Tamanho da lista ao lado do preço. Valor e data saem do relatório; a data fica escrita para a frase continuar certa se a página envelhecer."""
    v = curto(soma(linhas))
    for a, b in ((" bi", " bilhões"), (" mi", " milhões")):
        if v.endswith(a): v = v[:-len(a)] + b
    return f"A lista de {dia_br(data_ref(refs))} soma {v} em compras públicas, em valor estimado. O Radar custa {ANUAL} pelo ano inteiro."
def curto(v): return next((f"R$ {v / d:.1f} {u}".replace(".", ",") for d, u in ((1e9, "bi"), (1e6, "mi"), (1e3, "mil")) if v >= d), brl(v))


LISTA_JS = """<script>(function(s){
  const lista=s.parentNode, reserva=lista.querySelector('template'), agora=()=>new Date().toLocaleString('sv-SE',{timeZone:'America/Sao_Paulo'}).replace(' ','T').slice(0,16);
  const vencido=x=>x.dataset.ate&&x.dataset.ate<=agora(), cartoes=()=>[...lista.querySelectorAll('.edital')], aviso=lista.querySelector('.lista-vazia'), curto=lista.querySelector('[data-bloco=curto]'), familia=lista.querySelector('[data-bloco=familia]');
  const tirar=()=>{cartoes().filter(vencido).forEach(x=>x.remove());aviso.hidden=cartoes().length>0;if(curto)curto.hidden=!lista.querySelector('.edital[data-curto]');if(familia)familia.hidden=!lista.querySelector('.edital[data-familia]')};
  tirar();
  const novos=reserva?[...reserva.content.children].filter(x=>!vencido(x)):[];
  while(cartoes().length<__N__&&novos.length)lista.insertBefore(novos.shift(),reserva);
  tirar();setInterval(tirar,60000)
})(document.currentScript)</script>"""


BLOCOS = (("tempo", "Dá tempo", "Editais com mais prazo para montar a proposta."),
          ("curto", "Prazo curto", "Dispensas, que costumam ter prazo menor, e editais que fecham nos próximos dias."),
          ("familia", "Agricultura familiar e credenciamento", "Muitos são só para produtor rural ou cooperativa. Confira no edital se a sua empresa pode participar."))
FAMILIA = re.compile(r"agricult\w*\s+(?:\w+\s+)?famil|empreendedor\w*\s+(?:\w+\s+)?famil|agricultura de interesse social|\bppais\b|programa de aquisi\w+ de alimentos|chamada p[uú]blica|chamamento p[uú]blico", re.I)


def so_familia(l, ramo):
    """Compra que a empresa comum, em geral, não pode atender: agricultura familiar e, em alimentos, credenciamento e chamada pública. Vai para o fim da lista grátis (29/12)."""
    return bool(FAMILIA.search(l["objeto"])) or ramo == "alimentos" and (l["modalidade"] or "").startswith(("Credenciamento", "Chamada"))


def prazo_curto(l):
    """Dispensa ou edital que fecha em menos de 5 dias: vai para o segundo bloco da lista grátis (acordado em 28/12)."""
    if (l["modalidade"] or "").startswith("Dispensa"): return True
    return bool(l["fim_propostas"]) and (dt.date.fromisoformat(l["fim_propostas"][:10]) - dt.date.fromisoformat(HOJE_ISO)).days < 5


def vence_em_7(l): return bool(l["fim_propostas"]) and (dt.date.fromisoformat(l["fim_propostas"][:10]) - dt.date.fromisoformat(HOJE_ISO)).days <= 7


def numero(l):
    """'76175884000187-1-000544/2026' -> '544/2026': sequencial e ano do registro no PNCP, que diferenciam dois editais do mesmo órgão."""
    m = re.search(r"-(\d+)/(\d{4})$", l["id"])
    return f"{int(m[1])}/{m[2]}" if m else l["id"]


def cartoes(linhas, ramo, n=10):
    """Cartões do kit (cartao-edital.html); o próprio modelo desfoca os últimos. Edital com prazo vencido não aparece: sai na montagem e,
    como a página fica horas no ar, também no navegador (LISTA_JS), que põe no lugar os da reserva: tantos quantos vencem até o meio-dia de amanhã.
    Dois blocos: "Dá tempo" primeiro e até 5 cartões de "Prazo curto" no fim. Só o prazo curto vence com a página no ar, então a reserva é dele.
    Agricultura familiar e credenciamento só entram se faltar edital aberto a qualquer empresa, em um terceiro bloco."""
    m = open(os.path.join(KIT, "cartao-edital.html"), encoding="utf-8").read()
    m = m[m.index("<article"):]
    vivos = [l for l in linhas if not l["fim_propostas"] or l["fim_propostas"] > AGORA_BRT]
    limite = (dt.date.fromisoformat(HOJE_ISO) + dt.timedelta(days=1)).isoformat() + "T12:00"
    familia = [l for l in vivos if so_familia(l, ramo)]; vivos = [l for l in vivos if not so_familia(l, ramo)]
    curtos = [l for l in vivos if prazo_curto(l)]
    folga = sorted((l for l in vivos if not prazo_curto(l)), key=vence_em_7)[:n - min(len(curtos), n // 2)]  # "Dá tempo" abre com quem tem mais de 7 dias
    reserva = min(sum(1 for l in curtos if l["fim_propostas"] and l["fim_propostas"] <= limite), 120)
    out, n_curtos = [], n - len(folga)
    curtos, familia = curtos[:n_curtos + reserva], familia[:max(0, n_curtos - len(curtos))]
    for l in folga + curtos + familia:
        v = {"PRAZO": fmt_data(l["fim_propostas"]), "SELO": prazo(l["fim_propostas"], HOJE_ISO), "ORGAO": nome_proprio(l["orgao"], l["municipio"]),
             "MUNICIPIO_UF": f"{l['municipio'] or ''}/{l['uf']}".lstrip("/"), "VALOR": brl(l["valor_estimado"]), "OBJETO": l["objeto"][:220], "LINK_PNCP": l["link"], "NUMERO": numero(l)}
        c = m.replace('<article class="edital"', f'<article class="edital" data-ate="{e(l["fim_propostas"][:16])}"{" data-familia" if so_familia(l, ramo) else " data-curto" if prazo_curto(l) else ""}', 1)
        for k, x in v.items(): c = c.replace("{{" + k + "}}", e(x))
        out.append(c.replace('<span class="seal"></span>', "").replace('<span class="seal">', f'<span class="seal" data-fim="{e(l["fim_propostas"][:10])}">'))
    def bloco(i, cs):
        chave, tit, sub = BLOCOS[i]
        return f'<div class="lista-tit" data-bloco="{chave}"><h3>{tit}</h3><p>{sub}</p></div>' + "".join(cs) if cs else ""
    return (bloco(0, out[:len(folga)]) + bloco(1, out[len(folga):min(n, len(folga) + len(curtos))]) + bloco(2, out[len(folga) + len(curtos):]) + f'<p class="lista-vazia"{" hidden" if out else ""}>Nenhum edital com prazo aberto nesta lista agora. A lista é atualizada todos os dias.</p>'
            + (f"<template>{''.join(out[n:])}</template>" if out[n:] and not familia else "") + LISTA_JS.replace("__N__", str(n)))


def amostra_home(dados, gerado):
    """3 editais reais para a tabela da página inicial, só dos ramos da coleta mais recente: prazo de 3 a 20 dias, objeto curto que cita o ramo,
    com valor e os dois links, de órgãos e estados diferentes. Campo que faltar sai como "—"."""
    dia = max(gerado.values(), default="")[:10]
    def dias(l): return (dt.date.fromisoformat(l["fim_propostas"][:10]) - dt.date.fromisoformat(HOJE_ISO)).days
    def falta(l): return sum(not l.get(k) for k in ("valor_estimado", "link", "link_sistema_origem"))
    def serve(r, l): return l.get("fim_propostas") and 3 <= dias(l) <= 20 and len(l["objeto"]) >= 35 and l["objeto"][0].isalpha() and any(
        t in l["objeto"].lower() for t in CAT[r]["termos"]) and not re.search(r"\d[\d./-]{9,}\d", l["objeto"])
    cand = sorted(((falta(l), len(l["objeto"]), l["id"], r, l) for r, v in dados.items() if gerado[r][:10] == dia for l in v if serve(r, l)), key=lambda c: c[:3])
    linhas, vistos = [], set()
    for *_, ramo, l in cand:
        if len(linhas) < 3 and not vistos & {ramo, l["uf"], l["orgao"]}: linhas.append(l); vistos |= {ramo, l["uf"], l["orgao"]}
    def link(u, t): return f'<a href="{e(u)}" target="_blank" rel="nofollow noopener">{t}</a>' if u else f"<span>{t}: —</span>"
    return "".join(
        f'<div class="dash-row real{" is-hot" if dias(l) <= 7 else ""}"><span title="{e(nome_proprio(l["orgao"], l["municipio"]))}">{e(cortar(nome_proprio(l["orgao"], l["municipio"]), 44)) or "—"}</span><span><i class="sr-only"> | </i>{e(l["uf"]) or "—"}</span>'
        f'<b>{e(curto(l["valor_estimado"])) if l["valor_estimado"] else "—"}</b><span class="dash-chip">{dia_br(l["fim_propostas"])}</span>'
        f'<span class="dash-obj"><em>{e((l["objeto"].capitalize() if l["objeto"].isupper() else l["objeto"])[:110])}</em>{link(l["link"], "Edital no PNCP")}{link(l.get("link_sistema_origem"), "Sistema de proposta")}</span></div>'
        for l in sorted(linhas, key=lambda l: l["fim_propostas"]))


def item_ramo(ramo, n):
    u, qtd = f'<use href="#i-{ramo}"/>', f"{n:,}".replace(",", ".")
    return (f'<li><a class="card-ramo" href="{BASE}/{ramo}/"><span class="ico-wrap"><span class="i4" style="--dl:-0s" aria-hidden="true"><span class="cube"><span class="tile"></span>'
            + "".join(f'<svg class="l{i}" viewBox="0 0 24 24">{u}</svg>' for i in (1, 2, 3))
            + f'</span></span></span><strong>{e(CAT[ramo]["nome"])}</strong><span class="qtd"><b>{qtd}</b> editais abertos</span></a></li>')


def item_uf(ramo, uf, n):
    return f'<li><a class="card-ramo card-uf" href="{BASE}/{ramo}/{uf.lower()}.html"><span class="uf">{uf}</span><strong>{e(UFN[uf])}</strong><span class="qtd"><b>{n}</b> editais</span></a></li>'


CURTO = {"limpeza": "limpeza", "epi": "EPI", "escritorio": "material de escritório", "alimentos": "alimentos", "construcao": "construção", "informatica": "informática", "uniformes": "uniformes", "mobiliario": "mobiliário"}  # nome do setor nos botões


def opcoes_uf(ramo, atual, validas, total):
    """Lista suspensa de estados, logo acima dos editais. O valor é o endereço da página."""
    return "".join(f'<option value="{BASE}/{ramo}/{arq}"{" selected" if uf == atual else ""}>{e(rot)} ({n:,})</option>'.replace(",", ".")
                   for uf, arq, rot, n in [("BR", "", "Todo o Brasil", total)] + [(u, f"{u.lower()}.html", UFN[u], len(v)) for u, v in sorted(validas.items(), key=lambda x: UFN[x[0]])])


def pagina_ramo(modelo, caminho, ramo, uf, linhas, titulo, sub, refs, titulo_pag, desc, **extra):
    return kit(modelo, caminho, TITULO_PAGINA=titulo_pag, DESCRICAO=desc, TITULO=titulo, SUBTITULO=sub, refs=refs,
               DATA=dia_br(data_ref(refs)), ATUALIZADO=atualizado(refs), ABERTOS=abertos("Editais abertos", refs),
               LINK_COMPRA=f"{BASE}/assinar.html?ramo={ramo}&uf={uf}", LISTA_EDITAIS=cartoes(linhas, ramo), NOME_CURTO=CURTO.get(ramo, CAT[ramo]["nome"].lower()), N_EDITAIS=f"{len(linhas):,}".replace(",", "."),
               N_URGENTES=sum(1 for l in linhas if prazo(l["fim_propostas"], HOJE_ISO)), PRECO=PRECO, PRECO_NUM=PRECO_NUM, N_MUN=MUNICIPIOS_PNCP[0], N_MUN_TOTAL=MUNICIPIOS_PNCP[1],
               VALOR_TOTAL=curto(soma(linhas)), **extra)


def botao(ramo, uf): return f'<a class=cta href="{BASE}/assinar.html?ramo={ramo}&uf={uf}">Ver todos os editais — {PRECO}</a>'
TRUST = "<div class=trust><span>Fonte oficial: PNCP</span><span>Cada edital conferido no registro oficial</span><span>Acesso após aprovação do pagamento</span></div>"


def hero(titulo, sub, ramo, uf, linhas):
    total = sum(l["valor_estimado"] for l in linhas)
    curto = sum(1 for l in linhas if prazo(l["fim_propostas"], HOJE_ISO))
    return (f"<section class=hero><h1>{titulo}</h1><p class=mu>{sub}</p><div class=stats>"
            f"<div class=stat><b>{len(linhas)}</b><span>editais abertos</span></div>"
            f"<div class=stat><b>{e(brl(total))}</b><span>em valor estimado</span></div>"
            f"<div class=stat><b>{curto}</b><span>encerram em até 7 dias</span></div></div>{botao(ramo, uf)}{TRUST}</section>")


def bloco_compra(ramo, uf, n, valor_total):
    return f"""<div class=box><h2 style="margin-top:0">Lista completa: {n} editais de {e(CAT[ramo]['nome'].lower())} em {e(UFN[uf])}</h2>
<p>Na Área do assinante: órgão, município, modalidade, valor estimado (soma {e(brl(valor_total))}),
abertura e encerramento das propostas, objeto completo e link oficial de cada edital, com filtro por estado e download para Excel.
A assinatura vale para <b>todos os ramos e estados</b>, atualizados todos os dias.</p>
<p><b>{PRECO}</b> no cartão de crédito pelo Mercado Pago, com renovação automática todo mês. Cancele quando quiser na Área do assinante. Ou <a href="{BASE}/assinar-pix.html">{ANUAL_CURTO}</a>, pagamento único.</p>{botao(ramo, uf)}
</div>"""


FORM_CSS = """<style>[hidden]{display:none!important}.f{display:grid;gap:10px;max-width:420px}.f input,.f select,.flt input,.flt select{font:inherit;padding:10px 12px;border:1px solid var(--li);border-radius:10px;background:#fff;width:100%}@media(max-width:760px){.f input,.f select,.flt input,.flt select{font-size:16px}}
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
@media(max-width:720px){.pre,.flt,.duas{grid-template-columns:1fr}.kpi b{font-size:1.45rem}}
.ck{position:relative;display:grid;grid-template-columns:1fr 1fr;gap:28px;align-items:center;padding:48px;border-radius:28px;overflow:hidden;color:#fff;
 background:radial-gradient(900px 420px at 0% 0%,rgba(31,94,255,.35),transparent 60%),radial-gradient(700px 400px at 100% 100%,rgba(47,209,154,.18),transparent 60%),#0b1733;
 box-shadow:0 30px 60px -30px rgba(11,23,51,.55)}
.ck:before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.04) 1px,transparent 1px);background-size:40px 40px;pointer-events:none}
.ck>*{position:relative}.ck-l{grid-column:1/-1}.ck .ck-card{align-self:stretch}
.ck-tag{display:inline-flex;align-items:center;gap:8px;font-size:.8rem;font-weight:600;color:#cfe0ff;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);padding:6px 12px;border-radius:999px}
.ck-tag i{width:8px;height:8px;border-radius:50%;background:#2fd19a;box-shadow:0 0 0 4px rgba(47,209,154,.2)}
.ck-h{font:800 clamp(2rem,4vw,3rem)/1.08 Sora,Inter,sans-serif;letter-spacing:-.03em;text-transform:none;color:#fff;margin:18px 0 14px}
.ck-h em{font-style:normal;background:linear-gradient(90deg,#7fb0ff,#2fd19a);-webkit-background-clip:text;background-clip:text;color:transparent}
.ck-p{color:#b9c6e0;font-size:1.05rem;line-height:1.6;max-width:34rem;margin:0 0 26px}
.ck-st{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:26px}
.ck-st div{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:16px;padding:14px 16px}
.ck-st b{display:block;font:800 1.7rem/1.1 Sora,Inter,sans-serif;color:#fff}.ck-st span{font-size:.78rem;color:#9fb0d0}
.ck-pas{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:8px 18px}.ck-pas li{display:flex;align-items:center;gap:8px;font-size:.9rem;color:#cfd9ee}
.ck-pas b{display:grid;place-items:center;width:24px;height:24px;border-radius:50%;background:#1f5eff;font-size:.78rem}
.ck-card{background:#fff;color:#141a26;border-radius:22px;padding:30px;box-shadow:0 24px 50px -20px rgba(0,0,0,.5)}
.ck-top{display:flex;justify-content:space-between;align-items:center;font:700 .8rem/1 Sora,Inter,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:#5d6779}
.ck-sel{white-space:nowrap;background:#e7f8f1;color:#0a7a55;padding:6px 10px;border-radius:999px;letter-spacing:.02em;text-transform:none;font-size:.78rem}
.ck-pr{font:800 3.6rem/1 Sora,Inter,sans-serif;letter-spacing:-.04em;color:#0b1733;margin:18px 0 4px;display:flex;align-items:flex-start}
.ck-pr small{font-size:1.2rem;margin:.5rem .3rem 0 0;color:#5d6779}.ck-pr sup{font-size:1.6rem;margin-top:.35rem}.ck-pr span{font-size:1rem;color:#5d6779;font-weight:600;align-self:flex-end;margin:0 0 .45rem .3rem;letter-spacing:0}
.ck-dia{color:#5d6779;font-size:.9rem;margin:0 0 18px}
.ck-inc{list-style:none;padding:16px 0;margin:0 0 18px;border-top:1px solid #e8ecf3;border-bottom:1px solid #e8ecf3;display:grid;gap:10px}
.ck-inc a,.ck-seg a{display:inline-block;padding:3px 0;margin:-3px 0}.ck-inc li{display:flex;gap:10px;font-size:.95rem}.ck-inc li:before{content:"✓";flex:none;display:grid;place-items:center;width:20px;height:20px;border-radius:50%;background:#e8efff;color:#1f5eff;font-size:.72rem;font-weight:800}
.ck-f{display:grid;grid-template-columns:minmax(0,1fr);gap:8px}.ck-f label{font-weight:700;font-size:.9rem}.ck-f label span{font-weight:500;color:#5d6779}
.ck-f input{font:inherit;padding:14px 16px;border:1.5px solid #dbe2ee;border-radius:12px;background:#f8fafd;transition:border-color .15s,box-shadow .15s}
.av a{color:inherit}.ck-f+.ck-fine,.ck-f+noscript+.ck-fine,#px-exp{margin-top:14px}.ck-f .ck-er{margin:0;color:#b00020;font-size:.88rem;font-weight:600}
.ck-f input:focus{outline:0;border-color:#1f5eff;background:#fff;box-shadow:0 0 0 4px rgba(31,94,255,.15)}
.ck-f button{margin-top:6px;font:700 1.05rem/1 Sora,Inter,sans-serif;color:#fff;border:0;border-radius:12px;padding:17px;cursor:pointer;background:linear-gradient(135deg,#1f5eff,#3d7bff);box-shadow:0 12px 24px -10px rgba(31,94,255,.7);transition:transform .15s,box-shadow .15s}
.ck-f button:hover{transform:translateY(-1px);box-shadow:0 16px 28px -10px rgba(31,94,255,.8)}.ck-f button:disabled{opacity:.7;cursor:wait;transform:none}
.ck-f button i{font-style:normal;margin-left:6px}
.ck-seg{list-style:none;padding:0;margin:18px 0 0;display:grid;gap:8px}.ck-seg li{display:flex;align-items:center;gap:8px;font-size:.85rem;color:#3d4757}
.ck-seg svg{width:16px;height:16px;flex:none;fill:none;stroke:#0a7a55;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.ck-fine{font-size:.78rem;color:#8590a3;margin:14px 0 0;line-height:1.5}
.ck-tot{font-size:1.02rem;font-weight:700;color:#0b1733;margin:8px 0 2px}.ck-l+.ck-pl{margin:0}.ck h2.ck-pl{grid-column:1/-1;color:#fff}.ck-ouro{box-shadow:0 0 0 3px #dfab42,0 24px 50px -20px rgba(0,0,0,.5)}
.ck-ct{grid-column:1/-1;display:grid;gap:8px;color:#cfd9ee}.ck .ck-ct p{margin:0}.ck-ct b{color:#fff}.ck-ct .ck-anc{font-size:.9rem;color:#b9c6e0}
@media(max-width:860px){.ck{grid-template-columns:minmax(0,1fr);padding:28px 20px;gap:28px;border-radius:22px}.ck-st b{font-size:1.35rem}.ck-card{padding:24px 20px}}
@media(max-width:420px){.ck-st{grid-template-columns:1fr 1fr}.ck-pr{font-size:3rem}}</style>"""


# Checkout: cria a assinatura por fetch para guardar no navegador o código n (só este navegador recebe sessão direta na volta do MP).
# Sem JS ou se o fetch falhar, o formulário segue normal e o acesso chega por link no e-mail.
ASSINAR_JS = r"""<script>
const API='__API__', $=i=>document.getElementById(i); if(new URLSearchParams(location.search).get('erro'))$('erro').hidden=false;
// Uma chave por carregamento da página (clique duplo repete a chave); se a pessoa corrigir o e-mail, a chave muda.
const nova=()=>{try{return crypto.randomUUID()}catch(e){return Date.now().toString(36)+'-'+Math.random().toString(36).slice(2)+Math.random().toString(36).slice(2)}}; let chave=nova(), emAntes='';
const aparelho=async()=>{for(let t=0;t<15&&!window.MP_DEVICE_SESSION_ID;t++)await new Promise(f=>setTimeout(f,100)); return String(window.MP_DEVICE_SESSION_ID||'').slice(0,255)};
$('fa').onsubmit=async ev=>{ev.preventDefault(); const b=$('fa').querySelector('button'), em=$('fa').email.value.trim(); b.disabled=true; b.textContent='Abrindo o Mercado Pago…';
  try{radarEvento('InitiateCheckout',{value:__MES__,currency:'BRL',content_name:'mensal'})}catch(e){}
  try{if(emAntes&&emAntes!==em)chave=nova(); emAntes=em; const d=await aparelho(), corpo={email:em,idempotency_key:chave}; if(d)corpo.device_id=d;
    const r=await fetch(API+'?acao=assinar&redir=0',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(corpo)}).then(r=>r.json());
    if(r.ok&&r.link){try{if(r.n)localStorage.setItem('radar_nonce',r.n)}catch(e){} foi('1'); location.href=r.link; return}
    $('erro').innerHTML=(r.mensagem||'Não foi possível iniciar agora.').replace(/</g,'&lt;')+' <b>Nada foi cobrado agora.</b>'+(r.painel?' <a href="__BASE__/painel/">Abrir a Área do assinante</a>':''); $('erro').hidden=false}
  catch(e){$('fa').submit(); return}
  b.disabled=false; b.textContent='Assinar agora'};
// Plano aberto: ?plano=anual abre no anual. O e-mail digitado vai junto na troca.
const ck=document.querySelector('.ck');
const plano=(v,rola)=>{const de=$(ck.dataset.plano==='anual'?'pe':'em').value; ck.dataset.plano=v; document.querySelector('input[name=plano][value='+v+']').checked=true;
  const para=$(v==='anual'?'pe':'em'); if(de&&!para.value)para.value=de; if(rola)$('planos').scrollIntoView({block:'start'})};
document.querySelectorAll('input[name=plano]').forEach(r=>{r.onchange=()=>plano(r.value)});
document.querySelectorAll('a[data-troca]').forEach(a=>{a.onclick=ev=>{ev.preventDefault(); plano(a.dataset.troca,true); document.querySelector('input[name=plano]:checked').focus({preventScroll:true})}});
const qs=new URLSearchParams(location.search); plano(qs.get('plano')==='anual'?'anual':'mensal');
// Quem vem da página de um setor vê editais daquele setor.
const ex=[...document.querySelectorAll('[data-ramo]')], meu=ex.find(x=>x.dataset.ramo&&x.dataset.ramo===qs.get('ramo')); if(meu)ex.forEach(x=>{x.hidden=x!==meu});
// Quem volta do Mercado Pago pelo botão do navegador reencontra o botão funcionando (a página pode voltar da memória, congelada em "Abrindo").
const foi=v=>{try{if(v)sessionStorage.setItem('radar_mp',v);else{const x=sessionStorage.getItem('radar_mp');sessionStorage.removeItem('radar_mp');return x}}catch(e){}};
addEventListener('pageshow',()=>{const b=$('fa').querySelector('button'); b.disabled=false; if(/^Abrindo/.test(b.textContent))b.textContent='Assinar agora'; if(foi()){$('volta').hidden=false; requestAnimationFrame(()=>scrollTo(0,0))}});
</script>"""


PIX_CSS = """<style>.px{grid-template-columns:minmax(0,480px);justify-content:center}.px h1{font-size:1.5rem;text-transform:none;letter-spacing:-.02em;margin:0 0 .4em}
#px-img{display:block;margin:14px auto;width:240px;height:240px;border:1px solid #e8ecf3;border-radius:12px;padding:8px;background:#fff;image-rendering:pixelated}
.px-v{display:flex;justify-content:space-between;align-items:center;border-block:1px solid #e8ecf3;padding:12px 0}.px-v b{font:800 1.5rem/1 Sora,Inter,sans-serif;color:#0b1733}
#px-qr ol{padding-left:1.2em;font-size:.92rem}#px-qr label{font-weight:700;font-size:.9rem}
#px-cod{width:100%;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;padding:12px;border:1.5px solid #dbe2ee;border-radius:12px;background:#f8fafd;resize:none;word-break:break-all;margin:6px 0 10px}
#px-copiar{width:100%}</style>"""


# Troca entre os dois planos que já existem, sem preço novo: subir (mensal -> anual) e descer (anual -> mensal). O endereço vale sem JavaScript.
TROCA_ANUAL = (f'<p class=ck-troca>Prefere pagar uma vez só? No anual sai por <b>{ANUAL_MES}/mês</b>: {ANUAL} à vista no PIX, 12 meses. Economia de {ECONOMIA}.<br>'
               f'<a data-troca=anual href="{BASE}/assinar-pix.html">Mudar para o anual no PIX</a></p>')
TROCA_MENSAL = (f'<p class=ck-troca>Prefere começar pelo mensal? São <b>{PRECO}</b> no cartão, e você cancela quando quiser. O acesso é o mesmo.<br>'
                f'<a data-troca=mensal href="{BASE}/assinar.html?plano=mensal">Mudar para o mensal no cartão</a></p>')

# Cartão recusado: a saída é o PIX. Com a assinatura mensal ainda aberta o Mercado Pago pode tentar cobrar de novo, por isso o aviso de cancelar antes.
PIX_RECUSA = (f'<p class=ck-troca><b>Sem cartão: 30 dias no PIX por R$ {PRECO_REAIS},{PRECO_CENT}.</b> Pagamento único, sem renovação, com o mesmo acesso. <span id=pix-antes hidden>Antes, clique em "Cancelar renovação" na Área do assinante, para o cartão não ser cobrado depois.</span><br>'
              f'<a id=pix-mes data-troca-mes href="{BASE}/pix-30-dias.html">Pagar 30 dias no PIX</a></p>'
              f'<p class=ck-fine>Se preferir 12 meses, o anual no PIX sai por {ANUAL_MES}/mês: {ANUAL} à vista. <a data-troca=anual href="{BASE}/assinar-pix.html">Ver o anual no PIX</a></p>')


def cartao_pix(n_ramos):
    """Cartão do plano anual com o formulário (assinar.html e assinar-pix.html). method=post: sem JavaScript, CPF e e-mail não vão para o endereço."""
    return f"""<div class="ck-card ck-ouro" id=anual><div class=ck-top><span>Anual</span><span class=ck-sel>Melhor valor por mês</span></div>
<div class=ck-pr><small>R$</small>{ANUAL_REAIS}<sup>,{ANUAL_CENTS}</sup><span>/mês</span></div><p class=ck-tot>{ANUAL} à vista no PIX — 12 meses</p><p class=ck-dia>Você economiza {ECONOMIA} em relação ao mensal. Equivale a {ANUAL_DIA} por dia.</p>
<ul class=ck-inc><li>Pagamento único, sem cobrança todo mês</li><li>12 meses de acesso</li><li><a href="{BASE}/regras.html#reembolso">7 dias de garantia</a></li><li>Todos os ramos ({n_ramos}) e os 27 estados</li><li>Mesma Área do assinante e Excel do plano mensal</li></ul>
<form id=fp class=ck-f action="{API_PIX}?acao=criar_pix" method=post>
{campos_pix()}
<p class=ck-hoje><span>Pagamento único</span><b>{ANUAL},00</b></p>
<button>Gerar PIX anual</button></form>
<noscript><p class=ck-fine>Para gerar o PIX, ative o JavaScript do navegador.</p></noscript>
<p class=ck-fine>Pagamento processado pelo Asaas. Nome e CPF/CNPJ servem só para emitir a cobrança. {PIX_PORQUE}</p>
{TROCA_MENSAL}</div>"""


# PIX anual: o formulário cria a cobrança e guarda a resposta (sem CPF) nesta aba; assinar-pix.html mostra o QR e pergunta o estado a cada 5 s, por até 10 min.
PIX_JS = r"""<script>
(function(){const API='__API_PIX__', $=i=>document.getElementById(i), K='__CHAVE__'; let P=null, fim=0;
const le=()=>{try{return JSON.parse(sessionStorage.getItem(K)||'null')}catch(e){return null}}, grava=v=>{try{v?sessionStorage.setItem(K,JSON.stringify(v)):sessionStorage.removeItem(K);return true}catch(e){return false}};
const diz=t=>{$('px-t').textContent=t[0]; $('px-s').textContent=t[1]};
function mostra(p){P=p; $('px-form').hidden=true; $('px-pagar').hidden=false; $('px-qr').hidden=false; $('px-ok').hidden=true; $('px-novo').hidden=true; $('px-troca').hidden=true;
  diz(['Pague com PIX para liberar o acesso','O acesso chega no e-mail assim que o pagamento for confirmado.']);
  $('px-valor').textContent=(p.valor_centavos/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'});
  $('px-img').src='data:image/png;base64,'+p.qr_image; $('px-cod').value=p.copy_paste;
  const x=/^(\d{4})-(\d\d)-(\d\d)/.exec(p.expiracao||''); $('px-exp').textContent=x?'Este código vale até '+x[3]+'/'+x[2]+'/'+x[1]+'.':'';
  window.scrollTo(0,0); fim=Date.now()+6e5; olha()}
async function olha(){const p=P; if(!p)return;
  const r=await fetch(API+'?acao=status&pedido_id='+encodeURIComponent(p.pedido_id)+'&token='+encodeURIComponent(p.token)).then(r=>r.json()).catch(()=>({}));
  if(P!==p)return;
  if(r.estado==='pago'){try{radarEvento('Purchase',{value:p.valor_centavos/100,currency:'BRL',content_name:'__PLANO__'},'pix-'+p.pedido_id)}catch(e){}
    $('px-troca').hidden=true; diz(['Pagamento confirmado','Enviamos o link de acesso para o seu e-mail. Confira também o spam. Se preferir, abra a Área do assinante e peça outro link com o mesmo e-mail.']);
    $('px-qr').hidden=true; $('px-ok').hidden=false; grava(null);
    // Este navegador gerou o PIX: entra direto quando o servidor permite. O link também vai por e-mail.
    if(p.entrada){const s=await fetch(API+'?acao=entrar_pix',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({pedido_id:p.pedido_id,token:p.token,entrada:p.entrada})}).then(r=>r.json()).catch(()=>({}));
      if(s.ok&&s.sessao){try{localStorage.setItem('radar_sessao',s.sessao); diz(['Pagamento confirmado','Seu acesso está liberado neste navegador. Também enviamos o link para o seu e-mail, para entrar em outro aparelho.'])}catch(e){}}}
    return}
  if(r.estado==='expirado'||r.motivo==='pedido_nao_encontrado'){diz(['Este PIX expirou','Gere outro para continuar. Se você já pagou, o acesso chega no seu e-mail.']); $('px-qr').hidden=true; $('px-novo').hidden=false; $('px-troca').hidden=false; return}
  if(Date.now()<fim)setTimeout(olha,5000);
  else{$('px-s').textContent='Ainda não recebemos a confirmação. Se você já pagou, pode fechar esta página: o acesso chega no e-mail assim que o pagamento for confirmado.'; $('px-novo').hidden=false}}
$('fp').onsubmit=async ev=>{ev.preventDefault(); const f=$('fp'), b=f.querySelector('button'), m=$('pm'), doc=f.cpfCnpj.value.replace(/\D/g,''); m.hidden=true;
  const erro=(t,painel)=>{m.textContent=t; if(painel){const a=document.createElement('a'); a.href='__BASE__/painel/'; a.textContent=' Abrir a Área do assinante'; m.append(a)} m.hidden=false; b.disabled=false; b.textContent='__BOTAO__'};
  if(doc.length!==11&&doc.length!==14)return erro('Digite um CPF com 11 números ou um CNPJ com 14 números.');
  b.disabled=true; b.textContent='Gerando o PIX…'; try{radarEvento('InitiateCheckout',{value:__VALOR__,currency:'BRL',content_name:'__PLANO__'})}catch(e){}
  const r=await fetch(API+'?acao=criar_pix',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({nome:f.nome.value.trim(),cpfCnpj:doc,email:f.email.value.trim(),plano:'__PLANO__'})}).then(r=>r.json()).catch(()=>({mensagem:'Falha de conexão. Tente de novo.'}));
  if(!r.ok)return erro(r.mensagem||'Não foi possível gerar o PIX agora. Tente de novo.',r.painel);
  b.disabled=false; b.textContent='__BOTAO__'; const guardou=grava(r);
  if($('px-pagar'))return mostra(r);
  if(guardou)location.href='__BASE__/assinar-pix.html'; else erro('Seu navegador bloqueou esta etapa. Abra a página Plano anual no PIX, no rodapé, e gere por lá.')};
if($('px-pagar')){
  $('px-copiar').onclick=async()=>{const c=$('px-cod'); let ok=false; try{await navigator.clipboard.writeText(c.value); ok=true}catch(e){c.select(); try{ok=document.execCommand('copy')}catch(e){}}
    $('px-copiar').textContent=ok?'Código copiado':'Selecione e copie o código'; setTimeout(()=>{$('px-copiar').textContent='Copiar código PIX'},2500)};
  $('px-novo').onclick=()=>{P=null; grava(null); $('px-pagar').hidden=true; $('px-form').hidden=false};
  const g=le(); if(g&&g.pedido_id&&g.copy_paste)mostra(g)}
})();
</script>""".replace("__API_PIX__", API_PIX).replace("__BASE__", BASE)


def pix_js(plano, valor, botao, chave):  # chave: onde a aba guarda o PIX aberto; uma por plano, para um QR nunca aparecer na página do outro
    return PIX_JS.replace("__PLANO__", plano).replace("__VALOR__", valor).replace("__BOTAO__", botao).replace("__CHAVE__", chave)


PIX_ANUAL_JS = pix_js("anual", str(ANUAL_CENT // 100), "Gerar PIX anual", "radar_pix")
PIX_MES_JS = pix_js("mes", PRECO_NUM, "Gerar PIX de 30 dias", "radar_pix_mes")


def campos_pix():
    return """<label for=pn>Nome completo ou razão social</label><input id=pn name=nome required minlength=3 maxlength=120 autocomplete=name>
<label for=pd>CPF ou CNPJ <span>(só números)</span></label><input id=pd name=cpfCnpj required inputmode=numeric maxlength=18 autocomplete=off>
<label for=pe>Seu e-mail <span>(é com ele que você entra)</span></label><input id=pe name=email type=email required autocomplete=email placeholder="voce@empresa.com.br">
<p id=pm class=ck-er role=alert hidden></p>"""


def cartao_mes(n_ramos):
    """30 dias no PIX, sem renovação (OK do Arthur em 29/12). Só se chega aqui pela tela de cartão recusado ou pelo aviso de quem voltou do Mercado Pago: não é um terceiro plano do site."""
    return f"""<div class=ck-card id=mes><div class=ck-top><span>30 dias no PIX</span><span class=ck-sel>Sem renovação</span></div>
<div class=ck-pr><small>R$</small>{PRECO_REAIS}<sup>,{PRECO_CENT}</sup></div><p class=ck-tot>Pagamento único no PIX, sem cartão</p><p class=ck-dia>30 dias de acesso a partir da confirmação. Nada mais é cobrado depois.</p>
<ul class=ck-inc><li>Todos os ramos ({n_ramos}) e os 27 estados</li><li>Mesma Área do assinante e Excel do plano mensal</li><li><a href="{BASE}/regras.html#reembolso">7 dias de garantia</a></li></ul>
<p id=mes-antes class=av hidden>Sua assinatura no cartão ainda está aberta. Antes de pagar, clique em "Cancelar renovação" na <a href="{BASE}/painel/">Área do assinante</a>, para o cartão não ser cobrado depois.</p>
<form id=fp class=ck-f action="{API_PIX}?acao=criar_pix" method=post><input type=hidden name=plano value=mes>
{campos_pix()}
<p class=ck-hoje><span>Pagamento único</span><b>R$ {PRECO_REAIS},{PRECO_CENT}</b></p>
<button>Gerar PIX de 30 dias</button></form>
<noscript><p class=ck-fine>Para gerar o PIX, ative o JavaScript do navegador.</p></noscript>
<p class=ck-fine>Pagamento processado pelo Asaas. Nome e CPF/CNPJ servem só para emitir a cobrança.</p></div>"""


def tela_pix(form, resumo, item, troca=""):
    """Página do PIX: formulário e, depois, QR Code, copia-e-cola e confirmação."""
    return f"""
<section id=px-form class="ck px">{form}</section>
<section id=px-pagar class="ck px" hidden><div class=ck-card><div role=status aria-live=polite><h1 id=px-t>Pague com PIX para liberar o acesso</h1><p id=px-s>O acesso chega no e-mail assim que o pagamento for confirmado.</p></div>
<div id=px-qr><p class=px-mes>{resumo}</p>
<p class=px-v><span>{item}</span><b id=px-valor></b></p>
<img id=px-img alt="QR Code do PIX" width=240 height=240>
<ol><li>Abra o aplicativo do seu banco e escolha pagar com PIX.</li><li>Leia o QR Code ou cole o código desta página.</li><li>Confira o valor e confirme.</li></ol>
<label for=px-cod>PIX copia-e-cola</label><textarea id=px-cod readonly rows=6></textarea>
<button class=cta id=px-copiar type=button>Copiar código PIX</button><p class=mu id=px-exp></p></div>
<p id=px-ok hidden><a class=cta href="{BASE}/painel/">Abrir a Área do assinante</a></p>
<p><button class="cta sec" id=px-novo type=button hidden>Gerar outro PIX</button></p>
<div id=px-troca hidden>{troca}</div>
<p class=ck-fine>Dúvidas? <a href="mailto:{CONTATO}">{CONTATO}</a> — resposta em até 1 dia útil.</p></div></section>
"""


SO_ALGUNS = re.compile(r"agricultura familiar|agricultor|empreendedor(es)? familiar|credenciamento|chamada publica|chamamento|leilao|dispensa")
# Palavras que o objeto precisa ter para servir de exemplo do setor: a lista inteira é mais ampla do que um exemplo deve ser.
EXEMPLO = {"limpeza": r"(material|materiais|produtos?)( \w+){0,3} (limpeza|higiene)", "epi": r"protecao individual|\bepis?\b", "escritorio": r"expediente|escritorio|papelaria",
           "alimentos": r"generos? alimenticio|alimentos|merenda|hortifruti|cestas? basica", "construcao": r"materia(l|is) de construcao", "informatica": r"informatica|computador|notebook",
           "uniformes": r"uniforme|fardamento|vestuario", "mobiliario": r"(aquisicao|fornecimento|compra|registro de precos?)( \w+){0,8} (mobiliario|moveis)"}


def paginas_assinatura(dados, refs):
    """Checkout (assinar.html), volta do Mercado Pago (painel/ativar.html) e dashboard do assinante (painel/index.html)."""
    todas = sorted(unicos(dados), key=lambda l: l["fim_propostas"] or "9")
    depois = (dt.date.fromisoformat(HOJE_ISO) + dt.timedelta(days=1)).isoformat()  # com folga de um dia, para não vencer com a página no ar
    # Editais mostrados no checkout: só compra comum, com valor e prazo. Credenciamento e agricultura familiar ficam de fora, porque empresa comum não pode atender.
    serve = lambda l: l["fim_propostas"][:10] > depois and 5e3 <= (l["valor_estimado"] or 0) <= 1e9 and not SO_ALGUNS.search(norm_nome(l["objeto"] or ""))
    por_ramo = {r: [l for l in sorted(v, key=lambda l: l["fim_propostas"] or "9") if serve(l) and re.search(EXEMPLO.get(r, ""), norm_nome(l["objeto"])[:150])][:3] for r, v in dados.items()}
    por_ramo = {r: v for r, v in por_ramo.items() if v}
    amostra = list({l["id"]: l for v in por_ramo.values() for l in v[:1]}.values())[:3] or todas[:3]  # quem chega sem setor vê um de cada setor
    exemplos = "".join(f'<div data-ramo="{r}"{" hidden" if r else ""}>{tabela(v, 3)}</div>' for r, v in [("", amostra), *por_ramo.items()])
    n_ufs = len({l["uf"] for l in todas})
    pagina(f"Assinar — Licitações no Radar — {PRECO}", "Todos os ramos e estados, atualizados todo dia, num painel com filtros e Excel. Renovação automática no cartão, cancele quando quiser.", FORM_CSS + CHECKOUT_CSS + f"""
<div id=erro class=av hidden>Digite um e-mail válido para continuar. <b>Nada foi cobrado.</b></div>
<section class=ck data-plano=mensal><div id=volta class=av role=status hidden>Voltou sem concluir o pagamento? É só tentar de novo com o mesmo e-mail. Prefere não usar cartão? <a data-troca-mes href="{BASE}/pix-30-dias.html">Pague 30 dias no PIX por R$ {PRECO_REAIS},{PRECO_CENT}</a>, sem renovação.</div>
<div class="ck-l ck-res">
<span class=ck-tag><i></i>{atualizado(refs).split(" às ")[0]}</span>
<h1 class=ck-h>Os editais abertos de {len(dados)} setores, separados por estado, <em>num painel só</em></h1>
<p class=ck-p>Todos os dias lemos os editais que estão recebendo propostas no PNCP, conferimos cada um no registro oficial e entregamos no seu painel, com filtros e Excel.</p>
<div class=ck-st><div><b>{format(len(todas), ',').replace(',', '.')}</b>{abertos("Editais abertos", refs)}</div><div><b>{sum(1 for l in todas if prazo(l['fim_propostas'], HOJE_ISO))}</b><span>encerram em até 7 dias</span></div><div><b>{n_ufs}</b><span>estados com editais</span></div></div>
<ol class=ck-pas><li><b>1</b><span>Digite seu e-mail</span></li><li><b>2</b><span>Pague no cartão ou no PIX</span></li><li><b>3</b><span>Entre na Área do assinante assim que o pagamento for aprovado</span></li></ol></div>
<div class=ck-lado id=planos>
<fieldset class=ck-op><legend>Escolha seu plano</legend>
<label><input type=radio name=plano value=mensal checked><b>Mensal</b><strong>{PRECO}</strong><small>No cartão, cancele quando quiser</small></label>
<label><input type=radio name=plano value=anual><b>Anual</b><strong>{ANUAL_MES}/mês</strong><small>{ANUAL} à vista no PIX, 12 meses</small></label></fieldset>
<div class=ck-card id=mensal><div class=ck-top><span>Mensal</span><span class=ck-sel>Cancela quando quiser</span></div>
<div class=ck-pr><small>R$</small>{PRECO_REAIS}<sup>,{PRECO_CENT}</sup><span>/mês</span></div><p class=ck-tot>No cartão, todo mês</p><p class=ck-dia>Cancela quando quiser. Equivale a {MES_DIA} por dia.</p>
<ul class=ck-inc><li>Todos os ramos ({len(dados)}) e os 27 estados</li><li>Editais novos todos os dias</li><li>Filtros por ramo, estado e palavra</li><li>Download para Excel</li><li>Link oficial de cada edital</li></ul>
<form id=fa class=ck-f action="{API}" method=get><input type=hidden name=acao value=assinar>
<label for=em>Seu e-mail <span>(é com ele que você entra)</span></label>
<input id=em name=email type=email required autocomplete=email placeholder="voce@empresa.com.br">
<p class=ck-hoje><span>Você paga hoje</span><b>R$ {PRECO_REAIS},{PRECO_CENT}</b></p>
<button>Assinar agora <i aria-hidden=true>→</i></button></form>
<ul class=ck-seg><li><svg viewBox="0 0 24 24" aria-hidden=true><path d="M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5z"/></svg>Pagamento seguro pelo Mercado Pago</li>
<li><svg viewBox="0 0 24 24" aria-hidden=true><path d="M3 12a9 9 0 1 0 3-6.7M3 4v5h5"/></svg><a href="{BASE}/regras.html#reembolso">7 dias de garantia</a></li>
<li><svg viewBox="0 0 24 24" aria-hidden=true><path d="M5 12l5 5L20 7"/></svg>Sem fidelidade e sem multa</li></ul>
<p class=ck-fine>Cobrança no cartão de crédito, renovada automaticamente todo mês até você cancelar na Área do assinante.</p>
{TROCA_ANUAL}</div>
{cartao_pix(len(dados))}</div>
<div class=ck-ct><p>{CONTA_ANO}</p><p><b>Qual escolher?</b> {QUAL_PLANO}</p><p>{COMO_PAGA} {PIX_PORQUE}</p><p class=ck-anc>{ancora(refs, todas)}</p></div></section>
<h2>Editais que já estão no painel</h2>{exemplos}<p class=mu>+ {max(len(todas) - len(amostra), 0)} editais na Área do assinante.</p>
<h2>Perguntas frequentes</h2>
<details><summary>Qual a diferença entre mensal e anual?</summary><p>{DIFERENCA}</p></details>
<details><summary>Como recebo o acesso?</summary><p>No mensal, você cadastra o cartão no Mercado Pago e volta para o nosso site. No anual, você paga o PIX pelo QR Code ou copia-e-cola. Nos dois, o acesso é liberado assim que o pagamento for aprovado e enviamos um link de acesso para o seu e-mail.</p></details>
<details><summary>Renova sozinho?</summary><p>O anual no PIX não renova: é um pagamento único. O mensal, sim: a assinatura é cobrada todo mês no mesmo cartão até você cancelar. Para parar, clique em "Cancelar renovação" na Área do assinante: nada mais é cobrado e o acesso continua até o fim do mês já pago.</p></details>
<details><summary>Preciso de senha?</summary><p>Não. Para entrar, digite seu e-mail na Área do assinante e clique no link que enviamos. Sem senha para lembrar.</p></details>
<details><summary>Como funciona o reembolso?</summary><p>{REEMBOLSO}</p></details>
<details><summary>Quais formas de pagamento?</summary><p>No plano mensal, cartão de crédito, pelo Mercado Pago. No plano anual, PIX, pelo Asaas. Não trabalhamos com boleto.</p></details>
<details><summary>Como falo com vocês?</summary><p>Suporte: <a href="mailto:{CONTATO}">{CONTATO}</a> — resposta em até 1 dia útil.</p></details>
<details><summary>Já sou assinante</summary><p><a href="{BASE}/painel/">Entre na Área do assinante</a> com seu e-mail.</p></details>
""" + ASSINAR_JS.replace("__MES__", PRECO_NUM).replace("__API__", API).replace("__BASE__", BASE) + PIX_ANUAL_JS, "assinar.html", refs)

    pagina(f"Plano anual no PIX — Licitações no Radar — {ANUAL_MES}/mês", f"{ANUAL_MES} por mês: pagamento único de {ANUAL} no PIX, com acesso por 12 meses a todos os ramos e estados.", FORM_CSS + PIX_CSS + CHECKOUT_CSS + tela_pix(cartao_pix(len(dados)), f"<b>{ANUAL_MES} por mês</b> — pagamento único de {ANUAL} no PIX (12 meses). Economia de {ECONOMIA} em relação ao mensal.", "Plano anual, 12 meses", TROCA_MENSAL) + PIX_ANUAL_JS, "assinar-pix.html")
    pagina("30 dias no PIX — Licitações no Radar", "30 dias de acesso a todos os ramos e estados, em pagamento único no PIX, sem renovação.", FORM_CSS + PIX_CSS + CHECKOUT_CSS
           + tela_pix(cartao_mes(len(dados)), "<b>30 dias de acesso</b>, em pagamento único no PIX. Não renova sozinho.", "Acesso de 30 dias") + PIX_MES_JS
           + "<script>if(new URLSearchParams(location.search).get('aberta')==='1')document.getElementById('mes-antes').hidden=false</script>", "pix-30-dias.html")

    pagina("Ativar assinatura — Licitações no Radar", "Confirmando sua assinatura.", FORM_CSS + PIX_CSS + CHECKOUT_CSS + r"""<section class="ck px"><div class=ck-card><div id=st data-estado=espera role=status aria-live=polite>
<span class=sinal aria-hidden=true><svg viewBox="0 0 24 24"><path class=s-esp d="M12 3a9 9 0 1 0 9 9"/><path class=s-ok d="M5 12.5l4.5 4.5L19 7.5"/><path class=s-nao d="M12 7v6M12 17v.01"/></svg></span><h1 id=tt>Confirmando seu pagamento…</h1>
<p id=tx>Pode levar alguns minutos. Assim que o pagamento for aprovado, você recebe o e-mail e a Área do assinante libera. Pode fechar esta página.</p>
<p id=av class=mu hidden></p>
<p id=ok hidden><a class=cta href="./">Abrir a Área do assinante</a></p>
<p id=nao hidden><a class=cta id=outro href="__BASE__/assinar.html">Tentar com outro cartão</a></p>
<div id=pix hidden>__PIX_RECUSA__</div></div>
<form id=fl class=f hidden><label>Seu e-mail<input id=le type=email required autocomplete=email></label>
<button class=cta>Enviar link de acesso</button><p id=lm class=mu></p></form>
<p class=ck-fine>Dúvidas? <a href="mailto:__CONTATO__">__CONTATO__</a> — resposta em até 1 dia útil.</p></div></section>
<script>
const API='__API__', $=i=>document.getElementById(i), pre=new URLSearchParams(location.search).get('preapproval_id')||''; let tent=0;
const guardado=k=>{try{return localStorage.getItem(k)||''}catch(e){return ''}};
let ses=guardado('radar_sessao');
const aviso=t=>{$('av').textContent=t||''; $('av').hidden=!t};
const estado=v=>{$('st').dataset.estado=v};
function aprovado(){try{radarEvento('Purchase',{value:__MES__,currency:'BRL',content_name:'mensal'},'mp-'+pre)}catch(e){} estado('ok'); $('tt').textContent='Pagamento aprovado — acesso liberado'; $('tx').textContent='Sua Área do assinante já está aberta com todos os ramos e estados.'; $('ok').hidden=false}
function recusado(aberta){estado('nao'); $('tt').textContent='Pagamento não aprovado'; $('nao').hidden=false; $('pix').hidden=false; $('pix-antes').hidden=!aberta; if(aberta)$('pix-mes').href+='?aberta=1';
  // com a assinatura ainda aberta no Mercado Pago, o servidor não deixa criar outra: primeiro cancela a renovação no painel
  if(aberta){$('outro').href='./'; $('outro').textContent='Abrir a Área do assinante'}
  $('tx').innerHTML='O Mercado Pago não aprovou a cobrança neste cartão. '+(aberta?'Para tentar com outro cartão, abra a Área do assinante, clique em "Cancelar renovação" e assine de novo.':'Tente de novo com outro cartão.')+' Se precisar de ajuda, escreva para <a href="mailto:__CONTATO__">__CONTATO__</a>.'}
async function vai(){
  if(!pre){estado('nao'); $('tt').textContent='Não recebemos o número da assinatura'; $('tx').textContent='Se você já assinou, peça um link de acesso abaixo.'; $('fl').hidden=false; return}
  const r=await fetch(API+'?acao=ativar',{method:'POST',headers:{'content-type':'application/json','x-radar-sessao':ses},body:JSON.stringify({preapproval_id:pre,n:guardado('radar_nonce')})}).then(r=>r.json()).catch(()=>({rede:1}));
  if(r.ok&&r.sessao){ses=r.sessao; try{localStorage.setItem('radar_sessao',ses)}catch(e){}}
  aviso(r.rede?'Falha de conexão, tentando de novo…':r.ja_ativado?r.mensagem:'');
  if(r.ok&&r.ja_ativado) $('fl').hidden=false;
  if(r.ok&&(r.pagamento==='aprovado'||r.ativo)) return aprovado();
  if(r.pagamento==='recusado'||/^assinatura_(cancelled|paused)$/.test(r.motivo||'')) return recusado(r.motivo!=='assinatura_cancelled'&&r.status!=='cancelled');
  // só repete a consulta quando ela não dispara outro e-mail: antes da autorização, com sessão reconhecida (campo pagamento) ou em falha
  const repete=r.aguardando||r.rede||r.motivo==='erro_interno'||(r.ok&&r.pagamento==='processando'&&!r.ja_ativado);
  if(repete){if(tent++<45) setTimeout(vai,4000); return}
  if(!r.ok){estado('nao'); $('tt').textContent='Não foi possível conferir a assinatura'; $('tx').textContent=r.mensagem||'Entre pela Área do assinante com seu e-mail.'; $('fl').hidden=false}}
$('fl').onsubmit=async ev=>{ev.preventDefault(); $('lm').textContent='Enviando…';
  const r=await fetch(API+'?acao=entrar',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({email:$('le').value})}).then(r=>r.json()).catch(()=>({mensagem:'Falha de conexão. Tente de novo.'}));
  $('lm').textContent=r.mensagem||''};
vai();
</script>""".replace("__MES__", PRECO_NUM).replace("__API__", API).replace("__BASE__", BASE).replace("__CONTATO__", CONTATO).replace("__PIX_RECUSA__", PIX_RECUSA), "painel/ativar.html")

    kit("05-painel.html", "painel/index.html", ACENTOS=json.dumps(ACENTOS, ensure_ascii=False), SIGLAS=json.dumps(sorted(SIGLAS)), LIGACOES=json.dumps(sorted(LIGACOES)), TITULO_PAGINA="Área do assinante — Licitações no Radar", DESCRICAO="Entre com seu e-mail para ver todas as licitações abertas.",
        API=API, PRECO=PRECO, ANUAL_CURTO=ANUAL_CURTO)


def conferir_listas():
    """Sem as listas o site sairia vazio, e com as de teste sairia falso: nos dois casos para antes de apagar docs/."""
    faltam = [r for r in CAT if not os.path.exists(os.path.join(RAIZ, "saida", f"{r}.json"))]
    if faltam: sys.exit(f"Sem a lista de: {', '.join(faltam)}. Elas não ficam no repositório. Para publicar mudança do site: workflow publicar-site. No PC: python radar.py listas")
    if not os.environ.get("RADAR_EXEMPLO") and any(json.load(open(os.path.join(RAIZ, "saida", f"{r}.json"), encoding="utf-8"))["conferencia"].get("exemplo") for r in CAT):
        sys.exit("As listas em saida/ são de teste (testes/listas_exemplo.py). Apague-as e baixe as de verdade, ou use RADAR_EXEMPLO=1 só para testar.")


def main():
    conferir_listas()
    if os.path.exists(DOCS): shutil.rmtree(DOCS)
    urls, dados, gerado = [], {}, {}
    for ramo in CAT:
        p = os.path.join(RAIZ, "saida", f"{ramo}.json")
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            if d["conferencia"].get("vendavel"): dados[ramo], gerado[ramo] = d["linhas"], d["conferencia"]["gerado_brt"]
    refs = [(CAT[r]["nome"], g) for r, g in gerado.items()]
    itens, ufs = [], set()
    for ramo, linhas in dados.items():
        nome = CAT[ramo]["nome"]; por_uf = {}; ref = [(nome, gerado[ramo])]; dia = dia_br(gerado[ramo])
        for l in linhas: por_uf.setdefault(l["uf"], []).append(l)
        validas = {uf: v for uf, v in sorted(por_uf.items()) if uf in UFN and uf != "BR"}
        ufs |= set(validas)
        urls.append(pagina_ramo("02-ramo.html", f"{ramo}/index.html", ramo, "BR", linhas, f"Licitações abertas de {nome}",
                                "Editais recebendo propostas em todo o Brasil, atualizados todos os dias.", ref,
                                f"Licitações abertas de {nome.lower()} em {dia} — {len(linhas)} editais",
                                f"{len(linhas)} editais de {nome.lower()} recebendo propostas no Brasil. Lista grátis e painel completo.",
                                OPCOES_UF=opcoes_uf(ramo, "BR", validas, len(linhas)), GRADE_UFS="".join(item_uf(ramo, uf, len(v)) for uf, v in validas.items())))
        for uf, v in validas.items():
            urls.append(pagina_ramo("03-ramo-estado.html", f"{ramo}/{uf.lower()}.html", ramo, uf, v, f"Licitações de {nome} em {UFN[uf]}",
                                    f"Editais recebendo propostas, conferidos com o registro oficial do PNCP em {dia}.", ref,
                                    f"Licitações de {nome.lower()} em {UFN[uf]} abertas em {dia}",
                                    f"{len(v)} editais de {nome.lower()} em {UFN[uf]} recebendo propostas. Prazo, órgão e link oficial.",
                                    OPCOES_UF=opcoes_uf(ramo, uf, validas, len(linhas)), LINK_RAMO=f"{BASE}/{ramo}/"))
        itens.append(item_ramo(ramo, len(linhas)))
    todas, soma_setores = unicos(dados), sum(map(len, dados.values()))
    urls.insert(0, kit("01-inicial.html", "index.html", TITULO_PAGINA="Licitações no Radar — editais abertos por ramo e estado, atualizados todo dia",
                       DESCRICAO="Editais recebendo propostas no PNCP por ramo e estado, conferidos com o registro oficial. Lista grátis e painel completo.",
                       GRADE_RAMOS="".join(itens) or "<li>atualizando…</li>", TOTAL_EDITAIS=f"{len(todas):,}".replace(",", "."), TOTAL_VALOR=curto(soma(todas)),
                       N_URGENTES=sum(1 for l in todas if prazo(l["fim_propostas"], HOJE_ISO)), AMOSTRA_HOME=amostra_home(dados, gerado),
                       PRECO_REAIS=PRECO_REAIS, PRECO_CENT=PRECO_CENT, ANUAL=ANUAL, ANUAL_REAIS=ANUAL_REAIS, ANUAL_CENTS=ANUAL_CENTS, ANUAL_DIA=ANUAL_DIA, MES_DIA=MES_DIA,
                       ANUAL_ECONOMIA=ECONOMIA, CONTA_ANO=CONTA_ANO, QUAL_PLANO=QUAL_PLANO, ANCORA=ancora(refs, todas), N_RAMOS=len(dados), REEMBOLSO=REEMBOLSO, PIX_PORQUE=PIX_PORQUE, COMO_PAGA=COMO_PAGA, SOMA_SETORES=f"{soma_setores:,}".replace(",", "."), N_MUN=MUNICIPIOS_PNCP[0], N_MUN_TOTAL=MUNICIPIOS_PNCP[1], DIA=dia_br(data_ref(refs)), LINHA_PRECO=f"{PRECO} no cartão ou {ANUAL_CURTO}", N_ESTADOS=len(ufs), FAIXA_UF=faixa_uf(todas),
                       ATUALIZADO=atualizado(refs), ABERTOS=abertos("Editais abertos", refs), refs=refs))
    for a in ("hero.mp4", "hero.jpg", "favicon.svg"):
        os.makedirs(os.path.join(DOCS, "assets"), exist_ok=True); shutil.copy(os.path.join(KIT, "assets", a), os.path.join(DOCS, "assets", a))
    shutil.copy(os.path.join(KIT, "assets", "favicon.svg"), os.path.join(DOCS, "favicon.svg"))
    pagina("Como funciona — Licitações no Radar", "Como o relatório é feito, o que vem na planilha e como receber.", f"""<h1>Como funciona</h1>
<ol><li>Veja grátis, em cada página de ramo e estado, quantos editais estão abertos e uma parte deles, com link oficial.</li>
<li>Assine por {PRECO} no cartão de crédito, pelo Mercado Pago. A assinatura renova sozinha todo mês até você cancelar.</li>
<li>Prefere pagar uma vez só? O <a href="{BASE}/assinar-pix.html">plano anual no PIX</a> sai por {ANUAL_MES}/mês: {ANUAL} à vista, 12 meses, e não renova sozinho.</li>
<li>O painel é liberado assim que o pagamento for aprovado, o que pode levar alguns minutos. Depois, é só digitar seu e-mail na Área do assinante: enviamos um link de acesso (sem senha).</li>
<li>No painel: todos os ramos e estados, atualizados todos os dias, com filtros e download para Excel.</li></ol>
<h2>O que vem em cada edital</h2><p>Número de controle PNCP, órgão, UF, município, modalidade, valor estimado, data de abertura e de encerramento das propostas,
objeto completo, link oficial no PNCP e link do sistema onde a proposta é enviada.</p>
<h2>O que não fazemos</h2><p>Não enviamos propostas, não analisamos edital, não garantimos vitória e não buscamos outros sites. Só ramos e estados do catálogo.</p>
<h2>Como conferimos</h2><p>A busca do PNCP só serve para achar o edital. Cada linha é lida no registro oficial da compra (API de consulta do PNCP).
Entra só o que tem órgão, UF, objeto, link e prazo de propostas ainda aberto no momento da geração.</p>""", "como-funciona.html")
    pagina("Regras, correção e reembolso — Licitações no Radar", "Preço, atualização, cancelamento e reembolso em até 7 dias.", f"""<h1>Regras</h1>
<ul><li><b>Preço:</b> {PRECO}. Assinatura mensal com todos os ramos e estados. <b>Renovação automática:</b> cobrada todo mês no mesmo cartão até você cancelar. Cancele quando quiser na Área do assinante, sem multa: nada mais é cobrado e o acesso continua até o fim do mês já pago.</li>
<li><b>Plano anual no PIX:</b> {ANUAL_MES}/mês, em pagamento único de {ANUAL}, com acesso por 12 meses a partir da confirmação. Não renova sozinho e nada mais é cobrado.</li>
<li><b>30 dias no PIX:</b> opção para quem teve o cartão recusado ou prefere não usar cartão: pagamento único de R$ {PRECO_REAIS},{PRECO_CENT}, com 30 dias de acesso a partir da confirmação. Não renova sozinho: o acesso termina no fim dos 30 dias.</li>
<li><b>Prazo:</b> o acesso é liberado assim que o Mercado Pago aprovar a cobrança no cartão ou o PIX for confirmado, o que pode levar alguns minutos.</li>
<li><b>Atualização:</b> todos os dias. Entram só editais com prazo de proposta ainda aberto, conferidos no registro oficial.</li>
<li><b id=reembolso>Reembolso:</b> vale para qualquer plano, mensal, anual no PIX ou 30 dias no PIX, a pedido, em até 7 dias de cada pagamento. <b>O acesso daquele pagamento termina no momento do reembolso</b> e a renovação, quando houver, é cancelada. No mensal, peça na própria Área do assinante. Nos pagamentos por PIX, peça por <a href="mailto:{CONTATO}">{CONTATO}</a>.</li>
<li><b>Contestação no cartão (chargeback) ou disputa:</b> o acesso é suspenso automaticamente enquanto o pagamento não estiver aprovado.</li>
<li><b>Dados:</b> públicos, do PNCP. Da sua conta guardamos o e-mail de acesso e os números da assinatura e dos pagamentos. Não há senha: o acesso é por link enviado ao seu e-mail. Os dados do cartão ficam só no Mercado Pago. No PIX, nome e CPF/CNPJ vão para o Asaas, que emite a cobrança; no nosso banco eles não ficam.</li></ul>""", "regras.html")
    urls.append(pagina("Política de privacidade — Licitações no Radar", "Quais dados o Licitações no Radar usa, para quê, com quem compartilha e como pedir acesso ou exclusão.", f"""<h1>Política de privacidade</h1>
<p>Vale para o site licitacoesnoradar.com.br e para a Área do assinante. Responsável pelos dados: {EMPRESA}. Contato para qualquer pedido sobre dados pessoais: <a href="mailto:{CONTATO}">{CONTATO}</a>.</p>
<h2>O que usamos e para quê</h2>
<ul><li><b>Conta e acesso:</b> seu e-mail, para criar a conta, enviar o link de entrada e avisar sobre a assinatura. Não há senha.</li>
<li><b>Assinatura e pagamentos:</b> números, valores, datas e situação da assinatura e dos pagamentos, para liberar o painel, cancelar e reembolsar.</li>
<li><b>Uso do painel:</b> os produtos, os estados e o tamanho da empresa que você cadastra, os custos que você digita nos itens, os editais que você marca como "Vou disputar" ou "Não serve", com o motivo, e, em teste grátis por convite, o setor e os estados que você informou.</li>
<li><b>PIX:</b> nome e CPF ou CNPJ, enviados ao Asaas para emitir a cobrança. Eles não ficam no cadastro da sua conta no nosso banco.</li>
<li><b>Cartão:</b> os dados são digitados no Mercado Pago. Nós não recebemos o número do cartão.</li>
<li><b>Segurança:</b> um código gerado a partir do endereço de internet (IP) e do e-mail, para limitar tentativas repetidas. O IP não é gravado. Na página de assinatura, o Mercado Pago identifica o aparelho para prevenir fraude.</li>
<li id="visitas"><b>Contagem e melhoria do site:</b> em cada visita anotamos as páginas abertas, de onde a visita veio (site ou anúncio), o tipo de aparelho e de navegador, o tempo em cada parte da página, até onde ela foi rolada, os botões e links clicados e em que etapa da assinatura a visita parou. Usamos um código sorteado, que vale só para aquela visita, e outro que muda todo dia. Não gravamos nome, e-mail nem IP nesse registro, e nunca o que você digita. Quem prefere ficar de fora pode desligar aqui: <button type="button" id="mudar-visitas">Não anotar minhas visitas neste navegador</button> <span id="estado-visitas" role="status"></span></li>
<li><b>Anúncio que trouxe a assinatura:</b> quando você inicia uma assinatura ou gera um PIX, guardamos o número dela junto do anúncio ou site que trouxe você, para saber quais anúncios funcionam. Esse registro não aponta para as páginas que você visitou.</li>
<li id="medicao-anuncios"><b>Medição de anúncios:</b> se você chega por um anúncio nosso no Facebook ou no Instagram, perguntamos se podemos usar o pixel da Meta. Só se você aceitar, a Meta recebe dados da visita, como páginas abertas, endereço IP, navegador e se a assinatura foi iniciada ou paga, e pode gravar cookies. Não enviamos o que você digita nos formulários. <span id="estado-medicao"></span> <button type="button" id="mudar-medicao" hidden>Desligar a medição</button></li>
<li><b>Suporte:</b> as mensagens que você nos envia, para responder.</li>
<li><b>Contato comercial com empresas:</b> nome, telefone, e-mail e contratos de empresas fornecedoras, a partir do PNCP e de outros dados públicos, para apresentar o serviço. Para não receber mais, responda "sair" ou escreva para o nosso e-mail.</li>
<li><b>Anúncios para empresas:</b> podemos enviar à Meta o e-mail e o telefone de contato de empresas fornecedoras, obtidos no PNCP e em outros dados públicos, para mostrar nossos anúncios no Facebook e no Instagram. Eles vão transformados em código (hash), e a Meta não nos informa quem foi encontrado. Quem responde "sair" ou escreve para o nosso e-mail sai também dessas listas.</li></ul>
<h2>Base legal</h2><p>Usamos os dados para cumprir o contrato com o assinante, para cumprir obrigações legais ligadas aos pagamentos e, na segurança, na contagem e melhoria do site, no contato comercial e nos anúncios para empresas, por legítimo interesse (Lei 13.709/2018, a LGPD, art. 7º). O pixel da Meta depende do seu consentimento, que você pode retirar quando quiser nesta página.</p>
<h2>Com quem compartilhamos</h2><p>Só com quem faz o serviço funcionar: Supabase (banco de dados, em São Paulo), Mercado Pago e Asaas (pagamentos), Brevo (e-mails de acesso), Bird (caixa de suporte e mensagens a empresas), GitHub (hospedagem do site), Google (letras usadas nas páginas) e Meta (anúncios e, com o seu aceite, a medição deles). Alguns podem tratar dados fora do Brasil. Não vendemos dados pessoais.</p>
<h2>O que fica no seu navegador</h2><p>O navegador guarda a sua sessão da Área do assinante, por até 30 dias, a origem e o código da visita, enquanto a aba estiver aberta, a marca de que você já veio, o último anúncio nosso em que você clicou, válido por até 30 dias, as suas escolhas sobre medição e, enquanto você paga, o código do PIX. Você pode apagar isso saindo da Área do assinante ou limpando os dados do site.</p>
<h2>Por quanto tempo</h2><p>Guardamos os dados da conta enquanto ela existir. Registros de pagamento ficam pelo prazo exigido em lei. O registro detalhado das visitas é apagado depois de 180 dias. O link de entrada vale 30 minutos.</p>
<h2>Seus direitos</h2><p>Você pode pedir confirmação do uso, acesso, correção, portabilidade, informação sobre compartilhamento, oposição e exclusão dos seus dados pelo e-mail <a href="mailto:{CONTATO}">{CONTATO}</a>. Também pode reclamar à Autoridade Nacional de Proteção de Dados (ANPD).</p>
<h2>Cadastro de fornecedores</h2><p>A página "Para fornecedores" é de um serviço separado, de intermediação de pedidos de compra. Os dados preenchidos ali servem só para enviar pedidos do seu ramo e região.</p>
<p class=mu>Versão de 29/12/2026.</p>""" + VISITAS_JS, "privacidade.html"))
    urls.append(pagina("Termos de uso — Licitações no Radar", "Condições de uso do site e da Área do assinante do Licitações no Radar.", f"""<h1>Termos de uso</h1>
<p>Ao assinar ou usar o painel, você concorda com estas condições. O serviço é oferecido por {EMPRESA}.</p>
<h2>O serviço</h2><p>Reunimos editais que estão recebendo propostas no PNCP, organizados por ramo e estado, com filtros, download para Excel e link oficial. É um serviço independente, sem vínculo com o governo ou com o PNCP.</p>
<h2>O que depende de você</h2><p>Confirme prazo e regras no link oficial antes de enviar proposta: o que vale é o que está publicado no PNCP. A decisão de participar e a proposta são suas. Não enviamos propostas e não garantimos resultado em licitação.</p>
<h2>Conta</h2><p>O acesso é pelo e-mail usado na assinatura, com link de entrada. Cuide desse e-mail: quem tem acesso a ele entra na sua conta.</p>
<h2>Planos e pagamento</h2><p>Mensal: {PRECO} no cartão, com renovação automática até você cancelar na Área do assinante, sem multa. Anual: {ANUAL_MES}/mês, em pagamento único de {ANUAL} no PIX, com 12 meses de acesso e sem renovação automática. 30 dias no PIX, para quem teve o cartão recusado ou prefere não usar cartão: pagamento único de R$ {PRECO_REAIS},{PRECO_CENT}, com 30 dias de acesso e sem renovação automática. Cancelamento, reembolso e contestação seguem as <a href="{BASE}/regras.html">regras</a>.</p>
<h2>Uso dos dados</h2><p>Os editais são dados públicos. Você pode usar as listas no trabalho da sua empresa. Não é permitido revender o acesso à Área do assinante nem sobrecarregar o serviço com consultas automáticas.</p>
<h2>Disponibilidade</h2><p>A lista é atualizada todos os dias, mas depende do PNCP. Se a coleta atrasar, a página mostra a data dos dados.</p>
<h2>Mudanças e lei aplicável</h2><p>Se os termos mudarem, a nova versão aparece aqui, com a data. Vale a lei brasileira, incluindo o Código de Defesa do Consumidor. Dúvidas: <a href="mailto:{CONTATO}">{CONTATO}</a>. Veja também a <a href="{BASE}/privacidade.html">política de privacidade</a>.</p>
<p class=mu>Versão de 28/12/2026.</p>""", "termos.html"))
    urls.append(pagina("Receba pedidos de compra da sua região — Licitações no Radar",
                       "Fornecedor do Nordeste: receba pedidos de compra do seu ramo e região. Sem mensalidade, você só paga 5% se fechar.",
                       open(os.path.join(RAIZ, "site", "fornecedores-corpo.html"), encoding="utf-8").read(), "fornecedores.html"))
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
    kit("04-compra-indisponivel.html", "indisponivel.html", TITULO_PAGINA="Compra indisponível — Licitações no Radar",
        DESCRICAO="Compra indisponível no momento. Nada foi cobrado.", TITULO_MENSAGEM="Compra indisponível agora",
        MENSAGEM="<span id=m>Esta compra não pode ser feita agora.</span> <b>Nada foi cobrado.</b> A lista grátis dos editais continua na página do ramo.",
        extra=f"""<script>
const q=new URLSearchParams(location.search), M={{vendas_ainda_fechadas:'O pagamento online ainda está sendo ativado. Volte em breve: a assinatura estará disponível por {PRECO}.',
 vendas_pausadas:'As vendas estão pausadas por alguns minutos para manutenção. Tente de novo mais tarde.'}};
const t=M[q.get('motivo')]||q.get('m'); if(t) document.getElementById('m').textContent=t;
const r=q.get('ramo')||'', u=(q.get('uf')||'').toLowerCase(), volta=document.querySelector('.state-actions a.btn');
if(/^[a-z]+$/.test(r)&&volta){{volta.href='{BASE}/'+r+'/'+(/^[a-z]{{2}}$/.test(u)&&u!=='br'?u+'.html':'');volta.textContent='Ver os editais'}}
</script>""")
    paginas_assinatura(dados, refs)
    shutil.copy(os.path.join(RAIZ, "site", "acessos.html"), os.path.join(DOCS, "acessos.html"))  # painel de acessos (fora do sitemap, noindex)
    shutil.copy(os.path.join(RAIZ, "site", "relatorio.html"), os.path.join(DOCS, "relatorio.html"))  # relatório das visitas (só com a chave)
    os.makedirs(os.path.join(DOCS, "assets"), exist_ok=True); open(os.path.join(DOCS, "assets", "jornada.js"), "w", encoding="utf-8").write(JORNADA_JS)
    open(os.path.join(DOCS, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    open(os.path.join(DOCS, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        "".join(f"<url><loc>{e(u)}</loc><changefreq>daily</changefreq></url>" for u in urls) + "</urlset>")
    open(os.path.join(DOCS, f"{INDEXNOW}.txt"), "w").write(INDEXNOW)
    open(os.path.join(DOCS, ".nojekyll"), "w").write("")
    open(os.path.join(DOCS, "CNAME"), "w").write(BASE.split("//")[1] + "\n")  # domínio próprio no GitHub Pages; o build recria docs/
    json.dump(urls, open(os.path.join(RAIZ, "saida", "urls.json"), "w"))
    print(f"{len(urls)} páginas; ramos vendáveis: {list(dados)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
