"""Medição descartável: a busca nova, de verdade, em 2 termos."""
import sys, time; sys.path.insert(0, "gerador")
import gerar as g
o = g.get
def conta(url, **k):
    t = time.time()
    try: r = o(url, **k); print(f"tam= ok {time.time()-t:.1f}s", flush=True); return r
    except Exception as e: print(f"tam= FALHA {time.time()-t:.1f}s {str(e)[:50]}", flush=True); raise
g.get = conta
for termo in ["mobiliário", "gêneros alimentícios"]:
    t = time.time(); _, _, r = g.buscar_termo(termo); print(f"tam= RESUMO {termo} {time.time()-t:.0f}s {r}", flush=True)
