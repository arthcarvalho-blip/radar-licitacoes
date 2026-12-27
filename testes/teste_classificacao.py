"""Teste sem rede da classificação por setor (gerador/classificacao.py + gerador/catalogo.json). Uso: python testes/teste_classificacao.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gerador"))
import gerar as g
from classificacao import classificar, norm

SETORES = ("alimentos", "uniformes", "mobiliario")
CASOS = [
    ("AQUISIÇÃO DE GÊNEROS ALIMENTÍCIOS PARA MERENDA ESCOLAR", {"alimentos": "alto", "uniformes": "excluido"}),
    ("REGISTRO DE PREÇOS PARA UNIFORMES ESCOLARES", {"uniformes": "alto"}),
    ("AQUISIÇÃO DE FARDAMENTO ESCOLAR", {"uniformes": "alto"}),
    ("MATERIAL HOSPITALAR DIVERSO", {"uniformes": "excluido"}),
    ("OBRA DE CONSTRUÇÃO DE DECANTADOR", {"mobiliario": "excluido"}),
    ("AQUISIÇÃO DE TRIOS ELÉTRICOS", {"mobiliario": "excluido"}),
    ("MÓVEIS ESCOLARES: MESAS E CADEIRAS", {"mobiliario": "alto"}),
    ("AQUISIÇÃO DE GÊNEROS ALIMENTÍCIOS E UNIFORMES ESCOLARES", {"alimentos": "alto", "uniformes": "alto"}),
    ("AQUISIÇÃO DE MATERIAIS DIVERSOS", dict.fromkeys(SETORES, "baixo")),
    # palavra inteira, plural que não está na lista, hífen e espaço
    ("UNIFORMIZAÇÃO DE PROCEDIMENTOS", {"uniformes": "baixo"}),
    ("SOFÁS E POLTRONAS", {"mobiliario": "alto"}),
    ("Locação de trio-elétrico", {"mobiliario": "excluido"}),
    ("fornecimento de cesta\n básica", {"alimentos": "alto"}),
    ("", dict.fromkeys(SETORES, "baixo")),
    # objetos reais da auditoria de 26/12/2026
    ("FORMAÇÃO DE REGISTRO DE PREÇOS PARA EVENTUAL AQUISIÇÃO DE GÊNEROS ALIMENTÍCIOS DESTINADOS À ALIMENTAÇÃO ESCOLAR", {"uniformes": "excluido"}),
    ("execução de obra de construção e ampliação do Decantador do Córrego do Tabuleiro", {"mobiliario": "excluido"}),
    ("locação de trios elétricos destinados à realização das festividades carnavalescas de 2027", {"mobiliario": "excluido"}),
]
for objeto, esperado in CASOS:
    for setor, sinal in esperado.items():
        assert classificar(objeto, g.CATALOGO[setor]) == sinal, (objeto, setor, classificar(objeto, g.CATALOGO[setor]))
assert norm("  Pão-de-AÇÚCAR ") == "pao de acucar"

# os outros setores não são filtrados, e a linha deles não muda
outros = [r for r in g.CATALOGO if r not in SETORES]
assert len(outros) == 5 and all(set(g.CATALOGO[r]) == {"nome", "termos"} for r in outros)
assert all(len(g.CATALOGO[r]["busca"]) <= 6 for r in SETORES)
det = lambda objeto, n=1: {"numeroControlePNCP": f"{n:014d}-1-{n:06d}/2026", "orgaoEntidade": {"razaoSocial": "x"}, "unidadeOrgao": {"ufSigla": "SP"},
                           "objetoCompra": objeto, "dataEncerramentoProposta": "2999-01-01T00:00"}
assert "setor_sinal" not in g.montar({}, det("fralda"), g.CATALOGO["limpeza"]) and classificar("fralda", {"positivos": [], "exclusoes": ["fralda"]}) is None
assert g.montar({}, det("x " * 400 + "uniformes"), g.CATALOGO["uniformes"])["setor_sinal"] == "alto"  # palavra depois do corte de 600 letras

# do edital ao relatório: excluído sai sem virar problema; alto e baixo ficam, marcados
linhas = [g.montar({}, det(o, n), g.CATALOGO["uniformes"]) for n, o in enumerate(("camisetas", "materiais diversos", "merenda escolar"), 1)]
ok, prob = g.conferir(linhas, "2026-12-26T00:00")
assert [r["setor_sinal"] for r in ok] == ["alto", "baixo"] and prob == []
assert g.sinais(ok, {"excluidos": 1}) == {"com_sinal": 1, "sem_sinal": 1, "excluidos": 1, "total": 2} and g.sinais(ok, {}) == {}

# termo tirado da busca de propósito aparece no saude.json, dentro do setor, e some se voltar
with tempfile.TemporaryDirectory() as d:
    g.SAIDA = d
    g.rodar([]); s = g.ler("saude.json")
    assert set(s) == set(g.CATALOGO) and [r for r in s if "termos_removidos" in s[r]] == ["alimentos"] and s["alimentos"]["termos_removidos"] == ["alimentos"]
    assert "alimentos" not in g.CATALOGO["alimentos"]["busca"]
    del g.CATALOGO["alimentos"]["termos_removidos"]; g.rodar([]); assert "termos_removidos" not in g.ler("saude.json")["alimentos"]
print("ok")
