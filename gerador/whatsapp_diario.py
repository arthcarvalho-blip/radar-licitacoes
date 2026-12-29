"""Robô sem IA: manda no máximo 30 WhatsApp por dia pelo Bird (modelo aprovado radar_editais_ramo), só celular, só dia útil.
Ordem do Arthur (01/12/2026): 30 por dia, nunca tudo de uma vez (risco de bloquear o número dele).
Chave: ~/.radar/bird.key (Arthur cria no Bird; nunca no git). Lista: prospeccao/whatsapp-envio.json.
Estado: prospeccao/whatsapp-enviados.json. Log: prospeccao/whatsapp-log.txt.
Tarefa do Windows roda de hora em hora das 9h às 17h; cada rodada completa o que falta para 30 no dia e para."""
import datetime as dt, json, os, random, sys, time, urllib.error, urllib.request

PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prospeccao")
POR_DIA = 30
NUMERO = os.path.expanduser("~/.radar/whatsapp.numero")  # remetente conectado no Bird (+55...), só no PC, nunca no git
MODELO = "radar_editais_ramo"
BRT = dt.timezone(dt.timedelta(hours=-3))


def faltam(lista, enviados, hoje, limite=POR_DIA):
    """Próximos celulares ainda não enviados, só o que falta para fechar o limite do dia."""
    feitos_hoje = sum(1 for v in enviados.values() if v.get("dia") == hoje)
    novos = [x for x in lista if len(x["to"]) == 14 and x["to"] not in enviados]  # +55 DD 9XXXXXXXX = celular
    return novos[:max(0, limite - feitos_hoje)]


def log(msg):
    linha = f"{dt.datetime.now(BRT):%d/%m %H:%M} {msg}"
    print(linha)
    open(os.path.join(PASTA, "whatsapp-log.txt"), "a", encoding="utf-8").write(linha + "\n")


def enviar(chave, de, item):
    regiao = chave.split("_")[1] if chave.count("_") >= 2 else "us1"  # bk_us1_... -> us1
    par = dict(item["parameters"], button_url=item["parameters"]["button_url"].split("?")[0] + "?utm_source=whatsapp")  # painel de acessos separa a origem
    corpo = {"to": item["to"], "from": de, "template": {"slug": MODELO, "language": "pt-BR", "parameters": par}}
    req = urllib.request.Request(f"https://{regiao}.platform.bird.com/v1/whatsapp/messages", data=json.dumps(corpo).encode(),
                                 method="POST", headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json",
                                                         "Idempotency-Key": f"radar-wa/{item['to']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("id", "")


def main():
    agora = dt.datetime.now(BRT)
    if agora.weekday() >= 5: return log("fim de semana: nada enviado")
    kp = os.path.expanduser("~/.radar/bird.key")
    if not os.path.exists(kp): return log("sem chave em ~/.radar/bird.key: nada enviado")
    chave = open(kp, encoding="utf-8-sig").read().strip()  # Bloco de Notas pode gravar BOM
    if not os.path.exists(NUMERO): return log("sem número em ~/.radar/whatsapp.numero: nada enviado")
    de = open(NUMERO, encoding="utf-8-sig").read().strip()
    lista = json.load(open(os.path.join(PASTA, "whatsapp-envio.json"), encoding="utf-8"))
    ep = os.path.join(PASTA, "whatsapp-enviados.json")
    enviados = json.load(open(ep, encoding="utf-8")) if os.path.exists(ep) else {}
    hoje = agora.date().isoformat()
    fila = faltam(lista, enviados, hoje)
    for i, item in enumerate(fila):
        try:
            mid = enviar(chave, de, item)
            enviados[item["to"]] = {"dia": hoje, "id": mid, "empresa": item["parameters"]["empresa"]}
            json.dump(enviados, open(ep, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            log(f"ok {item['to']} {item['parameters']['empresa']}")
        except urllib.error.HTTPError as e:
            txt = e.read().decode(errors="replace")[:200]
            log(f"ERRO {e.code} {item['to']}: {txt}")
            # modelo ainda não aprovado, chave, limite: para a rodada sem marcar o contato; a próxima hora tenta de novo
            # (número sem WhatsApp não dá erro aqui: a falha chega depois, na entrega)
            return log("parado: envio recusado, tenta na próxima rodada")
        except Exception as e:  # rede fora: tenta na próxima rodada
            return log(f"parado: {e}")
        if i < len(fila) - 1: time.sleep(random.randint(60, 150))  # espaçado, parece envio humano
    log(f"rodada fim: {len(fila)} tentativas; total enviados {len(enviados)}")


if __name__ == "__main__":
    L = [{"to": f"+55119{n:08d}"} for n in range(40)] + [{"to": "+551133334444"}]
    assert len(faltam(L, {}, "d")) == 30 and len(faltam(L, {L[0]["to"]: {"dia": "d"}}, "d")) == 29
    assert len(faltam(L, {x["to"]: {"dia": "d"} for x in L[:30]}, "d")) == 0 and len(faltam(L, {}, "d", 50)) == 40
    if "--teste" not in sys.argv: main()
