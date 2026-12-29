"""Gera o relatório diário de editais abertos por ramo (fonte: PNCP, dados abertos oficiais).
Cada linha é conferida com o registro oficial da compra (API de consulta do PNCP) antes de entrar.
Uso: python gerador/gerar.py [ramo ...]  -> saida/<ramo>.json  (+ envia ao servidor se RADAR_URL e RADAR_ADMIN existirem)
"""
import concurrent.futures, datetime as dt, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from classificacao import classificar, vetado

CATALOGO = json.load(open(os.path.join(os.path.dirname(__file__), "catalogo.json"), encoding="utf-8"))
UA = {"User-Agent": "radar-licitacoes/1.0 (dados abertos PNCP)", "Accept": "application/json"}
SAIDA = os.path.join(os.path.dirname(__file__), "..", "saida")
# Medido em 13/12: a consulta do PNCP aceita ~12 pedidos em rajada e depois responde 429; 1 pedido a cada 2 s passou sem recusa.
PAUSA = float(os.environ.get("PNCP_PAUSA", "2"))
FREIO_429 = 45  # segundos que TODAS as threads esperam depois de um 429
TAM_PAGINA = 100
MAX_PAGINAS = max(5, int(os.environ.get("MAX_PAGINAS") or 15))  # teto de páginas da busca por termo
ESPERA_ENVIO = (2, 6, 18)  # segundos depois de cada tentativa de envio que falhou (a última não espera)
LIMITE_COLETA_MIN = float(os.environ.get("LIMITE_COLETA_MIN") or 320)  # a coleta para aqui e publica o que tem; o GitHub mata a rodada aos 350, sem publicar nada
_trava, _proximo = threading.Lock(), 0.0
_fim_coleta = float("inf")  # time.monotonic() em que a coleta para; rodar() define


class TempoEsgotado(Exception):
    """A rodada chegou a LIMITE_COLETA_MIN: nenhum pedido novo ao PNCP."""
    def __str__(self): return "tempo da rodada esgotado"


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
        if time.monotonic() >= _fim_coleta: raise TempoEsgotado
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (404, 422): raise
            erro = e
            if fila and e.code == 429: frear(); continue
        except Exception as e:
            erro = e
        # conexão derrubada na hora: a seguinte costuma passar, então a espera é curta; lentidão e erro do servidor: espera crescente
        if t < tentativas - 1: time.sleep(10 if isinstance(getattr(erro, "reason", erro), ConnectionError) else min(5 * 2 ** t, 60))
    raise erro


def busca(termo, pag, tentativas=20, limite=120):
    """Uma página da busca. Medido no GitHub em 27/12: o PNCP derruba parte das conexões em menos de 1 s e aceita a seguinte;
    por isso espera curta e fixa (5 s) e mais tentativas. Nenhuma tentativa começa depois de `limite` segundos na mesma página."""
    q = urllib.parse.urlencode({"q": f'"{termo}"', "tipos_documento": "edital", "ordenacao": "-data", "pagina": pag,
                                "tam_pagina": TAM_PAGINA, "status": "recebendo_proposta"})
    fim = time.monotonic() + limite
    for t in range(1, tentativas + 1):
        try:
            return get("https://pncp.gov.br/api/search/?" + q, tentativas=1)
        except Exception as e:
            espera = FREIO_429 if isinstance(e, urllib.error.HTTPError) and e.code == 429 else 5
            if isinstance(e, TempoEsgotado) or isinstance(e, urllib.error.HTTPError) and e.code in (404, 422): raise
            if t == tentativas or time.monotonic() + espera >= fim: raise
            time.sleep(espera)


