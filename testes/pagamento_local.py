"""Testes de aceite do pagamento, inteiros nesta máquina: Postgres temporário, as duas funções em Deno,
Mercado Pago simulado (radar-mpmock) e um servidor de e-mail falso. Não toca no servidor publicado nem manda e-mail.
O ambiente "real" da função é exercitado aqui, com os endereços do Mercado Pago e do Brevo trocados numa cópia temporária.
Precisa de: postgres (initdb, pg_ctl), psql e deno. Uso: python testes/pagamento_local.py [--e2e | --so-asaas]
--e2e também roda testes/e2e_assinatura.py e testes/e2e.py contra as funções locais.
Depois do Mercado Pago roda o plano anual no PIX (testes/asaas_local.py); --so-asaas roda só essa parte.
"""
import datetime as dt, glob, hashlib, hmac, http.server, itertools, json, os, shutil, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

import asaas_local, listas_exemplo

AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
ADMIN, TOKEN, SEGREDO = "a" * 40, "token-simulador", "segredo-webhook"
RECUSA, corpos = "Pagamento não aprovado — Licitações no Radar", {}
res, emails, email_status, ips = [], [], [201], itertools.count(1)


def porta():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


PG, PF, PM, PB, PA, PX, PS, PV = (porta() for _ in range(8))  # PA: Asaas falso; PX, PS e PV: radar-asaas com base de produção, de sandbox e de produção com valor de teste
API, MOCK = f"http://127.0.0.1:{PF}/radar", f"http://127.0.0.1:{PM}/radar-mpmock"
DB = f"postgres://postgres@127.0.0.1:{PG}/postgres"


