"""Robô sem IA: vigia da entrega do Radar (roda no GitHub Actions, workflow vigia-radar.yml).

O servidor recusa vender relatório com mais de 36 h. Este vigia lê saida/saude.json (gravado
pela rodada diária) e o site publicado, e lista o que precisa de atenção:
- ramo com relatório velho (mais de LIMITE_H horas): perto de sair da venda;
- ramo marcado como não vendável ou com 0 editais;
- ramo do catálogo que sumiu do saude.json;
- busca do PNCP que veio incompleta, com páginas perdidas ou cortada no teto de páginas;
- rodada que passou de LIMITE_MIN minutos;
- setor com editais demais sem nenhuma palavra do setor no objeto (mais de VIGIA_SEM_SINAL_PCT %, padrão 40);
- lista que não chegou ao servidor e reconciliação de assinaturas que falhou;
- página inicial do site fora do ar;
- vendas pausadas no servidor (config pausado=true), que não voltam sozinhas.
Grava a lista em problemas.md (vazio = tudo certo). O workflow abre/atualiza/fecha a issue.
Uso: python testes/vigia.py   |   teste: python testes/vigia_teste.py
"""
import datetime as dt, json, os, sys, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
LIMITE_H = float(os.environ.get("VIGIA_LIMITE_H", "30"))
LIMITE_MIN = float(os.environ.get("VIGIA_LIMITE_MIN", "280"))  # só avisa; a coleta para aos 320 (LIMITE_COLETA_MIN) e o GitHub corta aos 350
SEM_SINAL_PCT = float(os.environ.get("VIGIA_SEM_SINAL_PCT") or 40)
SITE = os.environ.get("VIGIA_SITE", "https://licitacoesnoradar.com.br/")

API = os.environ.get("RADAR_URL", "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar")


def agora_brt():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(hours=3)


def problemas(saude, catalogo, agora, limite_h=LIMITE_H, sem_sinal_pct=SEM_SINAL_PCT):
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
        falhas = s.get("paginas_falhas") or []
        if s.get("busca_incompleta") or falhas:
            valendo = f"mantida a lista anterior, de {s['gerado_brt']}" if s.get("rodada_descartada") else "a lista no ar é parcial"
            motivo = s.get("motivo") or ", ".join(f"{f.get('termo')} p{f.get('pagina')}" for f in falhas) or "sem detalhe"
            lista.append(f"`{ramo}`: busca incompleta na última rodada ({motivo}); {valendo}")
        if s.get("teto_paginas"):
            cheios = [f"\"{t}\": {b['coletados']} de {b['total']}" for t, b in (s.get("buscas") or {}).items() if (b.get("total") or 0) > b.get("coletados", 0)]
            lista.append(f"`{ramo}`: a busca parou no teto de páginas e há mais editais no PNCP ({'; '.join(cheios) or 'total desconhecido'}); aumentar MAX_PAGINAS")
        sem, total = s.get("sem_sinal") or 0, s.get("total") or 0
        if total and not s.get("sem_sinal_fora") and 100 * sem / total > sem_sinal_pct:
            lista.append(f"`{ramo}`: {sem} de {total} editais ({100 * sem / total:.0f}%) sem palavra do setor no objeto, acima do limite de {sem_sinal_pct:g}%; rever `positivos` e `exclusoes` em gerador/catalogo.json")
        if s.get("envio_ok") is False:
            lista.append(f"`{ramo}`: a lista não chegou ao servidor (3 tentativas); o painel do assinante segue com a versão anterior")
    tempos = {r: s for r, s in saude.items() if r in catalogo and s.get("tempo_rodada_s")}
    total = max((s["tempo_rodada_s"] for s in tempos.values()), default=0) / 60
    if total > LIMITE_MIN:
        lentos = sorted(((s.get("tempo_s") or 0, r) for r, s in tempos.items() if s["tempo_rodada_s"] / 60 == total), reverse=True)[:3]
        lista.append(f"a rodada levou {total:.0f} min (aviso acima de {LIMITE_MIN:.0f}; a coleta para aos 320); mais lentos: "
                     + ", ".join(f"{r} {t / 60:.0f} min" for t, r in lentos) + ". Reduzir a variável MAX_PAGINAS")
    return lista


def problemas_operacao(op):
    """Passos do radar-diario fora da coleta (saida/operacao.json)."""
    r = (op or {}).get("reconciliar") or {}
    return [f"reconciliação das assinaturas falhou em {r.get('quando')} ({r.get('detalhe')})"] if r.get("ok") is False else []


def site_no_ar(url=SITE):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "radar-vigia"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200, f"HTTP {r.status}"
    except Exception as e:  # noqa: BLE001 - qualquer falha de rede conta como fora do ar
        return False, str(e)[:120]


def vendas_pausadas(resposta):
    """Problema (texto) se a prévia pública do servidor disser que as vendas estão pausadas; senão None."""
    if resposta.get("motivo") != "vendas_pausadas":
        return None
    return "VENDAS PAUSADAS no servidor: ninguém consegue assinar. Não volta sozinho. Motivo e rota: `python radar.py status`; para religar: `python radar.py retomar`"


def previa(ramo, api=API):
    try:
        with urllib.request.urlopen(f"{api}?acao=previa&ramo={ramo}&uf=BR", timeout=30) as r:
            return json.load(r)
    except Exception as e:  # noqa: BLE001
        return {"motivo": "sem_resposta", "detalhe": str(e)[:120]}


def main():
    raiz = os.path.join(AQUI, "..")
    saude = json.load(open(os.path.join(raiz, "saida", "saude.json"), encoding="utf-8"))
    catalogo = list(json.load(open(os.path.join(raiz, "gerador", "catalogo.json"), encoding="utf-8")))
    lista = problemas(saude, catalogo, agora_brt())
    operacao = os.path.join(raiz, "saida", "operacao.json")
    if os.path.exists(operacao):
        lista += problemas_operacao(json.load(open(operacao, encoding="utf-8")))
    ok, detalhe = site_no_ar()
    if not ok:
        lista.append(f"site {SITE} não respondeu ({detalhe})")
    resp = previa(catalogo[0])
    if resp.get("motivo") == "sem_resposta":
        lista.append(f"servidor de vendas não respondeu ({resp['detalhe']})")
    elif vendas_pausadas(resp):
        lista.append(vendas_pausadas(resp))
    with open("problemas.md", "w", encoding="utf-8") as f:
        f.writelines(f"- [ ] {p}\n" for p in lista)
    print("\n".join(lista) or "Tudo certo.")


if __name__ == "__main__":
    sys.exit(main())
