"""Pede a reconciliação das assinaturas ao servidor e registra o resultado em saida/operacao.json (lido por testes/vigia.py).
Falha não derruba a rodada (o site é publicado do mesmo jeito), mas aparece como erro no Actions e na issue do vigia.
Fica fora do saude.json porque ele só tem ramos. Uso: RADAR_URL=... RADAR_ADMIN=... python .github/scripts/reconciliar.py"""
import datetime as dt, json, os, sys, urllib.error, urllib.request

SAIDA = os.environ.get("RADAR_SAIDA") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "saida")


def reconciliar():
    """(ok, detalhe). Só contagens e tipo do erro: log e arquivo são públicos."""
    try:
        req = urllib.request.Request(os.environ["RADAR_URL"] + "?acao=reconciliar", data=b"", method="POST", headers={"x-radar-admin": os.environ["RADAR_ADMIN"]})
        with urllib.request.urlopen(req, timeout=180) as r: j = json.load(r)
        n = {k: j.get(k) for k in ("assinaturas", "conferidos", "mudou", "erros")}
        return j.get("ok") is True and not n["erros"], ", ".join(f"{k}: {v}" for k, v in n.items())
    except urllib.error.HTTPError as e: return False, f"HTTP {e.code}"
    except Exception as e: return False, type(e).__name__


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ok, detalhe = reconciliar()
    destino = os.path.join(SAIDA, "operacao.json")
    with open(destino + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"reconciliar": {"ok": ok, "detalhe": detalhe, "quando": dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m-%dT%H:%M")}}, f, ensure_ascii=False)
    os.replace(destino + ".tmp", destino)
    print("reconciliar:", detalhe) if ok else print(f"::error title=Reconciliação das assinaturas falhou::{detalhe} (o site segue; ver a issue radar-vigia)")
