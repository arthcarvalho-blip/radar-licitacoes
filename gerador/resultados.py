"""Coleta itens, vencedores e preços homologados dos editais encerrados (fonte: PNCP, dados abertos). Sem IA.
Pede a fila ao servidor (resultados_pendentes), consulta um edital por vez e devolve as linhas (resultados_salvar).
Repetir a coleta do mesmo edital não duplica: a chave de cada linha é calculada no servidor.
Uso: RADAR_URL=... RADAR_ADMIN=... python gerador/resultados.py
Ajustes por ambiente: LIMITE (editais, 50), MAX_CHAMADAS (pedidos ao PNCP, 800), PAUSA (segundos entre pedidos, 3), FILA (backfill = histórico; vazio = dia a dia).
O log do Actions é público: só contagens e o número do edital, nunca nome ou documento de fornecedor.
"""
import collections, json, os, re, sys, time, urllib.error, urllib.request
from classificacao import norm, padrao

BASE = "https://pncp.gov.br/api/pncp"
UA = {"User-Agent": "radar-licitacoes/1.0 (dados abertos PNCP)", "Accept": "application/json"}
LIMITE = int(os.environ.get("LIMITE") or 50)
MAX_CHAMADAS = int(os.environ.get("MAX_CHAMADAS") or 800)
PAUSA = float(os.environ.get("PAUSA") or 3)
FILA = os.environ.get("FILA") or ""
FREIO_429, MAX_429 = 60, 10  # segundos parados a cada 429; recusas seguidas da mesma chamada até desistir do edital
ESPERAS = (5, 20, 60)  # depois de cada tentativa que falhou por 5xx ou rede (a última não espera)
MAX_SEGUIDAS = 3  # editais seguidos sem resposta do PNCP até encerrar a rodada: é queda, e o resto da fila não gasta tentativa
TAM_PAGINA = 500  # sem tamanhoPagina o PNCP devolve só 10 itens (visto em 26/12/2026)
CONFERIR_DIARIO = 120  # segundos entre uma olhada e outra no radar-diario
CATALOGO = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalogo.json"), encoding="utf-8"))


class Parar(Exception):
    """Fim da rodada no meio de um edital: ele fica na fila como estava, sem gastar tentativa."""


class Falhou(Exception):
    """O PNCP não respondeu a uma chamada depois de todas as tentativas."""


chamadas, recusas_429, _ultima, _olhou = 0, 0, 0.0, 0.0


def chave(ncp):
    """'00394460000141-1-000123/2026' -> ('00394460000141', 2026, 123); fora do padrão, None."""
    m = re.match(r"^(\d{14})-1-(\d+)/(\d{4})$", ncp or "")
    return (m.group(1), int(m.group(3)), int(m.group(2))) if m else None


def setores(descricao):
    """Setores do item: `positivos` do catálogo (as `exclusoes` só valem quando nenhum positivo casa); sem eles, as expressões de busca."""
    texto = norm(descricao)
    return [s for s, c in CATALOGO.items() if padrao(tuple(c.get("positivos") or c.get("busca") or c["termos"])).search(texto)]


def mapear(item, r):
    """Um resultado do PNCP -> uma linha de radar.resultados. Em registro de preços há vários por item, e todos entram."""
    data = lambda k: (r.get(k) or "")[:10] or None
    texto = lambda v: None if v is None or v == "" else str(v)
    return {"numero_item": item["numeroItem"], "descricao_item": item.get("descricao"), "unidade_medida": (item.get("unidadeMedida") or "").strip() or None,
            "quantidade_homologada": r.get("quantidadeHomologada"), "valor_unitario_homologado": r.get("valorUnitarioHomologado"),
            "valor_total_homologado": r.get("valorTotalHomologado"), "percentual_desconto": r.get("percentualDesconto"),
            "ni_fornecedor": texto(r.get("niFornecedor")), "tipo_pessoa": texto(r.get("tipoPessoa")), "nome_fornecedor": r.get("nomeRazaoSocialFornecedor"),
            "porte_fornecedor": r.get("porteFornecedorNome"), "natureza_juridica": r.get("naturezaJuridicaNome"), "localidade_fornecedor": texto(r.get("localidadeFornecedor")),
            "data_resultado": data("dataResultado"), "situacao": r.get("situacaoCompraItemResultadoNome"), "data_cancelamento": data("dataCancelamento"),
            "motivo_cancelamento": r.get("motivoCancelamento"), "ordem_classificacao_srp": texto(r.get("ordemClassificacaoSrp")), "setores": setores(item.get("descricao"))}


