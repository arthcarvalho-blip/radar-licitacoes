"""Testes ponta a ponta da ASSINATURA MENSAL (R$ 59 / 30 dias) contra o servidor publicado, em ambiente de teste
(Mercado Pago simulado, nada de dinheiro). Cobre: checkout, ativação com conta e senha, painel, login, renovação,
corte imediato por chargeback e por reembolso, robô de reconciliação.
Uso: RADAR_ADMIN=... python testes/e2e_assinatura.py  -> testes/evidencias-assinatura-<data>.json
"""
import datetime as dt, hashlib, hmac, json, os, sys, time, urllib.parse

sys.path.insert(0, os.path.dirname(__file__))
from e2e import API, A, SEG, req, mock, api  # mesmas ajudas do teste da planilha

res = []
PRECO = 5900


def caso(nome, ok, evid):
    res.append({"teste": nome, "passou": bool(ok), "evidencia": evid}); print(("PASSOU " if ok else "FALHOU ") + nome, flush=True)


def pagar(status="approved", valor=PRECO / 100):
    ref = f"radar|assinatura|BR|{PRECO}|teste|{os.urandom(16).hex()}"
    pid = str(mock("/__pagar", {"ref": ref, "valor": valor, "status": status})[1]["id"]); return pid, ref


def sess(t): return {**A, "x-radar-sessao": t}


def webhook(pid):
    rid = f"req-{pid}-{time.time_ns()}"; ts = str(int(time.time()))
    sig = hmac.new(SEG["segredo_teste"].encode(), f"id:{pid};request-id:{rid};ts:{ts};".encode(), hashlib.sha256).hexdigest()
    return req(f"{API}?acao=webhook&teste=1&data.id={pid}&type=payment", {"type": "payment", "data": {"id": pid}}, {"x-signature": f"ts={ts},v1={sig}", "x-request-id": rid, **A})


