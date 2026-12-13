"""Teste sem rede: PNCP falso com o limite medido em 13/12 (rajada de 12, depois 429), em escala de tempo reduzida.
Uso: python testes/ritmo.py"""
import datetime as dt, io, json, os, sys, tempfile, threading, time, urllib.error
os.environ["PNCP_PAUSA"] = "0.02"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "gerador"))
import gerar as g

trava, balde = threading.Lock(), {"fichas": 12.0, "t": time.monotonic(), "n": 0}


def urlopen_falso(req, timeout=0):
    with trava:
        agora = time.monotonic(); balde["n"] += 1
        balde["fichas"] = min(12, balde["fichas"] + (agora - balde["t"]) / 0.018); balde["t"] = agora
        if balde["fichas"] < 1: raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {}, None)
        balde["fichas"] -= 1
    if "/api/search/" in req.full_url:
        itens = [{"numero_controle_pncp": f"{i:014d}-1-{i:06d}/2026", "uf": "SP"} for i in range(1, 100)]
        return io.BytesIO(json.dumps({"items": itens}).encode())
    i = int(req.full_url.rsplit("/", 1)[1])
    return io.BytesIO(json.dumps({"numeroControlePNCP": f"{i:014d}-1-{i:06d}/2026", "orgaoEntidade": {"razaoSocial": "x"}, "unidadeOrgao": {"ufSigla": "SP"},
                                  "objetoCompra": "o", "dataEncerramentoProposta": "2999-01-01T00:00"}).encode())


g.urllib.request.urlopen = urlopen_falso
dormir = time.sleep
g.time.sleep = lambda s: dormir(s / 100 if s >= 1 else s)  # esperas longas encolhem 100x; o ritmo já está em escala
g.FREIO_429 = 0.3
g.CATALOGO = {"teste": {"termos": ["x"]}}
with tempfile.TemporaryDirectory() as d:
    g.SAIDA = d
    linhas, conf = g.gerar("teste")
print({k: conf[k] for k in ("achados_na_busca", "aprovados", "sem_registro_oficial", "vendavel")}, "pedidos:", balde["n"])
assert conf["sem_registro_oficial"] == 0 and conf["aprovados"] == 99 and conf["vendavel"], "o ritmo estourou o limite do PNCP"

# relatório reprovado não derruba o bom da rodada anterior
h = lambda horas: (dt.datetime.now(g.BRT) - dt.timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M")
base = {"orgao": "x", "uf": "SP", "objeto": "o", "link": "l"}
bom = lambda horas, ok=True: {"ramo": "t", "linhas": [dict(base, id="a", fim_propostas="2020-01-01T00:00"), dict(base, id="b", fim_propostas="2999-01-01T00:00")],
                              "conferencia": {"vendavel": ok, "gerado_brt": h(horas), "aprovados": 2}}
v = g.manter_bom(bom(24))
assert [l["id"] for l in v["linhas"]] == ["b"] and v["conferencia"]["aprovados"] == 1 and v["conferencia"]["gerado_brt"] == h(24)
assert g.manter_bom(bom(100)) is None and g.manter_bom(bom(24, ok=False)) is None and g.manter_bom(None) is None
print("ok")
