"""Listas inventadas, só para os testes montarem o site sem as listas de verdade (que não ficam no repositório).
Uso: python testes/listas_exemplo.py PASTA   (não troca lista que já existe). site/build.py recusa publicar com elas, salvo RADAR_EXEMPLO=1."""
import datetime as dt, json, os, sys

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BRT = dt.timezone(dt.timedelta(hours=-3))
UFS = ("MG", "SP", "BA", "RS")


def lista(ramo, n=48):
    agora = dt.datetime.now(BRT); linhas = []
    for i in range(1, n + 1):
        cnpj = f"{i:014d}"; fim = agora + dt.timedelta(days=1 + i % 20)
        linhas.append({"id": f"{cnpj}-1-{i:06d}/2026", "orgao": f"MUNICIPIO DE EXEMPLO {i}", "uf": UFS[i % len(UFS)], "municipio": f"Exemplo {i}", "modalidade": "Pregão - Eletrônico",
                       "valor_estimado": 1000.0 * i, "abertura_propostas": agora.strftime("%Y-%m-%dT08:00"), "fim_propostas": fim.strftime("%Y-%m-%dT09:00"),
                       "objeto": f"Edital inventado para teste, {ramo}, número {i}", "link": f"https://pncp.gov.br/app/editais/{cnpj}/2026/{i}", "link_sistema_origem": ""})
    linhas.sort(key=lambda l: (l["fim_propostas"], -l["valor_estimado"]))
    return {"ramo": ramo, "linhas": linhas, "conferencia": {"exemplo": True, "vendavel": True, "busca_incompleta": False, "aprovados": n, "chamadas": n, "gerado_brt": agora.strftime("%Y-%m-%dT%H:%M"),
            "gerado": agora.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")}}


def criar(pasta):
    os.makedirs(pasta, exist_ok=True)
    for ramo in json.load(open(os.path.join(RAIZ, "gerador", "catalogo.json"), encoding="utf-8")):
        p = os.path.join(pasta, f"{ramo}.json")
        if not os.path.exists(p): json.dump(lista(ramo), open(p, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__": criar(sys.argv[1])
