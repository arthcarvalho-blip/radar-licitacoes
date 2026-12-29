"""Ficha do edital: baixa os arquivos do PNCP, separa o texto página a página e pede à IA só o que está escrito, sempre com o trecho e a página.
O que a IA devolve só vale se o trecho citado estiver mesmo naquela página; o resto vira "não encontrado". A IA nunca faz conta.
Pede a fila ao servidor (fichas_pendentes) e devolve a ficha (fichas_salvar). Edital com os mesmos arquivos da última leitura não gasta IA.
Uso: RADAR_URL=... RADAR_ADMIN=... ANTHROPIC_API_KEY=... python gerador/fichas.py
     python gerador/fichas.py --textos ARQUIVO     (só baixa e separa o texto dos editais de saida/alimentos.json; sem IA e sem servidor)
     python gerador/fichas.py --ler TEXTOS SAIDA   (só IA, sobre um arquivo de --textos)
Ajustes por ambiente: LIMITE (editais, 40), GASTO_MAX_USD (por rodada, 1), MODELO, e MAX_CHAMADAS e PAUSA como em resultados.py.
"""
import collections, datetime as dt, gzip, hashlib, io, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
import resultados as R
from classificacao import norm

LIMITE = int(os.environ.get("LIMITE") or 40)
GASTO_MAX = float(os.environ.get("GASTO_MAX_USD") or 1)
MAX_ARQUIVO, MAX_ARQUIVOS, MAX_PAGINAS = 60_000_000, 12, 700
PAGINA_LEGIVEL = 80  # letras; página com menos que isso é imagem, capa ou folha em branco


# ---------- arquivos do PNCP ----------
def baixar(url):
    """GET de arquivo no mesmo ritmo das outras chamadas ao PNCP."""
    if not re.match(r"https://(www\.)?pncp\.gov\.br/", url or ""): raise R.Falhou("endereço fora do PNCP")
    for espera in (*R.ESPERAS[:2], None):
        time.sleep(max(0.0, R._ultima + R.PAUSA - time.monotonic())); R.chamadas += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": R.UA["User-Agent"]}), timeout=90) as r:
                dado = r.read(MAX_ARQUIVO + 1)
            if len(dado) > MAX_ARQUIVO: raise R.Falhou("arquivo grande demais")
            return dado
        except urllib.error.HTTPError as e:
            erro = f"HTTP {e.code}"
            if e.code == 429: R.recusas_429 += 1; time.sleep(R.FREIO_429)
            elif e.code < 500: raise R.Falhou(erro)
        except OSError as e: erro = type(e).__name__
        finally: R._ultima = time.monotonic()
        if espera is not None: time.sleep(espera)
    raise R.Falhou(erro)


def abrir(nome, dado, nivel=0):
    """Um arquivo baixado -> [(nome, tipo, bytes)], abrindo zip (também zip dentro de zip)."""
    if b"%PDF" in dado[:1024]: return [(nome, "pdf", dado)]
    if dado[:2] == b"PK":
        try: z = zipfile.ZipFile(io.BytesIO(dado)); nomes = z.namelist()
        except zipfile.BadZipFile: return [(nome, "ilegivel", b"")]
        if "word/document.xml" in nomes: return [(nome, "docx", dado)]
        if "[Content_Types].xml" in nomes: return [(nome, "planilha", b"")]
        if nivel > 1: return [(nome, "ilegivel", b"")]
        saida = []
        for i in z.infolist()[:60]:
            if i.is_dir() or i.file_size > MAX_ARQUIVO or not re.search(r"\.(pdf|docx|zip)$", i.filename, re.I): continue
            try: saida += abrir(os.path.basename(i.filename), z.read(i), nivel + 1)
            except Exception: saida.append((os.path.basename(i.filename), "ilegivel", b""))
        return saida
    return [(nome, {b"Rar!": "rar", b"\xd0\xcf\x11\xe0": "doc", b"7z\xbc\xaf": "7z"}.get(dado[:4], "outro"), b"")]