class Brevo(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if email_status[0] < 300: emails.append((c["to"][0]["email"], c["subject"])); corpos[c["to"][0]["email"]] = c["htmlContent"]
        self.send_response(email_status[0]); self.end_headers(); self.wfile.write(b"{}")
    def log_message(self, *a): pass


def sql(q):
    r = subprocess.run(["psql", DB, "-XAtq", "-v", "ON_ERROR_STOP=1", "-c", q], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def http_(url, corpo=None, h=None):
    r = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo is not None else None, headers={"Content-Type": "application/json", **(h or {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as x: return x.code, json.loads(x.read() or b"{}")


def mock(p, corpo=None): return http_(MOCK + p, corpo, {"authorization": f"Bearer {TOKEN}"})[1]
def assinar(email, ip=None, **x): return http_(f"{API}?acao=assinar&redir=0", {"email": email, **x}, {"x-forwarded-for": ip or f"10.1.0.{next(ips)}"})  # IP novo por chamada, salvo no teste do limite
def n_mp(email): return int(sql(f"select count(*) from radar.mp_mock where id like 'pre-%' and corpo->>'payer_email'='{email}'"))


def webhook(tipo, data_id, rid=None):
    rid = rid or f"r-{time.time_ns()}"; ts = str(int(time.time()))
    v1 = hmac.new(SEGREDO.encode(), f"id:{str(data_id).lower()};request-id:{rid};ts:{ts};".encode(), hashlib.sha256).hexdigest()
    return http_(f"{API}?acao=webhook&data.id={data_id}&type={tipo}", {"type": tipo, "data": {"id": str(data_id)}}, {"x-signature": f"ts={ts},v1={v1}", "x-request-id": rid})


def sessao(email):
    t = os.urandom(32).hex()
    sql(f"insert into radar.sessoes (token_hash, conta_id, expira) select '{hashlib.sha256(t.encode()).hexdigest()}', id, now()+interval '1 day' from radar.contas where email='{email}'")
    return {"x-radar-sessao": t}


def caso(nome, ok, evid=""):
    res.append(bool(ok)); print(("PASSOU " if ok else "FALHOU ") + nome + (f"  {json.dumps(evid, ensure_ascii=False)}" if evid != "" else ""), flush=True)


def testes():
    # A. cabeçalhos
    st, r = assinar("a@x.com", device_id="abc", idempotency_key="k1"); pre = r["preapproval_id"]
    cab = json.loads(sql(f"select corpo->'cabecalhos' from radar.mp_mock where id='pre-{pre}'"))
    caso("A. device ID e chave chegam nos cabecalhos do MP", st == 200 and cab == {"x-meli-session-id": "abc", "x-device-session-id": "abc", "x-idempotency-key": "k1"}, cab)
    _, r = assinar("a2@x.com", device_id="ruim\nx: y", idempotency_key=123); cab = json.loads(sql(f"select corpo->'cabecalhos' from radar.mp_mock where id='pre-{r['preapproval_id']}'"))
    caso("A. valor invalido e ignorado e o servidor gera a chave", cab["x-meli-session-id"] is None and len(cab["x-idempotency-key"]) == 36)
    st, r = http_(f"{API}?acao=assinar&redir=0&email=a3@x.com"); caso("A. site antigo (GET so com e-mail) continua assinando", st == 200 and r["ok"])
    # B. assinatura em dobro
    st, r = assinar("a@x.com", idempotency_key="k2")
    caso("B. pendente recente: devolve o mesmo link, sem criar outra e sem o codigo do navegador", st == 200 and r["preapproval_id"] == pre and "n" not in r and n_mp("a@x.com") == 1)
    mock("/__cobrar", {"preapproval_id": pre}); st, r = assinar("a@x.com")
    caso("B. ja assinante: 409, sem criar outra", st == 409 and r["motivo"] == "ja_assinante" and n_mp("a@x.com") == 1, r)
    out = []; ts = [threading.Thread(target=lambda: out.append(assinar("duplo@x.com", idempotency_key="kd"))) for _ in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    caso("B. 4 cliques ao mesmo tempo: uma assinatura so", n_mp("duplo@x.com") == 1 and all(s == 200 for s, _ in out) and len({r["preapproval_id"] for _, r in out}) == 1, [s for s, _ in out])
    _, r = assinar("velha@x.com"); sql("update radar.assinaturas set criado=now()-interval '25 hours' where conta_id=(select id from radar.contas where email='velha@x.com')")
    _, r2 = assinar("velha@x.com"); caso("B. pendente com mais de 24 h: cancela no MP e cria nova", mock(f"/preapproval/{r['preapproval_id']}")["status"] == "cancelled" and r2["preapproval_id"] != r["preapproval_id"])
    _, r = assinar("mesma@x.com", idempotency_key="km"); mock(f"/preapproval/{r['preapproval_id']}")
    sql(f"update radar.mp_mock set corpo=corpo||'{{\"status\":\"cancelled\"}}' where id='pre-{r['preapproval_id']}'"); st, r2 = assinar("mesma@x.com", idempotency_key="km")
    caso("B. chave repetida que devolve assinatura antiga: cria outra com chave nova", st == 200 and r2["preapproval_id"] != r["preapproval_id"])
    # limite de abuso
    sts = []
    for _ in range(4):
        st, r = assinar("lim@x.com", ip="10.0.0.2"); sts.append(st)
        sql("update radar.mp_mock set corpo=corpo||'{\"status\":\"cancelled\"}' where corpo->>'payer_email'='lim@x.com'")
    caso("Limite: 4a criacao do mesmo e-mail em 1 h recusada (429)", sts == [200, 200, 200, 429], sts)
    sts = [assinar(f"ip{i}@x.com", ip="10.0.0.3")[0] for i in range(11)]; caso("Limite: 11a criacao do mesmo IP em 1 h recusada (429)", sts == [200] * 10 + [429], sts)
    caso("Limite: IP puro nao fica gravado", sql("select count(*) from radar.registro where detalhe::text ~ '10[.][01][.]0[.]'") == "0")
    # C. cancelar todas
    _, r = assinar("c@x.com"); p1 = r["preapproval_id"]; mock("/__cobrar", {"preapproval_id": p1}); webhook("subscription_preapproval", p1)
    p2 = mock("/preapproval", {"external_reference": "radar|mensal|5990|real|extra", "payer_email": "c@x.com", "auto_recurring": {"transaction_amount": 59.9}})["id"]
    sql(f"insert into radar.assinaturas (conta_id, ref, preapproval_id, status) select id, 'radar|mensal|5990|real|extra', '{p2}', 'pending' from radar.contas where email='c@x.com'")
    s = sessao("c@x.com"); _, c = http_(f"{API}?acao=conta", None, s); caso("C. a conta mostra a assinatura que cobra, nao a pendente mais nova", c["renovacao"]["status"] == "authorized")
    mock("/__falhar", {"vezes": 20}); st, r = http_(f"{API}?acao=cancelar", {}, s); mock("/__falhar", {"vezes": 0})
    caso("C. MP fora do ar: nao diz que cancelou", st == 503 and not r["ok"] and len(r["nao_canceladas"]) == 2, r)
    st, r = http_(f"{API}?acao=cancelar", {}, s); m = [mock(f"/preapproval/{p}") for p in (p1, p2)]
    caso("C. cancelar: dois PUT cancelled e as duas canceladas no banco", st == 200 and all(x["status"] == "cancelled" and x["cancelamentos"] == 1 for x in m)
         and sql(f"select count(*) from radar.assinaturas where preapproval_id in ('{p1}','{p2}') and status='cancelled'") == "2", r["mensagem"])
    st, _ = http_(f"{API}?acao=dados", None, s); caso("C. acesso continua ate o fim do periodo pago", st == 200)
    _, r = assinar("p1@x.com"); q1 = r["preapproval_id"]; _, r = assinar("p2@x.com"); q2 = r["preapproval_id"]; mock("/__cobrar", {"preapproval_id": q2})
    adm = {"x-radar-admin": ADMIN}; corpo = {"ids": [q1, q2, "nao-existe-1"], "cancelar": True}
    st, r = http_(f"{API}?acao=assinaturas_mp", corpo, adm); caso("Limpeza de pendentes: cancela a pendente e nao toca na que cobra", st == 200 and [x.get("depois") for x in r["assinaturas"]] == ["cancelled", "authorized", None]
         and mock(f"/preapproval/{q2}")["status"] == "authorized" and http_(f"{API}?acao=assinaturas_mp", corpo)[0] == 404, r["assinaturas"])
    # Cancelada direto no Mercado Pago (fora do site): só o aviso conta, e é ele que muda o banco
    _, r = assinar("fora@x.com"); pf = r["preapproval_id"]; c = mock("/__cobrar", {"preapproval_id": pf}); webhook("payment", c["payment"]["id"]); webhook("subscription_preapproval", pf)
    antes = sql(f"select status from radar.assinaturas where preapproval_id='{pf}'"); sql(f"update radar.mp_mock set corpo=corpo||'{{\"status\":\"cancelled\"}}' where id='pre-{pf}'")
    st, _ = webhook("subscription_preapproval", pf); depois = sql(f"select status from radar.assinaturas where preapproval_id='{pf}'"); s = sessao("fora@x.com"); a1 = http_(f"{API}?acao=dados", None, s)[0]
    sql(f"update radar.pedidos set validade=now()-interval '1 minute' where payment_id='{c['payment']['id']}'"); a2 = http_(f"{API}?acao=dados", None, s)[0]
    caso("Webhook subscription_preapproval: cancelada no MP vira cancelled no banco; acesso vai ate o fim do periodo pago e depois fecha", [st, antes, depois, a1, a2] == [200, "authorized", "cancelled", 200, 402], [st, antes, depois, a1, a2])
    st, _ = webhook("tipo_novo_do_mp", "123456", "ev-novo"); caso("Webhook de tipo desconhecido: gravado com o tipo e respondido 200", st == 200 and sql("select tipo||processado from radar.eventos where id='real:ev-novo'") == "tipo_novo_do_mptrue")
    # D. pendente -> aprovado
    _, r = assinar("d@x.com"); pre = r["preapproval_id"]; c = mock("/__cobrar", {"preapproval_id": pre, "status": "pending"}); pid = c["payment"]["id"]
    s = sessao("d@x.com"); meus = lambda e="d@x.com": sum(1 for p, _ in emails if p == e)
    st1, _ = webhook("payment", pid); a1, _ = http_(f"{API}?acao=dados", None, s); e1 = meus()
    mock("/__status", {"id": pid, "status": "approved"}); st2, _ = webhook("payment", pid, "ev-d"); a2, _ = http_(f"{API}?acao=dados", None, s)
    n = lambda: sql(f"select count(*) from radar.pedidos where payment_id='{pid}'")
    caso("D. pendente nao libera; aprovado depois libera, 1 pedido e 1 e-mail", (st1, a1, e1, st2, a2, n(), meus()) == (200, 402, 0, 200, 200, "1", 1), [st1, a1, e1, st2, a2, n(), meus()])
    st, r = webhook("payment", pid, "ev-d"); webhook("payment", pid); webhook("subscription_authorized_payment", c["authorized_payment_id"]); webhook("subscription_preapproval", pre)
    ts = [threading.Thread(target=webhook, args=("payment", pid)) for _ in range(5)]; [t.start() for t in ts]; [t.join() for t in ts]
    vendas = sql(f"select count(*) from radar.registro where tipo='venda_assinatura' and detalhe->>'pid'='{pid}'")
    caso("D. mesmo evento repetido, outros avisos e 5 simultaneos: nada duplica", r.get("repetido") and (n(), meus(), vendas) == ("1", 1, "1"), [n(), meus(), vendas])
    _, r = assinar("d2@x.com"); c = mock("/__cobrar", {"preapproval_id": r["preapproval_id"]}); st, _ = webhook("subscription_authorized_payment", c["authorized_payment_id"])
    caso("D. subscription_authorized_payment aprovado libera com 1 e-mail", st == 200 and http_(f"{API}?acao=dados", None, sessao("d2@x.com"))[0] == 200 and meus("d2@x.com") == 1)
    _, r = assinar("d3@x.com"); c = mock("/__cobrar", {"preapproval_id": r["preapproval_id"]}); email_status[0] = 500
    st1, _ = webhook("payment", c["payment"]["id"], "ev-d3"); email_status[0] = 201; st2, _ = webhook("payment", c["payment"]["id"], "ev-d3")
    caso("D. e-mail falhou: acesso liberado, 500, e o reenvio manda o e-mail uma vez", (st1, st2, meus("d3@x.com")) == (500, 200, 1), [st1, st2, meus("d3@x.com")])
    _, r = assinar("d4@x.com"); mock("/__cobrar", {"preapproval_id": r["preapproval_id"], "status": "rejected"}); webhook("subscription_preapproval", r["preapproval_id"])
    caso("D. assinatura authorized sem pagamento aprovado nao libera", http_(f"{API}?acao=dados", None, sessao("d4@x.com"))[0] == 402)
    # G. página de ativação: confirmando, aprovado e não aprovado
    ativar = lambda pre, n="", h=None: http_(f"{API}?acao=ativar", {"preapproval_id": pre, "n": n}, h)
    titulos = lambda e: [t for p, t in emails if p == e]
    _, r = assinar("g@x.com"); pre, cod = r["preapproval_id"], r["n"]; _, r0 = ativar(pre, cod)
    c = mock("/__cobrar", {"preapproval_id": pre, "status": "in_process"}); _, r1 = ativar(pre, cod); s = {"x-radar-sessao": r1.get("sessao", "")}
    _, r2 = ativar(pre, cod, s); links = titulos("g@x.com")
    mock("/__status", {"id": c["payment"]["id"], "status": "approved"}); _, r3 = ativar(pre, cod, s)
    caso("G. pendente, em analise e aprovado: estados certos, consulta repetida sem e-mail", r0.get("aguardando") and (r1["pagamento"], r1["ativo"], r2["pagamento"], r2["ativo"], r3["pagamento"], r3["ativo"]) == ("processando", False, "processando", False, "aprovado", True)
         and links == [] and "sessao" not in r2 and titulos("g@x.com") == ["Pagamento aprovado. Acesso liberado."], titulos("g@x.com"))
    _, r = assinar("g2@x.com"); mock("/__cobrar", {"preapproval_id": r["preapproval_id"], "status": "rejected"}); _, r1 = ativar(r["preapproval_id"], r["n"])
    caso("G. cartao recusado: pagamento recusado, sem acesso e sem e-mail de liberacao", (r1["pagamento"], r1["ativo"], titulos("g2@x.com")) == ("recusado", False, [RECUSA]) and http_(f"{API}?acao=dados", None, {"x-radar-sessao": r1["sessao"]})[0] == 402)
    _, r1 = ativar(pre, "", sessao("g2@x.com")); caso("G. sessao de outra conta nao vale: segue o link por e-mail", r1.get("ja_ativado") and "sessao" not in r1)
    # R. e-mail de pagamento não aprovado
    _, r = assinar("r@x.com"); pre = r["preapproval_id"]; pid = mock("/__cobrar", {"preapproval_id": pre, "status": "rejected"})["payment"]["id"]
    st, _ = webhook("payment", pid, "ev-r"); webhook("payment", pid, "ev-r"); webhook("subscription_preapproval", pre)
    ts = [threading.Thread(target=webhook, args=("payment", pid)) for _ in range(5)]; [t.start() for t in ts]; [t.join() for t in ts]
    corpo = corpos.get("r@x.com", "")
    caso("R. recusado: 1 e-mail, mesmo com aviso repetido e 5 simultaneos", st == 200 and titulos("r@x.com") == [RECUSA], titulos("r@x.com"))
    caso("R. e-mail traz outro cartao, anual no PIX e suporte", all(x in corpo for x in ("/assinar.html", "/assinar-pix.html", "R$ 597, 12 meses", "contato@editaisnoradar.com.br")), corpo)
    pid2 = mock("/__cobrar", {"preapproval_id": pre, "status": "rejected"})["payment"]["id"]; webhook("payment", pid2)
    caso("R. segundo cartao recusado no mesmo dia: sem outro e-mail", titulos("r@x.com") == [RECUSA])
    pid3 = mock("/__cobrar", {"preapproval_id": pre})["payment"]["id"]; webhook("payment", pid3); webhook("payment", pid2)
    caso("R. aprovado depois: so o e-mail de liberacao a mais", titulos("r@x.com") == [RECUSA, "Pagamento aprovado. Acesso liberado."], titulos("r@x.com"))
    _, r = assinar("r2@x.com"); pre = r["preapproval_id"]; pid = mock("/__cobrar", {"preapproval_id": pre, "status": "rejected"})["payment"]["id"]
    sql(f"update radar.mp_mock set corpo = corpo || '{{\"date_created\": \"2026-01-01T12:00:00Z\"}}' where id='pay-{pid}'"); st, _ = webhook("payment", pid)
    caso("R. recusa antiga relida: sem e-mail", st == 200 and titulos("r2@x.com") == [])
    _, r = assinar("r3@x.com"); pid = mock("/__cobrar", {"preapproval_id": r["preapproval_id"], "status": "rejected"})["payment"]["id"]; email_status[0] = 500
    st1, _ = webhook("payment", pid, "ev-r3"); email_status[0] = 201; st2, _ = webhook("payment", pid, "ev-r3")
    caso("R. e-mail falhou: 500, e o reenvio manda uma vez", (st1, st2, titulos("r3@x.com")) == (500, 200, [RECUSA]), [st1, st2, titulos("r3@x.com")])
    # E. falha no GET do MP
    _, r = assinar("e@x.com"); c = mock("/__cobrar", {"preapproval_id": r["preapproval_id"]}); mock("/__falhar", {"vezes": 1}); t0 = time.time()
    st1, _ = webhook("payment", c["payment"]["id"], "ev-e"); p1 = sql("select processado from radar.eventos where id='real:ev-e'"); seg = time.time() - t0
    st2, _ = webhook("payment", c["payment"]["id"], "ev-e"); p2 = sql("select processado from radar.eventos where id='real:ev-e'")
    caso("E. falha no MP: 500 e processado=false; reenvio processa", (st1, p1, st2, p2) == (500, "f", 200, "t") and seg < 5 and meus("e@x.com") == 1, [st1, p1, st2, p2, f"{seg:.1f}s"])
    # F. rota pública não pausa
    sts = {http_(f"{API}?acao=entrega&payment_id=99{i}&external_reference=radar%7Cx")[0] for i in range(25)}
    sts2 = {http_(f"{API}?acao=reembolso", {"t": "nao-e-uuid"})[0] for i in range(25)}
    caso("F. 25 entregas inexistentes (404) e 25 pedidos invalidos (400): vendas seguem abertas", sts == {404} and sts2 == {400} and sql("select valor from radar.config where chave='pausado'") == "false", [list(sts), list(sts2)])
    mock("/__falhar", {"vezes": 999}); erros = int(sql("select count(*) from radar.registro where tipo='erro' and ambiente='real'"))
    for i in range(22 - erros): webhook("payment", 5)
    mock("/__falhar", {"vezes": 0}); porque = json.loads(sql("select valor from radar.config where chave='pausado_por'"))
    caso("F. erro interno repetido ainda pausa, com motivo e rota, registrado uma vez", sql("select valor from radar.config where chave='pausado'") == "true" and porque["rota"] == "webhook_sync"
         and sql("select count(*) from radar.registro where tipo='pausa_automatica'") == "1", porque)
    sys.path.insert(0, AQUI); import vigia
    caso("F. vigia avisa a pausa", "PAUSADAS" in (vigia.vendas_pausadas(vigia.previa("limpeza", API)) or ""))


def main():
    tmp = tempfile.mkdtemp(prefix="radar-"); procs = []
    como = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []
    pgbin = os.path.dirname(shutil.which("initdb") or (sorted(glob.glob("/usr/lib/postgresql/*/bin/initdb")) or [""])[-1])
    if como: shutil.chown(tmp, "postgres")
    dados = os.path.join(tmp, "pg")
    try:
        subprocess.run([*como, f"{pgbin}/initdb", "-D", dados, "-U", "postgres", "-A", "trust"], check=True, capture_output=True, cwd="/")
        subprocess.run([*como, f"{pgbin}/pg_ctl", "-D", dados, "-w", "-l", f"{tmp}/pg.log", "-o", f"-p {PG} -k /tmp -c listen_addresses=127.0.0.1", "start"], check=True, stdout=subprocess.DEVNULL, cwd="/")
        subprocess.run(["psql", DB, "-Xq", "-v", "ON_ERROR_STOP=1", "-f", os.path.join(AQUI, "esquema_local.sql")], check=True)
        for m in ("20261227_asaas.sql", "20261227_asaas_expirado.sql", "20261228_painel_itens.sql", "20261229_painel_produtos_fichas.sql", "20261230_itens_brasil.sql") * 2: subprocess.run(["psql", DB, "-Xq", "-v", "ON_ERROR_STOP=1", "-f", os.path.join(RAIZ, "supabase", "migrations", m)], check=True, stderr=subprocess.DEVNULL)  # duas vezes: pode repetir
        sha = hashlib.sha256(ADMIN.encode()).hexdigest()
        sql(f"insert into radar.config (chave, valor) values ('admin_sha','\"{sha}\"'),('mock_token','\"{TOKEN}\"'),('segredo_teste','\"{SEGREDO}\"')")
        for ramo in ("mobiliario", "limpeza"):
            real = os.path.join(RAIZ, "saida", f"{ramo}.json"); d = json.load(open(real, encoding="utf-8")) if os.path.exists(real) else listas_exemplo.lista(ramo); f = os.path.join(tmp, "rel.sql")
            open(f, "w", encoding="utf-8").write(f"insert into radar.relatorios (ramo, linhas, conferencia) values ('{ramo}', $q${json.dumps(d['linhas'], ensure_ascii=False)}$q$, '{{}}');")
            subprocess.run(["psql", DB, "-Xq", "-v", "ON_ERROR_STOP=1", "-f", f], check=True)
        brevo = http.server.ThreadingHTTPServer(("127.0.0.1", PB), Brevo); threading.Thread(target=brevo.serve_forever, daemon=True).start()
        falso = http.server.ThreadingHTTPServer(("127.0.0.1", PA), asaas_local.Asaas); threading.Thread(target=falso.serve_forever, daemon=True).start()
        trocas = [("https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-mpmock", MOCK), ("https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar", API),
                  ("https://api.mercadopago.com", MOCK), ("https://api.brevo.com/v3/smtp/email", f"http://127.0.0.1:{PB}/")]
        for nome, p, base in (("radar", PF, ""), ("radar-mpmock", PM, ""), ("radar-asaas", PX, "producao"), ("radar-asaas", PS, "sandbox/v3"), ("radar-asaas", PV, "producao/v3")):
            for m in glob.glob(os.path.join(RAIZ, "supabase", "functions", nome, "*.ts")):  # módulos ao lado do index
                if not m.endswith("index.ts"): shutil.copy(m, tmp)
            t = open(os.path.join(RAIZ, "supabase", "functions", nome, "index.ts"), encoding="utf-8").read()
            for a, b in trocas: t = t.replace(a, b)
            assert ".supabase.co" not in t and "mercadopago.com" not in t and "brevo.com" not in t, "endereço de produção sobrou na cópia de teste"
            arq = os.path.join(tmp, nome + ".ts"); open(arq, "w", encoding="utf-8").write(t)
            env = {**os.environ, "DENO_SERVE_ADDRESS": f"tcp:127.0.0.1:{p}", "SUPABASE_DB_URL": DB, "MP_ACCESS_TOKEN": TOKEN, "MP_WEBHOOK_SECRET": SEGREDO, "BREVO_API_KEY": "x", "RADAR_EMAIL_REMETENTE": "t@x.com",
                   "ASAAS_BASE_URL": f"http://127.0.0.1:{PA}/{base}", "ASAAS_API_KEY": asaas_local.CHAVE, "ASAAS_WEBHOOK_TOKEN": asaas_local.TOKEN, "ASAAS_VALOR_TESTE_CENTAVOS": "500" if p == PV else "",
                   "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
            procs.append(subprocess.Popen(["deno", "run", "-A", "--node-modules-dir=none", arq], env=env, stdout=open(f"{tmp}/{nome}.log", "w"), stderr=subprocess.STDOUT, cwd=tmp))
            for _ in range(120):
                try: socket.create_connection(("127.0.0.1", p), 1).close(); break
                except OSError: time.sleep(0.5)
            else: raise SystemExit(open(f"{tmp}/{nome}.log").read())
        if "--so-asaas" not in sys.argv: testes()
        sql("truncate radar.registro; update radar.config set valor='false' where chave='pausado'")
        asaas_local.testes(sys.modules[__name__], f"http://127.0.0.1:{PX}/radar-asaas", f"http://127.0.0.1:{PS}/radar-asaas", f"http://127.0.0.1:{PV}/radar-asaas", API)
        print(f"{sum(res)}/{len(res)} passaram")
        falhou = not all(res)
        if "--e2e" in sys.argv:
            sql("truncate radar.registro; update radar.config set valor='false' where chave='pausado'")
            seg = os.path.join(tmp, "teste.json"); json.dump({"mock_token": TOKEN, "segredo_teste": SEGREDO}, open(seg, "w"))
            env = {**os.environ, "RADAR_API": API, "RADAR_MOCK": MOCK, "RADAR_TESTE_JSON": seg, "RADAR_ADMIN": ADMIN, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
            for t in ("e2e_assinatura.py", "e2e.py"): print(f"--- {t}", flush=True); subprocess.run([sys.executable, os.path.join(AQUI, t)], env=env)
        return 1 if falhou else 0
    finally:
        for p in procs: p.terminate()
        subprocess.run([*como, f"{pgbin}/pg_ctl", "-D", dados, "-m", "immediate", "stop"], capture_output=True, cwd="/")
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); sys.exit(main())
