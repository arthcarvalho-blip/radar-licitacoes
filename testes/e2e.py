"""Testes ponta a ponta contra o servidor publicado, em AMBIENTE DE TESTE (pagamentos simulados, marcados ambiente='teste').
Não cria compra real nem receita: o simulador não movimenta dinheiro e o painel separa 'teste' de 'real'.
Uso: RADAR_ADMIN=... python testes/e2e.py [ramo_com_relatorio]  -> testes/evidencias-<data>.json
"""
import datetime as dt, hashlib, hmac, json, os, random, sys, time, urllib.error, urllib.parse, urllib.request

API = os.environ.get("RADAR_API", "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar")  # testes/pagamento_local.py troca pelos locais
MOCK = os.environ.get("RADAR_MOCK", "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-mpmock")
ADM = os.environ["RADAR_ADMIN"]
SEG = json.load(open(os.environ.get("RADAR_TESTE_JSON") or os.path.expanduser("~/.radar/teste.json")))  # token do simulador e segredo do webhook de teste (fora do repositório)
RAMO = sys.argv[1] if len(sys.argv) > 1 else "mobiliario"
res = []


def req(url, corpo=None, h=None, metodo=None):
    hd = {"Content-Type": "application/json", **(h or {})}
    r = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo is not None else None, headers=hd, method=metodo or ("POST" if corpo is not None else "GET"))
    try:
        with urllib.request.urlopen(r, timeout=60) as x: b = x.read(); st = x.status; ct = x.headers.get("Content-Type", "")
    except urllib.error.HTTPError as x: b = x.read(); st = x.code; ct = x.headers.get("Content-Type", "")
    return st, (json.loads(b) if "json" in ct else b.decode("utf-8-sig"))


A = {"x-radar-admin": ADM}
api = lambda q, corpo=None: req(f"{API}?{q}&teste=1", corpo, A)
mock = lambda p, corpo=None: req(MOCK + p, corpo, {"authorization": "Bearer " + SEG["mock_token"]})
REF = {}
def pagar(ramo, uf, status="approved", valor=29.0, preco=2900):
    ref = f"radar|{ramo}|{uf}|{preco}|teste|{os.urandom(16).hex()}"; pid = mock("/__pagar", {"ref": ref, "valor": valor, "status": status})[1]["id"]; REF[pid] = ref; return pid
ent = lambda pid, ref=None: api(f"acao=entrega&payment_id={pid}&external_reference={urllib.parse.quote(ref or REF[pid])}")


def caso(nome, ok, evid):
    res.append({"teste": nome, "passou": bool(ok), "evidencia": evid}); print(("PASSOU " if ok else "FALHOU ") + nome, flush=True)


