"""Teste sem rede da "lista inteira": busca incompleta, teto de páginas, preservação da lista anterior, envio que falha e cache da consulta oficial.
Uso: python testes/lista_inteira.py"""
import contextlib, datetime as dt, io, json, os, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.parse
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(RAIZ, "gerador"))
for v in ("RADAR_URL", "RADAR_ADMIN", "FORCAR", "ENVIAR_MESMO_FALHO", "RETOMADA_H", "MAX_PAGINAS", "LIMITE_COLETA_MIN"): os.environ.pop(v, None)
os.environ["PNCP_PAUSA"] = "0"
import gerar as g
import listas_exemplo

SERVIDOR = "https://servidor.teste/radar"
esperas = []; g.time.sleep = esperas.append
pncp = {}  # estado do PNCP e do servidor falsos


def zerar(**k): pncp.clear(); pncp.update({"total": 0, "sem_total": False, "falha": set(), "instavel": {}, "curta": set(), "buscas": [], "oficiais": [], "envios": [], "envio_falha": 0}, **k); g._oficiais.clear(); esperas.clear()


def urlopen_falso(req, timeout=0):
    u = urllib.parse.urlparse(req.full_url)
    if "/api/search/" in u.path:
        pag = int(urllib.parse.parse_qs(u.query)["pagina"][0]); pncp["buscas"].append(pag)
        if pag in pncp["falha"] or pncp["buscas"].count(pag) <= pncp["instavel"].get(pag, 0): raise ConnectionError("Remote end closed connection")
        ids = range((pag - 1) * 100 + 1, min(pag * 100, pncp["total"]) + 1)
        if pag in pncp["curta"]: ids = list(ids)[:60]
        j = {"items": [{"numero_controle_pncp": f"{i:014d}-1-{i:06d}/2026", "uf": "SP"} for i in ids]}
        return io.BytesIO(json.dumps(j if pncp["sem_total"] else {**j, "total": pncp["total"]}).encode())
    if req.full_url.startswith(SERVIDOR):
        pncp["envios"].append(json.loads(req.data))
        if len(pncp["envios"]) <= pncp["envio_falha"]: raise urllib.error.HTTPError(req.full_url, 503, "x", {}, None)
        return io.BytesIO(b'{"ok":true}')
    pncp["oficiais"].append(req.full_url); i = int(u.path.rsplit("/", 1)[1])
    return io.BytesIO(json.dumps({"numeroControlePNCP": f"{i:014d}-1-{i:06d}/2026", "orgaoEntidade": {"razaoSocial": "Órgão"}, "unidadeOrgao": {"ufSigla": "SP", "municipioNome": "X"},
                                  "objetoCompra": "objeto", "dataEncerramentoProposta": "2999-01-01T00:00"}).encode())


g.urllib.request.urlopen = urlopen_falso
h = lambda horas: (dt.datetime.now(g.BRT) - dt.timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M")
linha = lambda i: {"id": i, "orgao": "x", "uf": "SP", "municipio": "m", "modalidade": "p", "valor_estimado": 1.0, "abertura_propostas": "", "fim_propostas": "2999-01-01T00:00", "objeto": "o", "link": "https://pncp.gov.br/", "link_sistema_origem": ""}
anterior = lambda horas, **c: {"ramo": "epi", "linhas": [linha("antiga")], "conferencia": {"vendavel": True, "busca_incompleta": False, "gerado_brt": h(horas), "aprovados": 1, "chamadas": 1, "gerado": "2026-12-25T09:00:00.000Z", **c}}


@contextlib.contextmanager
def cenario(antes=None, ramos=("epi",), saude=None, **k):
    zerar(**k); g.CATALOGO = {r: {"nome": r, "termos": ["termo"]} for r in ramos}
    with tempfile.TemporaryDirectory() as d:
        g.SAIDA = d
        if antes: g.gravar("epi.json", antes)
        if saude: g.gravar("saude.json", saude)
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida): g.rodar(ramos)
        assert not [f for f in os.listdir(d) if f.endswith(".tmp")]
        yield g.ler("epi.json"), g.ler("saude.json"), saida.getvalue()