def mascarar(ni, tipo_pessoa):
    """CPF só com os 3 últimos dígitos; CNPJ inteiro (é dado público de empresa)."""
    if not ni: return ni
    return ni if tipo_pessoa == "PJ" and len(re.sub(r"\D", "", ni)) != 11 else "********" + ni[-3:]


def diario_rodando():
    """O radar-diario usa o mesmo PNCP, que recusa pedidos simultâneos (429), e tem prioridade. Só dá para saber dentro do Actions."""
    repo, token = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and token): return False
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/workflows/diario.yml/runs?per_page=10",
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r: return any(x["status"] != "completed" for x in json.load(r)["workflow_runs"])
    except Exception as e:
        print(f"::warning::não deu para saber se o radar-diario está rodando ({type(e).__name__}); a coleta segue", flush=True)
        return False


def pncp(caminho):
    """GET com ritmo. Devolve lista; 204, corpo vazio e 404 = []."""
    global chamadas, recusas_429, _ultima, _olhou
    falhas = recusas = 0
    while True:
        if chamadas >= 3 * MAX_CHAMADAS: raise Falhou(f"edital grande demais: passou de {3 * MAX_CHAMADAS} chamadas na rodada")
        if time.monotonic() - _olhou > CONFERIR_DIARIO:
            if diario_rodando(): raise Parar("o radar-diario começou")
            _olhou = time.monotonic()
        time.sleep(max(0.0, _ultima + PAUSA - time.monotonic()))
        chamadas += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + caminho, headers=UA), timeout=40) as r:
                corpo = r.read()
            dado = json.loads(corpo) if corpo.strip() else []
            if not isinstance(dado, list): raise ValueError("resposta não é lista")
            return dado
        except urllib.error.HTTPError as e:
            if e.code == 404: return []
            if e.code == 429:
                recusas += 1; recusas_429 += 1
                if recusas >= MAX_429: raise Falhou("HTTP 429")
                time.sleep(FREIO_429); continue
            if e.code < 500: raise Falhou(f"HTTP {e.code}")
            erro = f"HTTP {e.code}"
        except Exception as e:  # rede, tempo esgotado ou resposta cortada
            erro = type(e).__name__
        finally:
            _ultima = time.monotonic()
        falhas += 1
        if falhas >= len(ESPERAS): raise Falhou(erro)
        time.sleep(ESPERAS[falhas - 1])


def itens_da_compra(raiz):
    itens, pag = {}, 1
    while True:
        lote = pncp(f"{raiz}/itens?pagina={pag}&tamanhoPagina={TAM_PAGINA}")
        novos = [i for i in lote if i.get("numeroItem") is not None and i["numeroItem"] not in itens]
        itens.update((i["numeroItem"], i) for i in novos)
        # página cheia tem 500; múltiplo de 50 pode ser um teto menor do servidor, então vale pedir a próxima
        if not novos or len(lote) % 50: return list(itens.values())
        pag += 1


