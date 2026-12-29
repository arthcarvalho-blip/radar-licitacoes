"""Testes do acompanhamento de visitas, inteiros nesta máquina: Postgres temporário e a função radar-jornada em Deno. Não toca no servidor publicado.
Precisa de postgres (initdb, pg_ctl), psql e deno. Uso: python testes/jornada_local.py [--fica]   (--fica deixa tudo ligado e imprime os endereços)"""
import glob, hashlib, json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI); SITE = "http://localhost:8099"; CHAVE = "c" * 40
def porta():
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
PG, PF = porta(), porta(); DB = f"postgres://postgres@127.0.0.1:{PG}/postgres"; URL = f"http://127.0.0.1:{PF}/radar-jornada"; res = []
CEL = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Instagram 350.0"
def sql(q):
    r = subprocess.run(["psql", DB, "-XAtq", "-v", "ON_ERROR_STOP=1", "-c", q], capture_output=True, text=True); assert r.returncode == 0, r.stderr; return r.stdout.strip()
def ok(nome, c): res.append(bool(c)); print("ok   " if c else "FALHA", nome, flush=True)
def http(corpo=None, q="", cab=None):
    h = {"User-Agent": CEL, "Origin": SITE, "Content-Type": "text/plain", **(cab or {})}
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(URL + q, data=None if corpo is None else (corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()), headers=h)) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
def visita(i, **k):
    b = {"pv": f"{i:020d}", "v": f"{k.pop('vis', i):021d}", "n": 1, "p": "/", "m": ["meta", "pago", "alimentos-frio", "video", "feed"], "q": 1, "l": 390, "k": 1, "t": 20, "f": 60, "i": 2,
         "s": [["Pare de procurar 1.236 editais", 12], ["Planos", 8]], "y": "Planos", "x": ["lista", "preco"], "c": [{"t": 5, "o": "Alimentos", "d": "/alimentos/"}]}; b.update(k); return http(b)

def testes():
    ok("grava uma visita (204)", visita(1)[0] == 204)
    ok("aparelho e aplicativo saem do navegador", sql("select aparelho||'|'||sistema||'|'||app||'|'||anuncio from radar.jornadas") == "celular|iPhone/iPad|dentro do Instagram|video")
    visita(1, q=5, t=44); visita(1, q=3, t=30)
    ok("aviso atrasado não apaga o mais novo", sql("select seq||'|'||tempo||'|'||count(*) over () from radar.jornadas") == "5|44|1")
    visita(1, vis=99, q=9, t=1); ok("outra visita não altera a página de uma existente", sql("select tempo from radar.jornadas where pv like '%1'") == "44")
    ok("site de fora é recusado", http({"pv": "a" * 20}, cab={"Origin": "https://outro.com"})[0] == 403)
    ok("corpo errado é recusado", http(b"{")[0] == 400 and http({"pv": "x", "v": "y", "p": "/"})[0] == 400 and http(b"x" * 17000)[0] == 413)
    visita(2, g="Mensal: fulano@empresa.com.br", e="CPF 123.456.789-09 não aceito", y="tel (11) 98888-7777 a@b.co", x=["campo", "invento"], p="/assinar.html", n=1)
    linha = sql("select row_to_json(j) from radar.jornadas j where pv like '%2'")
    ok("e-mail e CPF que escapem do site não são gravados", "fulano" not in linha and "456" not in linha and "a@b" not in linha and "invento" not in linha)
    visita(3, m=["teste", "", "", "", ""]); http({"pv": "r" * 20, "v": "s" * 20, "p": "/", "m": ["direto"]}, cab={"User-Agent": "Mozilla/5.0 HeadlessChrome/140"}); visita(4, w=1)
    ok("teste, robô e navegador automático ficam fora", sql("select count(*) from radar.jornadas where robo") == "3")
    cols = sql("select string_agg(column_name, ',') from information_schema.columns where table_schema='radar' and table_name in ('jornadas','vendas_origem')")
    ok("não existe coluna de IP, navegador completo, e-mail ou conta", not any(x in cols.split(",") for x in ("ip", "user_agent", "email", "conta_id")))
    sql("insert into radar.contas (email) values ('a@a.com'); insert into radar.assinaturas (conta_id, ref, preapproval_id, status) values (1,'r1','preapproval0001','authorized')")
    sql("insert into radar.pedidos (payment_id, ramo, uf, valor_centavos, status_pagamento, tipo, conta_id, assinatura_id) values ('p1','todos','BR',5990,'approved','assinatura',1,1)")
    sql("insert into radar.pedidos (payment_id, ramo, uf, valor_centavos, status_pagamento, tipo, gateway, estado) values ('p2','todos','BR',59700,'pending','anual_pix','asaas','pendente')")
    tk = sql("select token from radar.pedidos where id=2")
    visita(5, p="/assinar.html", x=["envio", "pagamento", "mensal"], d="mp:preapproval0001"); visita(6, d="mp:naoexiste00000"); visita(7, d="pix:2:" + "0" * 36)
    ok("venda só é ligada a número que existe no banco", sql("select string_agg(ref||'|'||anuncio, ';') from radar.vendas_origem") == "mp:preapproval0001|video")
    visita(8, d="mp:preapproval0001", m=["direto", "", "", "", ""]); visita(9, d=f"pix:2:{tk}", m=["direto", "", "", "", ""], u=["meta", "pago", "alimentos-frio", "vendedor", "stories"])
    ok("o primeiro anúncio vale; quem volta direto conta para o último anúncio clicado", sql("select string_agg(ref||'|'||anuncio, ';' order by ref) from radar.vendas_origem") == "mp:preapproval0001|video;pix:2|vendedor")
    sql("insert into radar.sessoes (token_hash, conta_id, expira) values ('t', 1, now() + interval '1 day')")
    visita(10, vis=5, n=2, p="/painel/ativar.html", x=["pago"], q=2)
    ok("relatório sem chave é recusado", http(q="?acao=relatorio")[0] == 403 and http(q="?acao=relatorio", cab={"x-radar-chave": "z" * 40})[0] == 403)
    s, b = http(q="?acao=relatorio", cab={"x-radar-chave": CHAVE}); d = json.loads(b); r = d.get("resumo", {})
    ok("relatório: visitas sem robôs, venda e valor certos", s == 200 and r["visitas"] == int(sql("select count(distinct visita) from radar.jornadas where not robo")) and r["robos"] == 3 and r["vendas"] == 1 and r["valor"] == 5990 and r["vendas_total"] == 1)
    ok("funil nunca cresce de um passo para o outro", all(a["n"] >= b["n"] for a, b in zip(d["passos"], d["passos"][1:])) and d["passos"][7]["n"] == 1)
    ok("venda aparece no anúncio certo", [x["vendas"] for x in d["anuncios"] if x["anuncio"] == "video"] == [1] and sum(x["vendas"] for x in d["anuncios"]) == 1)
    pg = {x["tipo"]: x for x in d["pagamentos"]}; ok("pagamentos iniciados: situação e entrada no painel", pg["mp"]["situacao"] == "approved" and pg["mp"]["entrou_min"] is not None and pg["anual_pix"]["situacao"] == "pending")
    ok("sinais contam clique em estado ou edital", d["sinais"]["edital"] >= 1 and d["sinais"]["iniciou"] == 1)
    d2 = json.loads(http(q="?acao=relatorio&anuncio=nada", cab={"x-radar-chave": CHAVE})[1]); ok("filtro sem ninguém responde vazio, sem erro", d2["ok"] and d2["resumo"]["visitas"] == 0 and d2["foco"]["secoes"] == [])
    ok("excesso do mesmo endereço é barrado", 429 in [visita(500 + i)[0] for i in range(200)])