def monta_site(saida):
    """site/build.py de verdade, numa cópia, com o epi.json do cenário e listas inventadas nos outros ramos."""
    with tempfile.TemporaryDirectory() as d:
        for p in ("site", "gerador", "saida", ".github"): shutil.copytree(os.path.join(RAIZ, p), os.path.join(d, p))
        shutil.rmtree(os.path.join(d, "saida")); listas_exemplo.criar(os.path.join(d, "saida"))
        for f in os.listdir(saida): shutil.copy(os.path.join(saida, f), os.path.join(d, "saida", f))
        for c in (["site/build.py"], [".github/scripts/verificar_site.py", "docs"]):
            r = subprocess.run([sys.executable, *c], cwd=d, capture_output=True, text=True, env={**os.environ, "RADAR_EXEMPLO": "1"}); assert r.returncode == 0, r.stdout + r.stderr
        return os.path.exists(os.path.join(d, "docs", "epi", "index.html"))


# A. página 4 fora do ar o tempo todo
with cenario(anterior(24), total=720, falha={4}) as (lista, saude, _):
    s = saude["epi"]
    print("A. páginas pedidas:", sorted(set(pncp["buscas"])), "| tentativas na p4:", pncp["buscas"].count(4), "| lista:", [l["id"] for l in lista["linhas"]], "de", lista["conferencia"]["gerado_brt"])
    print("   saude:", json.dumps({k: v for k, v in s.items() if k != "buscas"}, ensure_ascii=False))
    assert set(pncp["buscas"]) == set(range(1, 9)) and pncp["buscas"].count(4) == 40
    assert [l["id"] for l in lista["linhas"]] == ["antiga"] and lista["conferencia"]["gerado_brt"] == s["gerado_brt"] == h(24)
    assert s["busca_incompleta"] and s["rodada_descartada"] and not s["teto_paginas"] and "4" in s["motivo"] and [f["pagina"] for f in s["paginas_falhas"]] == [4] and s["vendavel"] and s["editais"] == 1
    assert monta_site(g.SAIDA); print("   site montado e verificado com a lista mantida")
# sem anterior, anterior velha ou anterior também parcial: publica a parcial, marcada
for antes in (None, anterior(80), anterior(24, busca_incompleta=True)):
    with cenario(antes, total=720, falha={4}) as (lista, saude, _):
        assert len(lista["linhas"]) == 620 and lista["conferencia"]["busca_incompleta"] and saude["epi"]["busca_incompleta"] and not saude["epi"]["rodada_descartada"]
# duas parciais: fica a que tem mais editais abertos, até 72 h (em 27/12 alimentos caiu de 1.000 para 300)
grande = lambda horas, **c: {**(a := anterior(horas, busca_incompleta=True, **c)), "linhas": [linha(f"antiga{i}") for i in range(700)] + [{**linha("vencida"), "fim_propostas": "2020-01-01T00:00"}]}
with cenario(grande(24), total=720, falha={4}) as (lista, saude, _):
    assert len(lista["linhas"]) == 700 and lista["conferencia"]["gerado_brt"] == h(24) and lista["conferencia"]["busca_incompleta"] and saude["epi"]["rodada_descartada"] and saude["epi"]["busca_incompleta"]
