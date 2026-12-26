// SIMULADOR de Mercado Pago, usado SOMENTE nos testes (ambiente "teste"). Não movimenta dinheiro.
// Imita as rotas usadas: POST /checkout/preferences, GET /v1/payments/:id, /v1/payments/search, POST /v1/payments/:id/refunds, /preapproval (POST/GET/PUT), GET /authorized_payments/:id.
// Ajudantes de teste: POST /__pagar {ref, valor, status}, /__cobrar {preapproval_id, status?, valor?}, /__status {id, status}, /__falhar {vezes}.
import postgres from "npm:postgres@3.4.5";
const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { max: 2, prepare: false });
const j = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { "Content-Type": "application/json" } });

Deno.serve(async (req) => {
  const [tk] = await sql`select valor #>> '{}' v from radar.config where chave='mock_token'`; // token aleatório só no banco
  if (!tk?.v || req.headers.get("authorization") !== `Bearer ${tk.v}`) return j({ message: "unauthorized" }, 401);
  const p = new URL(req.url).pathname.replace(/^.*radar-mpmock/, "");
  const [falha] = await sql`select corpo from radar.mp_mock where id='__falhar'`;
  if (falha && falha.corpo.vezes > 0 && !p.startsWith("/__")) { // falha de provedor injetada
    await sql`update radar.mp_mock set corpo=jsonb_set(corpo,'{vezes}',to_jsonb((corpo->>'vezes')::int-1)) where id='__falhar'`;
    return j({ message: "simulated outage" }, 503);
  }
  if (req.method === "POST" && p === "/checkout/preferences") {
    const b = await req.json(); const id = "pref-teste-" + crypto.randomUUID().slice(0, 8);
    await sql`insert into radar.mp_mock values (${id}, ${sql.json(b)})`;
    return j({ id, init_point: `https://simulador.invalid/checkout/${id}` }, 201);
  }
  if (req.method === "POST" && p === "/__pagar") {
    const b = await req.json(); const id = String(Date.now()) + Math.floor(Math.random() * 1000);
    const valor = Number(b.valor), taxa = Math.round(valor * 0.0099 * 100) / 100;
    const pay = { id: Number(id), status: b.status ?? "approved", transaction_amount: valor, external_reference: b.ref, payer: { email: "comprador-teste@exemplo.invalid" },
      fee_details: [{ type: "mercadopago_fee", amount: taxa }], transaction_details: { net_received_amount: Math.round((valor - taxa) * 100) / 100 },
      money_release_date: b.liberacao ?? new Date().toISOString() };
    await sql`insert into radar.mp_mock values (${"pay-" + id}, ${sql.json(pay)})`;
    return j(pay, 201);
  }
  if (req.method === "POST" && p === "/__status") { // simula chargeback/disputa: muda o status de um pagamento já feito
    const b = await req.json();
    await sql`update radar.mp_mock set corpo = corpo || ${sql.json({ status: String(b.status) })} where id=${"pay-" + String(b.id)}`;
    return j({ ok: true });
  }
  if (req.method === "POST" && p === "/__falhar") { const b = await req.json(); await sql`insert into radar.mp_mock values ('__falhar', ${sql.json({ vezes: b.vezes })}) on conflict (id) do update set corpo=excluded.corpo`; return j({ ok: true }); }
  // ---- Assinaturas (preapproval): criar, ler, cancelar; /__cobrar simula a cobrança mensal no cartão.
  const q = new URL(req.url).searchParams;
  if (req.method === "POST" && p === "/preapproval") {
    const b = await req.json(); const id = "pre" + crypto.randomUUID().replaceAll("-", "").slice(0, 20);
    const cabecalhos = Object.fromEntries(["x-meli-session-id", "x-device-session-id", "x-idempotency-key"].map((h) => [h, req.headers.get(h)]));
    if (cabecalhos["x-idempotency-key"]) { // mesma chave e mesmo pagador: devolve a assinatura já criada (é o que se espera do MP; não documentado para /preapproval)
      const [ja] = await sql`select corpo from radar.mp_mock where id like 'pre-%' and corpo->'cabecalhos'->>'x-idempotency-key'=${cabecalhos["x-idempotency-key"]} and corpo->>'payer_email'=${b.payer_email}`;
      if (ja) return j(ja.corpo);
    }
    const pa = { id, status: "pending", external_reference: b.external_reference, payer_email: b.payer_email, auto_recurring: b.auto_recurring, back_url: b.back_url, cabecalhos, cancelamentos: 0,
      init_point: `https://simulador.invalid/subscriptions/checkout?preapproval_id=${id}`, next_payment_date: null };
    await sql`insert into radar.mp_mock values (${"pre-" + id}, ${sql.json(pa)})`; return j(pa, 201);
  }
  let m = p.match(/^\/preapproval\/([\w-]+)$/);
  if (m && req.method === "GET") { const [r] = await sql`select corpo from radar.mp_mock where id=${"pre-" + m[1]}`; return r ? j(r.corpo) : j({ message: "not found" }, 404); }
  if (m && req.method === "PUT") { const b = await req.json(); await sql`update radar.mp_mock set corpo = corpo || ${sql.json({ status: String(b.status) })} || jsonb_build_object('cancelamentos', coalesce((corpo->>'cancelamentos')::int,0) + 1) where id=${"pre-" + m[1]}`; return j({ id: m[1], status: b.status }); }
  if (req.method === "POST" && p === "/__cobrar") { // cliente autorizou o cartão (1ª vez) ou chegou o mês: assinatura authorized + pagamento novo
    const b = await req.json(); const [r] = await sql`select corpo from radar.mp_mock where id=${"pre-" + b.preapproval_id}`;
    if (!r) return j({ message: "not found" }, 404);
    await sql`update radar.mp_mock set corpo = corpo || ${sql.json({ status: "authorized", next_payment_date: new Date(Date.now() + 30 * 8.64e7).toISOString() })} where id=${"pre-" + b.preapproval_id}`;
    const id = String(Date.now()) + Math.floor(Math.random() * 1000), valor = Number(b.valor ?? r.corpo.auto_recurring.transaction_amount);
    const pay = { id: Number(id), status: b.status ?? "approved", transaction_amount: valor, external_reference: r.corpo.external_reference, date_approved: new Date().toISOString(),
      payer: { email: r.corpo.payer_email }, fee_details: [{ type: "mercadopago_fee", amount: Math.round(valor * 0.0499 * 100) / 100 }], money_release_date: new Date().toISOString() };
    await sql`insert into radar.mp_mock values (${"pay-" + id}, ${sql.json(pay)})`;
    const apId = "ap" + id; await sql`insert into radar.mp_mock values (${"ap-" + apId}, ${sql.json({ id: apId, preapproval_id: b.preapproval_id, payment: { id: Number(id), status: pay.status } })})`;
    return j({ payment: pay, authorized_payment_id: apId }, 201);
  }
  m = p.match(/^\/authorized_payments\/([\w-]+)$/);
  if (m && req.method === "GET") { const [r] = await sql`select corpo from radar.mp_mock where id=${"ap-" + m[1]}`; return r ? j(r.corpo) : j({ message: "not found" }, 404); }
  if (req.method === "GET" && p === "/v1/payments/search") {
    const rs = await sql`select corpo from radar.mp_mock where id like 'pay-%' and corpo->>'external_reference'=${q.get("external_reference") ?? ""} order by id desc`;
    return j({ results: rs.map((r: any) => r.corpo) });
  }
  m = p.match(/^\/v1\/payments\/(\d+)$/);
  if (req.method === "GET" && m) { const [r] = await sql`select corpo from radar.mp_mock where id=${"pay-" + m[1]}`; return r ? j(r.corpo) : j({ message: "Payment not found" }, 404); }
  m = p.match(/^\/v1\/payments\/(\d+)\/refunds$/);
  if (req.method === "POST" && m) {
    const idem = req.headers.get("x-idempotency-key") ?? "";
    const novo = await sql`insert into radar.mp_mock values (${"ref-" + idem}, ${sql.json({ payment: m[1] })}) on conflict do nothing returning id`;
    if (novo.length) await sql`update radar.mp_mock set corpo = corpo || '{"status":"refunded"}' where id=${"pay-" + m[1]}`;
    const [{ n }] = await sql`select count(*)::int n from radar.mp_mock where corpo->>'payment'=${m[1]}`;
    return j({ id: idem, payment_id: Number(m[1]), status: "approved", estornos_registrados: n }, 201);
  }
  return j({ message: "not found" }, 404);
});