def main():
    tmp = tempfile.mkdtemp(prefix="radar-j-"); p = None; como = ["runuser", "-u", "postgres", "--"] if os.geteuid() == 0 else []
    pgbin = os.path.dirname(shutil.which("initdb") or (sorted(glob.glob("/usr/lib/postgresql/*/bin/initdb")) or [""])[-1])
    if como: shutil.chown(tmp, "postgres")
    try:
        subprocess.run([*como, f"{pgbin}/initdb", "-D", f"{tmp}/pg", "-U", "postgres", "-A", "trust"], check=True, capture_output=True, cwd="/")
        subprocess.run([*como, f"{pgbin}/pg_ctl", "-D", f"{tmp}/pg", "-w", "-l", f"{tmp}/pg.log", "-o", f"-p {PG} -k /tmp -c listen_addresses=127.0.0.1", "start"], check=True, stdout=subprocess.DEVNULL, cwd="/")
        for f in ("testes/esquema_local.sql", "supabase/migrations/20261227_asaas.sql", *["supabase/migrations/20261231_jornadas.sql"] * 2): subprocess.run(["psql", DB, "-Xq", "-v", "ON_ERROR_STOP=1", "-f", os.path.join(RAIZ, f)], check=True, stderr=subprocess.DEVNULL)
        sql(f"insert into radar.config (chave, valor) values ('relatorio_sha', '\"{hashlib.sha256(CHAVE.encode()).hexdigest()}\"')")
        shutil.copy(os.path.join(RAIZ, "supabase/functions/radar-jornada/index.ts"), f"{tmp}/j.ts")
        p = subprocess.Popen(["deno", "run", "-A", "--node-modules-dir=none", f"{tmp}/j.ts"], cwd=tmp, stdout=open(f"{tmp}/j.log", "w"), stderr=subprocess.STDOUT,
                             env={**os.environ, "DENO_SERVE_ADDRESS": f"tcp:127.0.0.1:{PF}", "SUPABASE_DB_URL": DB, "RADAR_JORNADA_ORIGENS": SITE, "NO_PROXY": "127.0.0.1"})
        for _ in range(120):
            try: socket.create_connection(("127.0.0.1", PF), 1).close(); break
            except OSError: time.sleep(0.5)
        if "--fica" in sys.argv:
            print(URL, DB, flush=True); time.sleep(3600)
        testes(); print(f"{sum(res)}/{len(res)} passaram")
        if not all(res): print(open(f"{tmp}/j.log").read()[-1500:])
        return 0 if all(res) else 1
    finally:
        if p: p.terminate()
        subprocess.run([*como, f"{pgbin}/pg_ctl", "-D", f"{tmp}/pg", "-m", "immediate", "stop"], capture_output=True, cwd="/"); shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__": sys.exit(main())
