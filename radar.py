"""Consulta e controle da operação. Uso: python radar.py status | pausar | retomar | rodar | listas | assinaturas ID... | cancelar-pendentes ID...
A chave de admin fica em ~/.radar/admin.key (fora do repositório)."""
import json, os, subprocess, sys, urllib.request
API = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar"
K = open(os.path.expanduser("~/.radar/admin.key")).read().strip()
def chamar(acao, corpo=None):
    r = urllib.request.Request(f"{API}?acao={acao}", data=json.dumps(corpo).encode() if corpo is not None else None, headers={"x-radar-admin": K, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=60))
cmd = (sys.argv[1:] or ["status"])[0]
if cmd == "status": print(json.dumps(chamar("painel"), ensure_ascii=False, indent=1))
elif cmd in ("pausar", "retomar"): print(chamar("pausar", {"pausado": cmd == "pausar"}))
elif cmd in ("assinaturas", "cancelar-pendentes"): print(json.dumps(chamar("assinaturas_mp", {"ids": sys.argv[2:], "cancelar": cmd == "cancelar-pendentes"}), indent=1))  # só cancela as que ainda estão pendentes
elif cmd == "listas":  # baixa as listas do dia para saida/ (não ficam no repositório)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gerador")); import listas; listas.baixar(API, K)
elif cmd == "rodar": subprocess.run(["gh", "workflow", "run", "radar-diario", "-R", "arthcarvalho-blip/radar-licitacoes"])
