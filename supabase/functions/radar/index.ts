// Radar de Licitações — venda e entrega sem atendimento humano.
// Rotas (?acao=): previa, comprar, entrega, baixar, corrigir, reembolso, webhook | admin: salvar, painel, pausar, reconciliar, resultados_pendentes, resultados_salvar, resultados_consulta, itens_pendentes, itens_salvar, itens_resumo, fichas_pendentes, fichas_salvar, avisos_rodar, convidar_teste
// Assinatura com renovação automática (MP preapproval): assinar, ativar, entrar (link no e-mail), entrar_link, sair, conta, dados, itens, marcar, perfil, ficha, custo, cancelar, reembolso_assinatura | sem sessão: parar_aviso
// Pagamento: Mercado Pago (Checkout Pro). Confirmação só pela API do MP, nunca por comprovante enviado pelo comprador.
import postgres from "npm:postgres@3.4.5";
import { compacto, expandir, GRUPOS, itensQueVende, norm, preparar, respostaDoDia, sobra } from "./produtos.ts";

const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { max: 3, prepare: false });
const SITE = Deno.env.get("RADAR_SITE") ?? "https://licitacoesnoradar.com.br";
const SELF = "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar";
const MP = { real: { base: "https://api.mercadopago.com", token: Deno.env.get("MP_ACCESS_TOKEN") ?? "", segredo: Deno.env.get("MP_WEBHOOK_SECRET") ?? "" },
             teste: { base: "https://sxezivabvpxklaiwkxgy.supabase.co/functions/v1/radar-mpmock", token: "", segredo: "" } }; // simulador; token e segredo vêm do banco
const RAMOS: Record<string, string> = { limpeza: "Material de limpeza", epi: "EPI", escritorio: "Material de escritório e expediente",
  alimentos: "Gêneros alimentícios", construcao: "Material de construção", informatica: "Equipamentos e material de informática",
  uniformes: "Uniformes e fardamento", mobiliario: "Mobiliário" };
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const FRESCOR_H = 36, PRAZO_REEMBOLSO_D = 7, MAX_CORRECOES = 1, MAX_PEDIDOS_MIN = 30;
const SESSAO_D = 30, MAX_LOGIN_FALHO_15MIN = 8;
const MAX_ASSINAR_IP_H = 10, MAX_ASSINAR_EMAIL_H = 3, PENDENTE_VALE_H = 24;
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, x-radar-admin, x-radar-sessao","Access-Control-Allow-Methods": "GET, POST, OPTIONS" };

type Amb = "real" | "teste";
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json; charset=utf-8" } });
const recusa = (motivo: string, msg: string, s = 422) => json({ ok: false, motivo, mensagem: msg }, s);

async function cfg(k: string) { const [r] = await sql`select valor from radar.config where chave=${k}`; return r?.valor; }
async function registrar(tipo: string, detalhe: unknown, amb: Amb = "real", custo = 0) {
  await sql`insert into radar.registro (tipo, detalhe, ambiente, custo_centavos) values (${tipo}, ${sql.json(detalhe as any)}, ${amb}, ${custo})`;
  if (tipo === "erro") { // pausa automática: erros demais na última hora
    const [{ n }] = await sql`select count(*)::int n from radar.registro where tipo='erro' and ambiente=${amb} and quando > now() - interval '1 hour'`;
    if (amb === "real" && n >= Number(await cfg("max_erros_hora") ?? 20)) {
      const [pausou] = await sql`update radar.config set valor='true', atualizado=now() where chave='pausado' and valor<>'true' returning chave`;
      if (pausou) { // motivo e rota do último erro, sem o texto do erro (pode ter dado de cliente)
        const d = detalhe as any, porque = { motivo: "erros_demais_na_hora", erros_hora: n, rota: String(d?.acao ?? d?.etapa ?? "desconhecida").slice(0, 60), quando: new Date().toISOString() };
        await sql`insert into radar.config (chave, valor) values ('pausado_por', ${sql.json(porque)}) on conflict (chave) do update set valor=excluded.valor, atualizado=now()`;
        await sql`insert into radar.registro (tipo, detalhe) values ('pausa_automatica', ${sql.json(porque)})`;
      }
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

class ErroMp extends Error { constructor(public status: number, msg: string) { super(msg); } }
const statusMp = (e: unknown) => e instanceof ErroMp ? e.status : 0;
// rapido = dentro do webhook: uma tentativa curta por chamada, para responder bem antes dos 22 s do MP (quem repete é o próprio MP).
type OpcoesMp = { cab?: Record<string, string>; rapido?: boolean };
async function mp(amb: Amb, metodo: string, caminho: string, corpo?: unknown, idem?: string, op: OpcoesMp = {}) {
  const c = amb === "teste" ? { base: MP.teste.base, token: String(await cfg("mock_token") ?? "") } : MP.real;
  if (!c.base || !c.token) throw new Error(`mp_${amb}_nao_configurado`);
  const h: Record<string, string> = { Authorization: `Bearer ${c.token}`, "Content-Type": "application/json", ...(op.cab ?? {}) };
  if (idem) h["X-Idempotency-Key"] = idem;
  const vezes = op.rapido ? 1 : 3;
  for (let t = 0; t < vezes; t++) { // tentativas limitadas com espera
    const res = await fetch(c.base + caminho, { method: metodo, headers: h, body: corpo ? JSON.stringify(corpo) : undefined, signal: AbortSignal.timeout(op.rapido ? 4000 : 10000) });
    if (res.status < 500) { const b = await res.json().catch(() => ({})); if (!res.ok) throw new ErroMp(res.status, `mp_${res.status}: ${JSON.stringify(b).slice(0, 200)}`); return b; }
    if (t < vezes - 1) await espera(800 * 2 ** t);
  }
  throw new Error("mp_indisponivel");
}

const espera = (ms: number) => new Promise((ok) => setTimeout(ok, ms));

async function hmac(segredo: string, texto: string) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(segredo), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(texto)))].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const sha = async (t: string) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");

// Atualiza o pedido com o estado do dinheiro lido no MP (aprovado, taxa, líquido, data de liberação, estorno).
// Pagamento de assinatura passa antes por gravarPagamentoAssinatura, que cria o pedido, libera e avisa (uma vez só).
async function sincronizar(amb: Amb, pid: string, op: OpcoesMp = {}, assinatura?: any) {
  const p = await mp(amb, "GET", `/v1/payments/${encodeURIComponent(pid)}`, undefined, undefined, op);
  const gravado = await gravarPagamentoAssinatura(amb, p, assinatura);
  const taxa = Math.round(((p.fee_details ?? []).reduce((s: number, f: any) => s + (f.amount ?? 0), 0)) * 100);
  const liquido = Math.round((p.transaction_details?.net_received_amount ?? (p.transaction_amount - taxa / 100)) * 100);
  await sql`update radar.pedidos set status_pagamento=${semVoltarAtras(p.status)}, taxa_centavos=${taxa}, liquido_centavos=${liquido},
            liberacao=${p.money_release_date ?? null}, estado = case when ${p.status} in ('refunded','charged_back') then 'reembolsado' else estado end,
            atualizado=now() where payment_id=${String(p.id)} and ambiente=${amb}`;
  return { ...p, gravado };
}
// Avisos fora de ordem: uma leitura antiga ("pendente") nunca desfaz um pagamento já aprovado.
const semVoltarAtras = (novo: string) => sql`case when radar.pedidos.status_pagamento='approved' and ${novo}::text in ('pending','in_process','authorized') then 'approved' else ${novo}::text end`;

// ---- Assinatura com renovação automática (Mercado Pago "Assinaturas"/preapproval, só cartão).
// Conta própria do Radar (isolada do login do BEC). Login por link no e-mail (sem senha), sessão por token aleatório.
// Acesso = existe pagamento APROVADO da assinatura com janela vigente (data do pagamento + 30 dias + 3 de tolerância).
// Cada cobrança mensal abre a sua janela; reembolso, chargeback ou disputa derrubam a janela daquele pagamento na hora.
const hex = (b: Uint8Array) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
const emailOk = (e: string) => /^[^\s@]{1,64}@[^\s@]{1,190}\.[a-z]{2,}$/i.test(e);
const TOLERANCIA_D = 3, LINK_MIN = 30, MAX_LINKS_15MIN = 5;
async function novaSessao(contaId: number) {
  const t = hex(crypto.getRandomValues(new Uint8Array(32)));
  await sql`insert into radar.sessoes (token_hash, conta_id, expira) values (${await sha(t)}, ${contaId}, now() + ${SESSAO_D + " days"}::interval)`;
  await sql`update radar.contas set ultimo_login=now() where id=${contaId}`;
  return t;
}
async function contaDaSessao(req: Request) {
  const t = req.headers.get("x-radar-sessao") ?? "";
  if (!/^[0-9a-f]{64}$/.test(t)) return null;
  const [c] = await sql`select c.* from radar.sessoes s join radar.contas c on c.id=s.conta_id where s.token_hash=${await sha(t)} and s.expira > now()`;
  return c ?? null;
}
async function validadeAtiva(contaId: number): Promise<Date | null> {
  const [r] = await sql`select max(validade) v from radar.pedidos where conta_id=${contaId}
                        and ((tipo='assinatura' and estado='ativo') or (tipo in ('anual_pix','mes_pix') and estado='pago')) -- anual e mês avulso no PIX: função radar-asaas
                        and status_pagamento='approved' and validade > now()`;
  return r?.v ?? null;
}
// Teste grátis por convite, sem cartão: vale até a data marcada e só abre os setores do convite. Quem paga deixa de depender dele.
async function testeAtivo(contaId: number) {
  const [t] = await sql`select ramos, ufs, fim from radar.testes where conta_id=${contaId} and fim > now()`;
  return t ?? null;
}
const SUPORTE = "contato@editaisnoradar.com.br"; // vai no fim de todo e-mail automático e recebe as respostas
async function avisarPorEmail(para: string, assunto: string, html: string, op: { de?: string; cab?: Record<string, string> } = {}) { // envia só se o Arthur configurar o remetente (Brevo, plano grátis)
  const chave = Deno.env.get("BREVO_API_KEY"), de = op.de ?? Deno.env.get("RADAR_EMAIL_REMETENTE");
  if (!chave || !de) return "email_nao_configurado";
  const r = await fetch("https://api.brevo.com/v3/smtp/email", { method: "POST", headers: { "api-key": chave, "Content-Type": "application/json" }, signal: AbortSignal.timeout(6000),
    body: JSON.stringify({ sender: { name: "Licitações no Radar", email: de }, to: [{ email: para }], replyTo: { name: "Licitações no Radar", email: SUPORTE }, subject: assunto, ...(op.cab ? { headers: op.cab } : {}),
      htmlContent: `${html}<p>Suporte: <a href="mailto:${SUPORTE}">${SUPORTE}</a> — resposta em até 1 dia útil.</p><p>Site: <a href="${SITE}">${SITE.replace("https://", "")}</a></p>` }) });
  return r.ok ? "enviado" : `falhou_${r.status}`;
}
async function linkDeAcesso(contaId: number) {
  const t = hex(crypto.getRandomValues(new Uint8Array(32)));
  await sql`insert into radar.links_acesso (token_hash, conta_id, expira) values (${await sha(t)}, ${contaId}, now() + ${LINK_MIN + " minutes"}::interval)`;
  return { t, url: `${SITE}/painel/?k=${t}` };
}
const ANUAL_PIX = "R$ 597, 12 meses de acesso"; // preço cobrado em radar-asaas; mudou lá, mudar aqui
const AVISO_RECUSA_H = 48;
const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;

