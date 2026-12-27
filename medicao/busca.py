"""Medição descartável: a busca real com pausa de 5 s e 2 min por página, em 2 termos."""
import sys, time; sys.path.insert(0, "gerador")
import gerar as g
o, n = g.busca, [0, 0]
get = g.get
def conta(u, **k):
    n[0] += 1
    try: return get(u, **k)
    except Exception: n[1] += 1; raise
def pagina(termo, pag, *a):
    t = time.time(); n[:] = [0, 0]
    try: r = o(termo, pag, *a); s = "ok"
    except Exception as e: s = "PERDIDA"; raise
    finally: print(f"tam= {termo} p{pag} {s} {time.time()-t:.0f}s tentativas={n[0]} quedas={n[1]}", flush=True)
    return r
g.get, g.busca = conta, pagina
for termo in ["mobiliário", "gêneros alimentícios"]:
    t = time.time(); print(f"tam= RESUMO {termo} {g.buscar_termo(termo)[2]} {time.time()-t:.0f}s", flush=True)