def buscar_termo(termo):
    """Todas as páginas de um termo. Página que falha é anotada e a busca segue para a próxima.
    Devolve (itens, páginas pedidas com sucesso, resumo). `total` é o campo da resposta com o nº de editais do termo (conferido ao vivo em 26/12)."""
    itens, pedidas, total, falhas, seguidas, ultima = [], 0, None, [], 0, 0
    for pag in range(1, MAX_PAGINAS + 1):
        try:
            # depois de uma página perdida o PNCP costuma estar fora: menos insistência até voltar, para não estourar os 350 min da rodada
            j = busca(termo, pag, *((10, 60) if seguidas else ()))
        except Exception as e:
            falhas.append({"termo": termo, "pagina": pag, "erro": str(e)[:80]}); seguidas += 1
            if total is not None and pag * TAM_PAGINA >= total: break  # era a última página
            if seguidas == 3 or isinstance(e, TempoEsgotado):  # busca fora do ar ou fim do tempo: as que faltam contam como perdidas, sem mais espera
                fim = MAX_PAGINAS if total is None else min(MAX_PAGINAS, -(-total // TAM_PAGINA))
                falhas += [{"termo": termo, "pagina": p, "erro": "não tentada: " + ("tempo da rodada esgotado" if isinstance(e, TempoEsgotado) else "3 páginas seguidas falharam")} for p in range(pag + 1, fim + 1)]
                break
            continue
        seguidas = 0; pedidas += 1
        its = j.get("items") or []; itens += its; ultima = len(its)
        if type(j.get("total")) is int: total = j["total"]
        time.sleep(max(PAUSA, 5))  # ritmo mais lento só na busca
        if (pag * TAM_PAGINA >= total) if total is not None else (ultima < TAM_PAGINA): break
    if seguidas < 3:  # segunda chance, no fim do termo, para as páginas perdidas no meio
        for f in list(falhas):
            try: j = busca(termo, f["pagina"])
            except Exception: continue
            falhas.remove(f); pedidas += 1; itens += j.get("items") or []
            if type(j.get("total")) is int: total = j["total"]
            time.sleep(max(PAUSA, 5))
    unicos = len({i.get("numero_controle_pncp") for i in itens})
    teto = total > MAX_PAGINAS * TAM_PAGINA if total is not None else not seguidas and pag == MAX_PAGINAS and ultima == TAM_PAGINA
    esperado = None if total is None else min(total, MAX_PAGINAS * TAM_PAGINA)
    # edital que entra ou sai no meio da busca desloca as páginas: repetição de até 2% é normal; linha a menos que o total, não
    falta = esperado is not None and (len(itens) < esperado or unicos < esperado * 0.98)
    return itens, pedidas, {"total": total, "coletados": unicos, "teto": teto, "falta": falta, "falhas": falhas}


def chave(ncp):
    """'00394460000141-1-000123/2026' -> ('00394460000141', '2026', 123)"""
    m = re.match(r"^(\d{14})-\d+-(\d+)/(\d{4})$", ncp or "")
    return (m.group(1), m.group(3), int(m.group(2))) if m else None


_oficiais = {}  # (cnpj, ano, sequencial) -> registro oficial; vale para a execução inteira (o mesmo edital aparece em vários ramos)


def oficial(ncp):
    k = chave(ncp)
    if not k: return None
    if k not in _oficiais: _oficiais[k] = get(f"https://pncp.gov.br/api/consulta/v1/orgaos/{k[0]}/compras/{k[1]}/{k[2]}", tentativas=12, fila=True)  # falha não entra no cache
    return _oficiais[k]


def montar(item, det, cfg=None):
    """Linha final: campos do registro oficial; a busca só serve para achar o edital. Setor com `positivos` no catálogo ganha `setor_sinal`.
    A consulta oficial não traz os itens da compra: o sinal sai só do objeto."""
    uo = det.get("unidadeOrgao") or {}
    ncp = det.get("numeroControlePNCP") or item.get("numero_controle_pncp")
    k = chave(ncp)
    r = {"id": ncp, "orgao": (det.get("orgaoEntidade") or {}).get("razaoSocial") or item.get("orgao_nome"),
            "uf": uo.get("ufSigla") or item.get("uf"), "municipio": uo.get("municipioNome") or item.get("municipio_nome"),
            "modalidade": det.get("modalidadeNome") or item.get("modalidade_licitacao_nome"),
            "valor_estimado": float(det.get("valorTotalEstimado") or 0),
            "abertura_propostas": (det.get("dataAberturaProposta") or "")[:16],
            "fim_propostas": (det.get("dataEncerramentoProposta") or "")[:16],
            "objeto": re.sub(r"\s+", " ", det.get("objetoCompra") or item.get("description") or "")[:600],
            "link": f"https://pncp.gov.br/app/editais/{k[0]}/{k[1]}/{k[2]}" if k else "",
            "link_sistema_origem": det.get("linkSistemaOrigem") or ""}
    sinal = classificar(det.get("objetoCompra") or item.get("description"), cfg or {})  # texto inteiro, sem o corte de 600 letras
    return {**r, "setor_sinal": sinal} if sinal else r


def conferir(rows, agora):
    """Critérios objetivos. Retorna (linhas aprovadas, problemas). Linha reprovada não vai ao cliente. Edital de outro setor sai sem contar como problema."""
    ok, prob, vistos = [], [], set()
    for r in rows:
        if r.get("setor_sinal") == "excluido": continue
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


def sinais(linhas, conf):
    """Contagem do setor para o saude.json; total = o que fica na lista. Vazio em setor sem filtro.
    Setor com `exige_sinal`: os sem sinal saíram da lista, `sem_sinal` diz quantos e `sem_sinal_fora` avisa que não entram no total."""
    if "excluidos" not in conf: return {}
    sem = sum(l.get("setor_sinal") == "baixo" for l in linhas); fora = "sem_sinal_retirados" in conf
    return {"com_sinal": len(linhas) - sem, "sem_sinal": conf["sem_sinal_retirados"] if fora else sem, "excluidos": conf["excluidos"], "total": len(linhas), **({"sem_sinal_fora": True} if fora else {})}


def retirados(conf):
    """Quantos editais o filtro do setor tirou da lista."""
    return conf.get("excluidos", 0) + conf.get("sem_sinal_retirados", 0)


def refiltrar(antes, cfg):
    """Lista já gravada de setor com `exige_sinal`: aplica o filtro atual sem coletar de novo. Devolve (lista, mudou)."""
    if not (antes and cfg.get("exige_sinal")): return antes, False
    # objeto cortado em 600 letras: o "alto" veio do texto inteiro e vale, a não ser que haja veto
    fica = lambda l: classificar(l["objeto"], cfg) == "alto" or (l.get("setor_sinal") == "alto" and len(l["objeto"]) >= 600 and not vetado(l["objeto"], cfg))
    linhas = [{**l, "setor_sinal": "alto"} for l in antes["linhas"] if fica(l)]
    if linhas == antes["linhas"]: return antes, False
    ca = antes["conferencia"]
    return {**antes, "linhas": linhas, "conferencia": {**ca, "aprovados": len(linhas), "excluidos": ca.get("excluidos", 0),
            "sem_sinal_retirados": ca.get("sem_sinal_retirados", 0) + len(antes["linhas"]) - len(linhas)}}, True


def gravar(nome, dado):
    """Troca atômica: quem lê vê o arquivo antigo inteiro ou o novo inteiro."""
    os.makedirs(SAIDA, exist_ok=True)
    destino = os.path.join(SAIDA, nome); tmp = f"{destino}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f: json.dump(dado, f, ensure_ascii=False)
        os.replace(tmp, destino)
    finally:
        if os.path.exists(tmp): os.remove(tmp)


def ler(nome):
    p = os.path.join(SAIDA, nome)
    if not os.path.exists(p): return None
    with open(p, encoding="utf-8") as f: return json.load(f)


def gerar(ramo):
    """Coleta e confere um ramo. Não grava: quem decide se a lista nova substitui a anterior é rodar()."""
    cfg = CATALOGO[ramo]; t0 = time.time(); achados, log, chamadas, falhas_det, buscas = {}, [], 0, 0, {}
    for termo in cfg.get("busca") or cfg["termos"]:
        its, pedidas, buscas[termo] = buscar_termo(termo); chamadas += pedidas
        for i in its: achados.setdefault(i.get("numero_controle_pncp"), i)
    paginas_falhas = [f for b in buscas.values() for f in b["falhas"]]
    log += [f"ERRO busca {f['termo']} p{f['pagina']}: {f['erro']}" for f in paginas_falhas]
    motivos = [f"{len(b['falhas'])} página(s) sem resposta em \"{t}\": {', '.join(str(f['pagina']) for f in b['falhas'])}" for t, b in buscas.items() if b["falhas"]]
    motivos += [f"\"{t}\": {b['coletados']} editais coletados de {b['total']} informados pelo PNCP" for t, b in buscas.items() if b["falta"]]
    chamadas -= sum(chave(n) in _oficiais for n in achados)  # reaproveitados de outro ramo: não são pedido novo
    rows, divergencias, sem_tempo = [], 0, []

    def um(par):  # PNCP lento (~19 s/consulta em 06/12): consultas em paralelo, no ritmo da fila única
        ncp, item = par
        try:
            det = oficial(ncp)
        except Exception as e:
            if isinstance(e, TempoEsgotado): sem_tempo.append(ncp)
            return item, None, f"sem registro oficial {ncp}: {str(e)[:60]}"
        return item, det, None
    with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get("PNCP_THREADS", "4"))) as ex:
        resultados = list(ex.map(um, achados.items()))  # map mantém a ordem
    for item, det, erro in resultados:
        chamadas += 1
        if erro: falhas_det += 1; log.append(erro); continue
        if not det: falhas_det += 1; continue
        r = montar(item, det, cfg)
        if item.get("uf") and r["uf"] != item.get("uf"): divergencias += 1  # busca x registro oficial
        rows.append(r)
    if sem_tempo: motivos.append(f"rodada parou aos {LIMITE_COLETA_MIN:.0f} min: {len(sem_tempo)} de {len(achados)} editais ficaram sem conferência")
    agora = agora_brt(); excluidos = sum(r.get("setor_sinal") == "excluido" for r in rows)
    sem_sinal = sum(r.get("setor_sinal") == "baixo" for r in rows)
    if cfg.get("exige_sinal"): rows = [r for r in rows if r.get("setor_sinal") != "baixo"]
    rows, prob = conferir(rows, agora)
    rows.sort(key=lambda r: (r["fim_propostas"], -r["valor_estimado"]))
    taxa_falha = falhas_det / max(1, len(achados))
    conf = {"achados_na_busca": len(achados), "aprovados": len(rows), "reprovados": len(prob), "sem_registro_oficial": falhas_det,
            "divergencias_uf_busca_x_oficial": divergencias, "chamadas": chamadas, "tempo_s": round(time.time() - t0),
            "vendavel": bool(rows) and taxa_falha <= 0.2,
            # busca_incompleta = faltou dado (página perdida ou total não alcançado); teto_paginas = parou no MAX_PAGINAS de propósito
            "busca_incompleta": bool(motivos), "motivo": "; ".join(motivos), "paginas_falhas": paginas_falhas,
            "teto_paginas": any(b["teto"] for b in buscas.values()),
            "buscas": {t: {"total": b["total"], "coletados": b["coletados"]} for t, b in buscas.items()},
            "problemas": prob[:50], "log": log[:50], "gerado_brt": agora,
            # identidade da rodada: calculada uma vez e repetida em toda tentativa de envio (chave ramo+gerado no banco, em milissegundos)
            "gerado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")}
    if cfg.get("positivos"): conf["excluidos"] = excluidos
    if cfg.get("exige_sinal"): conf["sem_sinal_retirados"] = sem_sinal
    return rows, conf