// Relê a assinatura no MP e grava status e próxima cobrança. Só aceita assinatura criada por nós (referência na tabela).
async function sincronizarAssinatura(amb: Amb, preId: string, op: OpcoesMp & { soStatus?: boolean } = {}) {
  const pa = await mp(amb, "GET", `/preapproval/${encodeURIComponent(preId)}`, undefined, undefined, op);
  const [a] = await sql`update radar.assinaturas set preapproval_id=${String(pa.id)}, status=${String(pa.status)},
      proximo_pagamento=${pa.next_payment_date ?? null}, atualizado=now()
      where ref=${String(pa.external_reference ?? "")} and ambiente=${amb} returning *`;
  if (!a) { await registrar("erro", { etapa: "assinatura_desconhecida", preId }, amb); return null; }
  if (op.soStatus) return a;
  const ps = await mp(amb, "GET", `/v1/payments/search?external_reference=${encodeURIComponent(a.ref)}&sort=date_created&criteria=desc&limit=50`, undefined, undefined, op);
  for (const p of ps.results ?? []) if (await gravarPagamentoAssinatura(amb, p, a) === "email_falhou") a.email_falhou = true;
  return a;
}
// Garante "uma vez só" para venda e e-mail: a chave primária de radar.eventos deixa passar apenas o primeiro.
async function primeiraVez(id: string, tipo: string) {
  return (await sql`insert into radar.eventos (id, tipo, corpo, processado) values (${id}, ${tipo}, '{}', true) on conflict do nothing returning id`).length > 0;
}
// Cartão recusado: um e-mail por pagamento e no máximo um por conta por dia (o cliente pode tentar vários cartões seguidos).
// Recusa antiga (relida pela reconciliação) e conta que já pagou depois da recusa não recebem nada.
async function avisarRecusa(amb: Amb, p: any, a: any, preco: number): Promise<boolean | "email_falhou"> {
  const quando = new Date(p.date_created ?? Date.now());
  if (Date.now() - quando.getTime() > AVISO_RECUSA_H * 3.6e6) return true;
  const [pago] = await sql`select 1 from radar.pedidos where conta_id=${a.conta_id} and status_pagamento='approved' and validade > now()
    and (tipo in ('anual_pix','mes_pix') or criado > ${quando}) limit 1`;
  if (pago) return true;
  const chaves = [`email-recusa:${amb}:${p.id}`, `email-recusa-dia:${amb}:${a.conta_id}:${new Date().toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" })}`];
  for (const c of chaves) if (!await primeiraVez(c, "email_recusa")) return true;
  let envio = "teste";
  if (amb === "real") {
    const [c] = await sql`select email from radar.contas where id=${a.conta_id}`;
    envio = await avisarPorEmail(c.email, "Pagamento não aprovado — Licitações no Radar",
      `<p>Olá! O Mercado Pago não aprovou o pagamento de ${brl(preco)} da assinatura mensal do Licitações no Radar.</p>
         <p>Você pode:</p>
         <ul><li><a href="${SITE}/assinar.html">Tentar com outro cartão</a> no plano mensal; ou</li>
         <li><a href="${SITE}/assinar-pix.html">Pagar o anual no PIX</a>: ${ANUAL_PIX}.</li></ul>
         <p>Se a assinatura mensal ainda estiver aberta, cancele antes na <a href="${SITE}/painel/">Área do assinante</a>, em "Cancelar renovação".</p>`).catch((e) => `erro_${e}`);
  }
  await registrar("email_recusa", { pid: p.id, resultado: envio }, amb);
  if (/^(falhou|erro)_/.test(envio)) { // solta as chaves para o próximo aviso tentar de novo
    await sql`delete from radar.eventos where id in ${sql(chaves)}`;
    return "email_falhou";
  }
  return true;
}
// Um pagamento mensal da assinatura vira uma linha em pedidos (janela própria de acesso). Idempotente por payment_id.
// Vale tanto para o pagamento que já chega aprovado quanto para o que chega pendente e é aprovado depois.
async function gravarPagamentoAssinatura(amb: Amb, p: any, assinatura?: any): Promise<boolean | "email_falhou"> {
  const ref = String(assinatura?.ref ?? p.external_reference ?? "");
  if (!ref.startsWith("radar|mensal|")) return false;
  const [a] = assinatura ? [assinatura] : await sql`select * from radar.assinaturas where ref=${ref} and ambiente=${amb}`;
  if (!a) return false;
  const preco = Number(ref.split("|")[2]);
  if (Math.round(Number(p.transaction_amount) * 100) !== preco) { await registrar("erro", { etapa: "valor_divergente_assinatura", pid: p.id, valor: p.transaction_amount, preco }, amb); return false; }
  const quando = new Date(p.date_approved ?? p.date_created ?? Date.now());
  const validade = new Date(quando.getTime() + (Number(await cfg("dias_assinatura") ?? 30) + TOLERANCIA_D) * 8.64e7);
  const estado = ["rejected", "cancelled"].includes(p.status) ? "recusado" : ["refunded", "charged_back"].includes(p.status) ? "reembolsado" : "ativo"; // disputa (in_mediation) corta pelo status, e volta se o MP decidir a favor
  const [ped] = await sql`insert into radar.pedidos (ref, ambiente, payment_id, ramo, uf, valor_centavos, status_pagamento, tipo, conta_id, assinatura_id, validade, estado)
      values (${ref}, ${amb}, ${String(p.id)}, 'assinatura', 'BR', ${preco}, ${p.status}, 'assinatura', ${a.conta_id}, ${a.id}, ${validade}, ${estado})
      on conflict (payment_id) do update set status_pagamento=${semVoltarAtras(p.status)},
        validade = case when radar.pedidos.status_pagamento is distinct from 'approved' and excluded.status_pagamento='approved' then excluded.validade else radar.pedidos.validade end,
        estado = case when radar.pedidos.estado='reembolsado' then 'reembolsado' else excluded.estado end, atualizado=now()
      returning estado, status_pagamento`;
  if (p.status === "rejected" && ped.status_pagamento === "rejected") return await avisarRecusa(amb, p, a, preco);
  if (p.status !== "approved" || ped.estado !== "ativo") return true;
  const primeira = (await sql`select count(*)::int n from radar.pedidos where assinatura_id=${a.id} and status_pagamento='approved'`)[0].n === 1;
  if (await primeiraVez(`venda:${amb}:${p.id}`, "venda_assinatura")) await registrar("venda_assinatura", { pid: p.id, valor: preco, renovacao: !primeira }, amb);
  const chaveEmail = `email:${amb}:${p.id}`;
  if (!await primeiraVez(chaveEmail, "email_confirmacao")) return true;
  let envio = "teste"; // ambiente de teste não manda e-mail de verdade
  if (amb === "real") {
    const [c] = await sql`select email from radar.contas where id=${a.conta_id}`;
    const l = await linkDeAcesso(a.conta_id);
    envio = await avisarPorEmail(c.email, primeira ? "Pagamento aprovado. Acesso liberado." : "Assinatura renovada — Licitações no Radar",
      `<p>Olá! O pagamento de ${brl(preco)}${primeira ? "" : " da renovação mensal"} foi aprovado e seu acesso ao Licitações no Radar está liberado.</p>
         <p><a href="${l.url}">Entrar na Área do assinante</a> (link válido por ${LINK_MIN} minutos; depois peça outro em ${SITE}/painel/ com este e-mail).</p>
         <p>A assinatura renova sozinha todo mês no cartão. Para parar, use "Cancelar renovação" na Área do assinante. Reembolso do último pagamento em até ${PRAZO_REEMBOLSO_D} dias.</p>`).catch((e) => `erro_${e}`);
  }
  await registrar("email_confirmacao", { pid: p.id, resultado: envio }, amb);
  if (/^(falhou|erro)_/.test(envio)) { // o acesso já está liberado; solta a chave para o próximo aviso (ou o robô diário) tentar o e-mail de novo
    await sql`delete from radar.eventos where id=${chaveEmail}`;
    return "email_falhou";
  }
  return true;
}

// Cancela uma assinatura no MP e no banco. Já cancelada ou inexistente lá também conta como cancelada; qualquer outra falha sobe como erro.
async function cancelarAssinatura(a: any) {
  const caminho = `/preapproval/${encodeURIComponent(a.preapproval_id)}`;
  try { await mp(a.ambiente, "PUT", caminho, { status: "cancelled" }); }
  catch (e) {
    const situacao = statusMp(e) === 404 ? "cancelled" : await mp(a.ambiente, "GET", caminho).then((x: any) => String(x.status), (x) => statusMp(x) === 404 ? "cancelled" : "");
    if (situacao !== "cancelled") throw e;
  }
  await sql`update radar.assinaturas set status='cancelled', atualizado=now() where id=${a.id}`;
  await registrar("assinatura_cancelada", { id: a.id }, a.ambiente);
}

// Reserva a vez de criar a assinatura desta conta (clique duplo ou duas abas): só um pedido por vez passa.
async function reservarCriacao(contaId: number, amb: Amb, ref: string, nonceHash: string) {
  return await sql.begin(async (tx: any) => {
    await tx`select pg_advisory_xact_lock(hashtext('radar_assinar'), ${contaId}::int)`;
    const [ocupada] = await tx`select id from radar.assinaturas where conta_id=${contaId} and ambiente=${amb}
      and ((status='criada' and criado > now() - interval '60 seconds') or status in ('authorized','pending','paused')) limit 1`;
    if (ocupada) return null;
    const [a] = await tx`insert into radar.assinaturas (conta_id, ambiente, ref, nonce_hash) values (${contaId}, ${amb}, ${ref}, ${nonceHash}) returning *`;
    return a;
  });
}
// O que já existe para a conta: devolve a que impede criar outra (paga ou pausada), o link da pendente recente, ou nada (caminho livre).
async function assinaturaExistente(contaId: number, amb: Amb): Promise<{ tipo: "ja" | "pausada" | "pendente"; link?: string; preapproval_id?: string } | null> {
  const vivas = await sql`select * from radar.assinaturas where conta_id=${contaId} and ambiente=${amb} and preapproval_id is not null
    and status in ('authorized','paused','pending') order by (status='authorized') desc, (status='paused') desc, criado desc`;
  let reaproveita: { tipo: "pendente"; link: string; preapproval_id: string } | null = null;
  for (const x of vivas) {
    let pa: any = null;
    try { pa = await mp(amb, "GET", `/preapproval/${encodeURIComponent(x.preapproval_id)}`); }
    catch (e) { if (x.status !== "pending" && statusMp(e) !== 404) return { tipo: x.status === "paused" ? "pausada" : "ja" }; } // MP fora: na dúvida não cobra de novo
    const st = pa ? String(pa.status) : "";
    if (st && st !== x.status) await sql`update radar.assinaturas set status=${st}, proximo_pagamento=${pa.next_payment_date ?? null}, atualizado=now() where id=${x.id}`;
    if (st === "authorized") return { tipo: "ja" };
    if (st === "paused") return { tipo: "pausada" };
    if (st === "cancelled") continue;
    const recente = Date.now() - new Date(x.criado).getTime() < PENDENTE_VALE_H * 3.6e6;
    if (st === "pending" && recente && pa.init_point && !reaproveita) { reaproveita = { tipo: "pendente", link: pa.init_point, preapproval_id: x.preapproval_id }; continue; }
    await cancelarAssinatura(x); // pendente velha, repetida ou que o MP não devolveu
  }
  return reaproveita;
}

