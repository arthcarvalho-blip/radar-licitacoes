"""Monta os arquivos de envio da divulgação a partir da lista de empresas.

Uso: python gerador/divulgacao.py prospeccao/empresas-radar.csv
Saída (pasta prospeccao/, fora do git porque tem contatos):
  whatsapp.html  1 botão por empresa: abre o WhatsApp com a mensagem pronta; marca "enviado" no navegador.
  emails.csv     e-mail, empresa, assunto e texto já preenchidos (para o disparo pelo Bird).
Telefone/e-mail que faltarem são buscados pelo CNPJ no cadastro público da Receita (BrasilAPI), com cache.
"""
import csv, datetime as dt, html, json, os, re, sys, time, urllib.parse, urllib.request

RAIZ = os.path.join(os.path.dirname(__file__), "..")
PASTA = os.path.join(RAIZ, "prospeccao")
SITE = "https://licitacoesnoradar.com.br"
RAMO_NOME = {"limpeza": "material de limpeza", "epi": "EPI", "escritorio": "material de escritório", "alimentos": "alimentos",
             "construcao": "material de construção", "informatica": "informática", "uniformes": "uniformes", "mobiliario": "mobiliário"}
HOJE = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()


def col(linha, *nomes):
    """Pega a 1ª coluna que existir, aceitando variações de nome (Nome/nome/razao_social...)."""
    chaves = {re.sub(r"[^a-z]", "", k.lower()): k for k in linha}
    for n in nomes:
        k = chaves.get(n)
        if k and (linha[k] or "").strip(): return linha[k].strip()
    return ""


def ramo_chave(r):
    """Aceita a chave (limpeza) ou o nome longo da lista de pesquisa ("Material de limpeza")."""
    r = r.lower()
    if r in RAMO_NOME: return r
    for k, pal in (("limpeza", "limpeza"), ("epi", "epi"), ("escritorio", "escrit"), ("alimentos", "aliment"),
                   ("construcao", "constru"), ("informatica", "inform"), ("uniformes", "uniforme"), ("mobiliario", "mobili")):
        if pal in r: return k
    return ""


def contagens():
    """{(ramo, UF): (abertos, encerram_em_7_dias)} a partir de saida/<ramo>.json."""
    c = {}
    for ramo in RAMO_NOME:
        p = os.path.join(RAIZ, "saida", f"{ramo}.json")
        if not os.path.exists(p): continue
        for l in json.load(open(p, encoding="utf-8"))["linhas"]:
            a, m = c.get((ramo, l["uf"]), (0, 0))
            try: perto = 0 <= (dt.date.fromisoformat(l["fim_propostas"][:10]) - HOJE).days <= 7
            except (ValueError, TypeError): perto = False
            c[(ramo, l["uf"])] = (a + 1, m + perto)
    return c


def receita(cnpj, cache):
    if cnpj in cache: return cache[cnpj]
    try:
        r = json.load(urllib.request.urlopen(f"https://brasilapi.com.br/api/cnpj/v1/{cnpj}", timeout=20))
        cache[cnpj] = {"tel": [r.get("ddd_telefone_1") or "", r.get("ddd_telefone_2") or ""], "email": (r.get("email") or "").lower(),
                       "fantasia": r.get("nome_fantasia") or "", "razao": r.get("razao_social") or ""}
    except Exception as e:  # CNPJ inexistente ou API fora: segue sem contato, não trava a lista
        cache[cnpj] = {"tel": [], "email": "", "fantasia": "", "razao": "", "erro": str(e)[:80]}
    time.sleep(0.4)  # BrasilAPI limita requisições; ~2/s é seguro
    return cache[cnpj]


def celular(tel):
    """'11987654321' -> '5511987654321'; fixo também vale (muita empresa usa WhatsApp Business no fixo)."""
    d = re.sub(r"\D", "", tel or "")
    if d.startswith("55") and len(d) in (12, 13): d = d[2:]
    return "55" + d if len(d) in (10, 11) else ""