with cenario(grande(80), total=720, falha={4}) as (lista, saude, _): assert len(lista["linhas"]) == 620 and not saude["epi"]["rodada_descartada"]  # passou de 72 h
with cenario(grande(24), total=720) as (lista, saude, _): assert len(lista["linhas"]) == 720 and not saude["epi"]["rodada_descartada"]  # completa sempre vence
conf_ = {"vendavel": True, "busca_incompleta": True, "motivo": "x"}
assert g.decidir(grande(24), [linha(str(i)) for i in range(500)], {**conf_, "excluidos": 250})[1] == ""  # 500 + 250 filtrados > 700: o filtro não faz a rodada parecer menor
# conexões derrubadas: a página 2 volta na 8ª tentativa; a 4 esgota as 20 e vem na segunda chance, no fim do termo
with cenario(anterior(24), total=720, instavel={2: 7, 4: 20}) as (lista, saude, _):
    assert len(lista["linhas"]) == 720 and not saude["epi"]["busca_incompleta"] and not saude["epi"]["paginas_falhas"] and pncp["buscas"][-1] == 4 and pncp["buscas"].count(2) == 8
# página que responde com menos linhas do que o total promete
with cenario(anterior(24), total=720, curta={3}) as (lista, saude, _): assert saude["epi"]["busca_incompleta"] and "680 editais coletados de 720" in saude["epi"]["motivo"] and saude["epi"]["rodada_descartada"]
# completa: substitui; teto: substitui e marca
with cenario(anterior(24), total=720) as (lista, saude, _): assert len(lista["linhas"]) == 720 and not saude["epi"]["busca_incompleta"] and not saude["epi"]["teto_paginas"]
with cenario(anterior(24), total=1794) as (lista, saude, _):
    assert len(lista["linhas"]) == 1500 and saude["epi"]["teto_paginas"] and not saude["epi"]["busca_incompleta"] and saude["epi"]["buscas"]["termo"] == {"total": 1794, "coletados": 1500}
    assert set(saude) == {"epi"} and {"tempo_s", "tempo_rodada_s"} <= set(saude["epi"])  # tempos dentro do ramo, sem chave solta
with cenario(total=1500) as (_, saude, _s): assert not saude["epi"]["teto_paginas"]
# total desconhecido: vale a página final curta
with cenario(total=250, sem_total=True) as (lista, saude, _): assert len(lista["linhas"]) == 250 and not saude["epi"]["busca_incompleta"] and max(pncp["buscas"]) == 3
# busca toda fora do ar: para depois de 3 páginas seguidas, conta as outras como perdidas, mantém a anterior
with cenario(anterior(24), total=720, falha=set(range(1, 16))) as (lista, saude, _):
    assert set(pncp["buscas"]) == {1, 2, 3} and len(saude["epi"]["paginas_falhas"]) == 15 and lista["linhas"][0]["id"] == "antiga" and saude["epi"]["rodada_descartada"]
# retomada: recente e completa não refaz (e guarda o que estava anotado); recente e parcial refaz
with cenario(anterior(1), total=5, saude={"epi": {"teto_paginas": True, "tempo_rodada_s": 9}}) as (_, saude, _s): assert not pncp["buscas"] and saude["epi"]["teto_paginas"] and saude["epi"]["tempo_rodada_s"] == 9
with cenario(anterior(1, busca_incompleta=True), total=5) as (lista, _, _s): assert len(lista["linhas"]) == 5
print("   variações (parcial sem anterior, total não alcançado, teto, total desconhecido, retomada): ok")

# C. servidor inválido ou fora do ar não para a execução
os.environ.update(RADAR_URL="endereco-invalido", RADAR_ADMIN="chave-que-nao-pode-vazar")
with cenario(ramos=("epi", "limpeza"), total=5) as (lista, saude, texto):
    print("C. RADAR_URL inválida:", {r: (s["editais"], s["envio_ok"]) for r, s in saude.items()}, "| esperas:", [e for e in esperas if e in g.ESPERA_ENVIO])
    assert all(s["envio_ok"] is False and s["editais"] == 5 for s in saude.values()) and "chave-que" not in texto + json.dumps(saude)
    assert monta_site(g.SAIDA); print("   os dois ramos gerados; site montado e verificado")
os.environ["RADAR_URL"] = SERVIDOR
with cenario(total=5, envio_falha=2) as (_, saude, _s):  # reenvio leva a mesma hora de geração
    assert saude["epi"]["envio_ok"] is True and len(pncp["envios"]) == 3 and len({e["gerado"] for e in pncp["envios"]}) == 1 and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", pncp["envios"][0]["gerado"])
