// Radar de Licitações — venda e entrega sem atendimento humano.
// Rotas (?acao=): previa, comprar, entrega, baixar, corrigir, reembolso, webhook | admin: salvar, painel, pausar
// Pagamento: Mercado Pago (Checkout Pro). Confirmação só pela API do MP, nunca por comprovante enviado pelo comprador.
import postgres from "npm:postgres@3.4.5";

const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { max: 3, prepare: false });
const SITE = Deno.env.get("RADAR_SITE") ?? "https://arthcarvalho-blip.github.io/radar-licitacoes";
const SELF = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar";
const MP = { real: { base: "https://api.mercadopago.com", token: Deno.env.get("MP_ACCESS_TOKEN") ?? "", segredo: Deno.env.get("MP_WEBHOOK_SECRET") ?? "" },
             teste: { base: "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-mpmock", token: "", segredo: "" } }; // simulador; token e segredo vêm do banco
const RAMOS: Record<string, string> = { limpeza: "Material de limpeza", epi: "EPI", escritorio: "Material de escritório e expediente",
  alimentos: "Gêneros alimentícios", construcao: "Material de construção", informatica: "Equipamentos e material de informática",
  uniformes: "Uniformes e fardamento", mobiliario: "Mobiliário" };
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const FRESCOR_H = 36, PRAZO_REEMBOLSO_D = 7, MAX_CORRECOES = 1, MAX_PEDIDOS_MIN = 30;
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, x-radar-admin", "Access-Control-Allow-Methods": "GET, POST, OPTIONS" };

type Amb = "real" | "teste";
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json; charset=utf-8" } });
const recusa = (motivo: string, msg: string, s = 422) => json({ ok: false, motivo, mensagem: msg }, s);

async function cfg(k: string) { const [r] = await sql`select valor from radar.config where chave=${k}`; return r?.valor; }
async function registrar(tipo: string, detalhe: unknown, amb: Amb = "real", custo = 0) {
  await sql`insert into radar.registro (tipo, detalhe, ambiente, custo_centavos) values (${tipo}, ${sql.json(detalhe as any)}, ${amb}, ${custo})`;
  if (tipo === "erro") { // pausa automática: erros demais na última hora
    const [{ n }] = await sql`select count(*)::int n from radar.registro where tipo='erro' and ambiente=${amb} and quando > now() - interval '1 hour'`;
    if (amb === "real" && n >= Number(await cfg("max_erros_hora") ?? 20)) {
      await sql`update radar.config set valor='true', atualizado=now() where chave='pausado'`;
      await sql`insert into radar.registro (tipo, detalhe) values ('pausa_automatica', ${sql.json({ erros_hora: n })})`;
    }
  }
}
async function relatorio(ramo: string, gerado?: string) {
  const [r] = gerado ? await sql`select * from radar.relatorios where ramo=${ramo} and gerado=${gerado}`
                     : await sql`select * from radar.relatorios where ramo=${ramo} order by gerado desc limit 1`;
  return r;
}
const fresco = (r: any) => r && (Date.now() - new Date(r.gerado).getTime()) / 3.6e6 <= FRESCOR_H;
const daUf = (r: any, uf: string) => (r?.linhas ?? []).filter((l: any) => uf === "BR" || l.uf === uf);

// Viabilidade antes da cobrança: só vende o que existe, está fresco e tem conteúdo.
async function viavel(ramo: string, uf: string) {
  if (!RAMOS[ramo]) return { erro: ["ramo_fora_do_catalogo", `Não atendemos "${ramo}". Ramos disponíveis: ${Object.keys(RAMOS).join(", ")}.`] };
  if (uf !== "BR" && !UFS.includes(uf)) return { erro: ["uf_invalida", "UF inválida. Use a sigla (ex.: SP) ou BR para o país todo."] };
  if ((await cfg("pausado")) === true) return { erro: ["vendas_pausadas", "Vendas pausadas temporariamente. Nada foi cobrado."] };
  const r = await relatorio(ramo);
  if (!fresco(r)) return { erro: ["relatorio_desatualizado", "O relatório de hoje ainda não foi gerado. Nada foi cobrado; tente após as 9h."] };
  const n = daUf(r, uf).length;
  if (n === 0) return { erro: ["sem_editais", `Nenhum edital aberto de ${RAMOS[ramo]} em ${uf} hoje. Não cobramos por relatório vazio.`] };
  return { r, n };
}