def main():
    st, pv = req(f"{API}?acao=previa&ramo={RAMO}&uf=BR")
    caso("previa publica do ramo com relatorio do dia", st == 200 and pv.get("ok") and pv["editais"] > 0, {"editais": pv.get("editais"), "gerado": pv.get("gerado")})
    uf = pv["amostra"][0]["uf"]
    # pedidos incompatíveis e dados incompletos: recusados antes de cobrar
    st, r = req(f"{API}?acao=comprar&ramo=pneus&uf=SP"); caso("ramo fora do catalogo recusado antes de cobrar", st == 422 and r["motivo"] == "ramo_fora_do_catalogo", r)
    st, r = req(f"{API}?acao=comprar&ramo={RAMO}&uf=XX"); caso("UF invalida recusada", st == 422 and r["motivo"] == "uf_invalida", r)
    st, r = req(f"{API}?acao=entrega&payment_id="); caso("entrega sem numero de pagamento recusada", st == 422 and r["motivo"] == "pagamento_invalido", r)
    pidx = pagar(RAMO, "SP"); st, r = ent(pidx, f"radar|{RAMO}|SP|2900|teste|chutada")
    caso("numero de pagamento sem a referencia secreta nao libera entrega (anti-IDOR)", st == 403 and r["motivo"] == "referencia_nao_confere", r)
    st, r = req(f"{API}?acao=comprar&ramo={RAMO}&uf={uf}&teste=1"); caso("modo teste exige chave de admin", st == 403, r)
    # checkout cria preferência com referência correta
    st, r = api(f"acao=comprar&ramo={RAMO}&uf={uf}&redir=0"); caso("checkout cria preferencia no provedor (simulado)", st == 200 and r["preference"].startswith("pref-teste"), r)
    # pagamento recusado: nada entregue, nenhum pedido criado
    pid = pagar(RAMO, uf, "rejected"); st, r = ent(pid)
    caso("pagamento recusado nao entrega", st == 402 and r["motivo"] == "pagamento_rejected", r)
    pid = pagar(RAMO, uf, "pending"); st, r = ent(pid)
    caso("pagamento pendente aguarda sem entregar", st == 402 and r["motivo"] == "pagamento_pending", r)
    pid = pagar("outro", uf); st, r = ent(pid); caso("pagamento de outro produto recusado", st == 422, r)
    pid = pagar(RAMO, uf, valor=1.0); st, r = ent(pid); caso("valor pago diferente do preco recusado", st == 409, r)
    # falha do provedor durante o processamento e retomada
    mock("/__falhar", {"vezes": 3}); pid = pagar(RAMO, uf)
    st1, r1 = ent(pid)
    st2, r2 = ent(pid)
    caso("falha do provedor: 1a tentativa falha sem criar pedido, 2a retoma e entrega", st1 == 422 and r1["motivo"] == "pagamento_nao_encontrado" and st2 == 200 and r2["ok"], {"1": r1, "2": r2})
    # pagamento confirmado + entrega duplicada
    pid = pagar(RAMO, uf); st, r = ent(pid)
    st_b, r_b = ent(pid)
    caso("pagamento confirmado entrega link", st == 200 and r["ok"] and r["editais"] > 0, r)
    caso("entrega repetida devolve o mesmo pedido, sem duplicar", st_b == 200 and r_b.get("repetido") and r_b["token"] == r["token"], r_b)
    tok = r["token"]
    st, csv = req(f"{API}?acao=baixar&t={tok}"); linhas = csv.strip().split("\r\n")
    caso("download do CSV com o numero de editais prometido", st == 200 and len(linhas) - 1 == r["editais"], {"linhas": len(linhas) - 1, "cabecalho": linhas[0]})
    # conferência por amostra contra a fonte oficial (PNCP, API de consulta), feita aqui fora do servidor
    cab = linhas[0].split(";"); amostra = random.sample(linhas[1:], min(5, len(linhas) - 1)); conf = []
    for l in amostra:
        v = dict(zip(cab, [c.strip('"') for c in l.split('";"')]))
        cnpj, resto = v["id"].split("-", 1); seq, ano = resto.split("-")[1].split("/")
        try:
            st_o, o = req(f"https://pncp.gov.br/api/consulta/v1/orgaos/{cnpj}/compras/{ano}/{int(seq)}")
        except Exception as x:
            conf.append({"id": v["id"], "erro": str(x)[:60]}); continue
        if st_o != 200: conf.append({"id": v["id"], "status": st_o}); continue
        iguais = {"orgao": o["orgaoEntidade"]["razaoSocial"] == v["orgao"], "uf": o["unidadeOrgao"]["ufSigla"] == v["uf"],
                  "fim_propostas": (o.get("dataEncerramentoProposta") or "")[:16] == v["fim_propostas"],
                  "valor": abs(float(o.get("valorTotalEstimado") or 0) - float(v["valor_estimado"] or 0)) < 0.01}
        conf.append({"id": v["id"], **iguais}); time.sleep(1.5)
    medidos = [c for c in conf if "orgao" in c]
    caso("amostra do CSV igual ao registro oficial do PNCP", medidos and all(all(c[k] for k in ("orgao", "uf", "fim_propostas", "valor")) for c in medidos), conf)
    # notificação de pagamento: assinatura válida, repetida, inválida
    rid = f"req-{pid}-{int(time.time())}"; ts = str(int(time.time()))
    sig = hmac.new(SEG["segredo_teste"].encode(), f"id:{pid};request-id:{rid};ts:{ts};".encode(), hashlib.sha256).hexdigest()
    h = {"x-signature": f"ts={ts},v1={sig}", "x-request-id": rid}
    s1, w1 = req(f"{API}?acao=webhook&teste=1&data.id={pid}&type=payment", {"type": "payment", "data": {"id": pid}}, {**h, **A})
    s2, w2 = req(f"{API}?acao=webhook&teste=1&data.id={pid}&type=payment", {"type": "payment", "data": {"id": pid}}, {**h, **A})
    s3, w3 = req(f"{API}?acao=webhook&teste=1&data.id={pid}&type=payment", {}, {"x-signature": f"ts={ts},v1=00", "x-request-id": rid + "x", **A})
    caso("webhook valido processado, repetido ignorado, assinatura falsa rejeitada", s1 == 200 and w1.get("ok") and not w1.get("repetido") and w2.get("repetido") and s3 == 401, [w1, w2, w3])
    # correção: sem versão nova -> recusa; com versão nova -> troca; segunda -> limite
    s, c1 = api("acao=corrigir", {"t": tok, "motivo": "teste: edital encerrado"})
    _, rel = json.load(open(os.path.join(os.path.dirname(__file__), "..", "saida", f"{RAMO}.json"), encoding="utf-8")), None
    d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "saida", f"{RAMO}.json"), encoding="utf-8"))
    api("acao=salvar", {"ramo": RAMO, "linhas": d["linhas"], "chamadas": 0, "conferencia": {**d["conferencia"], "nota": "copia para teste de correcao"}})
    s2c, c2 = api("acao=corrigir", {"t": tok, "motivo": "teste"}); s3c, c3 = api("acao=corrigir", {"t": tok})
    caso("correcao: sem versao nova recusa; com nova troca; segunda bate no limite",
         c1.get("motivo") == "sem_versao_nova" and c2.get("ok") and c3.get("motivo") == "limite_de_correcoes", [c1, c2, c3])
    # reembolso pedido pelo cliente, repetido sem estorno duplo
    s, e1 = api("acao=reembolso", {"t": tok, "motivo": "teste"}); s, e2 = api("acao=reembolso", {"t": tok})
    _, p = mock(f"/v1/payments/{pid}")
    st, csv2 = req(f"{API}?acao=baixar&t={tok}")
    caso("reembolso automatico, repetido sem estorno duplo, link bloqueado", e1.get("ok") and e2.get("repetido") and p["status"] == "refunded" and st == 404, [e1, e2, p["status"], st])
    # falha sem relatório para entregar: estorno automático
    sem = next((r for r in ("uniformes", "mobiliario", "construcao") if r != RAMO and req(f"{API}?acao=previa&ramo={r}&uf=BR")[1].get("motivo") == "relatorio_desatualizado"), None)
    if sem:
        pid2 = pagar(sem, "SP"); st, r = ent(pid2); _, p2 = mock(f"/v1/payments/{pid2}")
        caso("entrega impossivel gera estorno automatico", st == 503 and r["motivo"] == "sem_relatorio" and p2["status"] == "refunded", [r, p2["status"]])
    # painel separa teste de real
    st, pn = req(f"{API}?acao=painel", None, A)
    caso("painel separa ambiente teste de real e mostra dinheiro retido x liberado", st == 200 and any(d["ambiente"] == "teste" for d in pn["dinheiro"]), pn["dinheiro"])
    st, r = req(f"{API}?acao=painel"); caso("painel exige chave", st == 404, r)
    out = os.path.join(os.path.dirname(__file__), f"evidencias-{dt.date.today()}.json")
    json.dump({"quando": dt.datetime.now().isoformat(), "ramo": RAMO, "resultados": res}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{sum(r['passou'] for r in res)}/{len(res)} passaram -> {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
