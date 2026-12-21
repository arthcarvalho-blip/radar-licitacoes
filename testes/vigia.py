"""Robô sem IA: vigia da entrega do Radar (roda no GitHub Actions, workflow vigia-radar.yml).

O servidor recusa vender relatório com mais de 36 h. Este vigia lê saida/saude.json (gravado
pela rodada diária) e o site publicado, e lista o que precisa de atenção:
- ramo com relatório velho (mais de LIMITE_H horas): perto de sair da venda;
- ramo marcado como não vendável ou com 0 editais;
- ramo do catálogo que sumiu do saude.json;
- página inicial do site fora do ar.
Grava a lista em problemas.md (vazio = tudo certo). O workflow abre/atualiza/fecha a issue.
Uso: python testes/vigia.py   |   teste: python testes/vigia_teste.py
"""
import datetime as dt, json, os, sys, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
LIMITE_H = float(os.environ.get("VIGIA_LIMITE_H", "30"))
SITE = os.environ.get("VIGIA_SITE", "https://licitacoesnoradar.com.br/")


def agora_brt():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=3)


def problemas(saude, catalogo, agora, limite_h=LIMITE_H):
    """Lista de problemas (texto) a partir do saude.json e do catálogo de ramos."""
    lista = []
    for ramo in catalogo:
        s = saude.get(ramo)
        if not s:
            lista.append(f"`{ramo}`: não aparece no saude.json da última rodada")
            continue
        try:
            idade = (agora - dt.datetime.fromisoformat(s.get("gerado_brt") or "")).total_seconds() / 3600
        except ValueError:
            lista.append(f"`{ramo}`: sem data de geração")
            continue
        if idade > limite_h:
            lista.append(f"`{ramo}`: relatório de {s['gerado_brt']} (há {idade:.0f} h); com mais de 36 h a venda desse ramo é recusada")
        if not s.get("vendavel"):
            lista.append(f"`{ramo}`: marcado como não vendável na última rodada")
        elif not s.get("editais"):
            lista.append(f"`{ramo}`: 0 editais na última rodada")
    return lista


def site_no_ar(url=SITE):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "radar-vigia"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200, f"HTTP {r.status}"
    except Exception as e:  # noqa: BLE001 - qualquer falha de rede conta como fora do ar
        return False, str(e)[:120]


def main():
    raiz = os.path.join(AQUI, "..")
    saude = json.load(open(os.path.join(raiz, "saida", "saude.json"), encoding="utf-8"))
    catalogo = list(json.load(open(os.path.join(raiz, "gerador", "catalogo.json"), encoding="utf-8")))
    lista = problemas(saude, catalogo, agora_brt())
    ok, detalhe = site_no_ar()
    if not ok:
        lista.append(f"site {SITE} não respondeu ({detalhe})")
    with open("problemas.md", "w", encoding="utf-8") as f:
        f.writelines(f"- [ ] {p}\n" for p in lista)
    print("\n".join(lista) or "Tudo certo.")


if __name__ == "__main__":
    sys.exit(main())