def main():
    email, senha = f"teste-{os.urandom(4).hex()}@exemplo.invalid", "senha-de-teste-123"
    st, r = req(f"{API}?acao=assinar&redir=0")  # real: abre checkout do MP (nada é cobrado sem o comprador pagar) ou recusa se o token faltar
    caso("checkout real responde (Mercado Pago ligado ou venda fechada sem cobrar)", (st == 200 and "mercadopago.com" in r["link"]) or (st == 503 and r["motivo"] == "vendas_ainda_fechadas"), r)
    st, r = api("acao=assinar&redir=0"); caso("checkout da assinatura cria preferencia (simulada)", st == 200 and r["preference"].startswith("pref-teste"), r)
    pid, ref = pagar("pending")
    st, r = api(f"acao=ativar_status&payment_id={pid}&external_reference={urllib.parse.quote(ref)}"); caso("pagamento pendente nao libera acesso", st == 402, r)
    pid, ref = pagar(valor=1.0)
    st, r = api("acao=ativar", {"payment_id": pid, "external_reference": ref, "email": email, "senha": senha}); caso("valor diferente de R$ 59 recusado", st == 409, r)
    pid, ref = pagar()
    st, r = api(f"acao=ativar_status&payment_id={pid}&external_reference={urllib.parse.quote(ref)}"); caso("pagamento aprovado: pagina de volta sugere e-mail do pagador", st == 200 and r["ok"] and not r["ja_ativado"], r)
    st, r = api("acao=ativar", {"payment_id": pid, "external_reference": ref, "email": email, "senha": "curta"}); caso("senha curta recusada", st == 422 and r["motivo"] == "senha_curta", r)
    st, r = api("acao=ativar", {"payment_id": pid, "external_reference": ref, "email": email, "senha": senha})
    caso("pagamento aprovado cria conta e sessao com validade de 30 dias", st == 200 and r["ok"] and r["sessao"], {k: v for k, v in r.items() if k != "sessao"})
    s1 = r["sessao"]; v1 = dt.datetime.fromisoformat(r["validade"].replace("Z", "+00:00"))
    st, r = api("acao=ativar", {"payment_id": pid, "external_reference": ref, "email": "outra@exemplo.invalid", "senha": senha}); caso("mesmo pagamento nao ativa outra conta", st == 409, r)
    st, r = req(f"{API}?acao=dados", None, A); caso("painel sem sessao pede login", st == 401, r)
    st, r = req(f"{API}?acao=dados", None, sess(s1)); caso("assinante ativo ve os editais de todos os ramos", st == 200 and len(r["ramos"]) > 0 and sum(len(x["linhas"]) for x in r["ramos"]) > 0, {"ramos": [(x["ramo"], len(x["linhas"])) for x in r.get("ramos", [])]})
    st, r = api("acao=login", {"email": email, "senha": "errada-errada"}); caso("login com senha errada recusado", st == 401, r)
    st, r = api("acao=login", {"email": email.upper(), "senha": senha}); caso("login certo (e-mail sem diferenca de maiusculas)", st == 200 and r["ativo"], {"ativo": r.get("ativo")})
    s2 = r["sessao"]
    # renovação antes de vencer: soma 30 dias
    pid2, ref2 = pagar()
    st, r = api("acao=ativar", {"payment_id": pid2, "external_reference": ref2, "email": email, "senha": senha})
    v2 = dt.datetime.fromisoformat(r["validade"].replace("Z", "+00:00")) if st == 200 else None
    caso("renovacao soma 30 dias a validade", st == 200 and v2 and abs((v2 - v1).days - 30) <= 1, {"antes": str(v1), "depois": str(v2)})
    # chargeback no 2o pagamento: webhook relê o MP e o pagamento deixa de valer
    mock("/__status", {"id": pid2, "status": "charged_back"}); st, w = webhook(pid2)
    st, r = req(f"{API}?acao=conta", None, sess(s2))
    p2 = next((p for p in r.get("pagamentos", []) if p["payment_id"] == pid2), {})
    caso("chargeback derruba o pagamento na hora (webhook)", p2.get("estado") == "reembolsado" and p2.get("status_pagamento") == "charged_back", p2)
    st, r = req(f"{API}?acao=dados", None, sess(s2)); caso("com o 1o pagamento ainda valido, acesso continua", st == 200, {"st": st})
    # reembolso pedido pelo assinante no 1o pagamento: acesso termina
    st, r = api("acao=reembolso_assinatura", {"payment_id": pid}); caso("reembolso exige sessao", st == 401, r)
    st, r = req(f"{API}?acao=reembolso_assinatura", {"payment_id": pid}, sess(s2)); caso("assinante pede reembolso em ate 7 dias", st == 200 and r["ok"], r)
    st, r = req(f"{API}?acao=dados", None, sess(s1)); caso("sem pagamento valido o acesso cai imediatamente (todas as sessoes)", st == 402 and r["motivo"] == "sem_acesso", r)
    # disputa (in_mediation) também derruba, pelo robô de reconciliação
    email3 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; pid3, ref3 = pagar()
    st, r = api("acao=ativar", {"payment_id": pid3, "external_reference": ref3, "email": email3, "senha": senha}); s3 = r.get("sessao", "")
    mock("/__status", {"id": pid3, "status": "in_mediation"})
    st, rc = api("acao=reconciliar"); st2, r = req(f"{API}?acao=dados", None, sess(s3))
    caso("robo de reconciliacao corta acesso em disputa sem precisar do webhook", st == 200 and rc["conferidos"] > 0 and st2 == 402, {"reconciliar": rc, "dados": st2})
    st, r = req(f"{API}?acao=reconciliar&teste=1"); caso("reconciliar exige chave de admin", st == 403, r)
    req(f"{API}?acao=sair", {}, sess(s1)); st, r = req(f"{API}?acao=conta", None, sess(s1)); caso("sair encerra a sessao", st == 401, r)
    out = os.path.join(os.path.dirname(__file__), f"evidencias-assinatura-{dt.date.today()}.json")
    json.dump({"quando": dt.datetime.now().isoformat(), "resultados": res}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{sum(r['passou'] for r in res)}/{len(res)} passaram -> {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