async function mp(amb: Amb, metodo: string, caminho: string, corpo?: unknown, idem?: string) {
  const c = amb === "teste" ? { base: MP.teste.base, token: String(await cfg("mock_token") ?? "") } : MP.real;
  if (!c.base || !c.token) throw new Error(`mp_${amb}_nao_configurado`);
  const h: Record<string, string> = { Authorization: `Bearer ${c.token}`, "Content-Type": "application/json" };
  if (idem) h["X-Idempotency-Key"] = idem;
  for (let t = 0; t < 3; t++) { // tentativas limitadas com espera
    const res = await fetch(c.base + caminho, { method: metodo, headers: h, body: corpo ? JSON.stringify(corpo) : undefined });
    if (res.status < 500) { const b = await res.json().catch(() => ({})); if (!res.ok) throw new Error(`mp_${res.status}: ${JSON.stringify(b).slice(0, 200)}`); return b; }
    await new Promise((ok) => setTimeout(ok, 800 * 2 ** t));
  }
  throw new Error("mp_indisponivel");
}

async function hmac(segredo: string, texto: string) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(segredo), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(texto)))].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const sha = async (t: string) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");

// Atualiza o pedido com o estado do dinheiro lido no MP (aprovado, taxa, líquido, data de liberação, estorno).
async function sincronizar(amb: Amb, pid: string) {
  const p = await mp(amb, "GET", `/v1/payments/${encodeURIComponent(pid)}`);
  const taxa = Math.round(((p.fee_details ?? []).reduce((s: number, f: any) => s + (f.amount ?? 0), 0)) * 100);
  const liquido = Math.round((p.transaction_details?.net_received_amount ?? (p.transaction_amount - taxa / 100)) * 100);
  await sql`update radar.pedidos set status_pagamento=${p.status}, taxa_centavos=${taxa}, liquido_centavos=${liquido},
            liberacao=${p.money_release_date ?? null}, estado = case when ${p.status} in ('refunded','charged_back') then 'reembolsado' else estado end,
            atualizado=now() where payment_id=${String(p.id)} and ambiente=${amb}`;
  return p;
}