async function rotaAssinatura(req: Request, url: URL, acao: string, amb: Amb, admin: boolean): Promise<Response | null> {
  if (acao === "assinar") { // cria a assinatura no MP com o e-mail informado e manda o cliente para o checkout de cartão do MP
    const nav = url.searchParams.get("redir") !== "0";
    const nega = (motivo: string, msg: string, s = 422) => nav ? Response.redirect(`${SITE}/indisponivel.html?${new URLSearchParams({ motivo, m: msg })}`, 303) : recusa(motivo, msg, s);
    const b = req.method === "POST" ? await req.json().catch(() => ({})) : {}; // sem JavaScript o formulário chega por GET, só com o e-mail
    const email = String(b?.email ?? url.searchParams.get("email") ?? "").trim().toLowerCase();
    if (!emailOk(email)) return nav ? Response.redirect(`${SITE}/assinar.html?erro=email`, 303) : recusa("email_invalido", "Digite um e-mail válido.");
    if ((await cfg("pausado")) === true) return nega("vendas_pausadas", "Vendas pausadas temporariamente. Nada foi cobrado.");
    if (amb === "real" && !MP.real.token) return nega("vendas_ainda_fechadas", "Pagamento online ainda não ativado. Nada foi cobrado.", 503);
    const cabecalho = (v: unknown, max: number) => typeof v === "string" && v.length <= max && /^[\x21-\x7e]+$/.test(v) ? v : ""; // vai em cabeçalho: só texto visível, sem quebra de linha
    const device = cabecalho(b?.device_id, 255), chave = cabecalho(b?.idempotency_key, 64) || crypto.randomUUID();
    const preco = Number(await cfg("preco_assinatura_centavos"));
    let [conta] = await sql`select * from radar.contas where email=${email}`;
    if (!conta) [conta] = await sql`insert into radar.contas (email) values (${email}) on conflict (email) do update set email=excluded.email returning *`;
    const ref = `radar|mensal|${preco}|${amb}|${hex(crypto.getRandomValues(new Uint8Array(16)))}`;
    const nonce = hex(crypto.getRandomValues(new Uint8Array(16))); // fica no navegador que iniciou o checkout; só ele recebe sessão direta na volta
    const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
    const ipHash = await sha(`${ip}|${await cfg("admin_sha")}`), emailHash = await sha(email); // IP nunca fica gravado, só o hash com sal
    let a: any = null;
    for (let t = 0; t < 6 && !a; t++) {
      let ex: Awaited<ReturnType<typeof assinaturaExistente>>;
      try { ex = await assinaturaExistente(conta.id, amb); }
      catch (e) { await registrar("erro", { etapa: "assinar_cancela_pendente", e: String(e) }, amb); return nega("tente_de_novo", "O Mercado Pago não respondeu. Nada foi cobrado; tente de novo em alguns minutos.", 503); }
      if (ex && ex.tipo !== "pendente") {
        if (nav) return Response.redirect(`${SITE}/painel/`, 303);
        return json({ ok: false, motivo: ex.tipo === "ja" ? "ja_assinante" : "assinatura_pausada", painel: `${SITE}/painel/`, mensagem: ex.tipo === "ja"
          ? "Este e-mail já tem assinatura. Entre na Área do assinante com ele: enviamos o link de acesso."
          : "Este e-mail tem uma assinatura pausada. Entre na Área do assinante e cancele a renovação antes de assinar de novo." }, 409);
      }
      // sem o código n: a sessão direta continua só do navegador que abriu este checkout primeiro
      if (ex) return nav ? Response.redirect(ex.link!, 303) : json({ ok: true, existente: true, link: ex.link, preapproval_id: ex.preapproval_id });
      const [{ por_ip, por_email }] = await sql`select count(*) filter (where detalhe->>'ip_hash'=${ipHash})::int por_ip, count(*) filter (where detalhe->>'email_hash'=${emailHash})::int por_email
        from radar.registro where tipo='assinar_tentativa' and ambiente=${amb} and quando > now() - interval '1 hour'`;
      if (por_ip >= MAX_ASSINAR_IP_H || por_email >= MAX_ASSINAR_EMAIL_H) return nega("muitas_tentativas", "Muitas tentativas seguidas. Aguarde 1 hora e tente de novo.", 429);
      a = await reservarCriacao(conta.id, amb, ref, await sha(nonce));
      if (!a) await espera(1000); // outro clique está criando agora: espera e reaproveita a dele
    }
    if (!a) return nega("em_andamento", "Seu pedido anterior ainda está abrindo. Tente de novo em 1 minuto.", 409);
    await registrar("assinar_tentativa", { ip_hash: ipHash, email_hash: emailHash, com_device: !!device }, amb);
    const criar = (idem: string) => mp(amb, "POST", "/preapproval", {
      reason: "Licitações no Radar - assinatura mensal", external_reference: ref, payer_email: email, // MP limita reason a 60 caracteres
      auto_recurring: { frequency: 1, frequency_type: "months", transaction_amount: preco / 100, currency_id: "BRL" },
      back_url: `${SITE}/painel/ativar.html`, status: "pending",
    }, idem, device ? { cab: { "X-Meli-Session-Id": device, "X-Device-Session-Id": device } } : {});
    let pa: any;
    try {
      pa = await criar(chave);
      // chave já usada (mesma página, tentativa anterior): o MP pode devolver a assinatura antiga; aí cria com chave nova
      if (pa.external_reference && pa.external_reference !== ref) pa = await criar(crypto.randomUUID());
    } catch (e) {
      await sql`update radar.assinaturas set status='falhou', atualizado=now() where id=${a.id}`;
      const st = statusMp(e);
      if (![400, 422].includes(st)) throw e;
      await registrar("assinar_recusado_mp", { e: String(e).slice(0, 200) }, amb); // dado recusado (ex.: e-mail): não é falha nossa, não conta para a pausa
      return nega("mp_recusou", "O Mercado Pago não aceitou este e-mail. Confira ou use outro.");
    }
    await sql`update radar.assinaturas set preapproval_id=${String(pa.id)}, status=${String(pa.status ?? "pending")}, atualizado=now() where id=${a.id}`;
    await registrar("checkout_assinatura", { preapproval: pa.id }, amb);
    return nav ? Response.redirect(pa.init_point, 303) : json({ ok: true, link: pa.init_point, preapproval_id: pa.id, n: nonce });
  }

  if (acao === "ativar") { // volta do MP com ?preapproval_id: confere no MP e entrega a 1ª sessão (uma vez só por assinatura)
    const b = await req.json().catch(() => ({}));
    const preId = String(b.preapproval_id ?? "");
    if (!/^[\w-]{6,64}$/.test(preId)) return recusa("assinatura_invalida", "Link de volta incompleto. Entre pela Área do assinante com seu e-mail.");
    const [ja] = await sql`select * from radar.assinaturas where preapproval_id=${preId} and ambiente=${amb}`;
    if (!ja) return recusa("assinatura_nao_encontrada", "Não achamos essa assinatura. Entre pela Área do assinante com seu e-mail.", 404);
    let a: any;
    try { a = await sincronizarAssinatura(amb, preId); } catch (e) { await registrar("erro", { etapa: "ativar_sync", preId, e: String(e) }, amb); }
    a = a ?? ja;
    if (a.status === "pending") return json({ ok: true, aguardando: true, mensagem: "Aguardando o Mercado Pago confirmar o cartão…" });
    const validade = await validadeAtiva(a.conta_id);
    const [ult] = await sql`select status_pagamento from radar.pedidos where assinatura_id=${a.id} order by criado desc, id desc limit 1`;
    const pagamento = validade ? "aprovado" : a.status !== "authorized" || ["rejected", "cancelled"].includes(ult?.status_pagamento) ? "recusado" : "processando"; // só informa a página; quem libera é validadeAtiva
    const dono = await contaDaSessao(req); // já entrou nesta conta: só responde o estado, sem criar outro link nem mandar outro e-mail
    if (dono && String(dono.id) === String(a.conta_id)) return json({ ok: true, ativo: !!validade, status: a.status, pagamento });
    if (a.status !== "authorized") return recusa(`assinatura_${a.status}`, "A assinatura não foi autorizada no Mercado Pago. Nada foi cobrado.", 402);
    // Segurança: quem digita o e-mail de outra pessoa no checkout não pode entrar na conta dela. Sessão direta só para o navegador
    // que iniciou o checkout (código n) e só em conta que nunca teve login (marcação atômica); senão, link no próprio e-mail.
    const doNavegador = !!ja.nonce_hash && ja.nonce_hash === await sha(String(b.n ?? ""));
    const [nova] = doNavegador ? await sql`update radar.contas set ultimo_login=now() where id=${a.conta_id} and ultimo_login is null returning email` : [];
    if (!nova) {
      const [c] = await sql`select email from radar.contas where id=${a.conta_id}`;
      const l = await linkDeAcesso(a.conta_id);
      const envio = amb === "teste" ? "teste" : await avisarPorEmail(c.email, "Seu link de acesso — Licitações no Radar",
        `<p><a href="${l.url}">Entrar na Área do assinante</a></p><p>O link vale por ${LINK_MIN} minutos e funciona uma vez. Se não foi você, ignore este e-mail.</p>`).catch((e) => `erro_${e}`);
      await registrar("link_pedido", { email_hash: await sha(c.email), resultado: envio, via: "ativar" }, amb);
      return json({ ok: true, ja_ativado: true, ativo: !!validade, status: a.status, pagamento, mensagem: "Por segurança, enviamos um link de acesso para o e-mail da assinatura. Confira a caixa de entrada e o spam." });
    }
    await registrar("sessao_volta_mp", { assinatura: String(a.id) }, amb);
    return json({ ok: true, sessao: await novaSessao(a.conta_id), ativo: !!validade, status: a.status, pagamento });
  }

  if (acao === "entrar") { // pede link de acesso por e-mail; resposta igual exista ou não a conta
    const b = await req.json().catch(() => ({}));
    const email = String(b.email ?? "").trim().toLowerCase(), eh = await sha(email);
    if (!emailOk(email)) return recusa("email_invalido", "Digite um e-mail válido.");
    const [{ n }] = await sql`select count(*)::int n from radar.registro where tipo='link_pedido' and detalhe->>'email_hash'=${eh} and quando > now() - interval '15 minutes'`;
    if (n >= MAX_LINKS_15MIN) return recusa("muitas_tentativas", "Muitos pedidos. Aguarde 15 minutos.", 429);
    const [c] = await sql`select id from radar.contas where email=${email}`;
    let envio = "sem_conta", teste: string | undefined;
    if (c) {
      const l = await linkDeAcesso(c.id);
      if (amb === "teste") { envio = "teste"; teste = l.t; }
      else envio = await avisarPorEmail(email, "Seu link de acesso — Licitações no Radar",
        `<p><a href="${l.url}">Entrar na Área do assinante</a></p><p>O link vale por ${LINK_MIN} minutos e funciona uma vez. Se não foi você, ignore este e-mail.</p>`).catch((e) => `erro_${e}`);
    }
    await registrar("link_pedido", { email_hash: eh, resultado: envio }, amb);
    return json({ ok: true, mensagem: "Se este e-mail tiver assinatura, enviamos um link de acesso. Confira a caixa de entrada e o spam.", ...(teste ? { k: teste } : {}) });
  }

  if (acao === "entrar_link") { // o link do e-mail troca o token de uso único por uma sessão
    const b = await req.json().catch(() => ({}));
    const k = String(b.k ?? "");
    if (!/^[0-9a-f]{64}$/.test(k)) return recusa("link_invalido", "Link inválido. Peça outro com seu e-mail.", 401);
    const [l] = await sql`update radar.links_acesso set usado=true where token_hash=${await sha(k)} and not usado and expira > now() returning conta_id`;
    if (!l) { // link do convite de teste: vale até o fim do teste, em mais de um aparelho, e para quando a conta passa a pagar
      const [c] = await sql`update radar.testes t set primeiro_acesso=coalesce(primeiro_acesso, now()) where token_hash=${await sha(k)} and fim > now()
        and not exists (select 1 from radar.pedidos p where p.conta_id=t.conta_id) and not exists (select 1 from radar.assinaturas a where a.conta_id=t.conta_id) returning conta_id`;
      if (c) return json({ ok: true, sessao: await novaSessao(c.conta_id) });
    }
    if (!l) return recusa("link_invalido", "Este link expirou ou já foi usado. Peça outro com seu e-mail.", 401);
    // 1º login provando posse do e-mail: derruba sessões abertas antes (ex.: alguém que assinou usando este e-mail)
    const [v] = await sql`update radar.contas set email_verificado=true where id=${l.conta_id} and not email_verificado returning id`;
    if (v) await sql`delete from radar.sessoes where conta_id=${l.conta_id}`;
    return json({ ok: true, sessao: await novaSessao(l.conta_id) });
  }

  if (acao === "parar_aviso" && req.method === "POST") { // link do e-mail, sem precisar entrar; a resposta é igual para token inexistente
    const t = url.searchParams.get("t") ?? "";
    if (/^[0-9a-f]{64}$/.test(t)) await sql`update radar.perfis set aviso=false, atualizado_em=now() where aviso_token=${t}`;
    return json({ ok: true, mensagem: "Pronto. Você não recebe mais o aviso diário." });
  }
  if (acao === "sair") { const t = req.headers.get("x-radar-sessao") ?? ""; await sql`delete from radar.sessoes where token_hash=${await sha(t)}`; return json({ ok: true }); }

  if (acao === "conta" || acao === "dados" || acao === "itens" || DO_PAINEL.includes(acao) || acao === "reembolso_assinatura" || acao === "cancelar") {
    const c = await contaDaSessao(req);
    if (!c) return recusa("sem_sessao", "Entre com seu e-mail.", 401);
    const [validade, noTeste] = await Promise.all([validadeAtiva(c.id), testeAtivo(c.id)]), teste = validade ? null : noTeste; // consultas que não dependem uma da outra vão juntas
    if (acao === "itens" || DO_PAINEL.includes(acao)) {
      if (!validade && !teste) return recusa("sem_acesso", "Seu acesso não está ativo. Assine para ver os editais.", 402);
      const corpo = async () => await req.json().catch(() => ({}));
      if (acao === "itens") return await itensDoEdital(url.searchParams.get("id") ?? "", teste?.ramos ?? null);
      if (acao === "marcar") return await marcar(c.id, await corpo());
      if (acao === "perfil") return req.method === "POST" ? await salvarPerfil(c, await corpo()) : json({ ok: true, perfil: await perfilDe(c.id), grupos: Object.values(GRUPOS).map((g) => g.nome), max_ufs: MAX_UFS, tem_email: !!c.email, recursos: await recursos() });
      if (acao === "ficha") return await fichaDoEdital(c.id, url.searchParams.get("id") ?? "", teste?.ramos ?? null);
      return await salvarCusto(c.id, await corpo(), teste?.ramos ?? null);
    }
    const vivas = await sql`select * from radar.assinaturas where conta_id=${c.id} and status in ('authorized','pending','paused')
      order by (status='authorized') desc, criado desc`; // a que cobra vem primeiro
    const a = vivas[0];
    if (acao === "conta") {
      const [ps, preco] = await Promise.all([sql`select payment_id, criado, validade, estado, status_pagamento, valor_centavos, tipo from radar.pedidos where conta_id=${c.id} and (tipo='assinatura' or (tipo in ('anual_pix','mes_pix') and estado in ('pago','reembolsado'))) order by criado desc limit 24`, cfg("preco_assinatura_centavos")]);
      return json({ ok: true, email: c.email, ativo: !!validade || !!teste, validade: validade ?? teste?.fim ?? null, teste: teste ? { ate: teste.fim } : null, preco_centavos: Number(preco),
        renovacao: a ? { status: a.status, proximo_pagamento: a.proximo_pagamento } : null,
        pagamentos: ps.map((p: any) => ({ ...p, pode_reembolsar: p.estado === "ativo" && p.status_pagamento === "approved" && (Date.now() - new Date(p.criado).getTime()) / 8.64e7 <= PRAZO_REEMBOLSO_D })) });
    }
    if (acao === "dados") {
      if (!validade && !teste) return recusa("sem_acesso", a ? "Aguardando a aprovação da cobrança no cartão. Atualize em instantes." : "Sua assinatura não está ativa. Assine para ver os editais.", 402);
      const [rs, lidos, marcas, perfil, ligados] = await Promise.all([
        sql`select distinct on (ramo) ramo, gerado, linhas from radar.relatorios where coalesce(conferencia->>'vendavel','true')<>'false' order by ramo, gerado desc`,
        sql`select numero_controle, selo, n_itens from radar.edital_itens where itens is not null`,
        sql`select edital_id, marca, motivo from radar.marcas where conta_id=${c.id}`, perfilDe(c.id), recursos()]);
      const itens = new Map(lidos.map((i: any) => [i.numero_controle, i])), agora = agoraBrasilia();
      const meus = rs.filter((r: any) => RAMOS[r.ramo] && (!teste || teste.ramos.includes(r.ramo)));
      return json({ ok: true, validade: validade ?? teste!.fim, teste: teste ? { ate: teste.fim, ramos: teste.ramos, ufs: teste.ufs } : null,
        marcas: Object.fromEntries(marcas.map((m: any) => [m.edital_id, { marca: m.marca, motivo: m.motivo }])),
        recursos: ligados, perfil, resposta: perfil ? await respostaDaConta(perfil, meus.flatMap((r: any) => r.linhas)) : null,
        ramos: meus.map((r: any) => ({ ramo: r.ramo, nome: RAMOS[r.ramo], gerado: r.gerado,
          linhas: r.linhas.filter((l: any) => String(l.fim_propostas) > agora).map(({ setor_sinal: _, ...l }: any) => ({ ...l, selo: itens.get(l.id)?.selo ?? null, n_itens: itens.get(l.id)?.n_itens ?? null })) })) });
    }
    const cancelaTodas = async () => { // todas as assinaturas vivas da conta; devolve as que não deu para cancelar
      const falhas: { status: string }[] = [];
      for (const x of vivas) {
        if (!x.preapproval_id) continue;
        try { await cancelarAssinatura(x); }
        catch (e) { await registrar("erro", { etapa: "cancelar_assinatura", id: x.id, e: String(e) }, x.ambiente); falhas.push({ status: x.status }); }
      }
      return falhas;
    };
    if (acao === "cancelar") {
      if (!a) return json({ ok: true, repetido: true, mensagem: "Não há renovação ativa nesta conta." });
      const falhas = await cancelaTodas();
      if (falhas.length) return json({ ok: false, motivo: "cancelar_falhou", canceladas: vivas.length - falhas.length, nao_canceladas: falhas,
        mensagem: "O Mercado Pago não confirmou o cancelamento e a renovação continua ativa. Tente de novo em alguns minutos." }, 503);
      return json({ ok: true, canceladas: vivas.length, mensagem: `Renovação cancelada. Nada mais será cobrado. Seu acesso continua até ${validade ? new Date(validade).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "o fim do período pago"}.` });
    }
    const { payment_id } = await req.json().catch(() => ({}));
    const [ped] = await sql`select * from radar.pedidos where conta_id=${c.id} and payment_id=${String(payment_id ?? "")} and tipo='assinatura'`;
    if (!ped) return recusa("pagamento_nao_encontrado", "Pagamento não encontrado nesta conta.", 404);
    if (ped.estado === "reembolsado") return json({ ok: true, repetido: true, mensagem: "Este pagamento já foi reembolsado." });
    if ((Date.now() - new Date(ped.criado).getTime()) / 8.64e7 > PRAZO_REEMBOLSO_D) return recusa("fora_do_prazo", `O reembolso vale por ${PRAZO_REEMBOLSO_D} dias após o pagamento.`);
    await reembolsar(ped.ambiente, ped, "pedido_do_assinante");
    const [depois] = await sql`select estado from radar.pedidos where id=${ped.id}`;
    if (depois.estado !== "reembolsado") return recusa("reembolso_falhou", "Não conseguimos pedir o reembolso agora. Tente de novo em alguns minutos.", 503);
    if ((await cancelaTodas()).length) // reembolso também para as cobranças futuras
      return json({ ok: true, renovacao_ativa: true, mensagem: "Reembolso solicitado ao Mercado Pago, mas a renovação ainda não foi cancelada. Clique em \"Cancelar renovação\" em alguns minutos." });
    return json({ ok: true, mensagem: "Reembolso solicitado ao Mercado Pago e renovação cancelada. O acesso deste pagamento terminou agora." });
  }

  if (acao === "reconciliar" && admin) { // robô diário: relê assinaturas e pagamentos no MP (webhook perdido, chargeback em até 180 dias)
    let mudou = 0, erros = 0, ultimo_erro = "";
    const falha = (e: unknown) => { erros++; ultimo_erro = String(e).slice(0, 200); };
    const as = await sql`select preapproval_id, status from radar.assinaturas where ambiente=${amb} and preapproval_id is not null and (status<>'cancelled' or atualizado > now() - interval '40 days')`;
    for (const x of as) { try { const r = await sincronizarAssinatura(amb, x.preapproval_id); if (r && r.status !== x.status) mudou++; } catch (e) { falha(e); } }
    const ps = await sql`select payment_id, ambiente, estado, status_pagamento from radar.pedidos where estado<>'reembolsado' and gateway='mp' and criado > now() - interval '200 days' and ambiente=${amb}`;
    for (const p of ps) {
      try { const r = await sincronizar(p.ambiente, p.payment_id); if (r.status !== p.status_pagamento) mudou++; } catch (e) { falha(e); }
    }
    await registrar("reconciliacao", { assinaturas: as.length, conferidos: ps.length, mudou, erros, ultimo_erro }, amb);
    return json({ ok: true, assinaturas: as.length, conferidos: ps.length, mudou, erros, ultimo_erro });
  }
  return null;
}

