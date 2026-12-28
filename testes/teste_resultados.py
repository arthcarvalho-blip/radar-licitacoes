"""Teste da coleta de resultados (gerador/resultados.py), sem rede. Uso: python testes/teste_resultados.py
Com RADAR_URL e RADAR_ADMIN no ambiente, também coleta e grava um edital real da fila (o 1º pendente, ou EDITAL=numero_controle) e mostra as linhas com CPF mascarado.
"""
import hashlib, io, json, os, sys, urllib.error
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gerador"))
import resultados as r

# campos como o PNCP devolveu em 26/12/2026
ITEM = {"numeroItem": 1, "descricao": "MESA DE TRABALHO COM GAVETAS", "unidadeMedida": "UN", "temResultado": True}
RES = {"numeroItem": 1, "sequencialResultado": 1, "niFornecedor": "11222333000181", "tipoPessoa": "PJ", "nomeRazaoSocialFornecedor": "Empresa Exemplo Ltda", "porteFornecedorNome": "EPP",
       "naturezaJuridicaNome": None, "localidadeFornecedor": None, "quantidadeHomologada": 2, "valorUnitarioHomologado": 362, "valorTotalHomologado": 724, "percentualDesconto": 0,
       "dataResultado": "2026-12-02", "situacaoCompraItemResultadoNome": "Informado", "dataCancelamento": None, "motivoCancelamento": None, "ordemClassificacaoSrp": 1}


def chave_md5(numero, l):
    """Mesma conta do servidor (rota resultados_salvar); testes/resultados_local.py confere uma contra a outra."""
    return hashlib.md5("|".join([numero, str(l["numero_item"]), l["ni_fornecedor"] or "", l["data_resultado"] or "", l["ordem_classificacao_srp"] or ""]).encode()).hexdigest()


