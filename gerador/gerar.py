"""Gera o relatório diário de editais abertos por ramo (fonte: PNCP, dados abertos oficiais).
Cada linha é conferida com o registro oficial da compra (API de consulta do PNCP) antes de entrar.
Uso: python gerador/gerar.py [ramo ...]  -> saida/<ramo>.json  (+ envia ao servidor se RADAR_URL e RADAR_ADMIN existirem)
"""
import concurrent.futures, datetime as dt, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request

CATALOGO = json.load(open(os.path.join(os.path.dirname(__file__), "catalogo.json"), encoding="utf-8"))
UA = {"User-Agent": "radar-licitacoes/1.0 (dados abertos PNCP)", "Accept": "application/json"}
SAIDA = os.path.join(os.path.dirname(__file__), "..", "saida")
# Medido em 13/12: a consulta do PNCP aceita ~12 pedidos em rajada e depois responde 429; 1 pedido a cada 2 s passou sem recusa.
PAUSA = float(os.environ.get("PNCP_PAUSA", "2"))
FREIO_429 = 45  # segundos que TODAS as threads esperam depois de um 429
_trava, _proximo = threading.Lock(), 0.0


def vez():
    """Fila única: as threads só absorvem a lentidão do PNCP; o ritmo dos pedidos é um só."""
    global _proximo
    with _trava:
        agora = time.monotonic(); espera = max(0.0, _proximo - agora); _proximo = agora + espera + PAUSA
    time.sleep(espera)


def frear():
    global _proximo
    with _trava: _proximo = max(_proximo, time.monotonic() + FREIO_429)


def get(url, tentativas=4, fila=False):
    erro = None
    for t in range(tentativas):  # limite de tentativas com espera crescente
        if fila: vez()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 422): raise
            erro = e
            if fila and e.code == 429: frear(); continue
        except Exception as e:
            erro = e
        time.sleep(5 * 2 ** t)
    raise erro


def busca(termo, pag):
    q = urllib.parse.urlencode({"q": f'"{termo}"', "tipos_documento": "edital", "ordenacao": "-data", "pagina": pag,
                                "tam_pagina": 100, "status": "recebendo_proposta"})
    # a busca do PNCP fecha conexões ("Remote end closed connection", 7 vezes em 30/11); 6 tentativas = até ~5 min de espera
    return get("https://pncp.gov.br/api/search/?" + q, tentativas=6)


def chave(ncp):
    """'00394460000141-1-000123/2026' -> ('00394460000141', '2026', 123)"""
    m = re.match(r"^(\d{14})-\d+-(\d+)/(\d{4})$", ncp or "")
    return (m.group(1), m.group(3), int(m.group(2))) if m else None


def oficial(ncp):
    k = chave(ncp)
    if not k: return None
    return get(f"https://pncp.gov.br/api/consulta/v1/orgaos/{k[0]}/compras/{k[1]}/{k[2]}", tentativas=8, fila=True)


def montar(item, det):
    """Linha final: campos do registro oficial; a busca só serve para achar o edital."""
    uo = det.get("unidadeOrgao") or {}
    ncp = det.get("numeroControlePNCP") or item.get("numero_controle_pncp")
    k = chave(ncp)
    return {"id": ncp, "orgao": (det.get("orgaoEntidade") or {}).get("razaoSocial") or item.get("orgao_nome"),
            "uf": uo.get("ufSigla") or item.get("uf"), "municipio": uo.get("municipioNome") or item.get("municipio_nome"),
            "modalidade": det.get("modalidadeNome") or item.get("modalidade_licitacao_nome"),
            "valor_estimado": float(det.get("valorTotalEstimado") or 0),
            "abertura_propostas": (det.get("dataAberturaProposta") or "")[:16],
            "fim_propostas": (det.get("dataEncerramentoProposta") or "")[:16],
            "objeto": re.sub(r"\s+", " ", det.get("objetoCompra") or item.get("description") or "")[:600],
            "link": f"https://pncp.gov.br/app/editais/{k[0]}/{k[1]}/{k[2]}" if k else "",
            "link_sistema_origem": det.get("linkSistemaOrigem") or ""}


def conferir(rows, agora):
    """Critérios objetivos. Retorna (linhas aprovadas, problemas). Linha reprovada não vai ao cliente."""
    ok, prob, vistos = [], [], set()
    for r in rows:
        falta = [c for c in ("id", "orgao", "uf", "objeto", "link", "fim_propostas") if not r.get(c)]
        if falta: prob.append(f"{r.get('id')}: sem {','.join(falta)}"); continue
        if r["id"] in vistos: prob.append(f"{r['id']}: duplicado"); continue
        if r["fim_propostas"] < agora: prob.append(f"{r['id']}: prazo já encerrado ({r['fim_propostas']})"); continue
        if len(r["uf"]) != 2: prob.append(f"{r['id']}: UF inválida"); continue
        vistos.add(r["id"]); ok.append(r)
    return ok, prob


BRT = dt.timezone(dt.timedelta(hours=-3))
agora_brt = lambda: dt.datetime.now(BRT).strftime("%Y-%m-%dT%H:%M")


def recente(conf, horas=12):
    """Pela hora gravada no relatório, não pelo mtime: no Actions o checkout põe mtime = agora em todo arquivo."""
    g = conf.get("gerado_brt")
    if not (conf.get("vendavel") and g): return False
    return dt.datetime.now(BRT) - dt.datetime.fromisoformat(g).replace(tzinfo=BRT) < dt.timedelta(hours=horas)


