"""Teste de aceite de Meus produtos, Resposta do dia, aviso diário, ficha do edital e conta da sobra, inteiro nesta máquina (montagem de testes/pagamento_local.py).
A IA e o PNCP são falsos: aqui se confere o que o sistema faz com a resposta, não a qualidade da leitura.
Uso: python testes/painel_etapas_local.py
"""
import http.server, os, re, sys, threading, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagamento_local as P
import resultados_local as L
import fichas as F
R, CNPJ, rota, linha, caso = F.R, L.CNPJ, L.rota, L.linha, P.caso
ID = lambda n: f"{CNPJ}-1-{n:06d}/2026"
PDFS = {}  # caminho -> bytes


def pdf(*pags):
    """PDF mínimo, uma linha de texto por item da página."""
    obj = ["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Count {len(pags)}/Kids[{' '.join(f'{4 + 2 * i} 0 R' for i in range(len(pags)))}]>>", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]
    for i, linhas in enumerate(pags):
        t = "BT /F1 9 Tf 30 800 Td 12 TL " + " ".join(f"({l}) Tj T*" for l in linhas) + " ET"
        obj += [f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 850]/Resources<</Font<</F1 3 0 R>>>>/Contents {5 + 2 * i} 0 R>>", f"<</Length {len(t.encode('cp1252'))}>>stream\n{t}\nendstream"]
    s, pos = "%PDF-1.4\n", []
    for n, o in enumerate(obj, 1): pos.append(len(s.encode("cp1252"))); s += f"{n} 0 obj{o}endobj\n"
    x = len(s.encode("cp1252")); s += f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n" + "".join(f"{p:010d} 00000 n \n" for p in pos) + f"trailer<</Size {len(obj) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF"
    return s.encode("cp1252")


class IA:
    """Cliente falso com a mesma forma do SDK: guarda os pedidos e devolve a próxima resposta da lista."""
    def __init__(self): self.pedidos, self.respostas, self.messages = [], [], self
    def parse(self, **k):
        self.pedidos.append(k); x = self.respostas.pop(0)
        if isinstance(x, Exception): raise x
        uso = types.SimpleNamespace(input_tokens=50_000, output_tokens=4_000, cache_read_input_tokens=0, cache_creation_input_tokens=None)
        return types.SimpleNamespace(stop_reason=x if isinstance(x, str) else "end_turn", parsed_output=None if isinstance(x, str) else k["output_format"](**x), usage=uso)


def testes():
    L.preparar(); P.sql("truncate radar.relatorios")
    tabs = "array['radar.perfis','radar.editais_vistos','radar.avisos','radar.fichas','radar.custos']"
    caso("Migração: anon e authenticated sem acesso, RLS ligada", P.sql(f"select bool_or(has_table_privilege(p, t, 'select')) from unnest(array['anon','authenticated']) p, unnest({tabs}) t") == "f" and P.sql(f"select bool_and(relrowsecurity) from pg_class where oid = any({tabs}::regclass[])") == "t")
    ed = lambda n, d, uf="MG", **x: linha(n, d, uf=uf, municipio="Cidade <b>", objeto=x.pop("objeto", "gêneros alimentícios"), **x)
    LINHAS = [ed(1, 5), ed(2, 3), ed(3, 9), ed(4, 5, "SP", objeto="Aquisição de BANANAS e outras frutas"), ed(5, -1), ed(6, 8, "SP", objeto="Aquisição de carne"), ed(7, 4, "RJ")]
    rota("salvar", {"ramo": "alimentos", "chamadas": 1, "linhas": LINHAS})
    it = lambda n, d, **x: {"n": n, "descricao": d, "qtd": 100, "unidade": "KG", "valor_unit": 5.5, "valor_total": 550, "me_epp": "aberto", **x}
    salva = lambda n, itens: rota("itens_salvar", {"numero_controle": ID(n), "ramo": "alimentos", "status": "coletado", "itens": itens})[0]
    caso("itens salvos", [salva(1, [it(1, "BANANA PRATA extra"), it(2, "Biscoito sabor banana"), it(3, "Tomate", valor_unit=None, valor_total=None)]), salva(2, [it(1, "Banana nanica", me_epp="exclusivo")]), salva(3, [it(1, "Leite UHT")])] == [200] * 3)
    _, c = rota("convidar_teste", {"rotulo": "f1", "ramos": ["alimentos"], "ufs": ["MG"]}); entrar = lambda c: {"x-radar-sessao": rota("entrar_link", {"k": c["link"].split("k=")[1]}, None)[1]["sessao"]}
    s = entrar(c); _, c2 = rota("convidar_teste", {"email": "dois@x.com", "ramos": ["alimentos"], "ufs": ["MG"]}); s2 = entrar(c2)

    # Meus produtos
    caso("sem sessão: 401 em todas as rotas novas", [rota(a, b, None)[0] for a, b in (("perfil", None), ("perfil", {}), (f"ficha&id={ID(1)}", None), ("custo", {}))] == [401] * 4)
    st, d = rota("perfil", None, s); caso("perfil vazio: devolve os atalhos de grupo, com ficha e aviso desligados", d["recursos"] == {"fichas": False, "avisos": False} == rota("dados", None, s)[1]["recursos"] and st == 200 and d["perfil"] is None and "Hortifruti" in d["grupos"] and rota("dados", None, s)[1]["resposta"] is None)
    ok = {"produtos": ["Banana", " banana ", "tomate"], "ufs": ["MG", "SP"], "porte": "me_epp"}
    caso("perfil inválido recusado", [rota("perfil", {**ok, **x}, s)[1]["motivo"] for x in ({"produtos": []}, {"produtos": ["x" * 61]}, {"produtos": [f"p{i}" for i in range(41)]}, {"ufs": []}, {"ufs": ["XX"]}, {"ufs": ["MG", "SP", "RJ", "ES", "BA", "PR"]}, {"porte": "outro"}, {"aviso": True})]
         == ["sem_produtos", "muitos_produtos", "muitos_produtos", "ufs_invalidas", "ufs_invalidas", "ufs_invalidas", "porte_invalido", "sem_email"])
    st, d = rota("perfil", ok, s); caso("perfil salvo, sem produto repetido", st == 200 and d["perfil"] == {"produtos": ["banana", "tomate"], "ufs": ["MG", "SP"], "porte": "me_epp", "aviso": False}, d)

    # Resposta do dia
    resp = lambda s: rota("dados", None, s)[1]["resposta"]; r = resp(s); serve = {x["id"]: x for x in r["servem"]}
    caso("serve: só o que ele vende, com os itens, o motivo e o valor; sabor banana não conta", serve[ID(1)]["itens"] == [1, 3] and serve[ID(1)]["produtos"] == ["banana", "tomate"] and serve[ID(1)]["valor"] == 550 and serve[ID(1)]["sem_valor"] == 1 and serve[ID(1)]["total_itens"] == 3, serve.get(ID(1)))
    caso("estado sem itens lidos: vale o objeto, e a resposta diz isso", serve[ID(4)]["base"] == "objeto" and set(serve) == {ID(1), ID(2), ID(4)} and r["abertos"] == 5)
    caso("não serve: com o motivo; outro estado e encerrado ficam fora", {x["id"]: x["motivo"] for x in r["nao"]} == {ID(3): "nenhum_item", ID(6): "objeto_nao_cita"}, r["nao"])
    rota("perfil", {**ok, "porte": "maior"}, s); caso("empresa maior: exclusivo para ME/EPP não serve", {x["id"]: x["motivo"] for x in resp(s)["nao"]}.get(ID(2)) == "so_me_epp"); rota("perfil", ok, s)
    P.sql(f"update radar.editais_vistos set visto_em=now()-interval '3 days' where numero_controle<>'{ID(2)}'"); rota("salvar", {"ramo": "alimentos", "chamadas": 1, "linhas": LINHAS})
    caso("novo: só o que apareceu no último dia, e a lista de hoje não renova a data", [x["id"] for x in resp(s)["servem"] if x["novo"]] == [ID(2)])
    fila = lambda: [x["numero_controle"] for x in rota("itens_pendentes")[1]]
    caso("fila de itens: os estados de clientes ativos passam na frente", fila() == [ID(4), ID(6), ID(7)], fila())
    P.sql("update radar.testes set fim=now()-interval '1 minute' where rotulo='f1'"); caso("conta vencida não passa ninguém na frente", fila() == [ID(7), ID(4), ID(6)], fila()); P.sql("update radar.testes set fim=now()+interval '5 days' where rotulo='f1'")
    caso("uma empresa não vê o perfil da outra", rota("perfil", None, s2)[1]["perfil"] is None)

    # Conta da sobra
    cu = lambda **b: rota("custo", {"id": ID(1), **b}, s); st, d = cu(n=1, custo=4)
    caso("sobra: teto menos custo, por unidade e no total", st == 200 and (d["unitario"], d["percentual"], d["total"], d["estado"]) == (1.5, 27.27, 150, "acima"), d)
    caso("custo acima do teto e item sem referência", cu(n=1, custo=6)[1]["estado"] == "abaixo" and cu(n=3, custo=2)[1]["estado"] == "sem_referencia")
    caso("custo inválido recusado", [cu(n=1, custo=x)[0] for x in (0, -1, "4", 1e12)] + [cu(n=99, custo=1)[0], rota("custo", {"id": "x", "n": 1, "custo": 1}, s)[0]] == [422] * 6)
    f = rota(f"ficha&id={ID(1)}", None, s)[1]; caso("custos ficam guardados e são só dele", {x["n"]: x["custo"] for x in f["custos"]} == {1: 6, 3: 2} and rota(f"ficha&id={ID(1)}", None, s2)[1]["custos"] == [] and [x["n"] for x in f["meus"]] == [1, 3])
    cu(n=3, custo=None); caso("apagar um custo", [x["n"] for x in rota(f"ficha&id={ID(1)}", None, s)[1]["custos"]] == [1])

    # Ficha por IA
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), L.Pncp); threading.Thread(target=srv.serve_forever, daemon=True).start()
    R.BASE, R.PAUSA, base = f"http://127.0.0.1:{srv.server_port}", 0, "/v1/orgaos/%s/compras/2026/%d/arquivos"
    def baixar(u):
        if u not in PDFS: raise R.Falhou("HTTP 404")
        return PDFS[u]
    F.baixar = baixar; enche = ["Texto comum do edital para a página ter conteúdo suficiente e não parecer uma imagem digitalizada."] * 2
    PDFS["u1"] = pdf(enche + ["8.1 O pagamento será efetuado em até 30 (trinta) dias após a entrega", "da nota fiscal."], enche + ["Prova de regularidade com o FGTS.", "O licitante apresentará amostra em 3 dias úteis."])
    PDFS["u2"] = pdf([], [])
    arq = lambda u, t="Edital": [{"sequencialDocumento": 1, "titulo": u, "url": u, "tipoDocumentoNome": t, "statusAtivo": True, "dataPublicacaoPncp": "2026-12-20"}]
    L.RESPOSTAS.update({base % (CNPJ, 1): arq("u1"), base % (CNPJ, 2): arq("u2"), base % (CNPJ, 3): arq("u3")})
    vazio = dict.fromkeys(F.CAMPOS) | {"documentos": []}; ct = lambda t, p, **x: {"trecho": t, "arquivo": 1, "pagina": p, **x}; ia = IA()
    ia.respostas = [vazio | {"pagamento_prazo": ct("O pagamento será efetuado em até 30 (trinta) dias após a entrega da nota fiscal", 2, resposta="Paga em até 30 dias depois da nota fiscal.", tambem=None),
                             "amostra": ct("O licitante apresentará amostra em 3 dias úteis", 2, resposta="Amostra em 5 dias úteis.", tambem=None),
                             "laudo": ct("Laudo de laboratório credenciado para cada lote", 1, resposta="Pede laudo.", tambem=None),
                             "documentos": [ct("Prova de regularidade com o FGTS", 2, nome="Certidão do FGTS", grupo="fiscal"), ct("Prova de regularidade com o FGTS", 2, nome="certidão do FGTS", grupo="fiscal"), ct("Balanço patrimonial do último exercício", 2, nome="Balanço", grupo="economica")]}]
    caso("fila de fichas: abertos com itens lidos, o que fecha antes primeiro", [x["numero_controle"] for x in rota("fichas_pendentes")[1]] == [ID(2), ID(1), ID(3)] and rota("fichas_pendentes", None, None)[0] == 404)
    esp, R.ESPERAS = R.ESPERAS, (0, 0, 0); caso("leitor: termina bem com digitalizado e com arquivo fora do ar", F.main(ia) == 0)
    caso("digitalizado não gasta IA; uma leitura só", len(ia.pedidos) == 1 and P.sql("select string_agg(estado, ' ' order by numero_controle) from radar.fichas") == "pronta digitalizado erro", P.sql("select string_agg(estado, ' ' order by numero_controle) from radar.fichas"))
    caso("fichas desligadas: o cliente vê em preparo", rota(f"ficha&id={ID(1)}", None, s)[1]["ficha"] == {"estado": "em_preparo", "lida_em": None})
    P.sql("update radar.config set valor='true' where chave='fichas_liberadas'"); f = rota(f"ficha&id={ID(1)}", None, s)[1]["ficha"]
    caso("resposta com trecho e a página onde ele está de verdade", f["pagamento_prazo"]["pagina"] == 1 and "30 (trinta)" in f["pagamento_prazo"]["trecho"], f["pagamento_prazo"])
    caso("número fora do trecho e trecho inventado viram não encontrado", f["amostra"] is None and f["laudo"] is None and f["validade"] is None)
    caso("documentos: sem repetido e sem o inventado", [d["resposta"] for d in f["documentos"]] == ["Certidão do FGTS"])
    caso("digitalizado aparece como digitalizado", rota(f"ficha&id={ID(2)}", None, s)[1]["ficha"]["estado"] == "digitalizado")
    P.sql("update radar.fichas set proximo_em=now()"); F.main(ia); caso("arquivos iguais: não gasta IA de novo e a ficha fica", len(ia.pedidos) == 1 and P.sql(f"select estado||(proximo_em>now()+interval '1 day') from radar.fichas where numero_controle='{ID(1)}'") == "prontatrue")
    L.RESPOSTAS[base % (CNPJ, 1)][0]["dataPublicacaoPncp"] = "2026-12-27"; P.sql("update radar.fichas set proximo_em=now()"); ia.respostas = ["max_tokens"]; F.main(ia)
    f2 = rota(f"ficha&id={ID(1)}", None, s)[1]["ficha"]; caso("edital mudou e a IA falhou: a ficha antiga fica, com a data dela, e tenta de novo", f2["estado"] == "pronta" and f2["lida_em"] == f["lida_em"] and len(ia.pedidos) == 2 and P.sql(f"select estado from radar.fichas where numero_controle='{ID(1)}'") == "erro")
    F.GASTO_MAX = 0; P.sql("update radar.fichas set proximo_em=now()"); F.main(ia); F.GASTO_MAX = 1; R.ESPERAS = esp; caso("teto de gasto para a rodada", len(ia.pedidos) == 2)
    caso("ficha sem trecho ou incompleta é recusada pelo servidor", [rota("fichas_salvar", {"numero_controle": ID(1), "estado": "pronta", "ficha": x})[0] for x in (None, {}, vazio | {"amostra": {"resposta": "x"}})] == [422] * 3)
    grande = [{"nome": "e", "tipo": "pdf", "paginas": ["capa do edital"] + ["nada " * 500] * 300 + ["prazo de pagamento 30 dias, nota fiscal e entrega"] + ["nada " * 500] * 60}]
    t = F.montar(grande); caso("edital enorme: cabe no limite e leva as páginas do assunto", len(t) < F.MAX_LETRAS + 5000 and "PÁGINA 302 ===" in t and "PÁGINA 1 ===" in t)

    # Aviso diário
    P.emails.clear(); av = lambda: rota("avisos_rodar", {})[1]; p2 = {"produtos": ["Hortifruti"], "ufs": ["MG"], "porte": "me_epp", "aviso": True}; rota("perfil", p2, s2)
    caso("o que já existia quando ligou não vira e-mail", av()["com_novidade"] == 0)
    P.sql(f"update radar.editais_vistos set visto_em=now()+interval '1 second' where numero_controle in ('{ID(1)}','{ID(2)}')")
    x = av(); caso("desligado: conta e não envia", (x["ligado"], x["com_novidade"], x["enviados"]) == (False, 1, 0) and P.emails == [] and P.sql("select count(*) from radar.avisos") == "0", x)
    P.sql("update radar.config set valor='true' where chave='avisos_ligados'"); P.email_status[0] = 500; x = av()
    caso("envio que falha: não marca como avisado", x["falhas"] == 1 and P.sql("select count(*) from radar.avisos") == "0", x); P.email_status[0] = 201
    x = av(); h = P.corpos["dois@x.com"]; caso("ligado: um e-mail com os 2 novos e o motivo, texto do órgão sem virar código", x["enviados"] == 1 and P.emails == [("dois@x.com", "2 editais novos para o que você vende")] and "Hortifruti" in h and "2 de 3 itens" in h and "Cidade <b>" not in h, h)
    caso("não repete no dia seguinte", av()["enviados"] == 0 and len(P.emails) == 1)
    P.sql(f"delete from radar.avisos where edital_id='{ID(1)}'"); caso("novidade no mesmo dia espera o dia seguinte", av()["enviados"] == 0); P.sql("update radar.avisos set enviado_em=now()-interval '1 day'"); caso("no dia seguinte vai só o que falta", av()["enviados"] == 1 and P.emails[-1][1].startswith("1 edital novo"))
    tk = re.search(r"parar=([0-9a-f]{64})", h)[1]; rota(f"parar_aviso&t={tk}", None, None); caso("abrir o link (leitor de e-mail) não desliga; confirmar desliga, sem sessão", P.sql("select aviso from radar.perfis where aviso_token='" + tk + "'") == "t" and rota(f"parar_aviso&t={tk}", {}, None)[0] == 200 and rota("perfil", None, s2)[1]["perfil"]["aviso"] is False)
    caso("nenhum erro que pause as vendas", P.sql("select count(*) from radar.registro where tipo='erro'") == "0")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ["RADAR_EMAIL_AVISOS"] = "avisos@x.com"
    P.testes = testes
    sys.exit(P.main())
