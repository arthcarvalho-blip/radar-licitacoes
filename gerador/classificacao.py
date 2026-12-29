"""Diz se um edital é mesmo do setor, pelo texto do objeto. Os termos ficam em catalogo.json (`positivos` e `exclusoes`).
Opcionais: `vetos` tiram o edital mesmo com termo do setor ("leiloeiro"); `neutros` são expressões ignoradas ao procurar os positivos ("bens móveis" não é mobília).
Setor sem `positivos` não é filtrado. Teste: python testes/teste_classificacao.py"""
import functools, re, unicodedata


def norm(texto):
    """Minúsculas, sem acento, hífen vira espaço, espaços colapsados."""
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[-‐-―]", " ", t)).strip()


@functools.lru_cache(maxsize=None)
def padrao(termos):
    """Uma expressão para a lista toda, sempre por palavra inteira. Termo simples com mais de 3 letras vale também com e sem o "s" final."""
    formas = set()
    for t in map(norm, termos):
        formas.add(t)
        if " " not in t and len(t) > 3: formas |= {t + "s", t.removesuffix("s")}
    return re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(formas, key=lambda f: (-len(f), f)))) + r")\b")


def vetado(objeto, cfg):
    return bool(cfg.get("vetos")) and bool(padrao(tuple(cfg["vetos"])).search(norm(objeto)))


def classificar(objeto, cfg):
    """"alto" (tem termo do setor), "excluido" (não tem, e tem termo de outro setor; ou tem veto), "baixo" (nenhum dos dois) ou None (setor sem filtro)."""
    positivos, exclusoes = tuple(cfg.get("positivos") or ()), tuple(cfg.get("exclusoes") or ())
    if not positivos: return None
    if vetado(objeto, cfg): return "excluido"
    texto = norm(objeto)
    if cfg.get("neutros"): texto = padrao(tuple(cfg["neutros"])).sub(" ", texto)
    if padrao(positivos).search(texto): return "alto"
    return "excluido" if exclusoes and padrao(exclusoes).search(texto) else "baixo"
