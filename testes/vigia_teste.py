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
assert "PAUSADAS" in v.vendas_pausadas({"ok": False, "motivo": "vendas_pausadas"})
assert v.vendas_pausadas({"ok": True}) is None and v.vendas_pausadas({"ok": False, "motivo": "relatorio_desatualizado"}) is None
print("ok")