async function rota(req: Request, url: URL) {
  const acao = url.searchParams.get("acao") ?? "";
  const chaveAdm = req.headers.get("x-radar-admin") ?? "";
  const admin = chaveAdm.length >= 32 && (await sha(chaveAdm)) === (await cfg("admin_sha")); // só o hash fica no banco
  const amb: Amb = url.searchParams.get("teste") === "1" ? "teste" : "real";
  if (amb === "teste" && !admin) return recusa("so_admin", "Modo de teste exige chave.", 403);
  const ass = await rotaAssinatura(req, url, acao, amb, admin);
  if (ass) return ass;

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
    const [{ n }] = await sql`select count(*)::int n from radar.pedidos where criado > now() - interval '1 minute' and gateway='mp'`; // PIX gerado e não pago não pode travar entrega
    if (n >= MAX_PEDIDOS_MIN) return recusa("ocupado", "Muitos pedidos agora. Tente em 1 minuto; seu pagamento está seguro.", 429);
    let p: any;
    try { p = await mp(amb, "GET", `/v1/payments/${encodeURIComponent(pid)}`); }
    catch (e) {
      // rota pública: número inventado não é defeito nosso e não pode contar para a pausa das vendas
      if ([400, 403, 404].includes(statusMp(e))) { await registrar("entrega_inexistente", { pid }, amb); return recusa("pagamento_nao_encontrado", "Não achamos esse pagamento no Mercado Pago. Se acabou de pagar, recarregue em 1 minuto.", 404); }
      await registrar("erro", { etapa: "entrega_consulta_mp", pid, e: String(e) }, amb); return recusa("pagamento_nao_encontrado", "Não achamos esse pagamento no Mercado Pago. Se acabou de pagar, recarregue em 1 minuto.");
    }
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
    const csv = "\uFEFF" + [cols.join(";"), ...daUf(r, ped.uf).map((l: any) => cols.map((c) => esc(l[c])).join(";"))].join("\r\n");
    return new Response(csv, { headers: { ...CORS, "Content-Type": "text/csv; charset=utf-8", "Content-Disposition": `attachment; filename="radar-${ped.ramo}-${ped.uf}-${String(r.gerado).slice(0, 10)}.csv"` } });
  }

  if (acao === "corrigir" || acao === "reembolso") {
    const { t, motivo } = await req.json().catch(() => ({}));
    const [ped] = await sql`select * from radar.pedidos where token=${String(t ?? "")} and gateway='mp'`;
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
    const tipo = String(corpo.type ?? url.searchParams.get("type") ?? url.searchParams.get("topic") ?? "payment");
    await sql`insert into radar.eventos (id, tipo, corpo) values (${evId}, ${tipo}, ${sql.json(corpo)}) on conflict do nothing`;
    const [ev] = await sql`select processado from radar.eventos where id=${evId}`;
    if (ev?.processado) return json({ ok: true, repetido: true }); // já tratada; a que falhou antes passa de novo
    const op = { rapido: true };
    try {
      let emailFalhou = false;
      if (dataId && tipo === "subscription_preapproval") emailFalhou = !!(await sincronizarAssinatura(amb, dataId, op))?.email_falhou;
      else if (dataId && tipo === "subscription_authorized_payment") { // cobrança mensal: relê a assinatura e o pagamento dela
        const ap: any = await mp(amb, "GET", `/authorized_payments/${encodeURIComponent(dataId)}`, undefined, undefined, op);
        const a = ap.preapproval_id ? await sincronizarAssinatura(amb, String(ap.preapproval_id), { ...op, soStatus: true }) : null;
        if (a && ap.payment?.id) emailFalhou = (await sincronizar(amb, String(ap.payment.id), op, a)).gravado === "email_falhou";
        else await sql`update radar.eventos set corpo = corpo || ${sql.json({ sem_pagamento: { status: ap.status ?? null, campos: Object.keys(ap) } })} where id=${evId}`; // cobrança só agendada ou formato novo
      } else if (dataId && tipo === "payment") // pagamento (inclui reembolso/chargeback): atualiza o pedido e grava se for da assinatura
        emailFalhou = (await sincronizar(amb, dataId, op)).gravado === "email_falhou";
      if (emailFalhou) throw new Error("email_nao_enviado");
    } catch (e) { // 500 e evento em aberto: o MP reenvia
      await registrar("erro", { etapa: "webhook_sync", tipo, dataId, e: String(e) }, amb);
      return json({ ok: false, motivo: "tente_de_novo" }, 500);
    }
    await sql`update radar.eventos set processado=true where id=${evId}`;
    return json({ ok: true });
  }

  if (acao === "visita") { // contador próprio do site (sem IP cru: só hash do IP+navegador+dia com sal secreto)
    const b = await req.json().catch(() => ({}));
    const t = (x: unknown, n: number) => String(x ?? "").slice(0, n);
    const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
    const vis = (await sha(`${ip}|${req.headers.get("user-agent") ?? ""}|${new Date().toISOString().slice(0, 10)}|${await cfg("admin_sha")}`)).slice(0, 16);
    const p = t(b.p, 120);
    if (!p.startsWith("/")) return recusa("corpo_invalido", "p");
    await sql`insert into radar.visitas (pagina, origem, ref, visitante) values (${p}, ${t(b.o, 30) || "direto"}, ${t(b.r, 120) || null}, ${vis})`;
    return json({ ok: true });
  }
  if (acao === "acessos") { // painel de acessos: chave só de leitura (hash em radar.config painel_sha)
    const k = url.searchParams.get("k") ?? "";
    if (!admin && !(k.length >= 32 && (await sha(k)) === (await cfg("painel_sha")))) return recusa("so_admin", "Chave inválida.", 403);
    const dia = sql`(quando at time zone 'America/Sao_Paulo')::date`;
    const dias = await sql`with v as (select ${dia} d, origem, visitante from radar.visitas where quando > now() - interval '30 days'),
      r as (select ${dia} d, tipo from radar.registro where ambiente='real' and quando > now() - interval '30 days' and tipo in ('checkout','checkout_assinatura','checkout_anual_pix','checkout_mes_pix','venda','venda_assinatura','venda_anual_pix','venda_mes_pix'))
      select d::text dia, (select count(*) from v where v.d=x.d)::int visitas, (select count(distinct visitante) from v where v.d=x.d)::int visitantes,
        coalesce((select jsonb_object_agg(origem, n) from (select origem, count(*)::int n from v where v.d=x.d group by 1) o), '{}') por_origem,
        (select count(*) from r where r.d=x.d and tipo like 'checkout%')::int cliques_comprar, (select count(*) from r where r.d=x.d and tipo like 'venda%')::int vendas
      from (select d from v union select d from r) x order by d`;
    const origens = await sql`select origem, count(*)::int visitas, count(distinct visitante)::int visitantes from radar.visitas where quando > now() - interval '30 days' group by 1 order by 2 desc`;
    const paginas = await sql`select pagina, count(*)::int visitas, count(distinct visitante)::int visitantes from radar.visitas where quando > now() - interval '30 days' group by 1 order by 2 desc limit 15`;
    // e-mails frios do Bird (robô gerador/cliques_bird.py): enviado = saiu do agendamento; aberto/clicado = ao menos 1 vez
    const em = sql`from radar.emails_bird where status not in ('scheduled','canceled') and enviado > now() - interval '30 days'`;
    const conta = sql`count(*)::int enviados, count(*) filter (where entregues>0)::int entregues, count(*) filter (where aberturas>0)::int abertos, count(*) filter (where cliques>0)::int clicados`;
    const email_dias = await sql`select (enviado at time zone 'America/Sao_Paulo')::date::text dia, ${conta} ${em} group by 1 order by 1 desc`;
    const email_ramos = await sql`select ramo, uf, ${conta} ${em} group by 1,2 order by clicados desc, abertos desc, enviados desc limit 30`;
    const [email_lido] = await sql`select max(atualizado) quando from radar.emails_bird`;
    return json({ atualizado: new Date().toISOString(), dias, origens, paginas, email: { dias: email_dias, ramos: email_ramos, lido: email_lido?.quando ?? null } });
  }

  if (!admin) return recusa("acao_desconhecida", "Ação desconhecida.", 404);

  if (acao === "consultar_mp") { // diagnóstico de recusa: só campos sem dado pessoal (nunca o token)
    const id = (url.searchParams.get("id") ?? "").replace(/[^\w-]/g, ""), tipo = url.searchParams.get("tipo") ?? "payment";
    if (tipo === "preapproval") { const r = await mp(amb, "GET", `/preapproval/${id}`); return json({ status: r.status, criado: r.date_created, ultima: r.last_modified, resumo: r.summarized }); }
    if (tipo === "authorized_payment") { const r = await mp(amb, "GET", `/authorized_payments/${id}`); return json({ status: r.status, motivo: r.rejection_code ?? null, tentativa: r.retry_attempt, pagamento: r.payment ?? null }); }
    const r = await mp(amb, "GET", `/v1/payments/${id}`);
    return json({ status: r.status, status_detail: r.status_detail, metodo: r.payment_method_id, tipo: r.payment_type_id, valor: r.transaction_amount, criado: r.date_created,
      pagador_e_vendedor: !!r.payer?.id && String(r.payer.id) === String(r.collector_id), origem: r.operation_type, descricao: r.description });
  }

  if (acao === "assinaturas_mp") { // situação no MP das assinaturas pedidas por id; com cancelar=true cancela SÓ as que ainda estão pendentes (nunca uma que cobra)
    const { ids, cancelar } = await req.json().catch(() => ({}));
    if (!Array.isArray(ids) || !ids.length || ids.length > 20 || !ids.every((i) => /^[\w-]{6,64}$/.test(String(i)))) return recusa("corpo_invalido", "ids");
    const saida: unknown[] = [];
    for (const id of ids.map(String)) {
      const [x] = await sql`select * from radar.assinaturas where preapproval_id=${id} and ambiente=${amb}`;
      if (!x) { saida.push({ id, resultado: "nao_esta_no_banco" }); continue; }
      try {
        const antes = String((await mp(amb, "GET", `/preapproval/${encodeURIComponent(id)}`)).status);
        if (cancelar === true && antes === "pending") await cancelarAssinatura(x);
        else if (antes !== x.status) await sql`update radar.assinaturas set status=${antes}, atualizado=now() where id=${x.id}`;
        saida.push({ id, antes, depois: cancelar === true && antes === "pending" ? String((await mp(amb, "GET", `/preapproval/${encodeURIComponent(id)}`)).status) : antes });
      } catch (e) { saida.push({ id, resultado: "falhou", e: String(e).slice(0, 120) }); }
    }
    return json({ ok: true, assinaturas: saida });
  }

  if (acao === "emails_bird") { // robô sem IA grava o estado de cada e-mail frio lido no Bird (contagens, sem o endereço: só hash)
    const lista = await req.json().catch(() => null);
    if (!Array.isArray(lista) || lista.length > 1000) return recusa("corpo_invalido", "lista");
    const n = (x: unknown) => Math.max(0, Math.trunc(Number(x) || 0)), t = (x: unknown, k: number) => x == null ? null : String(x).slice(0, k);
    const linhas = lista.filter((e: any) => /^em_\w{10,40}$/.test(String(e?.id))).map((e: any) => ({ id: String(e.id), campanha: t(e.campanha, 40), ramo: t(e.ramo, 40), uf: t(e.uf, 2),
      link: t(e.link, 200), para_hash: t(e.para_hash, 64), enviado: e.enviado ? new Date(e.enviado) : null, status: t(e.status, 30),
      entregues: n(e.entregues), aberturas: n(e.aberturas), cliques: n(e.cliques), atualizado: new Date() }));
    if (linhas.length) await sql`insert into radar.emails_bird ${sql(linhas)} on conflict (id) do update set status=excluded.status, enviado=excluded.enviado,
      entregues=excluded.entregues, aberturas=excluded.aberturas, cliques=excluded.cliques, atualizado=now()`;
    return json({ ok: true, gravados: linhas.length });
  }
  if (acao === "salvar") { // gerador diário (GitHub Actions) entrega o relatório conferido
    const { ramo, linhas, chamadas, conferencia, gerado } = await req.json();
    if (!RAMOS[ramo] || !Array.isArray(linhas)) return recusa("corpo_invalido", "ramo/linhas");
    const quando = gerado ? new Date(gerado) : new Date(); // hora da rodada, igual em todo reenvio; data no futuro ficaria sempre como a mais nova
    if (isNaN(quando.getTime()) || quando.getTime() > Date.now() + 6e5) return recusa("corpo_invalido", "gerado");
    await sql`insert into radar.relatorios (ramo, gerado, linhas, chamadas, conferencia) values (${ramo}, ${quando}, ${sql.json(linhas)}, ${chamadas ?? 0}, ${sql.json(conferencia ?? {})})
      on conflict (ramo, gerado) do update set linhas=excluded.linhas, chamadas=excluded.chamadas, conferencia=excluded.conferencia`;
    await registrar("relatorio", { ramo, linhas: linhas.length }, amb);
    try { await sql`insert into radar.editais_vistos (numero_controle) select distinct l->>'id' from jsonb_array_elements(${sql.json(linhas)}) l where l->>'id' is not null on conflict do nothing`; }
    catch (e) { await registrar("editais_vistos_falhou", { ramo, e: String(e).slice(0, 200) }, amb).catch(() => {}); }
    try { await enfileirarResultados(ramo, linhas); } // a fila é acessório: falha aqui não derruba a entrega nem conta para a pausa das vendas
    catch (e) { console.error("fila_resultados", String(e).slice(0, 200)); await registrar("fila_resultados_falhou", { ramo, e: String(e).slice(0, 200) }, amb).catch(() => {}); }
    return json({ ok: true, ramo, linhas: linhas.length });
  }
  if (acao === "relatorio") { // a lista valendo de um ramo, para o robô diário (o repositório é público e não guarda mais as listas)
    const ramo = url.searchParams.get("ramo") ?? "";
    if (!RAMOS[ramo]) return recusa("corpo_invalido", "ramo");
    const [r] = await sql`select linhas, conferencia from radar.relatorios where ramo=${ramo} and coalesce(conferencia->>'vendavel','true')<>'false' order by gerado desc limit 1`;
    return json({ ok: true, relatorio: r ? { ramo, linhas: r.linhas, conferencia: r.conferencia ?? {} } : null });
  }
  if (acao === "convidar_teste") return await convidarTeste(await req.json().catch(() => ({})), amb);
  if (/^(resultados|itens|fichas|avisos)_/.test(acao)) {
    const grupo = acao.split("_")[0];
    try { const r = await ({ itens: rotaItens, fichas: rotaFichas, avisos: rotaAvisos } as any)[grupo]?.(req, url, acao) ?? (grupo === "resultados" ? await rotaResultados(req, url, acao) : null); if (r) return r; }
    catch (e) { // tipo próprio no registro: erro desta coleta não pode somar para a pausa automática das vendas
      const dado = /^22/.test(String((e as any)?.code ?? "")); // valor que não cabe no campo: o coletor marca o edital e segue
      await registrar(`${grupo}_falhou`, { acao, codigo: (e as any)?.code ?? null }, amb).catch(() => {});
      return recusa(dado ? "linha_invalida" : "falha_interna", "Não gravado.", dado ? 422 : 500);
    }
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
    return json({ pausado: await cfg("pausado"), pausado_por: await cfg("pausado_por") ?? null, dinheiro, sacado_para_banco: "não medido pela API (saque é manual no Mercado Pago)", relatorios: rel, ultimas_24h: reg });
  }
  return recusa("acao_desconhecida", "Ação desconhecida.", 404);
}

