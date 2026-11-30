"""Testes ponta a ponta da ASSINATURA COM RENOVAÇÃO AUTOMÁTICA (R$ 59,90/mês no cartão, Mercado Pago preapproval)
contra o servidor publicado, em ambiente de teste (Mercado Pago simulado, nada de dinheiro). Cobre: checkout, volta do MP,
login por link no e-mail, painel, cobrança mensal automática, cancelamento da renovação, corte imediato por
chargeback, disputa e reembolso, robô de reconciliação.
Antes de rodar de novo: o Supabase limita chamadas função->função (o simulador do MP é uma função), então a conferência
diária no ambiente de teste estoura com muitos dados antigos. Envelheça os dados de teste antes (SQL no Supabase):
  update radar.assinaturas set status='cancelled', atualizado=now()-interval '60 days' where ambiente='teste';
  update radar.pedidos set criado=criado-interval '300 days' where ambiente='teste' and criado > now()-interval '200 days';
Uso: RADAR_ADMIN=... python testes/e2e_assinatura.py  -> testes/evidencias-assinatura-<data>.json
"""
import datetime as dt, hashlib, hmac, json, os, sys, time

sys.path.insert(0, os.path.dirname(__file__))
from e2e import API, A, SEG, req, mock, api  # mesmas ajudas do teste da planilha

res = []
PRECO = 5990


def caso(nome, ok, evid):
    res.append({"teste": nome, "passou": bool(ok), "evidencia": evid}); print(("PASSOU " if ok else "FALHOU ") + nome, flush=True)


def sess(t): return {"x-radar-sessao": t}


def webhook(tipo, data_id):
    rid = f"req-{data_id}-{time.time_ns()}"; ts = str(int(time.time()))
    sig = hmac.new(SEG["segredo_teste"].encode(), f"id:{str(data_id).lower()};request-id:{rid};ts:{ts};".encode(), hashlib.sha256).hexdigest()
    return req(f"{API}?acao=webhook&teste=1&data.id={data_id}&type={tipo}", {"type": tipo, "data": {"id": data_id}}, {"x-signature": f"ts={ts},v1={sig}", "x-request-id": rid, **A})


def assinar(email):
    st, r = api(f"acao=assinar&redir=0&email={email}"); return st, r, r.get("preapproval_id", "")


def entrar_por_link(email):
    st, r = api("acao=entrar", {"email": email}); k = r.get("k", "")
    st2, r2 = req(f"{API}?acao=entrar_link", {"k": k}); return r2.get("sessao", ""), (st, r, st2, r2)


