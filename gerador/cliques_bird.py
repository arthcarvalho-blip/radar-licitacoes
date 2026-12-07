"""Robô sem IA: lê no Bird o estado dos e-mails frios (entregues, aberturas, cliques) e grava no Supabase para o painel acessos.html.
Só leitura no Bird: não cria, não altera nem cancela e-mail agendado.
Chave do Bird: ~/.radar/bird-email.key (escopo emails:read); se não existir, tenta ~/.radar/bird.key. Nunca no git.
Chave do Radar: ~/.radar/admin.key. Log: prospeccao/cliques-bird-log.txt. Tarefa do Windows "Radar cliques e-mail" roda de hora em hora."""
import datetime as dt, hashlib, json, os, sys, urllib.error, urllib.parse, urllib.request

RADAR = os.path.expanduser("~/.radar")
PASTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prospeccao")
API = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar"
CAMPANHAS = ("radar-frio-2", "radar-frio")


def log(msg):
    linha = f"{dt.datetime.now():%Y-%m-%d %H:%M} {msg}"
    print(linha)
    open(os.path.join(PASTA, "cliques-bird-log.txt"), "a", encoding="utf-8").write(linha + "\n")


def linha(m, campanha):
    """Mensagem do Bird -> linha da tabela radar.emails_bird (sem o endereço do destinatário: só hash)."""
    p = m.get("parameters") or {}
    para = ((m.get("to") or [{}])[0].get("email") or "").lower()
    return {"id": m["id"], "campanha": campanha, "ramo": p.get("ramo"), "uf": p.get("uf"), "link": p.get("link"),
            "para_hash": hashlib.sha256(para.encode()).hexdigest() if para else None,
            "enviado": m.get("scheduled_at") or m.get("created_at"), "status": m.get("status"),
            "entregues": m.get("delivered_count", 0), "aberturas": m.get("open_count", 0), "cliques": m.get("click_count", 0)}


def bird(chave, campanha, depois=None):
    regiao = chave.split("_")[1] if chave.count("_") >= 2 else "us1"  # bk_us1_... -> us1
    q = {"tag": f"campanha:{campanha}", "limit": 100, **({"starting_after": depois} if depois else {})}
    req = urllib.request.Request(f"https://{regiao}.platform.bird.com/v1/email/messages?{urllib.parse.urlencode(q)}",
                                 headers={"Authorization": f"Bearer {chave}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    nome = next((n for n in ("bird-email.key", "bird.key") if os.path.exists(os.path.join(RADAR, n))), None)
    if not nome: return log("parado: falta a chave do Bird em ~/.radar")
    chave = open(os.path.join(RADAR, nome)).read().strip()
    if not (chave.isascii() and chave.startswith("bk_") and not any(c.isspace() for c in chave)): return log(f"parado: {nome} não tem só a chave")  # senão o erro do urllib mostra a chave
    adm = open(os.path.join(RADAR, "admin.key")).read().strip()
    linhas = []
    try:
        for c in CAMPANHAS:
            cursor = None
            for _ in range(50):  # no máximo 5.000 e-mails por campanha
                pag = bird(chave, c, cursor)
                linhas += [linha(m, c) for m in pag.get("data", []) if m.get("status") not in ("scheduled", "canceled")]
                cursor = pag.get("next_cursor")
                if not cursor or not pag.get("data"): break
    except urllib.error.HTTPError as e:
        return log(f"parado: Bird {e.code} {e.read()[:200]!r} (chave {nome})")
    except (urllib.error.URLError, OSError) as e:  # rede fora do ar (06/12 22:14): registra e tenta na próxima hora
        return log(f"parado: rede ao falar com o Bird ({type(e).__name__})")
    req = urllib.request.Request(f"{API}?acao=emails_bird", data=json.dumps(linhas).encode(), method="POST",
                                 headers={"x-radar-admin": adm, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
    except (urllib.error.URLError, OSError) as e:
        return log(f"parado: rede ao falar com o Radar ({type(e).__name__})")
    soma = lambda k: sum(1 for x in linhas if x[k])
    log(f"ok {res.get('gravados')} enviados; entregues {soma('entregues')}, abertos {soma('aberturas')}, clicados {soma('cliques')}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--teste" in sys.argv:  # autoteste sem rede
        x = linha({"id": "em_x", "to": [{"email": "A@B.com"}], "parameters": {"ramo": "epi", "uf": "SP"}, "status": "delivered",
                   "delivered_count": 1, "open_count": 2, "click_count": 0, "scheduled_at": "2026-12-01T12:00:00Z"}, "radar-frio-2")
        assert x["para_hash"] == hashlib.sha256(b"a@b.com").hexdigest() and x["aberturas"] == 2 and x["uf"] == "SP" and "A@B" not in json.dumps(x)
        print("ok")
    else:
        main()
