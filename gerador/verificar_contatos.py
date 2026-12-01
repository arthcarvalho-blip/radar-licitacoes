"""Verifica e-mails (DNS + SMTP sem enviar) e telefones (formato BR) da lista de prospecção.

Uso: python gerador/verificar_contatos.py prospeccao/empresas-radar.csv
Gera prospeccao/verificacao.csv. Nenhuma mensagem é enviada: a conversa SMTP para no RCPT.
"""
import csv, json, os, re, smtplib, sys, uuid, urllib.request
from concurrent.futures import ThreadPoolExecutor

DDDS = {11,12,13,14,15,16,17,18,19,21,22,24,27,28,31,32,33,34,35,37,38,41,42,43,44,45,46,47,48,49,
        51,53,54,55,61,62,63,64,65,66,67,68,69,71,73,74,75,77,79,81,82,83,84,85,86,87,88,89,
        91,92,93,94,95,96,97,98,99}


def dns(nome, tipo):
    url = f"https://dns.google/resolve?name={nome}&type={tipo}"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return [a["data"] for a in json.load(r).get("Answer", []) if a.get("type") == {"MX": 15, "A": 1}[tipo]]
    except Exception:
        return None  # falha de consulta, não prova inexistência


def mx_de(dominio):
    mx = dns(dominio, "MX")
    if mx is None:
        return None
    hosts = sorted((int(m.split()[0]), m.split()[1].rstrip(".")) for m in mx if len(m.split()) == 2)
    if hosts:
        return [h for _, h in hosts]
    return [dominio] if dns(dominio, "A") else []


def smtp_rcpt(mxs, emails):
    """Retorna {email: código RCPT} e se o domínio aceita qualquer endereço (catch-all)."""
    for host in mxs[:2]:
        try:
            s = smtplib.SMTP(host, 25, timeout=15)
            s.ehlo("licitacoesnoradar.com.br")
            s.mail("verificacao@licitacoesnoradar.com.br")
            res = {e: s.rcpt(e)[0] for e in emails}
            falso = f"naoexiste-{uuid.uuid4().hex[:10]}@{emails[0].split('@')[1]}"
            catch_all = s.rcpt(falso)[0] == 250
            s.quit()
            return res, catch_all
        except Exception:
            continue
    return None, False


def status_email(codigo, catch_all):
    if codigo is None:
        return "dominio ok, servidor nao respondeu"
    if codigo in (250, 251):
        return "aceita qualquer endereco (provavel)" if catch_all else "ativo"
    if 500 <= codigo < 600:
        return "INEXISTENTE"
    return f"incerto (codigo {codigo})"


def telefone(t):
    d = re.sub(r"\D", "", t or "")
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    if len(d) not in (10, 11):
        return t, "INVALIDO (tamanho)"
    ddd, num = int(d[:2]), d[2:]
    if ddd not in DDDS:
        return t, "INVALIDO (DDD)"
    if len(num) == 9:
        return f"({ddd}) {num[:5]}-{num[5:]}", "celular" if num[0] == "9" else "INVALIDO (celular sem 9)"
    if num[0] in "2345":
        return f"({ddd}) {num[:4]}-{num[4:]}", "fixo"
    if num[0] in "6789":  # celular antigo sem o nono dígito
        n = "9" + num
        return f"({ddd}) {n[:5]}-{n[5:]}", "celular (9 incluido)"
    return t, "INVALIDO (inicio)"


def main(caminho):
    with open(caminho, encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f, delimiter=";"))
    por_dom = {}
    for l in linhas:
        e = (l.get("email") or "").strip().lower()
        if e:
            por_dom.setdefault(e.split("@")[1], []).append(e)

    def checa(item):
        dom, emails = item
        mxs = mx_de(dom)
        if mxs is None:
            return {e: "nao verificado (falha DNS)" for e in emails}
        if not mxs:
            return {e: "INEXISTENTE (dominio sem e-mail)" for e in emails}
        res, ca = smtp_rcpt(mxs, emails)
        return {e: status_email(None if res is None else res[e], ca) for e in emails}

    st = {}
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(checa, por_dom.items()):
            st.update(r)

    saida = os.path.join(os.path.dirname(caminho), "verificacao.csv")
    with open(saida, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["nome", "ramo", "uf", "email", "email_status", "telefone", "telefone_corrigido", "telefone_tipo"])
        for l in linhas:
            e = (l.get("email") or "").strip().lower()
            tc, tt = telefone(l.get("telefone")) if (l.get("telefone") or "").strip() else ("", "")
            w.writerow([l["nome"], l["ramo"], l["uf"], e, st.get(e, "") if e else "", l.get("telefone", ""), tc, tt])
    print(saida)


if __name__ == "__main__":
    assert telefone("(48) 8821-3773") == ("(48) 98821-3773", "celular (9 incluido)")
    assert telefone("(49) 3222-8345")[1] == "fixo" and telefone("(10) 3222-8345")[1] == "INVALIDO (DDD)"
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "prospeccao", "empresas-radar.csv"))
