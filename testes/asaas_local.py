"""Plano anual no PIX (função radar-asaas) contra um Asaas falso, nesta máquina. Quem chama é testes/pagamento_local.py.
O Asaas falso segue a documentação da API v3: exige access_token e User-Agent, não devolve o QR na criação da cobrança e
responde os status PENDING, RECEIVED, OVERDUE e REFUNDED. As letras A a E são as do teste de aceite do pedido.
"""
import base64, datetime as dt, http.server, itertools, json, re, threading, time, urllib.parse

CHAVE, TOKEN = "$aact_hmlg_falsa", "tkn-9f3KqZ7xW2mB8vR4cL6pH1sD5gJ0yTnE"
CPF, CNPJ = "52998224725", "11222333000181"  # válidos só no dígito verificador
ids = itertools.count(1)


class Asaas(http.server.BaseHTTPRequestHandler):
    clientes, cobrancas, chamadas, falhar = {}, {}, [], [0]

    def responde(self, st, corpo):
        b = json.dumps(corpo).encode(); self.send_response(st); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)

    def trata(self):
        u = urllib.parse.urlsplit(self.path); q = dict(urllib.parse.parse_qsl(u.query)); p = re.sub(r"^/(sandbox|producao)/v3", "", u.path)
        c = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"); Asaas.chamadas.append((self.command, p, c))
        if Asaas.falhar[0] > 0: Asaas.falhar[0] -= 1; return self.responde(500, {})
        if self.headers.get("access_token") != CHAVE or not self.headers.get("User-Agent"): return self.responde(401, {"errors": [{"code": "invalid_access_token"}]})
        if p == "/customers" and self.command == "GET":
            d = [x for x in Asaas.clientes.values() if x["cpfCnpj"] == q.get("cpfCnpj") and q.get("email") in (None, x["email"])]
            return self.responde(200, {"data": d, "hasMore": False, "totalCount": len(d)})
        if p == "/customers":
            if c["cpfCnpj"] == "11111111111": return self.responde(400, {"errors": [{"code": "invalid_object", "description": "O CPF/CNPJ informado é inválido."}]})
            x = {**c, "id": f"cus_{next(ids):012d}", "deleted": False}; Asaas.clientes[x["id"]] = x; return self.responde(200, x)
        if p.startswith("/customers/"): return self.responde(200, Asaas.clientes[p.split("/")[2]])
        if p == "/payments":
            x = {**c, "id": f"pay_{next(ids):016d}", "status": "PENDING", "netValue": c["value"] - 1.99}; Asaas.cobrancas[x["id"]] = x; return self.responde(200, x)
        m = re.fullmatch(r"(?:/sandbox/payment|/payments)/(pay_\d+)(/\w+)?", p); x = m and Asaas.cobrancas.get(m[1])
        if not x: return self.responde(404, {})
        if m[2] == "/pixQrCode": return self.responde(200, {"encodedImage": base64.b64encode(b"\x89PNG").decode(), "payload": f"00020126-{x['id']}", "expirationDate": "2027-12-27 23:59:59"})
        if self.command == "DELETE": x["deleted"] = True; return self.responde(200, {"deleted": True, "id": x["id"]})
        if m[2] == "/confirm" and p.startswith("/sandbox/"): x["status"] = "RECEIVED"
        return self.responde(200, x)

    do_GET = do_POST = do_DELETE = trata
    def log_message(self, *a): pass