// ---------- Resultados (vencedor e preço homologado), coletados por gerador/resultados.py ----------
// Editais do relatório que encerram até depois de amanhã entram na fila; os já conhecidos só têm os dados do edital atualizados.
async function enfileirarResultados(ramo: string, linhas: any[]) {
  const fila = new Map<string, unknown>();
  for (const l of linhas) {
    const m = /^(\d{14})-1-(\d{1,9})\/(\d{4})$/.exec(String(l?.id ?? "")), fim = String(l?.fim_propostas ?? "");
    if (!m || !/^\d{4}-\d\d-\d\dT\d\d:\d\d/.test(fim)) continue;
    const quando = new Date(`${fim.slice(0, 16)}:00-03:00`); // o PNCP informa a hora de Brasília
    if (isNaN(quando.getTime())) continue;
    fila.set(m[0], { numero_controle: m[0], cnpj_orgao: m[1], ano: Number(m[3]), sequencial: Number(m[2]), uf: l.uf ?? null, orgao_nome: l.orgao ?? null, encerramento: quando.toISOString() });
  }
  if (!fila.size) return;
  await sql`insert into radar.coleta_resultados (numero_controle, cnpj_orgao, ano, sequencial, uf, orgao_nome, setor, encerramento, proximo_em)
    select x.numero_controle, x.cnpj_orgao, x.ano, x.sequencial, x.uf, x.orgao_nome, ${ramo}, x.encerramento, now()
    from jsonb_to_recordset(${sql.json([...fila.values()] as any)}) x(numero_controle text, cnpj_orgao text, ano int, sequencial int, uf text, orgao_nome text, encerramento timestamptz)
    where (x.encerramento at time zone 'America/Sao_Paulo')::date <= (now() at time zone 'America/Sao_Paulo')::date + 2
    on conflict (numero_controle) do update set uf=excluded.uf, orgao_nome=excluded.orgao_nome, setor=excluded.setor, encerramento=excluded.encerramento, atualizado_em=now()`;
}