def paginas(tipo, dado):
    """Texto de cada página. Word não tem página fixa: vem como uma só."""
    if tipo == "docx":
        import xml.etree.ElementTree as ET
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        with zipfile.ZipFile(io.BytesIO(dado)) as z: raiz = ET.fromstring(z.read("word/document.xml"))
        return ["\n".join("".join(t.text or "" for t in p.iter(w + "t")) for p in raiz.iter(w + "p"))]
    with tempfile.TemporaryDirectory() as pasta:
        arq = os.path.join(pasta, "a.pdf"); open(arq, "wb").write(dado)
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", arq, "-"], capture_output=True, timeout=120)
    return [re.sub(r"[ \t]{3,}", "  ", re.sub(r"\n\s*\n+", "\n", p)).strip() for p in r.stdout.decode("utf-8", "replace").split("\f")[:-1]]


def ler_arquivos(numero, hash_anterior=None):
    """(hash da lista de arquivos, documentos). documentos = None quando nada mudou desde a última leitura."""
    c, ano, seq = R.chave(numero)
    lista = [a for a in R.pncp(f"/v1/orgaos/{c}/compras/{ano}/{seq}/arquivos") if a.get("statusAtivo") is not False]
    h = hashlib.sha256(json.dumps(sorted([a.get("sequencialDocumento"), a.get("titulo"), a.get("dataPublicacaoPncp")] for a in lista)).encode()).hexdigest()[:32]
    if h == hash_anterior: return h, None
    docs = []
    # o edital primeiro; depois termo de referência e anexos
    ordem = lambda a: (a.get("tipoDocumentoNome") != "Edital", a.get("sequencialDocumento") or 0)
    for a in sorted(lista, key=ordem)[:MAX_ARQUIVOS]:
        for nome, tipo, dado in abrir(a.get("titulo") or "arquivo", baixar(a.get("url") or a.get("uri"))):
            try: pags = paginas(tipo, dado) if dado else []
            except Exception as e: tipo, pags = "ilegivel", []; print(f"    {type(e).__name__} ao abrir um arquivo", flush=True)
            docs.append({"nome": nome[:120], "tipo": tipo, "url": a.get("url"), "origem": a.get("tipoDocumentoNome"), "paginas": pags})
    vistos, unicos = set(), []
    for d in docs:  # o mesmo arquivo costuma vir solto e dentro do zip
        k = hashlib.sha256("\f".join(d["paginas"]).encode()).hexdigest() if d["paginas"] else d["nome"]
        if k not in vistos: vistos.add(k); unicos.append(d)
    return h, unicos


def cobertura(docs):
    """legivel, digitalizado (PDF que é só imagem), parcial (parte imagem) ou sem_arquivo."""
    pags = [p for d in docs for p in d["paginas"]]
    if not pags: return "sem_arquivo"
    lidas = sum(len(re.sub(r"\W", "", p)) >= PAGINA_LEGIVEL for p in pags)
    return "legivel" if lidas >= .7 * len(pags) else "parcial" if lidas >= 3 else "digitalizado"


def textos(saida):
    import itens as I
    I.LIMITE = LIMITE; R._olhou = time.monotonic(); tudo = {}
    for ed in I.fila_local():
        n = ed["numero_controle"]
        try: h, docs = ler_arquivos(n)
        except R.Parar as e: print(f"parou: {e}"); break
        except R.Falhou as e: print(f"  {n}: {e}", flush=True); tudo[n] = {"erro": str(e)}; continue
        tudo[n] = {"hash": h, "docs": docs, "cobertura": cobertura(docs)}
        print(f"  {n}: {tudo[n]['cobertura']} {[(d['tipo'], len(d['paginas']), sum(map(len, d['paginas']))) for d in docs]}", flush=True)
    with gzip.open(saida, "wt", encoding="utf-8") as f: json.dump(tudo, f, ensure_ascii=False)
    print(dict(collections.Counter(x.get("cobertura", "erro") for x in tudo.values())))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--textos"]: sys.exit(textos(sys.argv[2]))