def testes(t, api, api_sandbox, api_valor, api_radar):
    """t = módulo pagamento_local; api = função com base de produção; api_sandbox = a mesma com base de sandbox; api_valor = produção com ASAAS_VALOR_TESTE_CENTAVOS=500."""
    sql, http_, caso = t.sql, t.http_, t.caso; adm = {"x-radar-admin": t.ADMIN}
    ip = lambda: {"x-forwarded-for": f"10.9.0.{next(ids)}"}
    criar = lambda email, base=api, h=None, **x: http_(f"{base}?acao=criar_pix", {"nome": "Maria Teste", "cpfCnpj": CPF, "email": email, **x}, {**ip(), **(h or {})})
    situacao = lambda r, base=api: http_(f"{base}?acao=status&pedido_id={r['pedido_id']}&token={r['token']}")
    aviso = lambda evento, pid, eid=None, base=api, token=TOKEN: http_(f"{base}?acao=webhook", {"id": eid or f"evt_{next(ids)}", "event": evento, "payment": {"id": pid}}, {"asaas-access-token": token})
    pedido = lambda r, campo: sql(f"select {campo} from radar.pedidos where id={r['pedido_id']}")
    pagar = lambda r, st="RECEIVED": Asaas.cobrancas[r["payment_id"]].update(status=st)
    meus = lambda e: [a for p, a in t.emails if p == e]
    dados = lambda e: http_(f"{api_radar}?acao=dados", None, t.sessao(e))[0]

    # A. criar_pix
    st, r = criar("ana@x.com", api_sandbox, adm, valor=5); cob = Asaas.cobrancas[r["payment_id"]]
    caso("A. sandbox: CPF valido e R$ 5 geram QR e payment_id; pedido pendente no banco", st == 200 and r["qr_image"] and r["copy_paste"] and r["expiracao"]
         and pedido(r, "gateway||'|'||tipo||'|'||estado||'|'||valor_centavos||'|'||payment_id||'|'||ambiente") == f"asaas|anual_pix|pendente|500|{r['payment_id']}|teste", {k: r[k] for k in ("pedido_id", "payment_id", "valor_centavos", "expiracao")})
    amanha = (dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))) + dt.timedelta(days=1)).date().isoformat()
    caso("A. cobranca no Asaas com os campos do pedido", (cob["billingType"], cob["value"], cob["dueDate"], cob["externalReference"], cob["description"]) == ("PIX", 5, amanha, f"radar:{r['pedido_id']}", "Licitações no Radar — plano anual (12 meses)"))
    caso("A. prazo mostrado ao cliente e o vencimento (amanha), nao o ano do QR", r["expiracao"] == f"{amanha} 23:59:59", r["expiracao"])
    st, r = criar("bia@x.com"); caso("A. producao cobra R$ 597,00", st == 200 and Asaas.cobrancas[r["payment_id"]]["value"] == 597 and pedido(r, "valor_centavos") == "59700"); bia = r
    st1, _ = criar("x@x.com", api_sandbox); st2, _ = criar("x@x.com", valor=5); caso("A. sandbox sem admin (503) e valor de teste sem admin (403) recusados", (st1, st2) == (503, 403), [st1, st2])
    ruins = [criar("x@x.com", nome="ab"), criar("x@x.com", cpfCnpj="123"), criar("sem-arroba"), criar("x@x.com", telefone="12"), criar("x@x.com", cpfCnpj="11111111111")]
    caso("A. nome, documento, e-mail e telefone ruins e CPF recusado pelo Asaas: 400", [s for s, _ in ruins] == [400] * 5, [b["motivo"] for _, b in ruins])
    n = len(Asaas.clientes); criar("bia@x.com", cpfCnpj="529.982.247-25"); n1 = len(Asaas.clientes); criar("outra@x.com"); criar("pj@x.com", cpfCnpj=CNPJ)
    caso("A. mesmo documento e e-mail reaproveitam o cliente; e-mail diferente cria outro", (n1, len(Asaas.clientes)) == (n, n + 2))
    fixo = {"x-forwarded-for": "10.8.0.1"}; sts = [http_(f"{api}?acao=criar_pix", {"nome": "Maria", "cpfCnpj": CPF, "email": "lim@y.com"}, fixo)[0] for _ in range(21)]
    caso("A. limite: 21a criacao do mesmo IP em 1 h recusada (429)", sts == [200] * 20 + [429], sts[-2:])
    caso("A. CPF e IP nao ficam no banco", sql(f"select count(*) from radar.registro where detalhe::text ~ '{CPF}|10[.]8[.]0[.]1'") == "0" and sql(f"select count(*) from radar.pedidos p where p::text ~ '{CPF}'") == "0")

    # C. token errado, D. status antes de pagar
    st1, _ = aviso("PAYMENT_RECEIVED", bia["payment_id"], "evt_c", token="errado"); st2, _ = http_(f"{api}?acao=webhook", {"event": "PAYMENT_RECEIVED"})
    caso("C. webhook com token errado ou sem token: 401, nada gravado, segue pendente", (st1, st2) == (401, 401) and sql("select count(*) from radar.eventos where id='asaas:evt_c'") == "0" and pedido(bia, "estado") == "pendente", [st1, st2])
    st, r = situacao(bia); caso("D. status antes de pagar: pendente", st == 200 and r == {"estado": "pendente", "conta_pronta": False}, r)
    caso("D. token de status errado: 404", situacao({**bia, "token": "0" * 8 + "-0000-0000-0000-" + "0" * 12})[0] == 404)

    # E. reconciliação sem pagamento
    sql(f"update radar.pedidos set criado=now()-interval '20 minutes' where id={bia['pedido_id']}")
    st, r = http_(f"{api}?acao=reconciliar", {}, adm); caso("E. reconciliar com pendente nao pago: nada muda", st == 200 and r["ok"] and r["conferidos"] == 1 and r["liberados"] == 0 and pedido(bia, "estado") == "pendente", r)
    caso("E. reconciliar sem chave de admin: 404", http_(f"{api}?acao=reconciliar", {})[0] == 404)

    # B. pagamento confirmado
    st, _ = aviso("PAYMENT_RECEIVED", bia["payment_id"], "evt_b0"); caso("B. aviso de pago com a API ainda em PENDING: 500, evento em aberto e sem acesso", st == 500 and sql("select processado from radar.eventos where id='asaas:evt_b0'") == "f" and pedido(bia, "estado") == "pendente")
    pagar(bia); st, _ = aviso("PAYMENT_RECEIVED", bia["payment_id"], "evt_b0")
    dias = float(pedido(bia, "extract(epoch from validade-now())/86400"))
    caso("B. PAYMENT_RECEIVED: pago, 365 dias, conta criada, 1 e-mail e painel aberto", st == 200 and pedido(bia, "estado") == "pago" and 364.9 < dias <= 365 and meus("bia@x.com") == ["Pagamento aprovado. Acesso liberado."] and dados("bia@x.com") == 200, {"dias": round(dias, 2), "emails": len(meus("bia@x.com"))})
    antes = pedido(bia, "validade"); st, rep = aviso("PAYMENT_RECEIVED", bia["payment_id"], "evt_b0")
    ts = [threading.Thread(target=aviso, args=("PAYMENT_CONFIRMED", bia["payment_id"])) for _ in range(5)]; [x.start() for x in ts]; [x.join() for x in ts]
    caso("B. reenvio do mesmo evento e 5 avisos simultaneos: nada duplica", rep.get("repetido") and pedido(bia, "validade") == antes and len(meus("bia@x.com")) == 1 and sql(f"select count(*) from radar.registro where tipo='venda_anual_pix' and detalhe->>'pid'='{bia['payment_id']}'") == "1")
    st, r = situacao(bia); caso("D. status depois de pagar: pago e conta pronta, sem CPF nem e-mail", r == {"estado": "pago", "conta_pronta": True}, r)
    st, r = criar("bia@x.com"); caso("B. quem ja tem o anual ativo nao paga de novo: 409", st == 409 and r["motivo"] == "ja_assinante")
    _, r = criar("sim@x.com", api_sandbox, adm); st, s = http_(f"{api_sandbox}?acao=simular_pagamento&payment_id={r['payment_id']}", {}, adm); aviso("PAYMENT_RECEIVED", r["payment_id"], base=api_sandbox)
    caso("B. pagamento simulado pelo endpoint de sandbox libera; em producao a rota nao existe", s["status"] == "RECEIVED" and pedido(r, "estado") == "pago" and http_(f"{api}?acao=simular_pagamento&payment_id={r['payment_id']}", {}, adm)[0] == 404)
    _, r = criar("mail@x.com"); pagar(r); t.email_status[0] = 500; st1, _ = aviso("PAYMENT_RECEIVED", r["payment_id"], "evt_m"); t.email_status[0] = 201; st2, _ = aviso("PAYMENT_RECEIVED", r["payment_id"], "evt_m")
    caso("B. e-mail falhou: acesso liberado, 500, e o reenvio manda uma vez", (st1, st2, len(meus("mail@x.com"))) == (500, 200, 1))
    _, r = criar("fora@y.com"); pagar(r); Asaas.falhar[0] = 1; t0 = time.time(); st1, _ = aviso("PAYMENT_RECEIVED", r["payment_id"], "evt_f"); seg = time.time() - t0; st2, _ = aviso("PAYMENT_RECEIVED", r["payment_id"], "evt_f")
    caso("B. Asaas fora do ar: 500 em menos de 10 s e o reenvio libera", (st1, st2, pedido(r, "estado")) == (500, 200, "pago") and seg < 10, f"{seg:.1f}s")
    _, r = criar("menor@x.com"); pagar(r); Asaas.cobrancas[r["payment_id"]]["value"] = 5; aviso("PAYMENT_RECEIVED", r["payment_id"]); caso("B. valor diferente do pedido nao libera", pedido(r, "estado") == "pendente")
    st1, _ = aviso("PAYMENT_OVERDUE", bia["payment_id"]); Asaas.cobrancas["pay_999"] = {"id": "pay_999", "status": "RECEIVED", "value": 9}; st2, _ = aviso("PAYMENT_RECEIVED", "pay_999")
    caso("B. outros eventos e cobranca de outro produto da conta: 200 e nada muda", (st1, st2) == (200, 200) and pedido(bia, "estado") == "pago")

    # valor de teste em produção e estorno parcial
    st1, x1 = criar("fora@z.com", api_valor); st2, r = criar("dono@z.com", api_valor, adm)
    caso("G. com o valor de teste ligado, publico e recusado (503) e so o admin cria, por R$ 5", (st1, x1["motivo"], st2) == (503, "vendas_ainda_fechadas", 200) and Asaas.cobrancas[r["payment_id"]]["value"] == 5)
    estornar = lambda r, *v: (Asaas.cobrancas[r["payment_id"]].update(refunds=[{"value": x, "status": s} for x, s in v]), aviso("PAYMENT_PARTIALLY_REFUNDED", r["payment_id"]))[1][0]
    pagar(r); aviso("PAYMENT_RECEIVED", r["payment_id"]); estornar(r, (1, "DONE"), (2.01, "CANCELLED")); meio = (pedido(r, "estado"), dados("dono@z.com")); st = estornar(r, (1, "DONE"), (2.01, "DONE"))
    caso("G. estorno parcial de R$ 1 mantem o acesso; R$ 3,01 (tudo menos a taxa) corta", meio == ("pago", 200) and (st, pedido(r, "estado"), dados("dono@z.com")) == (200, "reembolsado", 402), meio)

    # pedido de teste, conferência do valor e cobrança de outro negócio
    caso("H. pedido de R$ 5 fica marcado como teste; venda e checkout dele nao entram no ambiente real", pedido(r, "ambiente") == "teste" and sql(f"select count(*) from radar.registro where ambiente='real' and detalhe->>'pid'='{r['payment_id']}' and (tipo like 'venda%' or tipo like 'checkout%')") == "0")
    caso("H. estorno encerra a validade no banco", pedido(r, "validade <= now()") == "t")
    st1, _ = criar("", conferencia_de=r["pedido_id"]); st2, c = http_(f"{api}?acao=criar_pix", {"conferencia_de": r["pedido_id"]}, {**ip(), **adm})
    caso("H. conferencia: so admin, R$ 597,00, marcada como teste", (st1, st2) == (400, 200) and c["valor_centavos"] == 59700 and Asaas.cobrancas[c["payment_id"]]["value"] == 597 and pedido(c, "ambiente") == "teste")
    st1, _ = http_(f"{api}?acao=cancelar_teste&pedido_id={c['pedido_id']}", {}); st2, x = http_(f"{api}?acao=cancelar_teste&pedido_id={c['pedido_id']}", {}, adm); st3, _ = http_(f"{api}?acao=cancelar_teste&pedido_id={bia['pedido_id']}", {}, adm)
    caso("H. cancelar_teste apaga no Asaas e marca expirado; sem chave ou em pedido real: 404", (st1, st2, st3) == (404, 200, 404) and x["asaas"]["deleted"] is True and pedido(c, "estado") == "expirado" and situacao(c)[1]["estado"] == "expirado", x)
    st1, x = http_(f"{api}?acao=consultar&pedido_id={r['pedido_id']}", None, adm); st2, _ = http_(f"{api}?acao=consultar&pedido_id={r['pedido_id']}")
    caso("H. consultar devolve o estorno do Asaas, sem dado do cliente, so para admin", (st1, st2) == (200, 404) and x["asaas"]["refunds"] and "customer" not in x["asaas"], x)
    erros = sql("select count(*) from radar.registro where tipo='erro'"); n = len(Asaas.chamadas); Asaas.falhar[0] = 1; st, x = aviso("PAYMENT_RECEIVED", "pay_888", "evt_outro"); Asaas.falhar[0] = 0
    caso("I. evento de outro negocio: gravado, 200, sem chamar a API e sem contar erro", st == 200 and x["ignorado"] == "outro_negocio" and len(Asaas.chamadas) == n and sql("select processado from radar.eventos where id='asaas:evt_outro'") == "t" and sql("select count(*) from radar.registro where tipo='erro'") == erros, x)

    # J. mês avulso: R$ 59,90, 30 dias, sem renovação
    st, m = criar("mes@x.com", plano="mes"); cob = Asaas.cobrancas[m["payment_id"]]
    caso("J. mes avulso cobra R$ 59,90 com referencia radar:<pedido>", st == 200 and (cob["value"], cob["externalReference"], cob["description"]) == (59.9, f"radar:{m['pedido_id']}", "Licitações no Radar — 30 dias de acesso, sem renovação") and pedido(m, "tipo||'|'||valor_centavos||'|'||ambiente") == "mes_pix|5990|real", cob)
    antes = dados("mes@x.com"); pagar(m); aviso("PAYMENT_RECEIVED", m["payment_id"]); d = float(pedido(m, "extract(epoch from validade-now())/86400"))
    caso("J. sem pagar nao entra; pago abre o painel por 30 dias, com 1 e-mail que fala em 30 dias", antes in (401, 402) and dados("mes@x.com") == 200 and 29.9 < d <= 30 and len(meus("mes@x.com")) == 1 and "acesso de 30 dias" in t.corpos["mes@x.com"] and "plano anual" not in t.corpos["mes@x.com"], round(d, 2))
    _, c = http_(f"{api_radar}?acao=conta", None, t.sessao("mes@x.com")); caso("J. painel mostra o mes avulso, sem renovacao", c["ativo"] and c["pagamentos"][0]["tipo"] == "mes_pix" and not c["renovacao"], c["pagamentos"])
    st, x = criar("mes@x.com", plano="mes"); st2, _ = criar("mail@x.com", plano="mes"); caso("J. quem ja tem acesso (30 dias ou anual) nao paga o mes de novo: 409", (st, x["motivo"], st2) == (409, "ja_assinante", 409))
    _, an = criar("mes@x.com"); pagar(an); aviso("PAYMENT_RECEIVED", an["payment_id"]); d = float(pedido(an, "extract(epoch from validade-now())/86400"))
    caso("J. do mes para o anual: cobra R$ 597 e soma os dias que restam", Asaas.cobrancas[an["payment_id"]]["value"] == 597 and 394.9 < d <= 395, round(d, 2))
    _, f = criar("fim@x.com", plano="mes"); pagar(f); aviso("PAYMENT_RECEIVED", f["payment_id"]); sql(f"update radar.pedidos set validade=now()-interval '1 minute' where id={f['pedido_id']}")
    caso("J. passados os 30 dias o acesso termina sozinho e da para comprar outro", dados("fim@x.com") == 402 and criar("fim@x.com", plano="mes")[0] == 200)
    _, e = criar("est@x.com", plano="mes"); pagar(e); aviso("PAYMENT_RECEIVED", e["payment_id"]); meio = dados("est@x.com"); pagar(e, "REFUNDED"); aviso("PAYMENT_REFUNDED", e["payment_id"]); caso("J. reembolso do mes avulso corta o acesso", (meio, dados("est@x.com")) == (200, 402))
    _, q = criar("mpix@x.com", plano="mes"); pagar(q); Asaas.cobrancas[q["payment_id"]]["value"] = 5; aviso("PAYMENT_RECEIVED", q["payment_id"]); caso("J. valor diferente no mes avulso nao libera", pedido(q, "estado") == "pendente")
    st, z = criar("outro@x.com", plano="xyz"); caso("J. plano desconhecido vira anual, nunca um preco menor", z["valor_centavos"] == 59700)

    # K. entrada na mesma tela depois do PIX pago
    entrar = lambda r, **x: http_(f"{api}?acao=entrar_pix", {"pedido_id": r["pedido_id"], "token": r["token"], "entrada": r.get("entrada"), **x})
    _, k = criar("nova@k.com", plano="mes"); st0, _ = entrar(k); caso("K. antes de pagar o codigo nao abre nada e continua valendo", st0 == 403 and len(k["entrada"]) == 64)
    pagar(k); aviso("PAYMENT_RECEIVED", k["payment_id"]); ruim = [entrar(k, entrada="0" * 64)[0], entrar(k, entrada=None)[0], entrar(k, token=bia["token"])[0]]
    rs = []; ts = [threading.Thread(target=lambda: rs.append(entrar(k))) for _ in range(5)]; [x.start() for x in ts]; [x.join() for x in ts]; ok = [b for s, b in rs if s == 200]
    caso("K. sem o codigo certo: 403; com ele, 5 pedidos juntos abrem uma sessao so", ruim == [403] * 3 and len(ok) == 1 and http_(f"{api_radar}?acao=dados", None, {"x-radar-sessao": ok[0]["sessao"]})[0] == 200 and entrar(k)[0] == 403, [ruim, sorted(s for s, _ in rs)])
    caso("K. o codigo nao fica no banco e o e-mail com o link continua saindo", sql(f"select count(*) from radar.eventos where corpo::text ~ '{k['entrada']}'") == "0" and len(meus("nova@k.com")) == 1)
    link = re.search(r"[?]k=([0-9a-f]{64})", t.corpos["nova@k.com"])[1]; http_(f"{api_radar}?acao=entrar_link", {"k": link}); caso("K. o dono do e-mail entra pelo link e a sessao da tela cai", http_(f"{api_radar}?acao=dados", None, {"x-radar-sessao": ok[0]["sessao"]})[0] == 401)
    sql("insert into radar.contas (email, ultimo_login) values ('jatem@k.com', now())"); _, k2 = criar("jatem@k.com"); pagar(k2); aviso("PAYMENT_RECEIVED", k2["payment_id"]); caso("K. conta que ja teve login nao recebe codigo nem entra pela tela", "entrada" not in k2 and entrar(k2, entrada="a" * 64)[0] == 403 and len(meus("jatem@k.com")) == 1)
    abre = lambda e, status, pago: sql(f"insert into radar.contas (email) values ('{e}'); insert into radar.assinaturas (conta_id, ref, status) select id, '{e}', '{status}' from radar.contas where email='{e}'; insert into radar.pedidos (payment_id, ramo, uf, tipo, conta_id, status_pagamento, estado, ref) select '{e}', 'assinatura', 'BR', 'assinatura', id, '{pago}', '{'recusado' if pago == 'rejected' else 'reembolsado'}', '{e}' from radar.contas where email='{e}'")
    abre("recusado@k.com", "authorized", "rejected"); _, k3 = criar("recusado@k.com", plano="mes"); s0 = entrar(k3)[0]; pagar(k3); aviso("PAYMENT_RECEIVED", k3["payment_id"])
    caso("K. cartao recusado e depois PIX: entra pela tela, so depois de pago e uma vez", s0 == 403 and len(k3.get("entrada", "")) == 64 and entrar(k3)[0] == 200 and entrar(k3)[0] == 403)
    abre("japagou@k.com", "cancelled", "refunded"); _, k6 = criar("japagou@k.com", plano="mes"); caso("K. conta que ja teve pagamento aprovado: so pelo e-mail", "entrada" not in k6)
    _, k7 = criar("meio@k.com"); sql("insert into radar.contas (email, ultimo_login) values ('meio@k.com', now())"); pagar(k7); aviso("PAYMENT_RECEIVED", k7["payment_id"])
    caso("K. conta usada depois de gerar o PIX: so pelo e-mail", pedido(k7, "estado") == "pago" and entrar(k7)[0] == 403)
    _, k4 = criar("tarde@k.com"); pagar(k4); aviso("PAYMENT_RECEIVED", k4["payment_id"]); sql(f"update radar.eventos set recebido=now()-interval '61 minutes' where id='entrada-pix:{k4['pedido_id']}'"); caso("K. codigo com mais de 1 hora nao vale", entrar(k4)[0] == 403)
    _, k5 = criar("volta@k.com"); pagar(k5); aviso("PAYMENT_RECEIVED", k5["payment_id"]); pagar(k5, "REFUNDED"); aviso("PAYMENT_REFUNDED", k5["payment_id"]); caso("K. pagamento reembolsado nao abre", entrar(k5)[0] == 403)

    # webhook perdido, estorno e contestação, e o trilho do Mercado Pago intacto
    _, r = criar("perdido@x.com"); pagar(r); sql(f"update radar.pedidos set criado=now()-interval '20 minutes' where id={r['pedido_id']}"); _, x = http_(f"{api}?acao=reconciliar", {}, adm)
    caso("E. webhook perdido: reconciliar libera e manda 1 e-mail", x["liberados"] == 1 and pedido(r, "estado") == "pago" and len(meus("perdido@x.com")) == 1, x)
    pagar(bia, "REFUNDED"); aviso("PAYMENT_REFUNDED", bia["payment_id"]); aviso("PAYMENT_CHARGEBACK_REQUESTED", r["payment_id"])
    caso("Estorno e contestacao cortam o acesso", (pedido(bia, "estado"), dados("bia@x.com"), pedido(r, "estado"), dados("perdido@x.com")) == ("reembolsado", 402, "reembolsado", 402))
    _, c = http_(f"{api_radar}?acao=conta", None, t.sessao("mail@x.com")); caso("Painel mostra o pagamento anual, sem renovacao e sem botao de reembolso do Mercado Pago", [(p["tipo"], p["estado"], p["pode_reembolsar"]) for p in c["pagamentos"]] == [("anual_pix", "pago", False)] and not c["renovacao"], c["pagamentos"])
    n = sql("select count(*) from radar.pedidos where gateway='asaas' and estado='pago'"); st, x = http_(f"{api_radar}?acao=reconciliar", {}, adm)
    caso("Reconciliacao do Mercado Pago nao toca nos pedidos do Asaas", st == 200 and sql("select count(*) from radar.pedidos where gateway='asaas' and estado='pago'") == n, x)
    caso("Vendas seguem abertas depois dos testes", sql("select valor from radar.config where chave='pausado'") == "false")
