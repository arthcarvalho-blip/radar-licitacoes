"""Coleta os itens dos editais ABERTOS que o painel mostra (todos os setores e estados, alimentos primeiro), com a marca de exclusivo ME/EPP. Fonte: PNCP. Sem IA.
Pede a fila ao servidor (itens_pendentes), lê um edital por vez no ritmo de gerador/resultados.py e devolve os itens (itens_salvar).
Uso: RADAR_URL=... RADAR_ADMIN=... python gerador/itens.py
     python gerador/itens.py --amostra ARQUIVO   (lê saida/alimentos.json, grava num arquivo e não fala com o servidor)
Ajustes por ambiente: LIMITE (editais, 150), MAX_CHAMADAS e PAUSA, como em resultados.py.
"""
import collections, datetime as dt, json, os, sys, time, urllib.error
import resultados as R

LIMITE = int(os.environ.get("LIMITE") or 150)
# tipoBeneficio do PNCP (conferido ao vivo em 28/12/2026); 5 = "Não se aplica" não diz quem pode participar: fica sem informação
ME_EPP = {1: "exclusivo", 2: "subcontratacao", 3: "cota", 4: "aberto"}
EM_ANDAMENTO = 1  # situacaoCompraItem; os outros são homologado, anulado ou revogado, deserto e fracassado


def mapear(i):
    v = lambda k: None if i.get("orcamentoSigiloso") else i.get(k) or None  # zero no PNCP também quer dizer "não informado"
    return {"n": i["numeroItem"], "descricao": " ".join((i.get("descricao") or "").split()), "qtd": i.get("quantidade"), "unidade": (i.get("unidadeMedida") or "").strip() or None,
            "valor_unit": v("valorUnitarioEstimado"), "valor_total": v("valorTotal"), "me_epp": ME_EPP.get(i.get("tipoBeneficio"))}


def coletar(numero):
    k = R.chave(numero)
    if not k: return "erro", []
    itens = R.itens_da_compra(f"/v1/orgaos/{k[0]}/compras/{k[1]}/{k[2]}")
    abertos = [i for i in itens if i.get("situacaoCompraItem") in (EM_ANDAMENTO, None)]  # item já encerrado ou cancelado não se disputa
    return ("coletado" if abertos else "sem_itens"), [mapear(i) for i in sorted(abertos, key=lambda i: i["numeroItem"])]


def fila_local():
    agora = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    linhas = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "saida", "alimentos.json"), encoding="utf-8"))["linhas"]
    return [{"numero_controle": l["id"], "ramo": "alimentos"} for l in sorted(linhas, key=lambda l: l["fim_propostas"]) if l["uf"] == "MG" and l["fim_propostas"] > agora][:LIMITE]


def main(amostra=None):
    if R.diario_rodando():
        print("::notice::o radar-diario está rodando; a coleta de itens fica para o próximo horário"); return 0
    R._olhou = t0 = time.monotonic()
    fila = fila_local() if amostra else R.servidor("itens_pendentes", extra=f"&limite={LIMITE}")
    contagem, selos, guardados, nao_salvos, seguidas = collections.Counter(), collections.Counter(), {}, 0, 0
    print(f"{len(fila)} edital(is) na fila desta rodada", flush=True)
    for ed in fila:
        numero = ed["numero_controle"]
        if R.chamadas >= R.MAX_CHAMADAS: print(f"parou: limite de {R.MAX_CHAMADAS} chamadas", flush=True); break
        try:
            status, itens = coletar(numero); seguidas = 0
        except R.Parar as e:
            print(f"parou: {e}", flush=True); break
        except R.Falhou as e:
            status, itens = "erro", []; seguidas += 1; print(f"  {numero}: PNCP não respondeu ({e})", flush=True)
        if amostra:
            if itens: guardados[numero] = {"consultado": dt.datetime.now(dt.timezone.utc).isoformat(), "itens": itens}
        else:
            try: selos[R.servidor("itens_salvar", {"numero_controle": numero, "ramo": ed["ramo"], "status": status, "itens": itens})["selo"]] += 1
            except Exception as e:
                nao_salvos += 1; print(f"  {numero}: não foi salvo ({type(e).__name__}{f' {e.code}' if isinstance(e, urllib.error.HTTPError) else ''})", flush=True)
                continue
        contagem[status] += 1
        print(f"  {numero}: {status}, {len(itens)} item(ns)", flush=True)
        if seguidas >= R.MAX_SEGUIDAS:
            print(f"::warning::PNCP fora do ar: {seguidas} editais seguidos sem resposta; o resto fica para o próximo horário", flush=True); break
    if amostra: json.dump(guardados, open(amostra, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"fim: {dict(contagem)}, selos {dict(selos)}, {R.chamadas} chamada(s) ao PNCP, {R.recusas_429} recusa(s) 429, {(time.monotonic() - t0) / 60:.1f} min", flush=True)
    if not amostra:
        try:
            for r in R.servidor("itens_resumo"): print(f"  {r['ramo']}: {r['abertos']} abertos, {r['com_itens']} com itens, {r['sem_itens']} sem itens no PNCP, {r['erro']} com erro, {r['nao_lidos']} por ler", flush=True)
        except Exception as e: print(f"::warning::resumo por setor indisponível ({type(e).__name__})", flush=True)  # só informa; a coleta já está salva
    return 1 if nao_salvos else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[2] if sys.argv[1:2] == ["--amostra"] else None))
