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
mob = [g.montar({}, det(o, n), g.CATALOGO["mobiliario"]) for n, o in enumerate(("cadeiras", "materiais diversos"), 1)]
assert [r["setor_sinal"] for r in mob] == ["alto", "baixo"] and [r for r in g.CATALOGO if g.CATALOGO[r].get("exige_sinal")] == ["alimentos", "uniformes", "mobiliario"]
ok, prob = g.conferir(linhas, "2026-12-26T00:00")
assert [r["setor_sinal"] for r in ok] == ["alto", "baixo"] and prob == []
assert g.sinais(ok, {"excluidos": 1}) == {"com_sinal": 1, "sem_sinal": 1, "excluidos": 1, "total": 2} and g.sinais(ok, {}) == {}

# uniformes: só fica quem tem palavra do setor; os retirados são contados, e a lista já gravada é refeita e reenviada com a mesma hora
UNI = g.CATALOGO["uniformes"]
for o in ("prestação de serviços de malharia e confecção em geral", "JAQUETA, EM TECIDO", "indumentárias tradicionais gaúchas", "CREDENCIAMENTO DE COSTUREIRAS(OS)"):
    assert classificar(o, UNI) == "alto", o
for o in ("materiais escolares, destinados à composição de conjuntos escolares", "material odontológico", "confecção de material gráfico"):
    assert classificar(o, UNI) == "baixo", o
# alimentos: objetos reais de 28/12 que o filtro não reconhecia, e outros que saem da lista
for o in ("AQUISIÇÃO DE 1.400 CESTAS BÁSICAS", "composição de cestas", "fornecimento de kits alimentação", "Aquisição de Gênero Alimentícios para o ano letivo de 2027", "GÊNEROS DE ALIMENTAÇÃO",
          "Aquisição de gêneros do QR - remanescentes", "Alimentação Escolar 2027 - Bloco 2 CRE Formosa", "FORNECEDORES DA AGRICULTURA FAMILIAR"):
    assert classificar(o, g.CATALOGO["alimentos"]) == "alto", o
for o in ("aquisição parcelada de materiais de limpeza, higiene pessoal, descartáveis", "UTENSÍLIOS DE COPA E COZINHA", "LOCAÇÃO DE SOFTWARES"):
    assert classificar(o, g.CATALOGO["alimentos"]) == "baixo", o
# alimentos: objetos reais de 29/12 que citam comida sem comprar comida (vale-alimentação, ração, frete, cozinheira, geladeira), e parecidos que ficam
for o, sinal in (("fornecimento de vale-alimentação, por meio de cartão eletrônico/magnético com chip, destinado à aquisição de gêneros alimentícios", "excluido"),
                 ("CARTÃO ALIMENTAÇÃO, QUE POSSIBILITE A AQUISIÇÃO DE GÊNEROS ALIMENTÍCIOS (CONCESSÃO DE CESTA BÁSICA)", "excluido"),
                 ("AQUISIÇÃO DE GÊNEROS ALIMENTÍCIOS DO TIPO RAÇÃO PARA EQUÍDEOS", "baixo"), ("SERVIÇOS DE TRANSPORTE, CARGA, DESCARGA E CONSERVAÇÃO DOS GÊNEROS ALIMENTÍCIOS", "excluido"),
                 ("apoio operacional à alimentação escolar, com dedicação exclusiva de mão de obra (cozinheiras)", "excluido"), ("geladeira industrial para armazenamento e conservação de gêneros alimentícios", "baixo"),
                 ("AQUISIÇÃO DE EMBALAGENS PARA ACONDICIONAMENTO E DISTRIBUIÇÃO DE ALIMENTOS", "baixo"), ("Aquisição de utensílios de cozinha para a alimentação escolar", "excluido"),
                 ("02 câmaras frias conjugadas, destinadas ao armazenamento de gêneros alimentícios da merenda escolar", "excluido"), ("utensílios destinados à composição do Kit Merenda Escolar, compreendendo copo e prato", "excluido"),
                 ("cestas básicas destinadas à concessão do benefício eventual de auxílio-alimentação", "alto"), ("fornecimento, transporte e distribuição de gêneros alimentícios", "alto"),
                 ("GÊNEROS ALIMENTÍCIOS, UTENSÍLIOS DE COPA E COZINHA E EPI", "alto"), ("agricultura familiar, priorizando-se os assentamentos da reforma agrária", "alto"),
                 ("PÃES E HORTIFRUTI, MEDIANTE TICKETS DO PROGRAMA VALE-FEIRA", "alto"), ("serviços de alimentação escolar, com fornecimento de gêneros alimentícios, mão de obra e utensílios", "alto")):
    assert classificar(o, g.CATALOGO["alimentos"]) == sinal, (o, classificar(o, g.CATALOGO["alimentos"]))