def unitario():
    # id
    assert r.chave("04628418000107-1-000062/2026") == ("04628418000107", 2026, 62)
    assert r.chave("04628418000107-2-000062/2026") is None and r.chave("x") is None and r.chave(None) is None
    # mapeamento
    l = r.mapear(ITEM, RES)
    assert (l["numero_item"], l["descricao_item"], l["valor_unitario_homologado"], l["data_resultado"], l["ordem_classificacao_srp"], l["data_cancelamento"]) == (1, ITEM["descricao"], 362, "2026-12-02", "1", None), l
    assert r.mapear(ITEM, {**RES, "dataCancelamento": "2026-12-20T10:00:00"})["data_cancelamento"] == "2026-12-20"
    # chave: muda com fornecedor, data e ordem; não muda com o preço
    n = "83256545000190-1-000185/2026"; k = chave_md5(n, l)
    assert k == hashlib.md5(b"83256545000190-1-000185/2026|1|11222333000181|2026-12-02|1").hexdigest()
    assert k == chave_md5(n, r.mapear(ITEM, {**RES, "valorUnitarioHomologado": 1})) and k != chave_md5(n, r.mapear(ITEM, {**RES, "ordemClassificacaoSrp": 2}))
    # setores: positivos quando existem, senão as expressões de busca; palavra inteira; mais de um setor permitido
    guardado = r.CATALOGO
    r.CATALOGO = {"mobiliario": {"termos": ["mobiliário"], "positivos": ["mesa", "cadeira"], "exclusoes": ["decantador"]}, "limpeza": {"termos": ["material de limpeza"]},
                  "alimentos": {"termos": ["gêneros alimentícios"], "positivos": ["leite", "pao"]}}
    assert r.setores(ITEM["descricao"]) == ["mobiliario"] and r.setores("MESAS e pão") == ["mobiliario", "alimentos"] and r.setores("MATERIAL-DE  LIMPEZA") == ["limpeza"]
    assert r.setores("Deleite") == [] and r.setores(None) == [] and r.setores("mobiliário") == []
    r.CATALOGO = guardado
    assert r.setores("Aquisição de MATERIAL DE LIMPEZA") == ["limpeza"]
    # CPF
    assert r.mascarar("12345678909", "PF") == "********909" and r.mascarar("11222333000181", "PJ") == "11222333000181"
    assert r.mascarar("12345678909", None) == "********909" and r.mascarar("12345678909", "PJ") == "********909" and r.mascarar(None, "PF") is None
    # ritmo e falhas do PNCP
    esperas, roteiro = [], []
    def falso(req, timeout=0):
        x = roteiro.pop(0)
        if isinstance(x, int): raise urllib.error.HTTPError(req.full_url, x, "", {}, None)
        if isinstance(x, Exception): raise x
        return io.BytesIO(x)
    abrir, dormir = r.urllib.request.urlopen, r.time.sleep
    r.urllib.request.urlopen, r.time.sleep = falso, lambda s: esperas.append(round(s))
    def roda(*xs): esperas.clear(); roteiro[:] = xs; return r.pncp("/x")
    try:
        assert roda(b"") == [] and roda(404) == [] and roda(b"[1]") == [1] and esperas == [3]
        assert roda(429, b"[2]") == [2] and 60 in esperas
        assert roda(500, TimeoutError(), b"[3]") == [3] and [e for e in esperas if e > 3] == [5, 20]
        for xs in ((500, 502, 503), (400,)):
            try: roda(*xs); raise SystemExit("devia falhar")
            except r.Falhou: pass
        # páginas: 50 itens pedem a próxima; repetição encerra
        pag = lambda a, b: json.dumps([{"numeroItem": i} for i in range(a, b)]).encode()
        roteiro[:] = [pag(1, 51), pag(51, 54)]; assert len(r.itens_da_compra("/c")) == 53 and not roteiro
        roteiro[:] = [pag(1, 51), pag(1, 51)]; assert len(r.itens_da_compra("/c")) == 50 and not roteiro
        r.chamadas = r.MAX_CHAMADAS; assert roda(b"[]") == []  # passou do teto no meio de um edital: termina o edital
        r.chamadas = 3 * r.MAX_CHAMADAS
        try: roda(b"[]"); raise SystemExit("devia falhar")
        except r.Falhou: pass
    finally:
        r.urllib.request.urlopen, r.time.sleep = abrir, dormir; r.chamadas, r.MAX_CHAMADAS = 0, 800
    # PNCP fora do ar: 3 editais seguidos sem resposta encerram a rodada; um que responde zera a conta
    salvos, guardado = [], (r.servidor, r.coletar, r.salvar, r.diario_rodando)
    def coletar(ed):
        if ed["cai"]: raise r.Falhou("URLError")
        return "sem_resultado", []
    r.coletar, r.diario_rodando, r.salvar = coletar, lambda: False, lambda n, s, l: salvos.append(s) or {"novas": 0}
    r.servidor = lambda *a, **k: [{"numero_controle": str(i), "cai": c == "x"} for i, c in enumerate("xx.xxx..")]
    try:
        assert r.main() == 0 and salvos == ["erro", "erro", "sem_resultado", "erro", "erro", "erro"], salvos
        salvos.clear(); r.MAX_CHAMADAS = 5
        def gasta(ed): r.chamadas += 4; return "sem_resultado", []
        r.coletar = gasta; assert r.main() == 0 and len(salvos) == 2, salvos  # 4, 8: o teto para antes do terceiro
    finally: r.servidor, r.coletar, r.salvar, r.diario_rodando = guardado; r.chamadas, r.MAX_CHAMADAS = 0, 800
    print("unitário: ok")


def integracao():
    alvo = os.environ.get("EDITAL")
    if not alvo:
        fila = r.servidor("resultados_pendentes", extra="&limite=1")
        if not fila: print("integração: fila vazia, nada a coletar"); return
        alvo = fila[0]["numero_controle"]
    status, linhas = r.coletar({"numero_controle": alvo})
    print(f"integração: {alvo}: {status}, {len(linhas)} linha(s), {r.chamadas} chamada(s) ao PNCP; servidor: {r.salvar(alvo, status, linhas)}")
    for l in linhas[:20]: print("  ", l["numero_item"], (l["descricao_item"] or "")[:50], l["valor_unitario_homologado"], mascarar_linha(l), l["data_resultado"], l["setores"])


def mascarar_linha(l): return r.mascarar(l["ni_fornecedor"], l["tipo_pessoa"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    unitario()
    if os.environ.get("RADAR_URL") and os.environ.get("RADAR_ADMIN"): integracao()
