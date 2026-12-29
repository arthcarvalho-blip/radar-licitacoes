"""Baixa do servidor a lista que está valendo em cada ramo (a última vendável) para saida/<ramo>.json.
As listas são o que o assinante paga: ficam no banco (radar.relatorios) e nunca entram no repositório, que é público (.gitignore).
O radar-diario roda isto antes da coleta, porque o gerador compara a rodada nova com a anterior e o site é montado com elas.
Uso: RADAR_URL=... RADAR_ADMIN=... python gerador/listas.py   |   no PC: python radar.py listas"""
import json, os, sys, time, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, "..", "saida")
ESPERAS = (5, 20, 60, 120)


def pedir(url, chave, ramo):
    """A lista do ramo, ou None se o servidor nunca recebeu uma. Falha depois das tentativas: só o tipo do erro, o log é público."""
    for t in range(len(ESPERAS) + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}?acao=relatorio&ramo={ramo}", headers={"x-radar-admin": chave}), timeout=90) as r: j = json.load(r)
            if j.get("ok") is not True: raise ValueError("resposta sem ok")
            return j["relatorio"]
        except Exception as e:
            erro = type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else "")
            print(f"  {ramo}: tentativa {t + 1} falhou ({erro})", flush=True)
            if t < len(ESPERAS): time.sleep(ESPERAS[t])
    raise SystemExit(f"::error title=Listas não baixadas::{ramo}: {erro}. A rodada para aqui: sem a lista anterior, uma coleta ruim tiraria o ramo do ar.")


def baixar(url, chave, saida=SAIDA):
    catalogo = json.load(open(os.path.join(AQUI, "catalogo.json"), encoding="utf-8")); os.makedirs(saida, exist_ok=True)
    prontas = {ramo: pedir(url, chave, ramo) for ramo in catalogo}  # só grava depois de ter todas
    for ramo, d in prontas.items():
        if not d: print(ramo, "sem lista no servidor", flush=True); continue
        destino = os.path.join(saida, f"{ramo}.json")
        with open(destino + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(destino + ".tmp", destino); print(ramo, len(d["linhas"]), "editais, de", d["conferencia"].get("gerado_brt"), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); baixar(os.environ["RADAR_URL"], os.environ["RADAR_ADMIN"])