with cenario(anterior(24), total=720, falha={4}) as _: assert not pncp["envios"]  # rodada descartada não vai ao servidor
with cenario(anterior(1), saude={"epi": {"envio_ok": False}}) as (_, saude, _s):  # lista que não tinha chegado é reenviada na rodada seguinte, sem nova coleta
    assert saude["epi"]["envio_ok"] is True and pncp["envios"][0]["gerado"] == "2026-12-25T09:00:00.000Z" and not pncp["buscas"]
with cenario(total=720, falha={4}) as _:  # a marca chega ao banco pela coluna conferencia
    assert pncp["envios"][0]["conferencia"]["busca_incompleta"] and pncp["envios"][0]["conferencia"]["paginas_falhas"][0]["pagina"] == 4 and pncp["envios"][0]["conferencia"]["motivo"]
print("   reenvio com a mesma hora, reenvio pendente e marca no payload: ok")
del os.environ["RADAR_URL"], os.environ["RADAR_ADMIN"]

# D. o mesmo edital em dois ramos
with cenario(ramos=("epi", "limpeza"), total=1) as (_, saude, _s):
    print("D. ramos com o edital:", [r for r, s in saude.items() if s["editais"] == 1], "| consultas oficiais:", len(pncp["oficiais"]))
    assert len(pncp["oficiais"]) == 1 and all(s["editais"] == 1 for s in saude.values())

# E. trava de tempo: o relógio anda 1 s por consulta oficial; o setor da vez sai pela metade, o seguinte nem começa, os dois ficam marcados
relogio, limite = g.time.monotonic, g.LIMITE_COLETA_MIN; g.time.monotonic = lambda: float(len(pncp["oficiais"])); g.LIMITE_COLETA_MIN = 1
with cenario(anterior(24), ramos=("limpeza", "epi"), total=300) as (lista, saude, _):
    print("E. trava de tempo:", {r: s["motivo"] for r, s in saude.items()})
    assert len(pncp["oficiais"]) < 70 and all(s["busca_incompleta"] for s in saude.values())
    assert "sem conferência" in saude["limpeza"]["motivo"] and not saude["limpeza"]["vendavel"]
    assert saude["epi"]["motivo"].startswith("não coletado") and saude["epi"]["rodada_descartada"] and saude["epi"]["vendavel"] and lista["linhas"][0]["id"] == "antiga" and saude["epi"]["gerado_brt"] == h(24)
with cenario(anterior(80), ramos=("limpeza", "epi"), total=300) as (_, saude, _s): assert not saude["epi"]["vendavel"]  # lista anterior com mais de 72 h não segue à venda
with cenario(ramos=("limpeza", "epi"), total=5, saude={"epi": {"motivo": "não coletado: a rodada parou aos 320 min"}}) as (_, _s, texto): assert texto.index("epi {") < texto.index("limpeza {")  # quem ficou de fora vai primeiro
g.LIMITE_COLETA_MIN = 0  # acaba antes da busca: páginas não tentadas aparecem
with cenario(total=300) as (_, saude, _s): assert saude["epi"]["motivo"].startswith("não coletado") and not pncp["buscas"]
g._fim_coleta = 0; assert g.buscar_termo("x")[2]["falhas"][-1]["erro"] == "não tentada: tempo da rodada esgotado"
g.time.monotonic, g.LIMITE_COLETA_MIN, g._fim_coleta = relogio, limite, float("inf")

# gravação interrompida não estraga o arquivo que já existe
with tempfile.TemporaryDirectory() as d:
    g.SAIDA = d; g.gravar("x.json", {"a": 1})
    try: g.gravar("x.json", {"a": object()})
    except TypeError: pass
    assert g.ler("x.json") == {"a": 1} and os.listdir(d) == ["x.json"]
print("ok")
