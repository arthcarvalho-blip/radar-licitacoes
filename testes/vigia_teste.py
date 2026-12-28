"""Teste sem rede do vigia (testes/vigia.py). Uso: python testes/vigia_teste.py"""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vigia as v

agora = dt.datetime(2026, 12, 21, 10, 0)
cat = ["limpeza", "epi", "construcao", "uniformes", "mobiliario"]
saude = {
    "limpeza": {"gerado_brt": "2026-12-21T06:17", "vendavel": True, "editais": 130},   # ok
    "epi": {"gerado_brt": "2026-12-20T13:04", "vendavel": True, "editais": 151},       # 21 h: ok
    "construcao": {"gerado_brt": "2026-12-19T13:04", "vendavel": True, "editais": 60}, # 45 h: velho
    "uniformes": {"gerado_brt": "2026-12-21T06:00", "vendavel": False, "editais": 0},  # não vendável
}
p = v.problemas(saude, cat, agora)
assert len(p) == 3, p
assert any("construcao" in x and "45 h" in x for x in p), p
assert any("uniformes" in x and "não vendável" in x for x in p), p
assert any("mobiliario" in x and "não aparece" in x for x in p), p
assert not any("limpeza" in x or "epi" in x for x in p), p
assert v.problemas({"epi": {"gerado_brt": "2026-12-21T06:00", "vendavel": True, "editais": 0}}, ["epi"], agora) == ["`epi`: 0 editais na última rodada"]
assert "sem data" in v.problemas({"epi": {"vendavel": True}}, ["epi"], agora)[0]

# busca incompleta, páginas perdidas, teto, envio e reconciliação
def um(**extra): return v.problemas({"epi": {"gerado_brt": "2026-12-21T06:00", "vendavel": True, "editais": 9, **extra}}, ["epi"], agora)
assert um() == [] and um(busca_incompleta=False, paginas_falhas=[], teto_paginas=False, envio_ok=None) == []
p = um(busca_incompleta=True, motivo="1 página(s) sem resposta em \"x\": 4", paginas_falhas=[{"termo": "x", "pagina": 4}], rodada_descartada=True)
assert len(p) == 1 and "x\": 4" in p[0] and "mantida a lista anterior, de 2026-12-21T06:00" in p[0], p
p = um(paginas_falhas=[{"termo": "x", "pagina": 4}])
assert len(p) == 1 and "x p4" in p[0] and "parcial" in p[0], p
p = um(teto_paginas=True, buscas={"x": {"total": 1194, "coletados": 1000}, "y": {"total": 7, "coletados": 7}})
assert len(p) == 1 and "1000 de 1194" in p[0] and "y" not in p[0].split("(")[1].split(")")[0], p
p = um(com_sinal=59, sem_sinal=41, excluidos=7, total=100)
assert len(p) == 1 and "41 de 100" in p[0] and "40%" in p[0], p
assert um(com_sinal=60, sem_sinal=40, excluidos=0, total=100) == [] and um(com_sinal=0, sem_sinal=0, excluidos=9, total=0) == []
assert um(com_sinal=30, sem_sinal=70, excluidos=0, total=30, sem_sinal_fora=True) == []  # sem sinal já retirados da lista
assert um(termos_removidos=["alimentos"]) == []  # termo tirado de propósito não é problema
assert "não chegou ao servidor" in um(envio_ok=False)[0]
assert um(tempo_s=900, tempo_rodada_s=280 * 60) == []
p = um(tempo_s=5400, tempo_rodada_s=301 * 60)
assert len(p) == 1 and "301 min" in p[0] and "epi 90 min" in p[0], p
assert v.problemas_operacao(None) == [] and v.problemas_operacao({"reconciliar": {"ok": True}}) == []
assert "HTTP 500" in v.problemas_operacao({"reconciliar": {"ok": False, "detalhe": "HTTP 500", "quando": "2026-12-21T08:00"}})[0]
assert "PAUSADAS" in v.vendas_pausadas({"ok": False, "motivo": "vendas_pausadas"})
assert v.vendas_pausadas({"ok": True}) is None and v.vendas_pausadas({"ok": False, "motivo": "relatorio_desatualizado"}) is None
print("ok")