def main():
    email = f"teste-{os.urandom(4).hex()}@exemplo.invalid"
    st, r = api("acao=assinar&redir=0&email=nao-e-email"); caso("e-mail invalido recusado antes de cobrar", st == 422 and r["motivo"] == "email_invalido", r)
    st, r, pre = assinar(email); n0 = r.get("n", "")
    caso("checkout cria assinatura mensal no MP e devolve link do cartao", st == 200 and r["ok"] and "subscriptions/checkout" in r["link"], r)
    pa = mock(f"/preapproval/{pre}", None)[1]
    caso("assinatura pede R$ 59,90 por mes, recorrente, com o e-mail do cliente",
         pa["auto_recurring"] == {"frequency": 1, "frequency_type": "months", "transaction_amount": 59.9, "currency_id": "BRL"} and pa["payer_email"] == email, pa)
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre, "n": n0}, A)
    caso("voltar do MP antes do cartao ser confirmado nao entrega sessao (fica aguardando)", st == 200 and r.get("aguardando") and "sessao" not in r, r)
    # sessao direta so para o navegador que iniciou o checkout (codigo n)
    e7 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, r7, pre7 = assinar(e7)
    c7 = mock("/__cobrar", {"preapproval_id": pre7})[1]; webhook("subscription_authorized_payment", c7["authorized_payment_id"])
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre7, "n": "0" * 32}, A)
    caso("volta do MP sem o codigo do navegador nao entrega sessao (so link no e-mail)", st == 200 and r.get("ja_ativado") and "sessao" not in r, r)
    # 1a cobranca no cartao (cliente cadastrou o cartao) -> aviso do MP
    c1 = mock("/__cobrar", {"preapproval_id": pre})[1]; pid1 = str(c1["payment"]["id"])
    st, w = webhook("subscription_authorized_payment", c1["authorized_payment_id"]); caso("webhook de cobranca mensal aceito", st == 200 and w["ok"], w)
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre, "n": n0}, A); s0 = r.get("sessao", "")
    caso("volta do MP com cartao autorizado entrega sessao a conta nova", st == 200 and bool(s0), {k: v for k, v in r.items() if k != "sessao"})
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre, "n": n0}, A); caso("a volta do MP entrega sessao uma vez so", st == 200 and r.get("ja_ativado") and "sessao" not in r, r)
    # cartao autorizado mas 1a cobranca recusada: entra, mas sem editais
    e5 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, r5, pre5 = assinar(e5)
    c0 = mock("/__cobrar", {"preapproval_id": pre5, "status": "rejected"})[1]; webhook("subscription_authorized_payment", c0["authorized_payment_id"])
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre5, "n": r5["n"]}, A); st2, d = req(f"{API}?acao=dados", None, sess(r.get("sessao", "")))
    caso("voltar do MP sem cobranca aprovada nao libera os editais", st == 200 and r.get("sessao") and st2 == 402 and d["motivo"] == "sem_acesso", {"dados": d})
    st, d = req(f"{API}?acao=dados", None, sess(s0)); caso("cobranca aprovada libera o painel com editais", st == 200 and d["ok"] and len(d["ramos"]) > 0, {"st": st, "ramos": len(d.get("ramos", []))})
    st, c = req(f"{API}?acao=conta", None, sess(s0))
    caso("minha conta mostra renovacao automatica e proxima cobranca", st == 200 and c["renovacao"]["status"] == "authorized" and c["renovacao"]["proximo_pagamento"], c.get("renovacao"))
    # login por link no e-mail (sem senha)
    st, r = api("acao=entrar", {"email": "ninguem-" + email}); caso("pedir link para e-mail sem conta da a mesma resposta (nao revela contas)", st == 200 and "k" not in r, r)
    s1, ev = entrar_por_link(email); caso("link do e-mail entra no painel", bool(s1), {"pedido": ev[1].get("mensagem"), "entrar_link": ev[2]})
    st, r = req(f"{API}?acao=entrar_link", {"k": ev[1].get("k", "")}); caso("link de acesso funciona uma vez so", st == 401 and r["motivo"] == "link_invalido", r)
    st, r = req(f"{API}?acao=entrar_link", {"k": "0" * 64}); caso("link inventado recusado", st == 401, r)
    # 2o mes: cobranca automatica sem o cliente fazer nada
    c2 = mock("/__cobrar", {"preapproval_id": pre})[1]; pid2 = str(c2["payment"]["id"])
    webhook("subscription_authorized_payment", c2["authorized_payment_id"])
    st, c = req(f"{API}?acao=conta", None, sess(s1))
    caso("renovacao do mes seguinte entra sozinha na conta", sum(1 for p in c["pagamentos"] if p["status_pagamento"] == "approved") == 2, [p["payment_id"] for p in c["pagamentos"]])
    # chargeback no 2o pagamento: o MP avisa (payment) e o pagamento deixa de valer
    mock("/__status", {"id": pid2, "status": "charged_back"}); webhook("payment", pid2)
    st, c = req(f"{API}?acao=conta", None, sess(s1)); p2 = next(p for p in c["pagamentos"] if p["payment_id"] == pid2)
    caso("chargeback derruba o pagamento na hora (webhook)", p2["estado"] == "reembolsado" and p2["status_pagamento"] == "charged_back", p2)
    st, r = req(f"{API}?acao=dados", None, sess(s1)); caso("com o 1o pagamento ainda valido, acesso continua", st == 200, {"st": st})
    # reembolso pedido pelo assinante: acesso termina e a renovacao e cancelada
    st, r = req(f"{API}?acao=reembolso_assinatura", {"payment_id": pid1}); caso("reembolso exige sessao", st == 401, r)
    st, r = req(f"{API}?acao=reembolso_assinatura", {"payment_id": pid1}, sess(s1)); caso("assinante pede reembolso em ate 7 dias", st == 200 and r["ok"], r)
    st, r = req(f"{API}?acao=dados", None, sess(s1)); caso("sem pagamento valido o acesso cai imediatamente", st == 402 and r["motivo"] == "sem_acesso", r)
    pa = mock(f"/preapproval/{pre}", None)[1]; caso("reembolso tambem cancela a renovacao no MP (nao cobra mais)", pa["status"] == "cancelled", {"status": pa["status"]})
    # cancelar renovacao sem reembolso: acesso continua ate o fim do periodo pago
    email2 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, _, pre2 = assinar(email2)
    c3 = mock("/__cobrar", {"preapproval_id": pre2})[1]; webhook("subscription_authorized_payment", c3["authorized_payment_id"])
    s2, _ = entrar_por_link(email2)
    st, r = req(f"{API}?acao=cancelar", {}, sess(s2)); st2, d = req(f"{API}?acao=dados", None, sess(s2))
    pa2 = mock(f"/preapproval/{pre2}", None)[1]
    caso("cancelar renovacao para as cobrancas e mantem o acesso ate o fim do mes pago", st == 200 and pa2["status"] == "cancelled" and st2 == 200, {"cancelar": r.get("mensagem"), "dados": st2})
    # seguranca: alguem assina com o e-mail de um cliente que ja entrou -> nao ganha sessao na conta dele
    _, rx, prx = assinar(email2); c6 = mock("/__cobrar", {"preapproval_id": prx, "status": "rejected"})[1]
    webhook("subscription_authorized_payment", c6["authorized_payment_id"])
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": prx, "n": rx["n"]}, A)
    caso("e-mail de outra pessoa no checkout nao entra na conta dela (manda link ao dono)", st == 200 and r.get("ja_ativado") and "sessao" not in r, r)
    # disputa (in_mediation) derruba pelo robo de reconciliacao, sem webhook
    email3 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, _, pre3 = assinar(email3)
    c4 = mock("/__cobrar", {"preapproval_id": pre3})[1]; pid4 = str(c4["payment"]["id"])
    st, rc = api("acao=reconciliar"); s3, _ = entrar_por_link(email3)
    st2, _ = req(f"{API}?acao=dados", None, sess(s3)); caso("robo de reconciliacao acha cobranca cujo aviso se perdeu", st == 200 and st2 == 200, {"reconciliar": rc, "dados": st2})
    mock("/__status", {"id": pid4, "status": "in_mediation"}); st, rc = api("acao=reconciliar"); st2, _ = req(f"{API}?acao=dados", None, sess(s3))
    caso("robo de reconciliacao corta acesso em disputa sem precisar do webhook", st == 200 and st2 == 402, {"reconciliar": rc, "dados": st2})
    st, r = req(f"{API}?acao=reconciliar&teste=1"); caso("reconciliar exige chave de admin", st == 403, r)
    # valor diferente do preco nao libera
    email4 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, _, pre4 = assinar(email4)
    c5 = mock("/__cobrar", {"preapproval_id": pre4, "valor": 1.0})[1]; webhook("subscription_authorized_payment", c5["authorized_payment_id"])
    s4, _ = entrar_por_link(email4); st, r = req(f"{API}?acao=dados", None, sess(s4)); caso("cobranca com valor diferente de R$ 59,90 nao libera", st == 402, r)
    st, r = req(f"{API}?acao=webhook&teste=1&data.id=1&type=payment", {"type": "payment"}, {"x-signature": "ts=1,v1=errado", "x-request-id": "x", **A})
    caso("webhook com assinatura falsa recusado", st == 401, r)
    # pre-sequestro: alguem assina com e-mail novo de outra pessoa; quando o dono entra pelo link do e-mail, a sessao do intruso cai
    e6 = f"teste-{os.urandom(4).hex()}@exemplo.invalid"; _, r6, pre6 = assinar(e6)
    c8 = mock("/__cobrar", {"preapproval_id": pre6})[1]; webhook("subscription_authorized_payment", c8["authorized_payment_id"])
    st, r = req(f"{API}?acao=ativar&teste=1", {"preapproval_id": pre6, "n": r6["n"]}, A); sa = r.get("sessao", "")
    sv, _ = entrar_por_link(e6); st, r = req(f"{API}?acao=conta", None, sess(sa)); st2, _ = req(f"{API}?acao=conta", None, sess(sv))
    caso("1o login pelo link do e-mail derruba sessoes abertas antes (intruso sai)", bool(sa) and st == 401 and st2 == 200, {"intruso": st, "dono": st2})
    req(f"{API}?acao=sair", {}, sess(s1)); st, r = req(f"{API}?acao=conta", None, sess(s1)); caso("sair encerra a sessao", st == 401, r)
    out = os.path.join(os.path.dirname(__file__), f"evidencias-assinatura-{dt.date.today()}.json")
    json.dump({"quando": dt.datetime.now().isoformat(), "resultados": res}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{sum(r['passou'] for r in res)}/{len(res)} passaram -> {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
