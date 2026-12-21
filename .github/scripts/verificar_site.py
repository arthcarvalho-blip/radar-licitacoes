#!/usr/bin/env python3
"""Robô sem IA: confere um site estático antes de ele ir ao ar.

1. Todo arquivo local citado no HTML (src, href, poster, srcset, url() do CSS) existe.
2. O manifest (.webmanifest) é JSON válido e os ícones dele existem.
3. O JavaScript de cada <script> embutido e de cada .js do site tem sintaxe válida (node --check).

Uso: python3 .github/scripts/verificar_site.py [pasta]   (sai com código 1 se achar defeito)
Só biblioteca padrão do Python; o node vem instalado no runner do GitHub.
"""
import html.parser, json, os, re, shutil, subprocess, sys, tempfile, urllib.parse

RAIZ = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
EXTERNO = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#|\{|\$)", re.I)  # http:, data:, mailto:, tel:, javascript:, âncora, modelo
ATRIBUTOS = {"src", "href", "poster", "data-src"}
TIPOS_JS = {"", "text/javascript", "module", "application/javascript"}
defeitos = []


def local(ref):
    ref = (ref or "").strip()
    return ref and not EXTERNO.match(ref)


def existe(base_dir, ref):
    caminho = urllib.parse.unquote(ref.split("#")[0].split("?")[0])
    if not caminho:
        return True
    alvo = os.path.join(RAIZ, caminho.lstrip("/")) if caminho.startswith("/") else os.path.join(base_dir, caminho)
    alvo = os.path.normpath(alvo)
    return os.path.exists(alvo) or (caminho.endswith("/") and os.path.exists(os.path.join(alvo, "index.html")))


class Leitor(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.scripts, self._script, self._tipo, self._estilo, self.css = [], [], None, "", False, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for nome, valor in attrs:
            if nome in ATRIBUTOS and valor:
                if tag == "link" and (a.get("rel") or "") in {"preconnect", "dns-prefetch", "canonical", "alternate"}:
                    continue
                if tag == "a" and nome == "href":
                    continue  # links de navegação podem apontar para rotas do servidor; confere só recursos
                self.refs.append(valor)
            if nome == "srcset" and valor:
                self.refs += [p.strip().split(" ")[0] for p in valor.split(",") if p.strip()]
            if nome == "style" and valor:
                self.css.append(valor)
        if tag == "script" and "src" not in a:
            self._script, self._tipo = [], (a.get("type") or "").strip().lower()
        if tag == "style":
            self._estilo = True

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            if self._tipo in TIPOS_JS:
                self.scripts.append(("".join(self._script), self._tipo == "module"))
            self._script = None
        if tag == "style":
            self._estilo = False

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)
        elif self._estilo:
            self.css.append(data)


def arquivos(ext):
    for d, pastas, nomes in os.walk(RAIZ):
        pastas[:] = [p for p in pastas if not p.startswith(".") and p != "node_modules"]
        for n in nomes:
            if n.endswith(ext):
                yield os.path.join(d, n)


def checar_js(codigo, modulo, origem, node):
    if not node or not codigo.strip():
        return
    with tempfile.NamedTemporaryFile("w", suffix=".mjs" if modulo else ".js", delete=False, encoding="utf-8") as t:
        t.write(codigo)
    try:
        r = subprocess.run([node, "--check", t.name], capture_output=True, text=True, timeout=60)
        if r.returncode:
            erro = next((l for l in r.stderr.splitlines() if "Error" in l), r.stderr.strip()[:200])
            defeitos.append(f"{origem}: JavaScript com erro de sintaxe: {erro}")
    finally:
        os.unlink(t.name)


def main():
    node = shutil.which("node")
    paginas = list(arquivos(".html"))
    for pag in paginas:
        rel = os.path.relpath(pag, RAIZ)
        leitor = Leitor()
        leitor.feed(open(pag, encoding="utf-8", errors="replace").read())
        refs = leitor.refs + [m for c in leitor.css for m in re.findall(r"url\(\s*['\"]?([^'\")]+)", c)]
        for ref in sorted(set(r for r in refs if local(r))):
            if not existe(os.path.dirname(pag), ref):
                defeitos.append(f"{rel}: arquivo citado não existe: {ref}")
        for i, (codigo, modulo) in enumerate(leitor.scripts, 1):
            checar_js(codigo, modulo, f"{rel} (script embutido {i})", node)
    for js in arquivos(".js"):
        if js.endswith(".min.js"):
            continue
        codigo = open(js, encoding="utf-8", errors="replace").read()
        checar_js(codigo, "import " in codigo or "export " in codigo, os.path.relpath(js, RAIZ), node)
    for man in list(arquivos(".webmanifest")) + [p for p in arquivos("manifest.json")]:
        rel = os.path.relpath(man, RAIZ)
        try:
            dados = json.load(open(man, encoding="utf-8"))
        except ValueError as e:
            defeitos.append(f"{rel}: manifest não é JSON válido: {e}")
            continue
        for ic in dados.get("icons", []):
            if local(ic.get("src")) and not existe(os.path.dirname(man), ic["src"]):
                defeitos.append(f"{rel}: ícone não existe: {ic['src']}")
    print(f"Conferidas {len(paginas)} página(s){'' if node else ' (sem node: sintaxe JS não conferida)'}.")
    for d in defeitos:
        print("DEFEITO", d)
    if defeitos:
        sys.exit(1)
    print("Nenhum defeito.")


if __name__ == "__main__":
    main()