const STATUS_RESULTADO = ["coletado", "sem_itens", "sem_resultado", "erro"], MAX_TENTATIVAS_RESULTADO = 20;
async function rotaResultados(req: Request, url: URL, acao: string): Promise<Response | null> {
  const limite = (padrao: number, teto: number) => Math.min(teto, Math.max(1, Math.trunc(Number(url.searchParams.get("limite")) || padrao)));
  const filtro = (k: string) => (url.searchParams.get(k) ?? "").trim() || null;

  if (acao === "resultados_pendentes") { // só prazo já encerrado; o que espera há mais tempo vem primeiro, senão os editais novos nunca deixam a vez para as novas tentativas
    // fila=backfill: histórico, separado do dia a dia; primeiro uma passada por todos, na ordem de prioridade, e só depois as novas tentativas
    return json(await sql`select numero_controle, cnpj_orgao, ano, sequencial, uf, orgao_nome, setor, encerramento, tentativas from radar.coleta_resultados
      where proximo_em <= now() and encerramento <= now() and tentativas < ${MAX_TENTATIVAS_RESULTADO} and (prioridade > 0) = ${url.searchParams.get("fila") === "backfill"}
      order by case when prioridade > 0 then (tentativas > 0)::int else 0 end, prioridade, proximo_em, encerramento desc limit ${limite(50, 200)}`);
  }

  if (acao === "resultados_salvar") {
    const { numero_controle, status, linhas } = await req.json().catch(() => ({}));
    if (typeof numero_controle !== "string" || !STATUS_RESULTADO.includes(status) || !Array.isArray(linhas) || linhas.length > 20000) return recusa("corpo_invalido", "numero_controle/status/linhas");
    if (linhas.some((l: any) => !Number.isInteger(l?.numero_item))) return recusa("linha_invalida", "numero_item");
    return await sql.begin(async (tx: any) => {
      const [f] = await tx`select numero_controle from radar.coleta_resultados where numero_controle=${numero_controle} for update`;
      if (!f) return recusa("fora_da_fila", "Edital não está na fila.", 404);
      const gravadas = !linhas.length ? [] : await tx`insert into radar.resultados (chave, numero_controle, cnpj_orgao, ano, sequencial, uf, orgao_nome, numero_item, descricao_item, unidade_medida,
          quantidade_homologada, valor_unitario_homologado, valor_total_homologado, percentual_desconto, ni_fornecedor, tipo_pessoa, nome_fornecedor, porte_fornecedor, natureza_juridica,
          localidade_fornecedor, data_resultado, situacao, data_cancelamento, motivo_cancelamento, ordem_classificacao_srp, setores)
        select distinct on (k.chave) k.chave, f.numero_controle, f.cnpj_orgao, f.ano, f.sequencial, f.uf, f.orgao_nome, x.numero_item, x.descricao_item, x.unidade_medida,
          x.quantidade_homologada, x.valor_unitario_homologado, x.valor_total_homologado, x.percentual_desconto, x.ni_fornecedor, x.tipo_pessoa, x.nome_fornecedor, x.porte_fornecedor, x.natureza_juridica,
          x.localidade_fornecedor, x.data_resultado, x.situacao, x.data_cancelamento, x.motivo_cancelamento, x.ordem_classificacao_srp, coalesce(x.setores, '{}')
        from radar.coleta_resultados f, jsonb_to_recordset(${tx.json(linhas.map((l: any, posicao: number) => ({ ...l, posicao })))}) x(posicao int, numero_item int, descricao_item text, unidade_medida text, quantidade_homologada numeric, valor_unitario_homologado numeric,
          valor_total_homologado numeric, percentual_desconto numeric, ni_fornecedor text, tipo_pessoa text, nome_fornecedor text, porte_fornecedor text, natureza_juridica text, localidade_fornecedor text,
          data_resultado date, situacao text, data_cancelamento date, motivo_cancelamento text, ordem_classificacao_srp text, setores text[]),
          lateral (select md5(f.numero_controle || '|' || x.numero_item || '|' || coalesce(x.ni_fornecedor,'') || '|' || coalesce(x.data_resultado::text,'') || '|' || coalesce(x.ordem_classificacao_srp,'')) chave) k
        where f.numero_controle=${numero_controle}
        order by k.chave, (x.data_cancelamento is not null), x.posicao desc -- o PNCP mantém o resultado cancelado (valor zero) ao lado do corrigido, com a mesma chave: fica o válido mais recente
        on conflict (chave) do update set uf=excluded.uf, orgao_nome=excluded.orgao_nome, descricao_item=excluded.descricao_item, unidade_medida=excluded.unidade_medida, quantidade_homologada=excluded.quantidade_homologada,
          valor_unitario_homologado=excluded.valor_unitario_homologado, valor_total_homologado=excluded.valor_total_homologado, percentual_desconto=excluded.percentual_desconto, tipo_pessoa=excluded.tipo_pessoa,
          nome_fornecedor=excluded.nome_fornecedor, porte_fornecedor=excluded.porte_fornecedor, natureza_juridica=excluded.natureza_juridica, localidade_fornecedor=excluded.localidade_fornecedor, situacao=excluded.situacao,
          data_cancelamento=excluded.data_cancelamento, motivo_cancelamento=excluded.motivo_cancelamento, setores=excluded.setores, atualizado_em=now()
        returning (xmax = 0) nova`;
      const [q] = await tx`update radar.coleta_resultados set tentativas=tentativas+1, ultima_tentativa=now(), ultimo_status=${status}, atualizado_em=now(),
        proximo_em = case when tentativas+1 >= ${MAX_TENTATIVAS_RESULTADO} then null
          else now() + case ${status}::text when 'sem_itens' then interval '3 days' when 'sem_resultado' then interval '2 days' when 'erro' then interval '1 day' end end
        where numero_controle=${numero_controle} returning tentativas, proximo_em`; // 'coletado' não tem prazo novo: now() + null = null
      return json({ ok: true, status, recebidas: linhas.length, novas: gravadas.filter((g: any) => g.nova).length, atualizadas: gravadas.filter((g: any) => !g.nova).length, ...q });
    });
  }

  if (acao === "resultados_consulta") { // CPF nunca sai inteiro: nem no documento, nem dentro do nome (razão social de MEI costuma trazer o CPF do dono)
    const setor = filtro("setor"), uf = filtro("uf")?.toUpperCase() ?? null, cnpj = filtro("cnpj_orgao")?.replace(/\D/g, "") ?? null;
    return json(await sql`select numero_controle, cnpj_orgao, orgao_nome, uf, numero_item, descricao_item, unidade_medida, quantidade_homologada, valor_unitario_homologado, valor_total_homologado, percentual_desconto,
        case when tipo_pessoa is distinct from 'PJ' or ni_fornecedor ~ '^\\D*(\\d\\D*){11}$' then '********' || right(ni_fornecedor, 3) else ni_fornecedor end ni_fornecedor, tipo_pessoa,
        regexp_replace(nome_fornecedor, '(^|\\D)\\d{3}[.]?\\d{3}[.]?\\d{2}(\\d)-?(\\d{2})(?!\\d)', '\\1********\\2\\3', 'g') nome_fornecedor, porte_fornecedor, data_resultado::text data_resultado, situacao,
        data_cancelamento::text data_cancelamento, ordem_classificacao_srp, setores
      from radar.resultados where (${setor}::text is null or setores @> array[${setor}::text]) and (${uf}::text is null or uf=${uf}) and (${cnpj}::text is null or cnpj_orgao=${cnpj})
      order by data_resultado desc nulls last, id limit ${limite(100, 500)}`);
  }
  return null;
}

// ---------- Itens dos editais abertos (coletados por gerador/itens.py), marcas do cliente e convite de teste ----------
// Itens de todos os setores e estados. Na fila, estes setores passam na frente; ampliar a ficha por IA (que custa) é outra decisão, em UFS_FICHA.
const PRIMEIROS = ["alimentos"], UFS_FICHA = ["MG"], MAX_FILA = 2000;
const ID_EDITAL = /^\d{14}-1-\d{1,9}\/\d{4}$/;
const ME_EPP = ["exclusivo", "cota", "subcontratacao", "aberto"], RESERVADO = ["exclusivo", "cota"];
const STATUS_ITENS = ["coletado", "sem_itens", "erro"];
const DO_PAINEL = ["marcar", "perfil", "ficha", "custo"];
const MARCAS = ["vou_disputar", "nao_serve"], MOTIVOS = ["produto", "distancia", "valor", "prazo", "documentos", "outro"], MAX_MARCAS = 5000;
const TESTE_D = 7, MAX_TESTE_D = 15, MAX_TESTES = 5;

// todo = todos os itens só para ME/EPP; em_parte = alguns; aberto = o órgão informou que nenhum é; null = faltou informação para afirmar
function seloDosItens(itens: { me_epp: string | null }[]) {
  const so = itens.filter((i) => RESERVADO.includes(i.me_epp ?? "")).length;
  if (so) return so === itens.length ? "todo" : "em_parte";
  return itens.length && itens.every((i) => i.me_epp) ? "aberto" : null;
}