def manter_bom(antes, horas=72):
    """Rodada reprovada não apaga o último relatório bom: ele continua (sem os prazos vencidos, com a hora original) por até 72 h."""
    if not antes or not recente(antes["conferencia"], horas): return None
    linhas, _ = conferir(antes["linhas"], agora_brt())
    return {**antes, "linhas": linhas, "conferencia": {**antes["conferencia"], "aprovados": len(linhas), "mantido_de_rodada_anterior": True}} if linhas else None


def gravar(nome, dado):
    json.dump(dado, open(os.path.join(SAIDA, nome), "w", encoding="utf-8"), ensure_ascii=False)


def gerar(ramo):
    cfg = CATALOGO[ramo]; t0 = time.time(); achados, log, chamadas, falhas_det = {}, [], 0, 0
    for termo in cfg["termos"]:
        for pag in range(1, 6):
            try:
                j = busca(termo, pag); chamadas += 1
            except Exception as e:
                log.append(f"ERRO busca {termo} p{pag}: {str(e)[:80]}"); break
            its = j.get("items", [])
            for i in its: achados.setdefault(i.get("numero_controle_pncp"), i)
            time.sleep(max(PAUSA, 5))  # ritmo mais lento só na busca
            if len(its) < 100: break
    rows, divergencias = [], 0

    def um(par):  # PNCP lento (~19 s/consulta em 06/12): consultas em paralelo, no ritmo da fila única
        ncp, item = par
        try:
            det = oficial(ncp)
        except Exception as e:
            return item, None, f"sem registro oficial {ncp}: {str(e)[:60]}"
        return item, det, None
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("PNCP_THREADS", "4"))) as ex:
        resultados = list(ex.map(um, achados.items()))  # map mantém a ordem
    for item, det, erro in resultados:
        chamadas += 1
        if erro: falhas_det += 1; log.append(erro); continue
        if not det: falhas_det += 1; continue
        r = montar(item, det)
        if item.get("uf") and r["uf"] != item.get("uf"): divergencias += 1  # busca x registro oficial
        rows.append(r)
    agora = agora_brt()
    rows, prob = conferir(rows, agora)
    rows.sort(key=lambda r: (r["fim_propostas"], -r["valor_estimado"]))
    taxa_falha = falhas_det / max(1, len(achados))
    conf = {"achados_na_busca": len(achados), "aprovados": len(rows), "reprovados": len(prob), "sem_registro_oficial": falhas_det,
            "divergencias_uf_busca_x_oficial": divergencias, "chamadas": chamadas, "tempo_s": round(time.time() - t0),
            # queda do PNCP numa página da busca deixa a lista parcial, mas cada linha já foi conferida no registro oficial: publica e marca
            "vendavel": bool(rows) and taxa_falha <= 0.2, "busca_incompleta": any(l.startswith("ERRO") for l in log),
            "problemas": prob[:50], "log": log[:50], "gerado_brt": agora}
    os.makedirs(SAIDA, exist_ok=True)
    gravar(f"{ramo}.json", {"ramo": ramo, "linhas": rows, "conferencia": conf})
    return rows, conf


def enviar(ramo, rows, conf):
    url, chave_adm = os.environ.get("RADAR_URL"), os.environ.get("RADAR_ADMIN")
    if not (url and chave_adm): return "sem servidor configurado"
    corpo = json.dumps({"ramo": ramo, "linhas": rows, "chamadas": conf["chamadas"], "conferencia": conf}).encode()
    req = urllib.request.Request(url + "?acao=salvar", data=corpo, method="POST",
                                 headers={"Content-Type": "application/json", "x-radar-admin": chave_adm})
    with urllib.request.urlopen(req, timeout=60) as r: return r.read().decode()[:200]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    assert chave("00394460000141-1-000123/2026") == ("00394460000141", "2026", 123)
    ok, prob = conferir([{"id": "a", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2020-01-01T00:00"},
                         {"id": "b", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2999-01-01T00:00"},
                         {"id": "b", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2999-01-01T00:00"}], "2026-11-30T10:00")
    assert [r["id"] for r in ok] == ["b"] and len(prob) == 2
    assert not recente({"vendavel": True, "gerado_brt": "2020-01-01T00:00"}) and recente({"vendavel": True, "gerado_brt": agora_brt()})
    for ramo in (sys.argv[1:] or list(CATALOGO)):
        feito = os.path.join(SAIDA, f"{ramo}.json")  # retomada: ramo já gerado há pouco não é refeito
        antes = json.load(open(feito, encoding="utf-8")) if os.path.exists(feito) else None
        if not os.environ.get("FORCAR") and antes and recente(antes["conferencia"], float(os.environ.get("RETOMADA_H") or 12)):
            print(ramo, "já gerado, pulando", flush=True); continue
        rows, conf = gerar(ramo)
        print(ramo, {k: conf[k] for k in ("achados_na_busca", "aprovados", "sem_registro_oficial", "chamadas", "tempo_s", "vendavel")}, flush=True)
        velho = None if conf["vendavel"] else manter_bom(antes)
        if velho: gravar(f"{ramo}.json", velho); print("  reprovado; mantido o relatório de", velho["conferencia"]["gerado_brt"], flush=True)
        if conf["vendavel"] or os.environ.get("ENVIAR_MESMO_FALHO"): print("  servidor:", enviar(ramo, rows, conf), flush=True)
    saude = {}
    for ramo in CATALOGO:
        p = os.path.join(SAIDA, f"{ramo}.json")
        c = json.load(open(p, encoding="utf-8"))["conferencia"] if os.path.exists(p) else {}
        saude[ramo] = {"gerado_brt": c.get("gerado_brt"), "vendavel": bool(c.get("vendavel")), "editais": c.get("aprovados", 0)}
    gravar("saude.json", saude)
