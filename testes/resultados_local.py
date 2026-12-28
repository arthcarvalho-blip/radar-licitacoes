"""Teste de aceite da coleta de resultados, inteiro nesta máquina: Postgres temporário com a migração real, a função em Deno e um PNCP falso.
Não toca no servidor publicado. Precisa de postgres, psql e deno, como testes/pagamento_local.py, de onde vem a montagem.
Uso: python testes/resultados_local.py            (PNCP falso)
     python testes/resultados_local.py --real ID  (consulta o PNCP de verdade e grava só no banco temporário)
"""
import datetime as dt, glob, http.server, io, json, os, re, subprocess, sys, threading, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagamento_local as P
import teste_resultados as T
r = T.r
ADM = {"x-radar-admin": P.ADMIN}
CNPJ = "11222333000181"
CANCELADO = {**T.RES, "quantidadeHomologada": 0, "valorTotalHomologado": 0, "situacaoCompraItemResultadoNome": "Cancelado", "dataCancelamento": "2026-12-02T00:00:00"}  # como no PNCP: mesma chave do resultado corrigido
RESPOSTAS = {}  # caminho sem a query -> lista, ou None = 204


class Pncp(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        d = RESPOSTAS.get(self.path.split("?")[0])
        if d == 500: self.send_response(500); self.end_headers(); return
        self.send_response(204 if d is None else 200); self.end_headers()
        if d is not None: self.wfile.write(json.dumps(d).encode())
    def log_message(self, *a): pass


def rodar(**aj):
    """Uma execução de gerador/resultados.py; devolve (código, log)."""
    r.chamadas = 0
    for k, v in aj.items(): setattr(r, k, v)
    s = io.StringIO()
    with contextlib.redirect_stdout(s): cod = r.main()
    return cod, s.getvalue()


rota = lambda acao, corpo=None, h=ADM: P.http_(f"{P.API}?acao={acao}", corpo, h)
fila = lambda n: json.loads(P.sql(f"select row_to_json(x) from (select tentativas, ultimo_status, round(extract(epoch from proximo_em-ultima_tentativa)/86400) dias from radar.coleta_resultados where numero_controle='{n}') x") or "null")
total = lambda: int(P.sql("select count(*) from radar.resultados"))
vencer = lambda: P.sql("update radar.coleta_resultados set proximo_em=now()")


def preparar():
    os.environ.update(RADAR_URL=P.API, RADAR_ADMIN=P.ADMIN)
    P.sql("create role anon; create role authenticated; alter default privileges in schema radar grant all on tables to anon, authenticated")
    for f in sorted(glob.glob(os.path.join(P.RAIZ, "supabase", "migrations", "*.sql"))):
        for _ in range(2): subprocess.run(["psql", P.DB, "-Xq", "-v", "ON_ERROR_STOP=1", "-f", f], check=True, stderr=subprocess.DEVNULL)  # 2 vezes: pode repetir


def linha(n, dias, **x):
    fim = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3) + dt.timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M")
    return {"id": f"{CNPJ}-1-{n:06d}/2026", "orgao": "Prefeitura", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": fim, **x}


def testes():
    preparar(); caso, i = P.caso, lambda n: f"{CNPJ}-1-{n:06d}/2026"
    caso("Migração: anon e authenticated sem acesso, RLS ligada", P.sql("select bool_or(has_table_privilege(p, t, 'select')) from unnest(array['anon','authenticated']) p, unnest(array['radar.resultados','radar.coleta_resultados']) t") == "f"
         and P.sql("select bool_and(relrowsecurity) from pg_class where oid in ('radar.resultados'::regclass,'radar.coleta_resultados'::regclass)") == "t")
    # fila pela rota salvar
    linhas = [linha(1, -1), linha(2, -1), linha(3, -1), linha(4, -1), linha(5, 1), linha(6, 5), linha(7, -1, id="fora-do-padrao"), linha(8, -1, fim_propostas="ruim")]
    st, d = rota("salvar", {"ramo": "mobiliario", "linhas": linhas, "chamadas": 1})
    caso("salvar: enfileira encerrados e os que encerram em até 2 dias; ignora id e data fora do padrão", st == 200 and d["linhas"] == 8 and P.sql("select string_agg(sequencial::text, ',' order by sequencial) from radar.coleta_resultados") == "1,2,3,4,5")
    P.sql(f"update radar.coleta_resultados set tentativas=7, ultimo_status='erro', proximo_em=null where sequencial=4")
    rota("salvar", {"ramo": "limpeza", "linhas": [linha(4, 1, uf="RJ", orgao="Outro")], "chamadas": 1})
    caso("salvar de novo: atualiza uf, órgão, setor e prazo, sem zerar tentativas", P.sql("select uf, orgao_nome, setor, tentativas, ultimo_status, proximo_em is null, encerramento>now() from radar.coleta_resultados where sequencial=4") == "RJ|Outro|limpeza|7|erro|t|t")
    P.sql("alter table radar.coleta_resultados rename to x"); st, d = rota("salvar", {"ramo": "epi", "linhas": linhas, "chamadas": 1}); P.sql("alter table radar.x rename to coleta_resultados")
    caso("salvar: fila quebrada não derruba a rota nem conta como erro que pausa as vendas", st == 200 and P.sql("select count(*) from radar.registro where tipo='erro'") == "0" and P.sql("select count(*) from radar.registro where tipo='fila_resultados_falhou'") == "1")
    # rotas
    caso("rotas só com a chave de admin", [rota(a, c, None)[0] for a, c in (("resultados_pendentes", None), ("resultados_salvar", {}), ("resultados_consulta", None))] == [404] * 3)
    st, p = rota("resultados_pendentes&limite=2"); caso("pendentes: respeita o limite, só prazo encerrado", st == 200 and len(p) == 2 and set(p[0]) == {"numero_controle", "cnpj_orgao", "ano", "sequencial", "uf", "orgao_nome", "setor", "encerramento", "tentativas"}
         and {x["sequencial"] for x in rota("resultados_pendentes")[1]} == {1, 2, 3}, p[0])
    # histórico: fila própria, por prioridade, uma passada por todos antes das novas tentativas
    hist = lambda n, dias, uf: linha(n, -dias, uf=uf); H = {"epi": [hist(101, 9, "MG")], "mobiliario": [hist(102, 9, "MG"), hist(103, 9, "MG")], "alimentos": [hist(103, 9, "MG"), hist(104, 9, "SP"), hist(1, 9, "SP")], "uniformes": [hist(105, 9, "MG"), hist(106, -3, "MG"), hist(107, 60, "MG")]}
    for k, v in H.items(): P.sql(f"insert into radar.relatorios (ramo, gerado, linhas) values ('{k}', '2026-12-10', $q${json.dumps(v)}$q$)")
    bf = open(os.path.join(P.RAIZ, "supabase", "backfill_resultados.sql"), encoding="utf-8").read(); P.sql(bf); P.sql(bf)
    caso("histórico: só encerrados desde 30/11, na ordem pedida, sem mexer no que já estava na fila", P.sql("select string_agg(sequencial||':'||prioridade||':'||setor, ' ' order by prioridade, sequencial) from radar.coleta_resultados where sequencial>100 or prioridade>0") == "103:1:alimentos 105:1:uniformes 104:2:alimentos 102:3:mobiliario 101:4:epi")
    P.sql("update radar.coleta_resultados set tentativas=1 where sequencial=103"); s = lambda q: [x["sequencial"] for x in rota("resultados_pendentes" + q)[1]]
    caso("histórico e dia a dia não se misturam; nova tentativa vai para o fim", s("&fila=backfill") == [105, 104, 102, 101, 103] and set(s("")) == {1, 2, 3}, s("&fila=backfill"))
    P.sql("delete from radar.coleta_resultados where sequencial>100")
    # coleta: 1 com resultados, 2 sem itens (204), 3 com itens sem resultado
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pncp); threading.Thread(target=srv.serve_forever, daemon=True).start()
    r.BASE = f"http://127.0.0.1:{srv.server_port}"; raiz = lambda n: f"/v1/orgaos/{CNPJ}/compras/2026/{n}/itens"
    it = lambda n, d, **x: {"numeroItem": n, "descricao": d, "unidadeMedida": "UN", **x}
    RESPOSTAS.update({raiz(1): [it(1, "Mobiliário: mesa", temResultado=True), it(2, "Uniformes", temResultado=True), it(3, "Outro", temResultado=False), it(4, "Sem o campo")],
        raiz(1) + "/1/resultados": [T.RES, {**T.RES, "niFornecedor": "99888777000166", "ordemClassificacaoSrp": 2}, CANCELADO],
        raiz(1) + "/2/resultados": [{**T.RES, "niFornecedor": "12345678909", "tipoPessoa": "PF", "nomeRazaoSocialFornecedor": "JOAO DA SILVA 123.456.789-09"}],
        raiz(1) + "/3/resultados": 500, raiz(3): [it(1, "x")]})
    cod, log = rodar(PAUSA=0, LIMITE=1); caso("B. LIMITE=1: um edital, coletado, 4 chamadas (item com temResultado=false é pulado)", cod == 0 and ": coletado, 4 linha(s), 3 nova(s), 4 chamada(s)" in log, log.splitlines()[1:])
    caso("B. fila: coletado não volta", fila(i(1)) == {"tentativas": 1, "ultimo_status": "coletado", "dias": None}, fila(i(1)))
    esperado = T.chave_md5(i(1), r.mapear(RESPOSTAS[raiz(1)][0], T.RES)); caso("chave do servidor igual à calculada em Python", P.sql(f"select count(*) from radar.resultados where chave='{esperado}'") == "1")
    caso("resultado cancelado com a mesma chave não toma o lugar do válido", P.sql(f"select valor_total_homologado, situacao from radar.resultados where chave='{esperado}'") == "724.0000|Informado")
    P.sql("update radar.coleta_resultados set proximo_em=now()-interval '1 day' where sequencial=1"); n = total(); _, log = rodar(LIMITE=1)
    caso("C. o mesmo edital de novo não duplica", n == 3 and total() == 3 and "0 nova(s)" in log and fila(i(1))["tentativas"] == 2, [n, total()])
    _, log = rodar(LIMITE=50); caso("D. 204 nos itens: sem_itens, +3 dias; itens sem resultado: sem_resultado, +2 dias", fila(i(2)) == {"tentativas": 1, "ultimo_status": "sem_itens", "dias": 3} and fila(i(3)) == {"tentativas": 1, "ultimo_status": "sem_resultado", "dias": 2}, [fila(i(2)), fila(i(3))])
    caso("log público sem nome nem documento de fornecedor", "Silva" not in log.title() and not re.search(r"\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?!\d|-1-)", log))
    RESPOSTAS[raiz(2)] = 500; P.sql("update radar.coleta_resultados set proximo_em=now() where sequencial=2"); esp, r.ESPERAS = r.ESPERAS, (0, 0, 0); _, log = rodar(); r.ESPERAS = esp
    caso("PNCP fora: erro depois de 3 tentativas, +1 dia", fila(i(2)) == {"tentativas": 2, "ultimo_status": "erro", "dias": 1} and "3 chamada(s)" in log, fila(i(2)))
    P.sql("update radar.coleta_resultados set tentativas=19, proximo_em=now() where sequencial=3"); rodar()
    caso("20ª tentativa: sai da fila com o último status", fila(i(3)) == {"tentativas": 20, "ultimo_status": "sem_resultado", "dias": None}, fila(i(3)))
    P.sql("update radar.coleta_resultados set proximo_em=now() - case sequencial when 1 then interval '1 day' else interval '0' end where sequencial in (1, 2)"); antes, t1 = fila(i(2)), fila(i(1))["tentativas"]; _, log = rodar(MAX_CHAMADAS=1); r.MAX_CHAMADAS = 800
    caso("MAX_CHAMADAS: termina o edital em andamento, para antes do próximo e não gasta a tentativa dele", "parou: limite de 1" in log and "1 edital(is) desta rodada ficaram" in log and fila(i(1))["tentativas"] == t1 + 1 and fila(i(2)) == antes, log.splitlines()[-4:])
    P.sql("update radar.coleta_resultados set proximo_em = case sequencial when 1 then now() end where sequencial in (1, 2)")
    antes, r.diario_rodando = r.diario_rodando, lambda: True; cod, log = rodar(); r.diario_rodando = antes; caso("radar-diario rodando: não começa e não falha", cod == 0 and "próximo horário" in log and r.chamadas == 0)
    RESPOSTAS[raiz(1) + "/1/resultados"] = [{**T.RES, "valorTotalHomologado": 1e20}]; _, log = rodar()
    caso("valor que não cabe: 422, vira erro e não pausa as vendas", "recusou" in log and fila(i(1))["ultimo_status"] == "erro" and total() == 3 and P.sql("select count(*) from radar.registro where tipo='erro'") == "0", log.splitlines()[1:])
    # consulta
    st, c = rota("resultados_consulta&setor=uniformes&uf=sp"); caso("E. consulta por setor e uf, com CPF mascarado no documento e no nome", st == 200 and len(c) == 1 and c[0]["ni_fornecedor"] == "********909" and c[0]["nome_fornecedor"] == "JOAO DA SILVA ********909", c)
    todas = rota(f"resultados_consulta&cnpj_orgao={CNPJ}")[1]; caso("E. CNPJ sai inteiro; filtros vazios trazem tudo", len(todas) == 3 and {x["ni_fornecedor"] for x in todas} == {CNPJ, "99888777000166", "********909"} and len(rota("resultados_consulta&uf=AC")[1]) == 0 and "12345678909" not in json.dumps(todas))
    caso("banco guarda o documento como veio", P.sql("select count(*) from radar.resultados where ni_fornecedor='12345678909'") == "1")
    caso("corpo inválido e edital fora da fila são recusados", [rota("resultados_salvar", x)[0] for x in ({}, {"numero_controle": i(1), "status": "x", "linhas": []}, {"numero_controle": "nao", "status": "erro", "linhas": []})] == [422, 422, 404])


def real(ids):
    preparar()
    rota("salvar", {"ramo": "mobiliario", "linhas": [linha(0, -1, id=x) for x in ids], "chamadas": 1})
    for vez in (1, 2):
        cod, log = rodar(); print(f"--- execução {vez} (código {cod})\n{log}linhas em radar.resultados: {total()}", flush=True); vencer()
    P.caso("duas execuções sem duplicar", total() == int(P.sql("select count(distinct (numero_controle, numero_item, ni_fornecedor, data_resultado, ordem_classificacao_srp)) from radar.resultados")), total())
    print(P.sql("select 'por setor: '||coalesce(string_agg(s||'='||n, ', '),'nenhum') from (select unnest(setores) s, count(*) n from radar.resultados group by 1) x"))
    for x in rota("resultados_consulta&limite=8")[1]: print({k: x[k] for k in ("numero_item", "descricao_item", "valor_unitario_homologado", "ni_fornecedor", "tipo_pessoa", "data_resultado", "situacao", "setores")})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ids = sys.argv[2:] if sys.argv[1:2] == ["--real"] else None
    P.testes = (lambda: real(ids)) if ids else testes
    sys.argv = sys.argv[:1]; sys.exit(P.main())