def enviar(ramo, rows, conf):
    """Entrega ao servidor. Nunca levanta exceção. Devolve (ok, texto); ok = None quando não há servidor configurado."""
    url, chave_adm = os.environ.get("RADAR_URL"), os.environ.get("RADAR_ADMIN")
    if not (url and chave_adm): return None, "sem servidor configurado"
    erro = ""
    for t in range(3):
        try:
            corpo = json.dumps({"ramo": ramo, "gerado": conf.get("gerado"), "linhas": rows, "chamadas": conf["chamadas"], "conferencia": conf}).encode()
            req = urllib.request.Request(url + "?acao=salvar", data=corpo, method="POST",
                                         headers={"Content-Type": "application/json", "x-radar-admin": chave_adm})
            with urllib.request.urlopen(req, timeout=60) as r: return True, r.read().decode()[:200]
        except Exception as e:  # só o tipo do erro: a mensagem pode trazer a chave, e log e saude.json são públicos
            erro = type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else "")
            print(f"  envio de {ramo}: tentativa {t + 1} de 3 falhou ({erro})", flush=True)
        if t < 2: time.sleep(ESPERA_ENVIO[t])
    return False, erro


def decidir(antes, rows, conf):
    """Lista que fica valendo: (dado, motivo do descarte da rodada ou ""). Lista anterior completa segura uma rodada incompleta; anterior parcial só segura se ainda tiver mais editais."""
    novo, ca = {"linhas": rows, "conferencia": conf}, (antes or {}).get("conferencia", {})
    if not conf["vendavel"]: motivo, velho = "rodada reprovada na conferência com o registro oficial", manter_bom(antes)
    elif conf["busca_incompleta"] and not ca.get("busca_incompleta"): motivo, velho = "busca incompleta: " + conf["motivo"], manter_bom(antes)
    elif conf["busca_incompleta"]:  # duas parciais: conta os editais ainda abertos, somando os que o filtro do setor tirou
        motivo, velho = "busca incompleta e com menos editais que a lista anterior: " + conf["motivo"], manter_bom(antes)
        if velho and len(velho["linhas"]) + retirados(ca) <= len(rows) + retirados(conf): velho = None
    else: motivo, velho = "", None
    return (velho, motivo) if velho else (novo, "")