async function rota(req: Request, url: URL) {
  const acao = url.searchParams.get("acao") ?? "";
  const chaveAdm = req.headers.get("x-radar-admin") ?? "";
  const admin = chaveAdm.length >= 32 && (await sha(chaveAdm)) === (await cfg("admin_sha")); // só o hash fica no banco
  const amb: Amb = url.searchParams.get("teste") === "1" ? "teste" : "real";
  if (amb === "teste" && !admin) return recusa("so_admin", "Modo de teste exige chave.", 403);

  if (acao === "previa") {
    const ramo = url.searchParams.get("ramo") ?? "", uf = (url.searchParams.get("uf") ?? "BR").toUpperCase();
    const v: any = await viavel(ramo, uf);
    if (v.erro) return json({ ok: false, motivo: v.erro[0], mensagem: v.erro[1], preco_centavos: Number(await cfg("preco_centavos")) });
    const amostra = daUf(v.r, uf).slice(0, 5).map((l: any) => ({ orgao: l.orgao, municipio: l.municipio, uf: l.uf, fim_propostas: l.fim_propostas, objeto: l.objeto.slice(0, 160), link: l.link }));
    return json({ ok: true, ramo, uf, editais: v.n, gerado: v.r.gerado, preco_centavos: Number(await cfg("preco_centavos")), amostra });
  }

  if (acao === "comprar") {
    const ramo = url.searchParams.get("ramo") ?? "", uf = (url.searchParams.get("uf") ?? "BR").toUpperCase();
    // clique no botão (navegador) recebe página amigável; chamadas da API seguem recebendo JSON
    const nav = url.searchParams.get("redir") !== "0" && (req.headers.get("accept") ?? "").includes("text/html");
    const nega = (motivo: string, msg: string, s = 422) => nav
      ? Response.redirect(`${SITE}/indisponivel.html?${new URLSearchParams({ motivo, m: msg, ramo, uf })}`, 303) : recusa(motivo, msg, s);
    const v: any = await viavel(ramo, uf);
    if (v.erro) return nega(v.erro[0], v.erro[1]);
    if (amb === "real" && !MP.real.token) return nega("vendas_ainda_fechadas", "Pagamento online ainda não ativado. Nada foi cobrado.", 503);
    const preco = Number(await cfg("preco_centavos"));
    const pref = await mp(amb, "POST", "/checkout/preferences", {
      items: [{ id: `${ramo}-${uf}`, title: `Radar de Licitações: ${RAMOS[ramo]} (${uf}) — ${v.n} editais abertos`, quantity: 1, unit_price: preco / 100, currency_id: "BRL" }],
      external_reference: `radar|${ramo}|${uf}|${preco}|${amb}|${crypto.randomUUID().replaceAll("-", "")}`, // código aleatório: prova de quem pagou
      back_urls: { success: `${SITE}/obrigado.html`, pending: `${SITE}/obrigado.html`, failure: `${SITE}/obrigado.html` }, auto_return: "approved",
      notification_url: SELF ? `${SELF}?acao=webhook${amb === "teste" ? "&teste=1" : ""}` : undefined,
      payment_methods: { excluded_payment_types: [{ id: "ticket" }] }, // sem boleto: compensa em dias e a preferência expira em 2 h
      statement_descriptor: "RADARLICIT", expires: true, expiration_date_to: new Date(Date.now() + 2 * 3.6e6).toISOString(),
    });
    await registrar("checkout", { ramo, uf, preference: pref.id }, amb);
    return url.searchParams.get("redir") === "0" ? json({ ok: true, link: pref.init_point, preference: pref.id }) : Response.redirect(pref.init_point, 303);
  }

  if (acao === "entrega") { // o comprador volta do MP com payment_id; conferimos no MP e liberamos o arquivo
    const pid = url.searchParams.get("payment_id") ?? "", ref = url.searchParams.get("external_reference") ?? "";
    if (!/^[\w-]{1,40}$/.test(pid) || !/^radar\|/.test(ref)) return recusa("pagamento_invalido", "Número de pagamento ou referência ausente. Use o link de volta do Mercado Pago.");
    const [ja] = await sql`select * from radar.pedidos where payment_id=${pid} and ambiente=${amb}`;
    if (ja && ja.ref !== ref) return recusa("referencia_nao_confere", "Referência não confere com o pagamento.", 403);
    if (ja) { // entrega repetida: mesmo pedido, mesmo link, sem cobrar nem gerar de novo
      if (ja.estado === "reembolsado") return recusa("reembolsado", "Este pedido foi reembolsado.");
      return json({ ok: true, repetido: true, estado: ja.estado, link: `${SELF}?acao=baixar&t=${ja.token}`, token: ja.token });
    }
    const [{ n }] = await sql`select count(*)::int n from radar.pedidos where criado > now() - interval '1 minute'`;
    if (n >= MAX_PEDIDOS_MIN) return recusa("ocupado", "Muitos pedidos agora. Tente em 1 minuto; seu pagamento está seguro.", 429);
    let p: any;
    try { p = await mp(amb, "GET", `/v1/payments/${encodeURIComponent(pid)}`); }
    catch (e) { await registrar("erro", { etapa: "entrega_consulta_mp", pid, e: String(e) }, amb); return recusa("pagamento_nao_encontrado", "Não achamos esse pagamento no Mercado Pago. Se acabou de pagar, recarregue em 1 minuto."); }
    if (String(p.external_reference ?? "") !== ref) return recusa("referencia_nao_confere", "Referência não confere com o pagamento.", 403);
    const [pre, ramo, uf, preco, ambRef] = ref.split("|");
    if (pre !== "radar" || !RAMOS[ramo] || ambRef !== amb) return recusa("pagamento_de_outro_produto", "Esse pagamento não é de um relatório do Radar.");
    if (p.status !== "approved") return json({ ok: false, motivo: `pagamento_${p.status}`, mensagem: p.status === "pending" || p.status === "in_process" ? "Pagamento ainda não aprovado. Esta página tenta de novo sozinha." : "Pagamento não aprovado. Nada foi entregue nem cobrado." }, 402);
    if (Math.round(p.transaction_amount * 100) !== Number(preco)) { await registrar("erro", { etapa: "valor_divergente", pid, valor: p.transaction_amount, preco }, amb); return recusa("valor_divergente", "Valor pago diferente do preço. Vamos estornar.", 409); }
    const r = await relatorio(ramo);
    const ok = fresco(r) && daUf(r, uf).length > 0;
    const [ped] = await sql`insert into radar.pedidos (ref, ambiente, payment_id, ramo, uf, valor_centavos, status_pagamento, payer_email_hash, relatorio_gerado, estado)
      values (${ref}, ${amb}, ${String(p.id)}, ${ramo}, ${uf}, ${Number(preco)}, ${p.status}, ${p.payer?.email ? await sha(p.payer.email.toLowerCase()) : null}, ${ok ? r.gerado : null}, ${ok ? "entregue" : "falhou"})
      on conflict (payment_id) do update set atualizado=now() returning *`;
    await sincronizar(amb, String(p.id)).catch((e) => registrar("erro", { etapa: "sincronizar", pid, e: String(e) }, amb));
    if (!ok) { // não há o que entregar: estorno automático, sem fila para humano
      await reembolsar(amb, ped, "relatorio_indisponivel_na_entrega");
      return recusa("sem_relatorio", "Não conseguimos montar o relatório agora. O valor foi estornado automaticamente.", 503);
    }
    await registrar("venda", { pid, ramo, uf, valor: preco }, amb);
    return json({ ok: true, estado: "entregue", link: `${SELF}?acao=baixar&t=${ped.token}`, token: ped.token, editais: daUf(r, uf).length });
  }

  if (acao === "baixar") {
    const t = url.searchParams.get("t") ?? "";
    if (!/^[0-9a-f-]{36}$/.test(t)) return recusa("link_invalido", "Link inválido.", 404);
    const [ped] = await sql`update radar.pedidos set downloads = downloads + 1, atualizado=now() where token=${t} and estado in ('entregue','corrigido') returning *`;
    if (!ped) return recusa("link_invalido", "Link inválido ou pedido reembolsado.", 404);
    const r = await relatorio(ped.ramo, ped.relatorio_gerado);
    const cols = ["id", "orgao", "uf", "municipio", "modalidade", "valor_estimado", "abertura_propostas", "fim_propostas", "objeto", "link", "link_sistema_origem"];
    const esc = (v: unknown) => `"${String(v ?? "").replaceAll('"', '""')}"`;
    const csv = "﻿" + [cols.join(";"), ...daUf(r, ped.uf).map((l: any) => cols.map((c) => esc(l[c])).join(";"))].join("\r\n");
    return new Response(csv, { headers: { ...CORS, "Content-Type": "text/csv; charset=utf-8", "Content-Disposition": `attachment; filename="radar-${ped.ramo}-${ped.uf}-${String(r.gerado).slice(0, 10)}.csv"` } });
  }

  if (acao === "corrigir" || acao === "reembolso") {
    const { t, motivo } = await req.json().catch(() => ({}));
    const [ped] = await sql`select * from radar.pedidos where token=${String(t ?? "")}`;
    if (!ped) return recusa("link_invalido", "Pedido não encontrado.", 404);
    if (ped.estado === "reembolsado") return json({ ok: true, repetido: true, mensagem: "Este pedido já foi reembolsado." });
    const dias = (Date.now() - new Date(ped.criado).getTime()) / 8.64e7;
    if (acao === "reembolso") {
      if (dias > PRAZO_REEMBOLSO_D) return recusa("fora_do_prazo", `O reembolso automático vale por ${PRAZO_REEMBOLSO_D} dias após a compra.`);
      await reembolsar(ped.ambiente, ped, String(motivo ?? "pedido_do_cliente").slice(0, 200));
      return json({ ok: true, mensagem: "Reembolso solicitado ao Mercado Pago. O estorno aparece no seu extrato conforme o meio de pagamento." });
    }
    if (ped.correcoes >= MAX_CORRECOES) return recusa("limite_de_correcoes", `Já fizemos ${MAX_CORRECOES} correção. Se ainda houver problema, peça o reembolso em até ${PRAZO_REEMBOLSO_D} dias.`);
    const r = await relatorio(ped.ramo);
    if (!r || new Date(r.gerado) <= new Date(ped.relatorio_gerado)) return recusa("sem_versao_nova", "A versão de hoje é a mais nova. Uma nova sai amanhã às 9h; tente de novo depois ou peça o reembolso.");
    if (daUf(r, ped.uf).length === 0) { await reembolsar(ped.ambiente, ped, "correcao_sem_editais"); return json({ ok: true, mensagem: "A versão nova não tem editais abertos. Estornamos o valor." }); }
    await sql`update radar.pedidos set relatorio_gerado=${r.gerado}, correcoes=correcoes+1, estado='corrigido', atualizado=now() where id=${ped.id}`;
    await registrar("correcao", { pid: ped.payment_id, motivo: String(motivo ?? "").slice(0, 200) }, ped.ambiente);
    return json({ ok: true, mensagem: "Seu link agora baixa a versão mais nova do relatório.", link: `${SELF}?acao=baixar&t=${ped.token}` });
  }

  if (acao === "webhook") { // notificação do MP: assinatura conferida, evento gravado uma vez só, estado relido na API
    const dataId = (url.searchParams.get("data.id") ?? "").toLowerCase(), xs = req.headers.get("x-signature") ?? "", rid = req.headers.get("x-request-id") ?? "";
    const parts = Object.fromEntries(xs.split(",").map((p) => p.trim().split("=", 2)));
    const segredo = amb === "teste" ? String(await cfg("segredo_teste") ?? "") : MP.real.segredo;
    const esperado = await hmac(segredo, `id:${dataId};request-id:${rid};ts:${parts.ts};`);
    if (!segredo || !parts.v1 || parts.v1 !== esperado) { await registrar("webhook_rejeitado", { dataId }, amb); return json({ ok: false }, 401); }
    const corpo = await req.json().catch(() => ({}));
    const evId = `${amb}:${rid || corpo.id || dataId}`;
    const ins = await sql`insert into radar.eventos (id, tipo, corpo) values (${evId}, ${corpo.type ?? url.searchParams.get("type") ?? ""}, ${sql.json(corpo)}) on conflict do nothing returning id`;
    if (!ins.length) return json({ ok: true, repetido: true }); // notificação repetida: ignorada
    if (dataId) await sincronizar(amb, dataId).catch((e) => registrar("erro", { etapa: "webhook_sync", dataId, e: String(e) }, amb));
    await sql`update radar.eventos set processado=true where id=${evId}`;
    return json({ ok: true });
  }

  if (!admin) return recusa("acao_desconhecida", "Ação desconhecida.", 404);

  if (acao === "salvar") { // gerador diário (GitHub Actions) entrega o relatório conferido
    const { ramo, linhas, chamadas, conferencia } = await req.json();
    if (!RAMOS[ramo] || !Array.isArray(linhas)) return recusa("corpo_invalido", "ramo/linhas");
    await sql`insert into radar.relatorios (ramo, linhas, chamadas, conferencia) values (${ramo}, ${sql.json(linhas)}, ${chamadas ?? 0}, ${sql.json(conferencia ?? {})})`;
    await registrar("relatorio", { ramo, linhas: linhas.length }, amb);
    return json({ ok: true, ramo, linhas: linhas.length });
  }
  if (acao === "pausar") { const { pausado } = await req.json(); await sql`update radar.config set valor=${sql.json(!!pausado)}, atualizado=now() where chave='pausado'`; return json({ ok: true, pausado: !!pausado }); }
  if (acao === "painel") {
    const dinheiro = await sql`select ambiente, count(*)::int pedidos, count(*) filter (where estado='reembolsado')::int reembolsados,
      coalesce(sum(valor_centavos) filter (where status_pagamento='approved' and estado<>'reembolsado'),0)::int faturamento,
      coalesce(sum(taxa_centavos) filter (where estado<>'reembolsado'),0)::int taxas,
      coalesce(sum(liquido_centavos) filter (where estado<>'reembolsado' and liberacao > now()),0)::int retido,
      coalesce(sum(liquido_centavos) filter (where estado<>'reembolsado' and (liberacao is null or liberacao <= now())),0)::int liberado_para_saque
      from radar.pedidos group by ambiente`;
    const rel = await sql`select distinct on (ramo) ramo, gerado, jsonb_array_length(linhas) linhas, conferencia->>'vendavel' vendavel from radar.relatorios order by ramo, gerado desc`;
    const reg = await sql`select tipo, ambiente, count(*)::int n, sum(custo_centavos)::int custo from radar.registro where quando > now() - interval '24 hours' group by 1,2`;
    return json({ pausado: await cfg("pausado"), dinheiro, sacado_para_banco: "não medido pela API (saque é manual no Mercado Pago)", relatorios: rel, ultimas_24h: reg });
  }
  return recusa("acao_desconhecida", "Ação desconhecida.", 404);
}

async function reembolsar(amb: Amb, ped: any, motivo: string) {
  try {
    await mp(amb, "POST", `/v1/payments/${encodeURIComponent(ped.payment_id)}/refunds`, {}, `refund-${ped.payment_id}`); // chave idempotente: no máximo 1 estorno
    await sql`update radar.pedidos set estado='reembolsado', atualizado=now() where id=${ped.id}`;
    await registrar("reembolso", { pid: ped.payment_id, motivo }, amb);
  } catch (e) {
    await registrar("erro", { etapa: "reembolso", pid: ped.payment_id, e: String(e) }, amb);
    await sql`update radar.pedidos set tentativas=tentativas+1, atualizado=now() where id=${ped.id}`;
  }
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  const url = new URL(req.url);
  try { return await rota(req, url); }
  catch (e) {
    await registrar("erro", { acao: url.searchParams.get("acao"), e: String(e).slice(0, 300) }, url.searchParams.get("teste") === "1" ? "teste" : "real").catch(() => {});
    return recusa("erro_interno", "Falha temporária. Nada foi cobrado em dobro; tente de novo em instantes.", 500);
  }
});