def nome_bonito(s):
    s = re.sub(r"\s+(LTDA|EIRELI|ME|EPP|S/?A|S\.A\.?)\.?$", "", s.strip(), flags=re.I)
    s = s.title() if s.isupper() else s
    return re.sub(r"\b(De|Da|Do|Das|Dos|E)\b", lambda x: x.group(1).lower(), s)


GENERICO = r"\b(com[eé]rcio|ind[uú]stria|distribui[cç][aã]o|distribuidora|servi[cç]os|atacad\w*|importa[cç][aã]o|representa[cç]\w*|empresa|grupo|equipamentos|materiais|produtos|solu[cç][oõ]es|assessoria|m[aá]quinas|tecnologia|eletr[oô]nicos)\b"


def nome_curto(s):
    """'Nutricionale Comercio de Alimentos' -> 'Nutricionale' (soa humano no assunto); se começar pelo genérico, fica inteiro."""
    m = re.search(GENERICO, s, flags=re.I)
    curto = s[:m.start()].strip(" -&,.") if m else s
    return curto if len(curto) >= 3 else s


def mensagens(empresa, ramo, uf, n, m):
    link = f"{SITE}/{ramo}/{uf.lower()}.html"
    r = RAMO_NOME[ramo]
    urg = (", 1 fecha nos próximos 7 dias" if m == 1 else f", {m} fecham nos próximos 7 dias") if m else ""
    zap = (f"Bom dia! Aqui é o Arthur, do Licitações no Radar. Vi que a {empresa} já fornece {r} para órgãos públicos.\n"
           f"Hoje tem {n} editais de {r} abertos em {uf}{urg}. Separei aqui: {link}\n"
           f"Se fizer sentido, o painel completo com todos os estados sai R$ 59,90/mês, cancela quando quiser. "
           f"Se não tiver interesse, é só me avisar que não mando mais.")
    e = nome_curto(empresa)
    pl = lambda k, um, varios: um if k == 1 else varios
    if m:
        assunto = f"{e}: {m} {pl(m, 'edital', 'editais')} de {r} {pl(m, 'fecha', 'fecham')} esta semana em {uf}"
        urg_txt = f", e {m} {pl(m, 'fecha', 'fecham')} nos próximos 7 dias"
    else:
        assunto, urg_txt = f"{e}: {n} {pl(n, 'edital', 'editais')} de {r} {pl(n, 'aberto', 'abertos')} hoje em {uf}", ""
    corpo = (f"Olá, equipe da {e}.\n\nVocês já vendem {r} para o governo, então vou direto: hoje há {n} {pl(n, 'edital', 'editais')} "
             f"de {r} {pl(n, 'aberto', 'abertos')} em {uf}{urg_txt}.\n\nA lista de hoje está aqui, aberta e sem cadastro:\n{link}\n\n"
             f"Edital bom raramente se perde por preço. Se perde porque alguém viu tarde.\n\n"
             f"O Licitações no Radar confere o PNCP toda manhã e mostra só o seu ramo e o seu estado, com prazo, link do edital e planilha em Excel. "
             f"R$ 59,90/mês, cancela quando quiser, e devolvemos o valor em até 7 dias se não servir.\n\n"
             f"Vale 2 minutos olhar a lista de hoje?\n\nArthur\nLicitações no Radar")
    params = {"assunto": assunto, "empresa": e, "ramo": r, "uf": uf, "n": f"{n} {pl(n, 'edital', 'editais')}",
              "aberto": pl(n, 'aberto', 'abertos'), "urg": urg_txt, "link": link}  # campos do modelo radar-frio-2 no Bird
    return zap, assunto, corpo, params


