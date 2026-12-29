"""Teste de aceite do painel do cliente (itens, marcas e convite de teste), inteiro nesta máquina, com a montagem de testes/pagamento_local.py.
Uso: python testes/painel_local.py
"""
import datetime as dt, http.server, os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagamento_local as P
import resultados_local as L
import itens as I
R, CNPJ = I.R, L.CNPJ
rota, linha, caso = L.rota, L.linha, P.caso
ID = lambda n: f"{CNPJ}-1-{n:06d}/2026"


def testes():
    L.preparar()
    caso("Migração: anon e authenticated sem acesso, RLS ligada", P.sql("select bool_or(has_table_privilege(p, t, 'select')) from unnest(array['anon','authenticated']) p, unnest(array['radar.edital_itens','radar.marcas','radar.testes']) t") == "f"
         and P.sql("select bool_and(relrowsecurity) from pg_class where oid in ('radar.edital_itens'::regclass,'radar.marcas'::regclass,'radar.testes'::regclass)") == "t")
    P.sql("truncate radar.relatorios")
    rota("salvar", {"ramo": "alimentos", "chamadas": 1, "linhas": [linha(n, d, uf=u) for n, d, u in ((1, 5, "MG"), (2, 3, "MG"), (3, 9, "MG"), (4, 5, "SP"), (5, -1, "MG"), (6, 8, "MG"))]})
    rota("salvar", {"ramo": "epi", "chamadas": 1, "linhas": [linha(50, 5, uf="MG"), linha(6, 8, uf="MG")]})
    # lista do dia para o robô diário (gerador/listas.py)
    import json, tempfile, listas
    st = lambda acao, chave: P.http_(f"{P.API}?acao={acao}", None, {"x-radar-admin": chave} if chave else {})[0]
    caso("lista do ramo: só com a chave de administrador", (st("relatorio&ramo=alimentos", None), st("relatorio&ramo=alimentos", "x" * 40), st("relatorio&ramo=nada", P.ADMIN), st("relatorio&ramo=alimentos", P.ADMIN)) == (404, 404, 422, 200),
         [st("relatorio&ramo=alimentos", None), st("relatorio&ramo=nada", P.ADMIN), st("relatorio&ramo=alimentos", P.ADMIN)])
    P.sql("insert into radar.relatorios (ramo, gerado, linhas, conferencia) values ('epi', now() + interval '1 minute', '[]', '{\"vendavel\": false}')")  # rodada ruim mais nova não vale
    with tempfile.TemporaryDirectory() as d:
        listas.baixar(P.API, P.ADMIN, d); l = {f: json.load(open(os.path.join(d, f), encoding="utf-8")) for f in os.listdir(d)}
        caso("listas baixadas: a última vendável, e nada para ramo sem lista", {f: len(x["linhas"]) for f, x in l.items()} == {"alimentos.json": 6, "epi.json": 2} and all(x["ramo"] + ".json" == f and "conferencia" in x for f, x in l.items()), {f: len(x["linhas"]) for f, x in l.items()})
    P.sql("delete from radar.relatorios where conferencia->>'vendavel'='false'")
    # coleta
    caso("rotas de administrador fechadas sem a chave", [rota(a, c, None)[0] for a, c in (("itens_pendentes", None), ("itens_salvar", {}), ("convidar_teste", {}))] == [404] * 3)
    fila = lambda: [x["numero_controle"] for x in rota("itens_pendentes")[1]]
    caso("fila: todos os setores e estados ainda abertos, alimentos na frente e o que fecha antes primeiro", fila() == [ID(2), ID(1), ID(4), ID(6), ID(3), ID(50)] and rota("itens_pendentes")[1][3]["ramo"] == "alimentos", fila())
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), L.Pncp); threading.Thread(target=srv.serve_forever, daemon=True).start()
    R.BASE, R.PAUSA = f"http://127.0.0.1:{srv.server_port}", 0; raiz = lambda n: f"/v1/orgaos/{CNPJ}/compras/2026/{n}/itens"
    it = lambda n, b, **x: {"numeroItem": n, "descricao": "Banana  prata\n", "quantidade": 10, "unidadeMedida": "KG ", "valorUnitarioEstimado": 5.5, "valorTotal": 55, "tipoBeneficio": b, "situacaoCompraItem": 1, "orcamentoSigiloso": False, **x}
    L.RESPOSTAS.update({raiz(1): [it(2, 4), it(1, 1), it(3, 4, situacaoCompraItem=3)], raiz(2): [it(1, 1), it(2, 3)], raiz(3): [it(1, 4, orcamentoSigiloso=True)], raiz(6): [it(1, 5), it(2, 4)]})
    caso("coletor: termina bem", I.main() == 0)
    caso("resumo por setor: abertos, com itens, sem itens e por ler", {r["ramo"]: (r["abertos"], r["com_itens"], r["sem_itens"], r["erro"], r["nao_lidos"]) for r in rota("itens_resumo")[1]} == {"alimentos": (5, 4, 1, 0, 0), "epi": (2, 1, 1, 0, 0)}, rota("itens_resumo")[1])
    caso("selo: todo, em parte, aberto e sem informação", P.sql("select string_agg(coalesce(selo,'-')||n_itens, ' ' order by numero_controle) from radar.edital_itens") == "em_parte2 todo2 aberto1 -2",
         P.sql("select string_agg(coalesce(selo,'-')||n_itens, ' ' order by numero_controle) from radar.edital_itens"))
    caso("lidos saem da fila e voltam em 3 dias", fila() == [] and P.sql("select bool_and(proximo_em between now()+interval '71 hours' and now()+interval '72 hours') and bool_and(busca is not null) from radar.edital_itens where status='coletado'") == "t")
    P.sql(f"update radar.edital_itens set proximo_em=now() where numero_controle in ('{ID(1)}','{ID(2)}')"); L.RESPOSTAS[raiz(1)] = 500; L.RESPOSTAS[raiz(2)] = []; esp, R.ESPERAS = R.ESPERAS, (0, 0, 0); I.main(); R.ESPERAS = esp
    caso("PNCP fora ou vazio na releitura: os itens já lidos ficam", P.sql(f"select string_agg(status||n_itens||(itens is not null), ' ' order by numero_controle) from radar.edital_itens where numero_controle in ('{ID(1)}','{ID(2)}')") == "erro2true sem_itens2true")
    caso("corpo inválido recusado", [rota("itens_salvar", x)[0] for x in ({}, {"numero_controle": ID(1), "ramo": "constructor", "status": "coletado", "itens": [{"n": 1}]}, {"numero_controle": ID(1), "ramo": "alimentos", "status": "coletado", "itens": []}, {"numero_controle": ID(1), "ramo": "alimentos", "status": "coletado", "itens": [{"n": "1"}]})] == [422] * 4)
    # convite
    st, c = rota("convidar_teste", {"rotulo": "fornecedor-1", "ramos": ["alimentos"], "ufs": ["MG"]}); k = c["link"].split("k=")[1]
    caso("convite sem e-mail: devolve o link do painel, 7 dias, e não envia nada", st == 200 and "/painel/?k=" in c["link"] and P.emails == [] and 6.9 < (dt.datetime.fromisoformat(c["ate"].replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)).total_seconds() / 86400 <= 7, c["ate"])
    entrar = lambda k: rota("entrar_link", {"k": k}, None); s = {"x-radar-sessao": entrar(k)[1]["sessao"]}
    caso("o mesmo link abre em outro aparelho; a chave não fica no banco", entrar(k)[0] == 200 and P.sql(f"select count(*) from radar.testes where token_hash='{k}'") == "0" and P.sql("select primeiro_acesso is not null from radar.testes") == "t")
    st, d = rota("dados", None, s); l = {x["id"]: x for x in d["ramos"][0]["linhas"]}
    caso("dados no teste: só o setor do convite, com selo, número de itens e filtro inicial", st == 200 and [r["ramo"] for r in d["ramos"]] == ["alimentos"] and (l[ID(2)]["selo"], l[ID(2)]["n_itens"], l[ID(4)]["n_itens"], l[ID(6)]["selo"]) == ("todo", 2, None, None) and d["teste"]["ufs"] == ["MG"] and d["marcas"] == {})
    st, x = rota(f"itens&id={ID(1)}", None, s)
    caso("itens: em ordem, texto limpo, item revogado fora", st == 200 and x["selo"] == "em_parte" and x["itens"][0] == {"n": 1, "descricao": "Banana prata", "qtd": 10, "unidade": "KG", "valor_unit": 5.5, "valor_total": 55, "me_epp": "exclusivo"} and len(x["itens"]) == 2, x["itens"])
    caso("orçamento sigiloso: sem valor", rota(f"itens&id={ID(3)}", None, s)[1]["itens"][0]["valor_unit"] is None)
    caso("itens não coletados ou id inválido: 404 com motivo", all(rota(f"itens&id={i}", None, s)[1]["motivo"] == "itens_indisponiveis" for i in (ID(4), "x", "%27")))
    caso("sem sessão: 401", [rota(a, b, None)[0] for a, b in ((f"itens&id={ID(1)}", None), ("marcar", {"id": ID(1), "marca": "vou_disputar"}))] == [401, 401])
    st, ct = rota("conta", None, s); caso("conta em teste: ativa, sem e-mail, sem pagamento", ct["ativo"] and ct["email"] is None and ct["teste"]["ate"] and ct["pagamentos"] == [] and ct["renovacao"] is None)
    # marcas
    m = lambda **b: rota("marcar", b, s)[0]
    caso("marcar, trocar com motivo e desfazer", [m(id=ID(1), marca="vou_disputar"), m(id=ID(2), marca="vou_disputar"), m(id=ID(1), marca="nao_serve", motivo="distancia"), m(id=ID(2), marca=None)] == [200] * 4 and rota("dados", None, s)[1]["marcas"] == {ID(1): {"marca": "nao_serve", "motivo": "distancia"}})
    caso("marcação inválida recusada", [m(id="x", marca="vou_disputar"), m(id=ID(1), marca="talvez"), m(id=ID(1), marca="vou_disputar", motivo="valor"), m(id=ID(1), marca="nao_serve", motivo="frio")] == [422] * 4)
    _, c2 = rota("convidar_teste", {"email": "Dois@x.com", "ramos": ["epi"]}); s2 = {"x-radar-sessao": entrar(c2["link"].split("k=")[1])[1]["sessao"]}
    caso("uma empresa não vê as marcas da outra, nem itens de setor fora do convite", rota("dados", None, s2)[1]["marcas"] == {} and [r["ramo"] for r in rota("dados", None, s2)[1]["ramos"]] == ["epi"] and rota(f"itens&id={ID(1)}", None, s2)[0] == 404)
    caso("edital que está em dois setores: os itens abrem também para quem só tem o segundo", rota(f"itens&id={ID(6)}", None, s2)[0] == 200)
    _, c3 = rota("convidar_teste", {"rotulo": "fornecedor-1", "ramos": ["alimentos"], "ufs": ["MG"]})
    caso("refazer o convite: mesma conta, link novo, o antigo para", entrar(k)[0] == 401 and entrar(c3["link"].split("k=")[1])[0] == 200 and P.sql("select count(*) from radar.testes") == "2")
    caso("convite inválido recusado", [rota("convidar_teste", x)[0] for x in ({"ramos": ["epi"]}, {"rotulo": "a", "ramos": []}, {"rotulo": "a", "ramos": ["constructor"]}, {"rotulo": "a", "ramos": ["epi"], "ufs": ["XX"]}, {"rotulo": "a", "ramos": ["epi"], "ate": "2030-01-01"}, {"rotulo": "a", "ramos": ["epi"], "ate": "2020-01-01"})] == [422] * 6)
    sts = [rota("convidar_teste", {"rotulo": f"r{i}", "ramos": ["epi"]})[0] for i in range(4)]; caso("no máximo 5 testes ao mesmo tempo", sts == [200, 200, 200, 409], sts)
    # fim do teste e passagem para pagante
    P.sql("update radar.testes set fim=now()-interval '1 minute' where rotulo='fornecedor-1'")
    caso("teste vencido: painel fecha e o link para", [rota("dados", None, s)[0], rota("marcar", {"id": ID(1), "marca": None}, s)[0], entrar(c3["link"].split("k=")[1])[0]] == [402, 402, 401] and rota("conta", None, s)[1]["ativo"] is False)
    _, a = P.assinar("dois@x.com"); P.mock("/__cobrar", {"preapproval_id": a["preapproval_id"]}); P.webhook("subscription_preapproval", a["preapproval_id"]); st, d = rota("dados", None, s2)
    caso("quem paga no teste vê todos os setores e o link do convite para", st == 200 and d["teste"] is None and {r["ramo"] for r in d["ramos"]} == {"alimentos", "epi"} and entrar(c2["link"].split("k=")[1])[0] == 401 and rota("convidar_teste", {"email": "dois@x.com", "ramos": ["epi"]})[0] == 409)
    caso("nenhum erro que pause as vendas", P.sql("select count(*) from radar.registro where tipo='erro'") == "0")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    P.testes = testes
    sys.exit(P.main())