# mobiliário: objetos reais de 29/12. "Bens móveis" não é mobília, e leiloeiro sai mesmo citando mobiliário
MOB = g.CATALOGO["mobiliario"]
for o, sinal in (("AQUISIÇÃO DE MOBILIÁRIO ESCOLAR - MESAS E CADEIRAS", "alto"), ("Registro de preços para eventual aquisição de material permanente", "alto"), ("Contratação de serviço de marcenaria", "alto"),
                 ("FORNECIMENTO E INSTALAÇÃO DE MÓVEIS PLANEJADOS, com mão de obra", "alto"), ("Locação de bens móveis: mesas e cadeiras", "alto"),
                 ("Credenciamento de leiloeiros oficiais para leilões de bens móveis (mobiliários e veículos inservíveis)", "excluido"), ("ALIENAÇÃO DE BENS MÓVEIS INSERVÍVEIS", "excluido"),
                 ("CONSULTORIA DE VALORES MOBILIÁRIOS", "excluido"), ("CONSULTAS OFTALMOLÓGICAS COM UNIDADES MÓVEIS DE SAÚDE", "baixo"), ("manutenção de bens móveis e imóveis", "baixo"),
                 ("internet via satélite móvel", "baixo"), ("aquisição de materiais de limpeza", "baixo")):
    assert classificar(o, MOB) == sinal, (o, classificar(o, MOB))
# regra nova alcança a lista já gravada: o "alto" antigo só vale sem conferir de novo quando o objeto foi cortado em 600 letras
longo = ("x " * 400)[:600]
velha = {"linhas": [{"objeto": o, "setor_sinal": "alto"} for o in ("mesas", "bens móveis inservíveis", longo, ("leiloeiro " + longo)[:600])], "conferencia": {"aprovados": 4, "excluidos": 1}}
nova, mudou = g.refiltrar(velha, MOB)
assert mudou and [l["objeto"] for l in nova["linhas"]] == ["mesas", longo] and nova["conferencia"]["sem_sinal_retirados"] == 2 and not g.refiltrar(nova, MOB)[1]
with tempfile.TemporaryDirectory() as d:
    g.SAIDA = d; enviados = []; g.enviar, original = (lambda ramo, rows, conf: (enviados.append((ramo, rows, conf)), (True, "ok"))[1]), g.enviar
    velhas = [{**r, "setor_sinal": "baixo"} for r in (g.montar({}, det("serviços de malharia", 7), UNI), linhas[1])] + [linhas[0]]
    g.gravar("uniformes.json", {"ramo": "uniformes", "linhas": velhas, "conferencia": {"vendavel": True, "aprovados": 3, "excluidos": 5, "gerado_brt": g.agora_brt(), "gerado": "G", "chamadas": 0}})
    g.rodar(["uniformes"]); s = g.ler("saude.json")["uniformes"]
    assert [l["objeto"] for l in g.ler("uniformes.json")["linhas"]] == ["serviços de malharia", "camisetas"]
    assert (s["com_sinal"], s["sem_sinal"], s["excluidos"], s["total"], s["editais"], s["sem_sinal_fora"], s["envio_ok"]) == (2, 1, 5, 2, 2, True, True), s
    assert len(enviados) == 1 and enviados[0][2]["gerado"] == "G" and len(enviados[0][1]) == 2
    g.rodar(["uniformes"]); assert len(enviados) == 1 and g.ler("saude.json")["uniformes"]["sem_sinal"] == 1  # segunda vez não muda nada
    g.enviar = original

# termo tirado da busca de propósito aparece no saude.json, dentro do setor, e some se voltar
with tempfile.TemporaryDirectory() as d:
    g.SAIDA = d
    g.rodar([]); s = g.ler("saude.json")
    assert set(s) == set(g.CATALOGO) and [r for r in s if "termos_removidos" in s[r]] == ["alimentos"] and s["alimentos"]["termos_removidos"] == ["alimentos"]
    assert "alimentos" not in g.CATALOGO["alimentos"]["busca"]
    del g.CATALOGO["alimentos"]["termos_removidos"]; g.rodar([]); assert "termos_removidos" not in g.ler("saude.json")["alimentos"]
print("ok")