def main(entrada):
    os.makedirs(PASTA, exist_ok=True)
    cpath = os.path.join(PASTA, "cnpj_cache.json")
    cache = json.load(open(cpath, encoding="utf-8")) if os.path.exists(cpath) else {}
    cont = contagens()
    # quem pediu para sair, e-mail de terceiro (contador etc.) ou com erro: 1 por linha, e-mail ou domínio
    bp = os.path.join(PASTA, "bloqueio.txt")
    bloq = {x.strip().lower() for x in open(bp, encoding="utf-8")} if os.path.exists(bp) else set()
    txt = open(entrada, encoding="utf-8-sig").read()
    cab = txt.splitlines()[0]
    linhas = list(csv.DictReader(txt.splitlines(), delimiter=";" if cab.count(";") > cab.count(",") else ","))
    vistos, zaps, mails, sem, sem_edital = set(), [], [], 0, 0
    for l in linhas:
        ramo = ramo_chave(col(l, "ramo"))
        uf = col(l, "uf", "estado").upper()
        if ramo not in RAMO_NOME or len(uf) != 2: continue
        n, m = cont.get((ramo, uf), (0, 0))
        if not n:  # sem edital aberto no estado dela hoje: a mensagem não tem gancho, fica para outro dia
            sem_edital += 1; continue
        cnpj = re.sub(r"\D", "", col(l, "cnpj"))
        tel = col(l, "telefone", "whatsapp", "celular", "fone")
        email = col(l, "email", "contatoemail").lower()
        contato = col(l, "contato", "contatopublico")
        if not email and "@" in contato: email = contato.lower()
        if not tel and re.search(r"\d{8}", re.sub(r"\D", "", contato)): tel = contato
        nome = col(l, "nomefantasia", "fantasia", "nome", "empresa", "razaosocial", "razao")
        if len(cnpj) == 14 and (not tel or not nome):
            r = receita(cnpj, cache)
            tel = tel or next((t for t in r["tel"] if t), "")
            # e-mail da Receita não entra: costuma ser do contador ou pessoal (Gmail etc.); só o da lista, já filtrado
            nome = nome or r["fantasia"] or r["razao"]
        nome = nome_bonito(nome or "sua empresa")
        chave = cnpj or nome.lower()
        if chave in vistos: continue
        vistos.add(chave)
        zap, assunto, corpo, params = mensagens(nome, ramo, uf, n, m)
        fone = "" if "repetido" in col(l, "fontecontato").lower() else celular(tel)  # telefone repetido = provável contador, não manda WhatsApp
        if fone: zaps.append((nome, ramo, uf, n, fone, zap))
        if "@" in email and email not in bloq and email.split("@")[1] not in bloq and email not in {x["email"] for x in mails}:  # mesmo e-mail em várias empresas: 1 só
            mails.append({"email": email, "empresa": nome, "ramo": ramo, "uf": uf, "assunto": assunto, "texto": corpo, "params": params})
        if not fone and "@" not in email: sem += 1
    json.dump(cache, open(cpath, "w", encoding="utf-8"), ensure_ascii=False)

    zaps.sort(key=lambda z: -z[3])  # mais editais abertos primeiro
    itens = "".join(
        f'<li><div><b>{html.escape(z[0])}</b><span>{RAMO_NOME[z[1]]} · {z[2]} · {z[3]} editais</span></div>'
        f'<a target="_blank" rel="noopener" href="https://wa.me/{z[4]}?text={urllib.parse.quote(z[5])}">Abrir WhatsApp</a></li>'
        for z in zaps)
    open(os.path.join(PASTA, "whatsapp.html"), "w", encoding="utf-8").write(f"""<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>Envio WhatsApp — Radar</title>
<style>body{{font:16px system-ui,sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#141a26;background:#f6f7fb}}
h1{{font-size:1.3rem}}ul{{list-style:none;padding:0}}li{{display:flex;justify-content:space-between;align-items:center;gap:12px;background:#fff;border:1px solid #dde2ec;border-radius:12px;padding:12px 14px;margin:8px 0}}
li span{{display:block;color:#5d6779;font-size:.85rem}}a{{background:#1fa855;color:#fff;text-decoration:none;font-weight:700;padding:10px 14px;border-radius:10px;white-space:nowrap}}
li.ok{{opacity:.45}}li.ok a{{background:#8a93a5}}#p{{color:#5d6779}}</style>
<h1>Envio pelo WhatsApp — {HOJE.strftime('%d/%m/%Y')}</h1>
<p id=p></p><p>Clique em <b>Abrir WhatsApp</b>, confira e aperte <b>Enviar</b>. A linha fica cinza sozinha. Meta: 20 a 30 por dia.</p>
<ul>{itens}</ul>
<script>const K='radar-zap-ok';let ok={{}};try{{ok=JSON.parse(localStorage.getItem(K)||'{{}}')}}catch(e){{}}
const T=document.querySelectorAll('li'),P=document.getElementById('p');
function conta(){{P.textContent=Object.keys(ok).length+' de '+T.length+' enviados'}}
T.forEach(li=>{{const a=li.querySelector('a'),id=a.href.split('?')[0];if(ok[id])li.classList.add('ok');
a.addEventListener('click',()=>{{ok[id]=Date.now();li.classList.add('ok');try{{localStorage.setItem(K,JSON.stringify(ok))}}catch(e){{}};conta()}})}});conta()</script>""")

    with open(os.path.join(PASTA, "emails.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["email", "empresa", "ramo", "uf", "assunto", "texto"], extrasaction="ignore")
        w.writeheader(); w.writerows(mails)
    json.dump(agenda(mails), open(os.path.join(PASTA, "agenda.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(linhas)} empresas | {len(zaps)} com WhatsApp | {len(mails)} com e-mail | {sem} sem contato | {sem_edital} sem edital aberto na UF hoje")


RAMPA = [10, 15, 20, 25, 30]  # aquecimento do domínio novo; depois 40/dia (Bird grátis: 50/dia, 1.000/mês)


def agenda(mails, inicio=None):
    """Mensagens no formato do Bird (email_send_batch), em dias úteis a partir de amanhã, 9h BRT, 1 a cada 4 min."""
    dia, fila, out = inicio or HOJE + dt.timedelta(days=1), list(mails), []
    n = 0
    while fila:
        while dia.weekday() >= 5: dia += dt.timedelta(days=1)
        cota = RAMPA[n] if n < len(RAMPA) else 40
        for i, m in enumerate(fila[:cota]):
            quando = dt.datetime(dia.year, dia.month, dia.day, 12, 0, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=4 * i)  # 12h UTC = 9h BRT
            out.append({"from": {"email": "contato@editaisnoradar.com.br", "name": "Arthur — Licitações no Radar"},
                        "to": [m["email"]], "reply_to": ["contato@editaisnoradar.com.br"], "category": "marketing",
                        "template": {"slug": "radar-frio-2", "language": "pt-BR", "parameters": m["params"]},
                        "idempotency_key": f"radar-frio-2/{m['email']}",
                        "tags": {"campanha": "radar-frio-2", "ramo": m["ramo"]}, "scheduled_at": quando.isoformat().replace("+00:00", "Z")})
        fila, dia, n = fila[cota:], dia + dt.timedelta(days=1), n + 1
    return out


if __name__ == "__main__":
    assert celular("(11) 98765-4321") == "5511987654321" and celular("1133334444") == "551133334444" and celular("123") == ""
    assert ramo_chave("Material de escritório e expediente") == "escritorio" and ramo_chave("Assessoria em licitações") == ""
    assert nome_bonito("LIMPA TUDO COMERCIO LTDA") == "Limpa Tudo Comercio" and nome_curto("Limpa Tudo Comercio") == "Limpa Tudo"
    assert nome_curto("Distribuidora Sol") == "Distribuidora Sol" and nome_bonito("CASA DE PAO") == "Casa de Pao"
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(PASTA, "empresas-radar.csv"))