def rodar(ramos):
    global _fim_coleta
    t0, coletados = time.monotonic(), []; _fim_coleta = t0 + LIMITE_COLETA_MIN * 60
    saude = {r: s for r, s in (ler("saude.json") or {}).items() if r in CATALOGO}  # ramo não refeito agora mantém o que a última rodada anotou
    ramos = sorted(ramos, key=lambda r: "rodada parou" not in (saude.get(r, {}).get("motivo") or ""))  # quem ficou sem tempo na última rodada vai primeiro
    for ramo in ramos:
        antes, mudou = refiltrar(ler(f"{ramo}.json"), CATALOGO[ramo]); s = saude.setdefault(ramo, {})
        if mudou: gravar(f"{ramo}.json", antes); s["envio_ok"] = False  # o servidor ainda tem a lista sem o filtro: se esta continuar valendo, vai de novo com a mesma hora
        ca = (antes or {}).get("conferencia", {})
        # retomada: ramo já gerado há pouco não é refeito, a não ser que tenha saído incompleto
        if not os.environ.get("FORCAR") and recente(ca, float(os.environ.get("RETOMADA_H") or 12)) and not ca.get("busca_incompleta"):
            print(ramo, "já gerado, pulando", flush=True); valendo = antes
        elif time.monotonic() >= _fim_coleta:  # não deu tempo de começar: fica a lista anterior e o ramo sai marcado, nunca em silêncio
            motivo = f"não coletado: a rodada parou aos {LIMITE_COLETA_MIN:.0f} min"
            valendo = manter_bom(antes) or {"linhas": [], **(antes or {}), "conferencia": {**ca, "vendavel": False}}
            gravar(f"{ramo}.json", {"ramo": ramo, **valendo})
            s.update(rodada_brt=agora_brt(), tempo_s=0, busca_incompleta=True, motivo=motivo, paginas_falhas=[], teto_paginas=False, buscas={}, rodada_descartada=True)
            print(ramo, motivo, flush=True)
        else:
            rows, conf = gerar(ramo); coletados.append(ramo)
            print(ramo, {k: conf[k] for k in ("achados_na_busca", "aprovados", "sem_registro_oficial", "chamadas", "tempo_s", "vendavel", "busca_incompleta", "teto_paginas")}, sinais(rows, conf), flush=True)
            valendo, descarte = decidir(antes, rows, conf)
            gravar(f"{ramo}.json", {"ramo": ramo, **valendo})
            pendente = s.get("envio_ok") is False  # a lista anterior nunca chegou ao servidor
            s = saude[ramo] = {"rodada_brt": conf["gerado_brt"], "tempo_s": conf["tempo_s"], "busca_incompleta": conf["busca_incompleta"], "motivo": descarte or conf["motivo"],
                               "paginas_falhas": conf["paginas_falhas"], "teto_paginas": conf["teto_paginas"], "buscas": conf["buscas"],
                               "rodada_descartada": bool(descarte), "envio_ok": False if descarte and pendente else None}
            if descarte: print(f"  rodada descartada ({descarte}); mantida a lista de {valendo['conferencia']['gerado_brt']}", flush=True)
            if (not descarte) if conf["vendavel"] else os.environ.get("ENVIAR_MESMO_FALHO"):
                s["envio_ok"], texto = enviar(ramo, rows, conf); print("  servidor:", texto, flush=True)
                continue
        if s.get("envio_ok") is False and valendo["conferencia"].get("gerado"):  # a lista que está valendo ainda não chegou ao servidor
            s["envio_ok"], texto = enviar(ramo, valendo["linhas"], valendo["conferencia"]); print("  reenvio:", texto, flush=True)
    total_s = round(time.monotonic() - t0)
    # o total vai dentro de cada ramo coletado, não numa chave à parte: quem lê o saude.json conta cada chave como um ramo
    for ramo in coletados: saude[ramo]["tempo_rodada_s"] = total_s
    print(f"rodada: {total_s // 60} min, {len(coletados)} ramo(s) coletado(s)", flush=True)
    for ramo in CATALOGO:
        d = ler(f"{ramo}.json") or {}; c = d.get("conferencia", {})
        saude[ramo] = {**saude.get(ramo, {}), **sinais(d.get("linhas", []), c), "gerado_brt": c.get("gerado_brt"), "vendavel": bool(c.get("vendavel")), "editais": c.get("aprovados", 0)}
        if CATALOGO[ramo].get("termos_removidos"): saude[ramo]["termos_removidos"] = CATALOGO[ramo]["termos_removidos"]  # decisão, não falha: o vigia não avisa
        else: saude[ramo].pop("termos_removidos", None)
    gravar("saude.json", saude)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    assert chave("00394460000141-1-000123/2026") == ("00394460000141", "2026", 123)
    ok, prob = conferir([{"id": "a", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2020-01-01T00:00"},
                         {"id": "b", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2999-01-01T00:00"},
                         {"id": "b", "orgao": "x", "uf": "SP", "objeto": "o", "link": "l", "fim_propostas": "2999-01-01T00:00"}], "2026-11-30T10:00")
    assert [r["id"] for r in ok] == ["b"] and len(prob) == 2
    assert not recente({"vendavel": True, "gerado_brt": "2020-01-01T00:00"}) and recente({"vendavel": True, "gerado_brt": agora_brt()})
    rodar(sys.argv[1:] or list(CATALOGO))