async function rotaItens(req: Request, url: URL, acao: string): Promise<Response | null> {
  if (acao === "itens_pendentes") { // editais abertos: primeiro os nunca lidos (na frente os estados de clientes ativos, depois alimentos, depois o que fecha antes); depois a releitura (o órgão pode retificar)
    const limite = Math.min(MAX_FILA, Math.max(1, Math.trunc(Number(url.searchParams.get("limite")) || 150)));
    return json(await sql`select x.id numero_controle, x.ramo from (
        select distinct on (l->>'id') l->>'id' id, r.ramo, l->>'uf' uf, l->>'fim_propostas' fim
        from (select distinct on (ramo) ramo, linhas from radar.relatorios where ramo in ${sql(Object.keys(RAMOS))} and coalesce(conferencia->>'vendavel','true')<>'false' order by ramo, gerado desc) r,
        jsonb_array_elements(r.linhas) l
        where l->>'fim_propostas' > to_char(now() at time zone 'America/Sao_Paulo', 'YYYY-MM-DD"T"HH24:MI')
        order by l->>'id', (r.ramo in ${sql(PRIMEIROS)}) desc, r.ramo) x
      left join radar.edital_itens e on e.numero_controle=x.id
      where e.numero_controle is null or e.proximo_em <= now() order by (e.consultado is not null), (x.uf in (select unnest(p.ufs) from radar.perfis p where ${comAcesso(sql`p.conta_id`)})) desc, (x.ramo in ${sql(PRIMEIROS)}) desc, x.fim, x.id limit ${limite}`);
  }
  if (acao === "itens_resumo") // por setor: abertos, com itens, o que o PNCP não trouxe e o que falta ler (edital em dois setores conta nos dois)
    return json(await sql`select r.ramo, count(distinct l->>'id')::int abertos, count(distinct l->>'id') filter (where e.itens is not null)::int com_itens,
        count(distinct l->>'id') filter (where e.itens is null and e.status='sem_itens')::int sem_itens, count(distinct l->>'id') filter (where e.itens is null and e.status='erro')::int erro,
        count(distinct l->>'id') filter (where e.numero_controle is null)::int nao_lidos
      from (select distinct on (ramo) ramo, linhas from radar.relatorios where ramo in ${sql(Object.keys(RAMOS))} and coalesce(conferencia->>'vendavel','true')<>'false' order by ramo, gerado desc) r,
        jsonb_array_elements(r.linhas) l left join radar.edital_itens e on e.numero_controle=l->>'id'
      where l->>'fim_propostas' > to_char(now() at time zone 'America/Sao_Paulo', 'YYYY-MM-DD"T"HH24:MI') group by 1 order by 2 desc`);
  if (acao === "itens_salvar") {
    const { numero_controle, ramo, status, itens } = await req.json().catch(() => ({}));
    if (!ID_EDITAL.test(String(numero_controle)) || !Object.hasOwn(RAMOS, String(ramo)) || !STATUS_ITENS.includes(status) || !Array.isArray(itens) || itens.length > 20000 || (status === "coletado") !== itens.length > 0)
      return recusa("corpo_invalido", "numero_controle/ramo/status/itens");
    const num = (x: unknown) => typeof x === "number" && isFinite(x) ? x : null;
    const limpos = itens.map((i: any) => ({ n: i?.n, descricao: String(i?.descricao ?? "").slice(0, 2000), qtd: num(i?.qtd), unidade: i?.unidade ? String(i.unidade).slice(0, 60) : null,
      valor_unit: num(i?.valor_unit), valor_total: num(i?.valor_total), me_epp: ME_EPP.includes(i?.me_epp) ? i.me_epp : null }));
    if (limpos.some((i: any) => !Number.isInteger(i.n))) return recusa("linha_invalida", "n");
    const leu = status === "coletado", selo = leu ? seloDosItens(limpos) : null, espera = { coletado: "3 days", sem_itens: "1 day", erro: "6 hours" }[status as string]!;
    await sql`insert into radar.edital_itens (numero_controle, ramo, itens, busca, selo, n_itens, status, consultado, proximo_em)
      values (${numero_controle}, ${ramo}, ${leu ? sql.json(limpos) : null}, ${leu ? sql.json(compacto(limpos)) : null}, ${selo}, ${leu ? limpos.length : null}, ${status}, ${leu ? new Date() : null}, now() + ${espera}::interval)
      on conflict (numero_controle) do update set ramo=excluded.ramo, status=excluded.status, proximo_em=excluded.proximo_em, atualizado_em=now(),
        itens=case when ${leu} then excluded.itens else edital_itens.itens end, busca=case when ${leu} then excluded.busca else edital_itens.busca end, selo=case when ${leu} then excluded.selo else edital_itens.selo end,
        n_itens=case when ${leu} then excluded.n_itens else edital_itens.n_itens end, consultado=coalesce(excluded.consultado, edital_itens.consultado)`;
    return json({ ok: true, status, itens: limpos.length, selo });
  }
  return null;
}

// ramos = setores do convite; null = assinante, vê todos. O edital pode estar em mais de um setor, e edital_itens guarda só um: por isso olha também a lista atual dos setores do convite.
async function comItens(id: string, ramos: string[] | null) {
  if (!ID_EDITAL.test(id)) return null;
  const [e] = await sql`select ramo, selo, consultado, itens from radar.edital_itens where numero_controle=${id} and itens is not null`;
  if (!e || !ramos || ramos.includes(e.ramo)) return e ?? null;
  const [l] = await sql`select 1 from (select distinct on (ramo) linhas from radar.relatorios where ramo in ${sql(ramos)} and coalesce(conferencia->>'vendavel','true')<>'false' order by ramo, gerado desc) r where r.linhas @> ${sql.json([{ id }])}`;
  return l ? e : null;
}
async function itensDoEdital(id: string, ramos: string[] | null) {
  const e = await comItens(id, ramos);
  if (!e) return recusa("itens_indisponiveis", "Ainda não temos os itens deste edital. Veja no PNCP.", 404);
  return json({ ok: true, id, selo: e.selo, consultado: e.consultado, itens: e.itens });
}

async function marcar(contaId: number, b: any) {
  const id = String(b?.id ?? ""), marca = b?.marca ?? null, motivo = b?.motivo ?? null;
  if (!ID_EDITAL.test(id) || (marca !== null && !MARCAS.includes(marca)) || (motivo !== null && (marca !== "nao_serve" || !MOTIVOS.includes(motivo)))) return recusa("corpo_invalido", "Não foi possível salvar esta marcação.");
  if (marca === null) await sql`delete from radar.marcas where conta_id=${contaId} and edital_id=${id}`;
  else {
    const [{ n }] = await sql`select count(*)::int n from radar.marcas where conta_id=${contaId} and edital_id<>${id}`;
    if (n >= MAX_MARCAS) return recusa("muitas_marcas", "Você chegou ao limite de editais marcados.", 429);
    await sql`insert into radar.marcas (conta_id, edital_id, marca, motivo) values (${contaId}, ${id}, ${marca}, ${motivo})
      on conflict (conta_id, edital_id) do update set marca=excluded.marca, motivo=excluded.motivo, atualizado_em=now()`;
  }
  return json({ ok: true, id, marca, motivo });
}

// Cria (ou refaz, com link novo) o convite de uma empresa. Não envia nada: devolve o link para quem convida.
async function convidarTeste(b: any, amb: Amb) {
  const email = b?.email ? String(b.email).trim().toLowerCase() : null, rotulo = b?.rotulo ? String(b.rotulo).slice(0, 80) : null;
  const ramos = Array.isArray(b?.ramos) ? b.ramos : [], ufs = Array.isArray(b?.ufs) ? b.ufs : [];
  const fim = b?.ate ? new Date(b.ate) : new Date(Date.now() + TESTE_D * 8.64e7);
  if (!email && !rotulo) return recusa("corpo_invalido", "email ou rotulo");
  if (email && !emailOk(email)) return recusa("email_invalido", "email");
  if (!ramos.length || ramos.some((r: any) => !Object.hasOwn(RAMOS, r)) || ufs.some((u: any) => !UFS.includes(u))) return recusa("corpo_invalido", "ramos/ufs");
  if (isNaN(fim.getTime()) || fim.getTime() <= Date.now() || fim.getTime() > Date.now() + MAX_TESTE_D * 8.64e7) return recusa("corpo_invalido", "ate");
  const t = hex(crypto.getRandomValues(new Uint8Array(32))), th = await sha(t);
  return await sql.begin(async (tx: any) => {
    await tx`select pg_advisory_xact_lock(hashtext('radar.testes'))`; // dois convites ao mesmo tempo não passam do limite
    let [c] = email ? await tx`select id from radar.contas where email=${email}` : await tx`select conta_id id from radar.testes where rotulo=${rotulo}`;
    if (c && (await tx`select 1 from radar.pedidos where conta_id=${c.id} union all select 1 from radar.assinaturas where conta_id=${c.id} limit 1`).length) return recusa("ja_cliente", "Esta conta já tem assinatura ou pagamento.", 409);
    const [{ n }] = await tx`select count(*)::int n from radar.testes where fim > now() and conta_id <> ${c?.id ?? 0}`;
    if (n >= MAX_TESTES) return recusa("limite_testes", `Já há ${MAX_TESTES} testes em andamento.`, 409);
    if (!c) [c] = await tx`insert into radar.contas (email) values (${email}) returning id`;
    await tx`insert into radar.testes (conta_id, token_hash, rotulo, ramos, ufs, fim) values (${c.id}, ${th}, ${rotulo}, ${ramos}, ${ufs}, ${fim})
      on conflict (conta_id) do update set token_hash=excluded.token_hash, rotulo=coalesce(excluded.rotulo, testes.rotulo), ramos=excluded.ramos, ufs=excluded.ufs, fim=excluded.fim`;
    await tx`insert into radar.registro (tipo, detalhe, ambiente) values ('teste_convite', ${tx.json({ conta: String(c.id), ramos, ufs, fim })}, ${amb})`;
    return json({ ok: true, link: `${SITE}/painel/?k=${t}`, ate: fim, ramos, ufs });
  });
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
  if (req.method === "OPTIONS") return new Response(null, { headers: { ...CORS, "Access-Control-Max-Age": "7200" } }); // o navegador não repete a pergunta a cada chamada
  const url = new URL(req.url);
  try { return await rota(req, url); }
  catch (e) {
    const entradaRuim = /^22/.test(String((e as any)?.code ?? "")); // Postgres classe 22: texto inválido enviado por quem chamou; não conta para a pausa
    await registrar(entradaRuim ? "entrada_invalida" : "erro", { acao: url.searchParams.get("acao"), e: String(e).slice(0, 300) }, url.searchParams.get("teste") === "1" ? "teste" : "real").catch(() => {});
    if (entradaRuim) return recusa("entrada_invalida", "Dados inválidos.", 400);
    return recusa("erro_interno", "Falha temporária. Nada foi cobrado em dobro; tente de novo em instantes.", 500);
  }
});

// ---------- Meus produtos, Resposta do dia, ficha do edital, conta da sobra e aviso diário ----------
const MAX_PRODUTOS = 40, MAX_UFS = 5, NOVO_H = 26; // o relatório sai uma vez por dia
// Conta que hoje pode ver o painel: pagamento vigente ou teste em andamento (a mesma regra de validadeAtiva e testeAtivo).
const comAcesso = (conta: any) => sql`(exists (select 1 from radar.testes t where t.conta_id=${conta} and t.fim > now()) or exists (select 1 from radar.pedidos p2 where p2.conta_id=${conta}
  and ((p2.tipo='assinatura' and p2.estado='ativo') or (p2.tipo in ('anual_pix','mes_pix') and p2.estado='pago')) and p2.status_pagamento='approved' and p2.validade > now()))`;

// O que o painel já pode mostrar: a tela esconde o que está desligado.
const avisosLigados = async () => (await cfg("avisos_ligados")) === true && !!Deno.env.get("RADAR_EMAIL_AVISOS");
const recursos = async () => ({ fichas: (await cfg("fichas_liberadas")) === true, avisos: await avisosLigados() });
async function perfilDe(contaId: number) {
  const [p] = await sql`select produtos, ufs, porte, aviso from radar.perfis where conta_id=${contaId}`;
  return p ?? null;
}
async function salvarPerfil(c: any, b: any) {
  const limpo = (x: unknown) => String(x ?? "").replace(/\s+/g, " ").trim(), unicos = (l: string[]) => [...new Map(l.map((x) => [norm(x), x])).values()];
  const produtos = Array.isArray(b?.produtos) ? unicos(b.produtos.map(limpo).filter((x: string) => norm(x).length > 1)) : [];
  const ufs = Array.isArray(b?.ufs) ? [...new Set(b.ufs)] as string[] : [], aviso = b?.aviso === true;
  if (!produtos.length) return recusa("sem_produtos", "Diga pelo menos um produto que você vende.");
  if (produtos.length > MAX_PRODUTOS || produtos.some((p) => p.length > 60)) return recusa("muitos_produtos", `Use até ${MAX_PRODUTOS} produtos, cada um com até 60 letras.`);
  if (!ufs.length || ufs.length > MAX_UFS || ufs.some((u) => !UFS.includes(u))) return recusa("ufs_invalidas", `Escolha de 1 a ${MAX_UFS} estados.`);
  if (b?.porte !== "me_epp" && b?.porte !== "maior") return recusa("porte_invalido", "Diga se a empresa é ME, EPP ou MEI, ou maior.");
  if (aviso && !c.email) return recusa("sem_email", "Para receber o aviso, a conta precisa de um e-mail.");
  await sql`insert into radar.perfis (conta_id, produtos, ufs, porte, aviso, aviso_desde, aviso_token) values (${c.id}, ${produtos}, ${ufs}, ${b.porte}, ${aviso}, ${aviso ? new Date() : null}, ${hex(crypto.getRandomValues(new Uint8Array(32)))})
    on conflict (conta_id) do update set produtos=excluded.produtos, ufs=excluded.ufs, porte=excluded.porte, aviso=excluded.aviso, atualizado_em=now(),
      aviso_desde=case when excluded.aviso and not perfis.aviso then now() else perfis.aviso_desde end`;
  return json({ ok: true, perfil: await perfilDe(c.id) });
}