def coletar(ed):
    """(status, linhas) de um edital da fila."""
    k = chave(ed["numero_controle"])
    if not k: return "erro", []
    raiz = f"/v1/orgaos/{k[0]}/compras/{k[1]}/{k[2]}"
    itens = itens_da_compra(raiz)
    if not itens: return "sem_itens", []
    linhas = []
    for item in itens:
        if item.get("temResultado") is False: continue  # o próprio PNCP diz que não há: a chamada voltaria 204
        linhas += [mapear(item, r) for r in pncp(f"{raiz}/itens/{item['numeroItem']}/resultados")]
    return ("coletado" if linhas else "sem_resultado"), linhas


def servidor(acao, corpo=None, extra=""):
    req = urllib.request.Request(f"{os.environ['RADAR_URL']}?acao={acao}{extra}", data=None if corpo is None else json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json", "x-radar-admin": os.environ["RADAR_ADMIN"]})
    for t in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 or t == 2: raise
        except Exception:
            if t == 2: raise
        time.sleep(5 * 4 ** t)


def salvar(numero, status, linhas):
    return servidor("resultados_salvar", {"numero_controle": numero, "status": status, "linhas": linhas})


def main():
    global _olhou
    if diario_rodando():
        print("::notice::o radar-diario está rodando; a coleta de resultados fica para o próximo horário"); return 0
    _olhou = t0 = time.monotonic()
    fila = servidor("resultados_pendentes", extra=f"&limite={LIMITE}" + (f"&fila={FILA}" if FILA else ""))
    por_setor, por_uf = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    contagem, linhas_total, nao_salvos, feitos, seguidas = collections.Counter(), 0, 0, 0, 0
    print(f"{len(fila)} edital(is) na fila desta rodada", flush=True)
    for ed in fila:
        numero, antes = ed["numero_controle"], chamadas
        # o teto vale entre editais: parar no meio perderia as chamadas já feitas, e um edital maior que o teto travaria a fila para sempre
        if chamadas >= MAX_CHAMADAS: print(f"parou: limite de {MAX_CHAMADAS} chamadas", flush=True); break
        try:
            status, linhas = coletar(ed); seguidas = 0
        except Parar as e:
            print(f"parou: {e}", flush=True); break
        except Falhou as e:
            status, linhas = "erro", []; seguidas += 1; print(f"  {numero}: PNCP não respondeu ({e})", flush=True)
        try:
            try:
                r = salvar(numero, status, linhas)
            except urllib.error.HTTPError as e:
                if e.code != 422: raise
                print(f"  {numero}: o servidor recusou as linhas", flush=True)  # valor que não cabe no campo: vira erro e tenta outro dia
                status, linhas = "erro", []; r = salvar(numero, status, linhas)
        except Exception as e:
            nao_salvos += 1; feitos += 1; print(f"  {numero}: não foi salvo ({type(e).__name__}{f' {e.code}' if isinstance(e, urllib.error.HTTPError) else ''})", flush=True)
            continue
        feitos += 1; contagem[status] += 1; por_setor[ed.get("setor")][status] += 1; por_uf[ed.get("uf")][status] += 1; linhas_total += len(linhas)
        print(f"  {numero}: {status}, {len(linhas)} linha(s), {r['novas']} nova(s), {chamadas - antes} chamada(s)", flush=True)
        if seguidas >= MAX_SEGUIDAS:
            print(f"::warning::PNCP fora do ar: {seguidas} editais seguidos sem resposta; o resto da fila fica para o próximo horário", flush=True); break
    print(f"fim: {dict(contagem)}, {linhas_total} linha(s), {chamadas} chamada(s) ao PNCP, {len(fila) - feitos} edital(is) desta rodada ficaram na fila", flush=True)
    print(f"tempo: {(time.monotonic() - t0) / 60:.1f} min; {chamadas / max(1, feitos):.1f} chamada(s) por edital; {recusas_429} recusa(s) 429", flush=True)
    for nome, d in (("setor", por_setor), ("UF", por_uf)): print(f"por {nome}: " + "; ".join(f"{k}: {dict(v)}" for k, v in sorted(d.items(), key=lambda x: str(x[0]))), flush=True)
    return 1 if nao_salvos else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