const agoraBrasilia = () => new Date().toLocaleString("sv-SE", { timeZone: "America/Sao_Paulo" }).replace(" ", "T").slice(0, 16);
async function respostaDaConta(perfil: any, linhas: any[]) {
  const agora = agoraBrasilia();
  const abertas = linhas.filter((l: any) => perfil.ufs.includes(l.uf) && String(l.fim_propostas) > agora), ids = [...new Set(abertas.map((l: any) => l.id))] as string[];
  if (!ids.length) return { servem: [], nao: [], abertos: 0 };
  const novos = new Set((await sql`select numero_controle from radar.editais_vistos where visto_em > now() - ${NOVO_H + " hours"}::interval and numero_controle in ${sql(ids)}`).map((v: any) => v.numero_controle));
  const porId = new Map(abertas.map((l: any) => [l.id, l])), r: { servem: any[]; nao: any[] } = { servem: [], nao: [] };
  for (let k = 0; k < ids.length; k += 300) { // em partes, para a memória da função não crescer com o número de estados
    const parte = ids.slice(k, k + 300);
    const itens = new Map((await sql`select numero_controle, coalesce(busca, itens) itens from radar.edital_itens where itens is not null and numero_controle in ${sql(parte)}`).map((i: any) => [i.numero_controle, expandir(i.itens)]));
    const x = respostaDoDia(parte.map((id) => porId.get(id)), itens, perfil);
    r.servem.push(...x.servem); r.nao.push(...x.nao);
  }
  return { servem: r.servem.map((s) => ({ ...s, novo: novos.has(s.id) })), nao: r.nao, abertos: ids.length };
}

const itensParaFicha = async (id: string, ramos: string[] | null) => (await comItens(id, ramos))?.itens as any[] | undefined;
async function fichaDoEdital(contaId: number, id: string, ramos: string[] | null) {
  const itens = await itensParaFicha(id, ramos);
  if (!itens) return recusa("itens_indisponiveis", "Ainda não temos os itens deste edital. Veja no PNCP.", 404);
  const perfil = await perfilDe(contaId), meus = perfil ? itensQueVende(itens, preparar(perfil.produtos), perfil.porte).meus : [];
  const custos = new Map((await sql`select item, custo::float8 custo from radar.custos where conta_id=${contaId} and edital_id=${id}`).map((c: any) => [c.item, c.custo]));
  const [f] = (await cfg("fichas_liberadas")) === true ? await sql`select estado, ficha, lida_em from radar.fichas where numero_controle=${id}` : [];
  const contas = itens.filter((i) => custos.has(i.n)).map((i) => ({ n: i.n, custo: custos.get(i.n), ...sobra(i, custos.get(i.n)!) }));
  return json({ ok: true, id, meus, custos: contas, ficha: { estado: f?.ficha ? "pronta" : f?.estado ?? "em_preparo", lida_em: f?.lida_em ?? null, ...(f?.ficha ?? {}) } });
}
async function salvarCusto(contaId: number, b: any, ramos: string[] | null) {
  const id = String(b?.id ?? ""), custo = b?.custo ?? null, item = (await itensParaFicha(id, ramos))?.find((i) => i.n === b?.n);
  if (!item || (custo !== null && !(typeof custo === "number" && custo >= 0.0001 && custo < 1e9))) return recusa("corpo_invalido", "Não foi possível salvar este custo.");
  if (custo === null) await sql`delete from radar.custos where conta_id=${contaId} and edital_id=${id} and item=${item.n}`;
  else await sql`insert into radar.custos (conta_id, edital_id, item, custo) values (${contaId}, ${id}, ${item.n}, ${custo})
    on conflict (conta_id, edital_id, item) do update set custo=excluded.custo, atualizado_em=now()`;
  return json({ ok: true, n: item.n, custo, ...(custo === null ? {} : sobra(item, custo)) });
}

// Fichas: gerador/fichas.py lê os arquivos e pede a extração à IA; aqui só entra o que tem página e trecho.
const ESTADOS_FICHA = ["pronta", "digitalizado", "sem_arquivo", "erro"];
const CAMPOS_FICHA = ["amostra", "laudo", "validade", "entrega_local", "entrega_prazo", "pagamento_prazo"];
async function rotaFichas(req: Request, url: URL, acao: string): Promise<Response | null> {
  if (acao === "fichas_pendentes") { // só editais abertos com itens lidos; nunca lidos primeiro, e o que fecha antes na frente
    const limite = Math.min(100, Math.max(1, Math.trunc(Number(url.searchParams.get("limite")) || 40)));
    return json(await sql`select x.id numero_controle, f.hash from (
        select distinct on (l->>'id') l->>'id' id, l->>'fim_propostas' fim from (select linhas from radar.relatorios where ramo='alimentos' and coalesce(conferencia->>'vendavel','true')<>'false' order by gerado desc limit 1) r,
        jsonb_array_elements(r.linhas) l where l->>'uf' in ${sql(UFS_FICHA)} and l->>'fim_propostas' > to_char(now() at time zone 'America/Sao_Paulo', 'YYYY-MM-DD"T"HH24:MI')) x
      join radar.edital_itens e on e.numero_controle=x.id and e.itens is not null left join radar.fichas f on f.numero_controle=x.id
      where f.numero_controle is null or f.proximo_em <= now() order by (f.lida_em is not null), x.fim, x.id limit ${limite}`);
  }
  if (acao === "fichas_salvar") {
    const { numero_controle, estado, hash, ficha, modelo, custo_usd, igual } = await req.json().catch(() => ({}));
    if (!ID_EDITAL.test(String(numero_controle))) return recusa("corpo_invalido", "numero_controle");
    if (igual === true) { await sql`update radar.fichas set proximo_em=now() + interval '2 days', atualizado_em=now() where numero_controle=${numero_controle}`; return json({ ok: true, igual: true }); }
    const achado = (a: any) => a === null || (typeof a === "object" && typeof a.resposta === "string" && typeof a.trecho === "string" && !!a.trecho && typeof a.arquivo === "string" && (a.pagina === null || Number.isInteger(a.pagina)));
    if (!ESTADOS_FICHA.includes(estado) || (estado === "pronta" && !(ficha && CAMPOS_FICHA.every((c) => c in ficha && achado(ficha[c])) && Array.isArray(ficha.documentos) && ficha.documentos.every((d: any) => d && achado(d)))))
      return recusa("corpo_invalido", "estado/ficha");
    const custo = Number(custo_usd) || 0, pronta = estado === "pronta", espera = pronta ? "2 days" : estado === "erro" ? "12 hours" : "3 days";
    await sql`insert into radar.fichas (numero_controle, hash, estado, ficha, lida_em, modelo, custo_usd, proximo_em)
      values (${numero_controle}, ${hash ?? null}, ${estado}, ${pronta ? sql.json(ficha) : null}, ${pronta ? new Date() : null}, ${modelo ?? null}, ${custo}, now() + ${espera}::interval)
      on conflict (numero_controle) do update set estado=excluded.estado, proximo_em=excluded.proximo_em, atualizado_em=now(), custo_usd=fichas.custo_usd + excluded.custo_usd,
        hash=case when ${estado !== "erro"} then excluded.hash else fichas.hash end, modelo=coalesce(excluded.modelo, fichas.modelo),
        ficha=case when ${estado !== "erro"} then excluded.ficha else fichas.ficha end, lida_em=case when ${estado !== "erro"} then excluded.lida_em else fichas.lida_em end`;
    return json({ ok: true, estado });
  }
  return null;
}

// Aviso diário: um e-mail por conta, só com edital novo que serve. Sem edital novo, sem e-mail. Desligado (avisos_ligados=false), só conta.
const MAX_NO_EMAIL = 10;
const esc = (t: unknown) => String(t ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
async function rotaAvisos(req: Request, _url: URL, acao: string): Promise<Response | null> {
  if (acao !== "avisos_rodar" || req.method !== "POST") return null;
  const de = Deno.env.get("RADAR_EMAIL_AVISOS"), ligado = await avisosLigados(); // remetente próprio do Radar, nunca o dos e-mails de acesso
  const rs = await sql`select distinct on (ramo) ramo, linhas from radar.relatorios where coalesce(conferencia->>'vendavel','true')<>'false' and gerado > now() - ${FRESCOR_H + " hours"}::interval order by ramo, gerado desc`;
  const contas = await sql`select p.*, c.email, (select ramos from radar.testes t where t.conta_id=p.conta_id and t.fim > now()) ramos_teste from radar.perfis p join radar.contas c on c.id=p.conta_id where p.aviso and c.email is not null and ${comAcesso(sql`p.conta_id`)}
    and not exists (select 1 from radar.avisos a where a.conta_id=p.conta_id and a.enviado_em > now() - interval '20 hours')`; // no máximo um e-mail por dia
  const saldo = { ligado, contas: contas.length, com_novidade: 0, enviados: 0, falhas: 0 };
  for (const p of contas) {
    const paga = await validadeAtiva(p.conta_id), linhas = rs.filter((r: any) => RAMOS[r.ramo] && (paga || p.ramos_teste?.includes(r.ramo))).flatMap((r: any) => r.linhas);
    const { servem } = await respostaDaConta(p, linhas);
    if (!servem.length) continue;
    const ids = servem.map((s: any) => s.id);
    const novos = new Set((await sql`select v.numero_controle from radar.editais_vistos v where v.numero_controle in ${sql(ids)} and v.visto_em > ${p.aviso_desde}
      and not exists (select 1 from radar.avisos a where a.conta_id=${p.conta_id} and a.edital_id=v.numero_controle)
      and not exists (select 1 from radar.marcas m where m.conta_id=${p.conta_id} and m.edital_id=v.numero_controle)`).map((v: any) => v.numero_controle));
    const porId = new Map(linhas.map((l: any) => [l.id, l])), lista = servem.filter((s: any) => novos.has(s.id)).sort((a: any, b: any) => porId.get(a.id).fim_propostas < porId.get(b.id).fim_propostas ? -1 : 1);
    if (!lista.length) continue;
    saldo.com_novidade++;
    if (!ligado) continue;
    const gravados = (await sql`insert into radar.avisos ${sql(lista.map((s: any) => ({ conta_id: p.conta_id, edital_id: s.id })))} on conflict do nothing returning edital_id`).map((x: any) => x.edital_id);
    if (!gravados.length) continue; // outra rodada pegou primeiro
    const uma = lista.length === 1, linha = (s: any) => { const l: any = porId.get(s.id), [d, h] = String(l.fim_propostas).split("T"), dia = d.split("-").reverse().join("/");
      const porque = s.base === "itens" ? `${s.itens.length} de ${s.total_itens} ${s.total_itens === 1 ? "item" : "itens"} do que você vende: ${s.produtos.join(", ")}` : `o objeto cita ${s.produtos.join(", ")}; confira os itens`;
      return `<li style="margin-bottom:14px"><b>${esc(l.municipio)}/${esc(l.uf)}</b>, ${esc(l.orgao)}<br>Por que serve: ${esc(porque)}<br>Propostas até ${dia} às ${h.slice(0, 5)} (horário de Brasília)<br><a href="${esc(l.link)}">Ver no PNCP</a></li>`; };
    const parar = `${SITE}/painel/?parar=${p.aviso_token}`;
    const envio = await avisarPorEmail(p.email, uma ? "1 edital novo para o que você vende" : `${lista.length} editais novos para o que você vende`,
      `<p>Olá! ${uma ? "Apareceu 1 edital novo que combina" : `Apareceram ${lista.length} editais novos que combinam`} com os seus produtos.</p><ul>${lista.slice(0, MAX_NO_EMAIL).map(linha).join("")}</ul>
       ${lista.length > MAX_NO_EMAIL ? `<p>E mais ${lista.length - MAX_NO_EMAIL} no painel.</p>` : ""}<p><a href="${SITE}/painel/">Abrir a Área do assinante</a></p><p style="font-size:12px">Você recebe este aviso porque ligou "Aviso diário" em Meus produtos. <a href="${parar}">Parar o aviso</a>.</p>`,
      { de, cab: { "List-Unsubscribe": `<${SELF}?acao=parar_aviso&t=${p.aviso_token}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" } }).catch(() => "erro");
    if (envio === "enviado") saldo.enviados++;
    else { saldo.falhas++; await sql`delete from radar.avisos where conta_id=${p.conta_id} and edital_id in ${sql(gravados)}`; } // tenta de novo amanhã
  }
  await registrar("avisos", saldo);
  return json({ ok: true, ...saldo });
}
