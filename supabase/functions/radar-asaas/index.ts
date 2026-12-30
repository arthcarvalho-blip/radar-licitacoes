// Radar de Licitações — PIX pelo Asaas, pagamento único: plano anual (365 dias) e mês avulso (30 dias, plano="mes", oferta de quem teve o cartão recusado). Trilho paralelo ao Mercado Pago (função radar).
// Rotas (?acao=): criar_pix, webhook, status, entrar_pix | admin: reconciliar, consultar, cancelar_teste, simular_pagamento (só sandbox)
// Pedido de teste ou de conferência nasce com ambiente='teste': fica fora de receita e de vendas, mas vale para o acesso como qualquer outro.
// Libera só com o pagamento relido na API do Asaas. O acesso em si é conferido na função radar (validadeAtiva).
// Com ASAAS_BASE_URL de sandbox ou ASAAS_VALOR_TESTE_CENTAVOS preenchido, criar_pix exige a chave de admin: ninguém de fora compra um ano com dinheiro de mentira ou por R$ 5.
import postgres from "npm:postgres@3.4.5";

const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { max: 3, prepare: false });
const SITE = Deno.env.get("RADAR_SITE") ?? "https://licitacoesnoradar.com.br";
const BASE = (Deno.env.get("ASAAS_BASE_URL") ?? "").trim().replace(/\/+$/, "").replace(/\/v3$/, ""); // aceita com ou sem /v3 no fim
const CHAVE = (Deno.env.get("ASAAS_API_KEY") ?? "").trim(), TOKEN = (Deno.env.get("ASAAS_WEBHOOK_TOKEN") ?? "").trim();
const SANDBOX = /sandbox/i.test(BASE), AMB = SANDBOX ? "teste" : "real";
const AGENTE = (Deno.env.get("ASAAS_USER_AGENT") ?? "").trim() || "LicitacoesNoRadar/1.0", VALOR_TESTE = (Deno.env.get("ASAAS_VALOR_TESTE_CENTAVOS") ?? "").trim();
const MIN_CENTAVOS = 500, MAX_CRIAR_IP_H = 20, LINK_MIN = 30, ENTRADA_MIN = 60, SESSAO_D = 30;
type Plano = { tipo: string; preco: number; dias: number; renovaAntesD: number; descricao: string; nome: string };
const ANO: Plano = { tipo: "anual_pix", preco: 59700, dias: 365, renovaAntesD: 30, descricao: "Licitações no Radar — plano anual (12 meses)", nome: "plano anual" };
const MES: Plano = { tipo: "mes_pix", preco: 5990, dias: 30, renovaAntesD: 5, descricao: "Licitações no Radar — 30 dias de acesso, sem renovação", nome: "acesso de 30 dias" };
const PAGO = ["RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"], ABERTO = ["PENDING", "OVERDUE"];
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, x-radar-admin", "Access-Control-Allow-Methods": "GET, POST, OPTIONS" };

const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json; charset=utf-8" } });
const recusa = (motivo: string, msg: string, s = 400) => json({ ok: false, motivo, mensagem: msg }, s);
const hex = (b: Uint8Array) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
const sha = async (t: string) => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t))));
const emailOk = (e: string) => /^[^\s@]{1,64}@[^\s@]{1,190}\.[a-z]{2,}$/i.test(e);
const brl = (c: number) => `R$ ${(c / 100).toFixed(2).replace(".", ",")}`;
async function cfg(k: string) { const [r] = await sql`select valor from radar.config where chave=${k}`; return r?.valor; }
// Compara os hashes por inteiro: o tempo não depende de quantos caracteres acertaram.
async function iguais(a: string, b: string) {
  const [x, y] = [await sha(a), await sha(b)]; let d = 0;
  for (let i = 0; i < x.length; i++) d |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return d === 0;
}

// Cópia do registrar() da função radar (cada função é publicada sozinha): 20 'erro' por hora no ambiente real pausam as vendas.
async function registrar(tipo: string, detalhe: unknown, amb = AMB) {
  await sql`insert into radar.registro (tipo, detalhe, ambiente) values (${tipo}, ${sql.json(detalhe as any)}, ${amb})`;
  if (tipo !== "erro" || amb !== "real") return;
  const [{ n }] = await sql`select count(*)::int n from radar.registro where tipo='erro' and ambiente='real' and quando > now() - interval '1 hour'`;
  if (n < Number(await cfg("max_erros_hora") ?? 20)) return;
  const [pausou] = await sql`update radar.config set valor='true', atualizado=now() where chave='pausado' and valor<>'true' returning chave`;
  if (!pausou) return;
  const d = detalhe as any, porque = { motivo: "erros_demais_na_hora", erros_hora: n, rota: String(d?.etapa ?? d?.acao ?? "desconhecida").slice(0, 60), quando: new Date().toISOString() };
  await sql`insert into radar.config (chave, valor) values ('pausado_por', ${sql.json(porque)}) on conflict (chave) do update set valor=excluded.valor, atualizado=now()`;
  await sql`insert into radar.registro (tipo, detalhe) values ('pausa_automatica', ${sql.json(porque)})`;
}
// Garante "uma vez só": a chave primária de radar.eventos deixa passar apenas o primeiro.
async function primeiraVez(id: string, tipo: string) {
  return (await sql`insert into radar.eventos (id, tipo, corpo, processado) values (${id}, ${tipo}, '{}', true) on conflict do nothing returning id`).length > 0;
}

class ErroAsaas extends Error { constructor(public status: number, public publico: string, msg: string) { super(msg); } }
// Uma tentativa curta por chamada: o Asaas espera 10 s pela resposta do webhook e ele mesmo reenvia.
async function asaas(metodo: string, caminho: string, corpo?: unknown, ms = 8000) {
  const r = await fetch(`${BASE}/v3${caminho}`, { method: metodo, signal: AbortSignal.timeout(ms), body: corpo ? JSON.stringify(corpo) : undefined,
    headers: { access_token: CHAVE, "User-Agent": AGENTE, ...(corpo ? { "Content-Type": "application/json" } : {}) } });
  const b = await r.json().catch(() => ({}));
  if (!r.ok) throw new ErroAsaas(r.status, String(b?.errors?.[0]?.description ?? ""), `asaas_${r.status}: ${JSON.stringify(b?.errors ?? b).slice(0, 200)}`);
  return b;
}

const SUPORTE = "contato@editaisnoradar.com.br";
async function avisarPorEmail(para: string, assunto: string, html: string) { // mesmo envio da função radar (Brevo)
  const chave = Deno.env.get("BREVO_API_KEY"), de = Deno.env.get("RADAR_EMAIL_REMETENTE");
  if (!chave || !de) return "email_nao_configurado";
  const r = await fetch("https://api.brevo.com/v3/smtp/email", { method: "POST", headers: { "api-key": chave, "Content-Type": "application/json" }, signal: AbortSignal.timeout(3000),
    body: JSON.stringify({ sender: { name: "Licitações no Radar", email: de }, to: [{ email: para }], replyTo: { name: "Licitações no Radar", email: SUPORTE }, subject: assunto,
      htmlContent: `${html}<p>Suporte: <a href="mailto:${SUPORTE}">${SUPORTE}</a> — resposta em até 1 dia útil.</p><p>Site: <a href="${SITE}">${SITE.replace("https://", "")}</a></p>` }) });
  return r.ok ? "enviado" : `falhou_${r.status}`;
}
async function linkDeAcesso(contaId: string) {
  const t = hex(crypto.getRandomValues(new Uint8Array(32)));
  await sql`insert into radar.links_acesso (token_hash, conta_id, expira) values (${await sha(t)}, ${contaId}, now() + ${LINK_MIN + " minutes"}::interval)`;
  return `${SITE}/painel/?k=${t}`;
}

// Pedido dono da cobrança. A segunda busca cobre o aviso que chega antes de o id do Asaas ser gravado no pedido.
async function pedidoDe(p: any) {
  const [a] = await sql`select * from radar.pedidos where payment_id=${String(p.id)} and gateway='asaas'`;
  if (a) return a;
  const ref = /^radar:(\d{1,15})$/.exec(String(p.externalReference ?? ""))?.[1];
  if (!ref) return null;
  const [b] = await sql`update radar.pedidos set payment_id=${String(p.id)}, atualizado=now()
    where id=${ref} and gateway='asaas' and ambiente in (${AMB}, 'teste') and payment_id like 'asaas:%' returning *`;
  return b ?? null;
}

// Pagamento relido no Asaas -> acesso. Pode rodar quantas vezes for: um pedido, uma validade e um e-mail.
async function liberar(p: any): Promise<string> {
  let ped: any = await pedidoDe(p);
  if (!ped) { await registrar("asaas_sem_pedido", { pid: p.id }); return "sem_pedido"; } // outra cobrança da mesma conta Asaas
  if (!PAGO.includes(p.status)) return "nao_pago";
  if (ped.estado === "reembolsado") return "reembolsado";
  if (Math.round(Number(p.value) * 100) !== ped.valor_centavos) { await registrar("erro", { etapa: "asaas_valor_divergente", pid: p.id, valor: p.value, esperado: ped.valor_centavos }); return "valor_divergente"; }
  if (ped.estado !== "pago") {
    let conta = ped.conta_id;
    if (!conta) { // o banco só guarda o hash do e-mail; o endereço fica no cliente que criamos no Asaas
      const email = String((await asaas("GET", `/customers/${encodeURIComponent(p.customer)}`, undefined, 2500)).email ?? "").trim().toLowerCase();
      if (!emailOk(email)) throw new Error("cliente_sem_email");
      conta = (await sql`insert into radar.contas (email) values (${email}) on conflict (email) do update set email=excluded.email returning id`)[0].id;
    }
    const liquido = Math.round(Number(p.netValue ?? p.value) * 100);
    const plano = ped.tipo === MES.tipo ? MES : ANO;
    // 365 ou 30 dias a partir de agora; quem compra de novo antes do fim soma ao que ainda tem no PIX.
    const [novo] = await sql`update radar.pedidos set estado='pago', status_pagamento='approved', conta_id=${conta}, atualizado=now(),
        liquido_centavos=${liquido}, taxa_centavos=${ped.valor_centavos - liquido}, liberacao=${p.creditDate ?? null},
        validade = greatest(now(), (select max(x.validade) from radar.pedidos x where x.conta_id=${conta} and x.tipo in ('anual_pix','mes_pix') and x.estado='pago')) + ${plano.dias + " days"}::interval
      where id=${ped.id} and estado in ('pendente','falhou','expirado') returning *`;
    if (novo) await registrar(`venda_${plano.tipo}`, { pid: p.id, pedido: String(ped.id), valor: ped.valor_centavos }, ped.ambiente);
    [ped] = await sql`select * from radar.pedidos where id=${ped.id}`; // dois avisos ao mesmo tempo: o outro pode ter liberado
    if (ped.estado !== "pago") return ped.estado;
  }
  const chaveEmail = `email:asaas:${p.id}`;
  if (!await primeiraVez(chaveEmail, "email_confirmacao")) return "pago";
  const [c] = await sql`select email from radar.contas where id=${ped.conta_id}`;
  const link = await linkDeAcesso(ped.conta_id);
  const envio = await avisarPorEmail(c.email, "Pagamento aprovado. Acesso liberado.",
    `<p>Olá! O pagamento de ${brl(ped.valor_centavos)} do ${(ped.tipo === MES.tipo ? MES : ANO).nome} foi aprovado e seu acesso ao Licitações no Radar está liberado até ${new Date(ped.validade).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" })}.</p>
       <p><a href="${link}">Entrar na Área do assinante</a> (link válido por ${LINK_MIN} minutos; depois peça outro em ${SITE}/painel/ com este e-mail).</p>
       <p>É um pagamento único: não renova sozinho e nada mais será cobrado por ele. Se você também tem a assinatura mensal no cartão, cancele a renovação na Área do assinante. Reembolso em até 7 dias: responda a este e-mail.</p>`).catch((e) => `erro_${e}`);
  await registrar("email_confirmacao", { pid: p.id, resultado: envio });
  if (/^(falhou|erro)_/.test(envio)) { // o acesso já está liberado; solta a chave para o próximo aviso (ou a reconciliação) tentar de novo
    await sql`delete from radar.eventos where id=${chaveEmail}`;
    throw new Error("email_nao_enviado");
  }
  return "pago";
}

async function criarPix(req: Request, admin: boolean) {
  const b = await req.json().catch(() => ({}));
  const conferencia = admin && !!b?.conferencia_de; // PIX só para conferir o valor: usa o cliente de um pedido que já existe, sem ninguém redigitar CPF
  if (conferencia) {
    const [base] = await sql`select payment_id from radar.pedidos where id=${String(b.conferencia_de)} and gateway='asaas' and payment_id like 'pay_%'`;
    if (!base) return recusa("pedido_nao_encontrado", "Pedido não encontrado.", 404);
    const c = await asaas("GET", `/customers/${encodeURIComponent((await asaas("GET", `/payments/${encodeURIComponent(base.payment_id)}`)).customer)}`);
    b.nome = c.name; b.cpfCnpj = c.cpfCnpj; b.email = c.email;
  }
  const nome = String(b?.nome ?? "").trim().replace(/\s+/g, " ").slice(0, 120), doc = String(b?.cpfCnpj ?? "").replace(/[.\-\/\s]/g, "");
  const email = String(b?.email ?? "").trim().toLowerCase(), telefone = String(b?.telefone ?? "").replace(/\D/g, "").replace(/^55(?=\d{10,11}$)/, "");
  if (nome.length < 3) return recusa("nome_invalido", "Digite seu nome completo ou a razão social.");
  if (!/^(\d{11}|\d{14})$/.test(doc)) return recusa("documento_invalido", "Digite um CPF com 11 números ou um CNPJ com 14 números.");
  if (!emailOk(email)) return recusa("email_invalido", "Digite um e-mail válido.");
  if (telefone && !/^\d{10,11}$/.test(telefone)) return recusa("telefone_invalido", "Digite o telefone com DDD.");
  if (!BASE || !CHAVE) return recusa("vendas_ainda_fechadas", "O PIX anual ainda não foi ativado. Nada foi cobrado.", 503);
  if ((SANDBOX || VALOR_TESTE) && !admin) return recusa("vendas_ainda_fechadas", "O PIX anual ainda está em teste. Nada foi cobrado.", 503);
  const plano = b?.plano === "mes" ? MES : ANO; // sem o campo, ou com qualquer outro valor, é o anual
  let valor = plano.preco;
  if (b?.valor !== undefined || VALOR_TESTE) { // valor de teste, do pedido ou da variável: sempre com a chave de admin
    valor = b?.valor !== undefined ? Math.round(Number(b.valor) * 100) : Number(VALOR_TESTE);
    if (!admin) return recusa("so_admin", "Valor de teste exige chave.", 403);
    if (!(Number.isInteger(valor) && valor >= MIN_CENTAVOS && valor <= plano.preco)) return recusa("valor_invalido", `O valor de teste vai de ${brl(MIN_CENTAVOS)} a ${brl(plano.preco)}.`);
  }
  const amb = conferencia || valor !== plano.preco ? "teste" : AMB;
  if ((await cfg("pausado")) === true) return recusa("vendas_pausadas", "Vendas pausadas temporariamente. Nada foi cobrado.", 503);
  const ip = (req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim();
  const ipHash = await sha(`${ip}|${await cfg("admin_sha")}`), emailHash = await sha(email); // IP nunca fica gravado, só o hash com sal
  const [{ n }] = await sql`select count(*)::int n from radar.registro where tipo='asaas_criar_pix' and ambiente=${AMB} and detalhe->>'ip_hash'=${ipHash} and quando > now() - interval '1 hour'`;
  if (n >= MAX_CRIAR_IP_H) return recusa("muitas_tentativas", "Muitas tentativas seguidas. Aguarde 1 hora e tente de novo.", 429);
  await registrar("asaas_criar_pix", { ip_hash: ipHash });

  const [conta] = await sql`select id from radar.contas where email=${email}`;
  if (conta && plano === MES) { // quem já tem acesso pago, no cartão ou no PIX, não paga o mês avulso por cima
    const [vigente] = await sql`select 1 from radar.pedidos where conta_id=${conta.id} and status_pagamento='approved' and validade > now() + ${MES.renovaAntesD + " days"}::interval
      and ((tipo='assinatura' and estado='ativo') or (tipo in ('anual_pix','mes_pix') and estado='pago')) limit 1`;
    if (vigente) return json({ ok: false, motivo: "ja_assinante", painel: `${SITE}/painel/`, mensagem: "Este e-mail já tem acesso ativo. Entre na Área do assinante com ele: enviamos o link de acesso." }, 409);
  } else if (conta) {
    const [vigente] = await sql`select max(validade) v from radar.pedidos where conta_id=${conta.id} and tipo='anual_pix' and estado='pago' and validade > now() + ${ANO.renovaAntesD + " days"}::interval`;
    if (vigente?.v) return json({ ok: false, motivo: "ja_assinante", painel: `${SITE}/painel/`, mensagem: "Este e-mail já tem o plano anual ativo. Entre na Área do assinante com ele: enviamos o link de acesso." }, 409);
  }
  // O pedido nasce antes da cobrança porque o id dele vai na cobrança (externalReference); até o Asaas responder, payment_id é provisório.
  const [ped] = await sql`insert into radar.pedidos (ref, ambiente, gateway, payment_id, ramo, uf, valor_centavos, status_pagamento, payer_email_hash, tipo, conta_id, estado)
    values (${`radar|${plano.tipo}|${valor}|${amb}|${hex(crypto.getRandomValues(new Uint8Array(16)))}`}, ${amb}, 'asaas', ${`asaas:${crypto.randomUUID()}`}, 'assinatura', 'BR', ${valor}, 'pending',
      ${emailHash}, ${plano.tipo}, ${conta?.id ?? null}, 'pendente') returning id, token`;
  try {
    // Só reaproveita o cliente com o mesmo documento E o mesmo e-mail: é do cliente que sai o e-mail do acesso, e nunca alteramos um que já existe.
    const achados = await asaas("GET", `/customers?${new URLSearchParams({ cpfCnpj: doc, email, limit: "10" })}`);
    let cliente = (achados.data ?? []).find((c: any) => !c.deleted && String(c.email ?? "").toLowerCase() === email && String(c.cpfCnpj ?? "").replace(/\D/g, "") === doc);
    // notificationDisabled: quem avisa o cliente somos nós, com um e-mail só
    if (!cliente) cliente = await asaas("POST", "/customers", { name: nome, cpfCnpj: doc, email, ...(telefone ? { mobilePhone: telefone } : {}), notificationDisabled: true });
    const vence = new Date(Date.now() + 8.64e7).toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" }); // amanhã, no Brasil
    const pg = await asaas("POST", "/payments", { customer: cliente.id, billingType: "PIX", value: valor / 100, dueDate: vence, description: plano.descricao, externalReference: `radar:${ped.id}` }); // o prefixo diz de quem é a cobrança: a conta Asaas é dividida com outro negócio
    await sql`update radar.pedidos set payment_id=${String(pg.id)}, atualizado=now() where id=${ped.id}`;
    const qr = await asaas("GET", `/payments/${encodeURIComponent(pg.id)}/pixQrCode`);
    if (!qr.encodedImage || !qr.payload) throw new Error("qr_vazio");
    await registrar(`checkout_${plano.tipo}`, { pid: pg.id, pedido: String(ped.id) }, amb);
    // Código de entrada: só para e-mail sem conta ou com conta nunca usada (o botão Assinar já cria a conta, e o cartão recusado vem parar aqui).
    // Fica no navegador que gerou o PIX; o banco guarda o hash. Quem já entrou ou já pagou alguma vez entra só pelo link no e-mail.
    let entrada: string | undefined;
    const [usada] = conta ? await sql`select 1 from radar.contas c where c.id=${conta.id} and not (${nuncaUsada(sql, ped.id)})` : [];
    if (!usada) {
      entrada = hex(crypto.getRandomValues(new Uint8Array(32)));
      await sql`insert into radar.eventos (id, tipo, corpo, processado) values (${`entrada-pix:${ped.id}`}, 'entrada_pix', ${sql.json({ hash: await sha(entrada) })}, true)`;
    }
    return json({ ok: true, pedido_id: String(ped.id), token: ped.token, ...(entrada ? { entrada } : {}), payment_id: pg.id, valor_centavos: valor, qr_image: qr.encodedImage, copy_paste: qr.payload, expiracao: `${vence} 23:59:59` }); // o Asaas aceita o QR por 1 ano; para o cliente vale o vencimento, o mesmo prazo de status(). Pago depois disso, o webhook libera do mesmo jeito
  } catch (e) { // rota pública: não conta como 'erro', para ninguém de fora conseguir pausar as vendas
    await sql`update radar.pedidos set estado='falhou', atualizado=now() where id=${ped.id} and estado='pendente'`;
    await registrar("asaas_criar_falhou", { pedido: String(ped.id), e: String(e).slice(0, 200) });
    if (e instanceof ErroAsaas && e.status === 400) return recusa("asaas_recusou", `${e.publico || "Dados não aceitos."} Confira os dados e tente de novo. Nada foi cobrado.`);
    return recusa("tente_de_novo", "Não conseguimos gerar o PIX agora. Nada foi cobrado; tente de novo em alguns minutos.", 503);
  }
}

// O Asaas não devolve a taxa: estornar tudo o que entrou (valor menos taxa) é reembolso e corta o acesso; menos que isso é desconto e o acesso continua.
async function estornoParcial(pid: string) {
  const [ped] = await sql`select id, valor_centavos, liquido_centavos from radar.pedidos where payment_id=${pid} and gateway='asaas' and estado='pago'`;
  if (!ped) return;
  const p = await asaas("GET", `/payments/${encodeURIComponent(pid)}`, undefined, 2500);
  const devolvido = (p.refunds ?? []).filter((r: any) => r.status !== "CANCELLED").reduce((s: number, r: any) => s + Math.round(Number(r.value) * 100), 0);
  const total = devolvido >= (ped.liquido_centavos ?? ped.valor_centavos);
  if (total) await sql`update radar.pedidos set estado='reembolsado', status_pagamento='refunded', validade=least(validade, now()), atualizado=now() where id=${ped.id} and estado='pago'`;
  await registrar(total ? "reembolso" : "estorno_parcial", { pid, devolvido, motivo: "asaas:PAYMENT_PARTIALLY_REFUNDED" });
}

async function webhook(req: Request) {
  if (TOKEN.length < 32 || !await iguais(req.headers.get("asaas-access-token") ?? "", TOKEN)) { await registrar("webhook_rejeitado", { gateway: "asaas" }); return json({ ok: false }, 401); }
  const corpo = await req.json().catch(() => null), evento = String(corpo?.event ?? ""), pid = String(corpo?.payment?.id ?? "");
  if (!evento) return json({ ok: true, ignorado: true });
  const evId = `asaas:${corpo.id ?? `${evento}:${pid}`}`;
  await sql`insert into radar.eventos (id, tipo, corpo) values (${evId}, ${`asaas:${evento}`}, ${sql.json(corpo)}) on conflict do nothing`;
  const [ev] = await sql`select processado from radar.eventos where id=${evId}`;
  if (ev?.processado) return json({ ok: true, repetido: true }); // já tratado; o que falhou antes passa de novo
  // A conta Asaas é dividida: cobrança sem a nossa marca e sem pedido aqui fica só registrada. Não relê a API, para uma falha dela não contar como erro nosso nem pausar as vendas.
  if (!/^radar:\d{1,15}$/.test(String(corpo.payment?.externalReference ?? "")) && !(await sql`select 1 from radar.pedidos where payment_id=${pid} and gateway='asaas'`).length) {
    await sql`update radar.eventos set processado=true where id=${evId}`;
    return json({ ok: true, ignorado: "outro_negocio" });
  }
  try {
    if (pid && ["PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"].includes(evento)) {
      const p = await asaas("GET", `/payments/${encodeURIComponent(pid)}`, undefined, 2500);
      if (ABERTO.includes(p.status)) throw new Error("aviso_de_pago_mas_api_diz_aberto");
      await liberar(p);
    } else if (pid && evento === "PAYMENT_PARTIALLY_REFUNDED") {
      await estornoParcial(pid);
    } else if (pid && (evento === "PAYMENT_REFUNDED" || evento.startsWith("PAYMENT_CHARGEBACK"))) {
      const [r] = await sql`update radar.pedidos set estado='reembolsado', status_pagamento=${evento === "PAYMENT_REFUNDED" ? "refunded" : "charged_back"}, validade=least(validade, now()), atualizado=now()
        where payment_id=${pid} and gateway='asaas' and estado<>'reembolsado' returning id`;
      if (r) await registrar("reembolso", { pid, motivo: `asaas:${evento}` });
    }
  } catch (e) { // 500 e evento em aberto: o Asaas reenvia
    await registrar("erro", { etapa: "asaas_webhook", evento, pid, e: String(e).slice(0, 300) });
    return json({ ok: false, motivo: "tente_de_novo" }, 500);
  }
  await sql`update radar.eventos set processado=true where id=${evId}`;
  return json({ ok: true });
}

async function status(url: URL) {
  const id = url.searchParams.get("pedido_id") ?? "", token = url.searchParams.get("token") ?? "";
  const [p] = /^\d{1,15}$/.test(id) && /^[0-9a-f-]{36}$/.test(token)
    ? await sql`select estado, conta_id, (criado at time zone 'America/Sao_Paulo')::date + 1 < (now() at time zone 'America/Sao_Paulo')::date vencido
        from radar.pedidos where id=${id} and token::text=${token} and gateway='asaas'` : [];
  if (!p) return recusa("pedido_nao_encontrado", "Pedido não encontrado.", 404);
  // 'expirado' é só o que a página mostra: se um PIX vencido for pago, o webhook libera do mesmo jeito
  const estado = p.estado === "pago" ? "pago" : p.estado === "pendente" && !p.vencido ? "pendente" : "expirado";
  return json({ estado, conta_pronta: estado === "pago" && !!p.conta_id });
}

// Conta (c) sem login, sem e-mail confirmado, sem acesso de teste e sem outro pedido que já tenha sido pago. Assinatura só iniciada ou com cartão recusado não conta como uso.
const nuncaUsada = (q: any, pedido: unknown) => q`c.ultimo_login is null and not c.email_verificado and not exists (select 1 from radar.testes t where t.conta_id=c.id)
  and not exists (select 1 from radar.pedidos o where o.conta_id=c.id and o.id<>${String(pedido)} and coalesce(o.status_pagamento,'') not in ('pending','in_process','rejected','cancelled','expired'))`;

// Depois de pago, o navegador que gerou o PIX entra sem esperar o e-mail. Quem digita o e-mail de outra pessoa não pode entrar na conta dela:
// só vale com o código guardado nesse navegador, uma vez, em até ENTRADA_MIN minutos, em conta que nunca teve login nem outro pagamento aprovado (nuncaUsada).
// O primeiro login pelo link do e-mail derruba esta sessão (email_verificado, na função radar).
async function entrarPix(req: Request) {
  const b = await req.json().catch(() => ({})), id = String(b?.pedido_id ?? ""), token = String(b?.token ?? ""), entrada = String(b?.entrada ?? "");
  const nao = () => recusa("entrada_indisponivel", "Use o link de acesso que enviamos para o seu e-mail.", 403); // a mesma resposta em todos os casos
  if (!/^\d{1,15}$/.test(id) || !/^[0-9a-f-]{36}$/.test(token) || !/^[0-9a-f]{64}$/.test(entrada)) return nao();
  const hash = await sha(entrada), sessao = hex(crypto.getRandomValues(new Uint8Array(32))), sessaoHash = await sha(sessao);
  const feita = await sql.begin(async (tx: any) => {
    const [p] = await tx`select p.id, p.conta_id, p.ambiente from radar.pedidos p join radar.contas c on c.id=p.conta_id
      where p.id=${id} and p.token::text=${token} and p.gateway='asaas' and p.estado='pago' and p.status_pagamento='approved' and p.validade > now()
        and ${nuncaUsada(tx, id)}`;
    if (!p) return false;
    const [cod] = await tx`delete from radar.eventos where id=${`entrada-pix:${p.id}`} and corpo->>'hash'=${hash} and recebido > now() - ${ENTRADA_MIN + " minutes"}::interval returning id`; // apagar é o uso único
    if (!cod) return false;
    const [c] = await tx`update radar.contas set ultimo_login=now() where id=${p.conta_id} and ultimo_login is null returning id`;
    if (!c) return false;
    await tx`insert into radar.sessoes (token_hash, conta_id, expira) values (${sessaoHash}, ${c.id}, now() + ${SESSAO_D + " days"}::interval)`;
    await tx`insert into radar.registro (tipo, detalhe, ambiente) values ('sessao_volta_pix', ${tx.json({ pedido: String(p.id) })}, ${p.ambiente})`;
    return true;
  });
  return feita ? json({ ok: true, sessao }) : nao();
}

// Webhook perdido: relê os pendentes e os pagos cujo e-mail não saiu, dos mais novos para os mais antigos.
async function reconciliar() {
  const inicio = Date.now(); let conferidos = 0, liberados = 0, erros = 0, ultimo_erro = "";
  const ps = await sql`select id, payment_id, estado from radar.pedidos p where gateway='asaas' and ambiente in (${AMB}, 'teste') and payment_id not like 'asaas:%'
    and criado < now() - interval '10 minutes' and criado > now() - interval '60 days'
    and (estado='pendente' or (estado='pago' and not exists (select 1 from radar.eventos e where e.id='email:asaas:' || p.payment_id)))
    order by criado desc limit 300`;
  for (const x of ps) {
    if (Date.now() - inicio > 100_000) break;
    conferidos++;
    try {
      const p = await asaas("GET", `/payments/${encodeURIComponent(x.payment_id)}`);
      if (PAGO.includes(p.status) && await liberar(p) === "pago" && x.estado === "pendente") liberados++;
    } catch (e) { erros++; ultimo_erro = String(e).slice(0, 200); }
  }
  await registrar("reconciliacao_asaas", { pendentes: ps.length, conferidos, liberados, erros, ultimo_erro });
  return json({ ok: erros === 0, pendentes: ps.length, conferidos, liberados, erros, ultimo_erro });
}

// Admin: o que o Asaas diz hoje da cobrança de um pedido nosso. Sem nenhum dado do cliente.
async function consultar(id: string) {
  const [ped] = /^\d{1,15}$/.test(id) ? await sql`select payment_id, estado, validade, ambiente from radar.pedidos where id=${id} and gateway='asaas' and payment_id like 'pay_%'` : [];
  if (!ped) return recusa("pedido_nao_encontrado", "Pedido não encontrado.", 404);
  const p = await asaas("GET", `/payments/${encodeURIComponent(ped.payment_id)}`);
  return json({ ok: true, pedido: { estado: ped.estado, validade: ped.validade, ambiente: ped.ambiente },
    asaas: { id: p.id, status: p.status, value: p.value, netValue: p.netValue, deleted: p.deleted, externalReference: p.externalReference,
      refunds: (p.refunds ?? []).map((r: any) => ({ status: r.status, value: r.value, effectiveDate: r.effectiveDate })) } });
}
// Admin: apaga no Asaas a cobrança de conferência ainda não paga e marca o pedido como expirado. Só mexe em pedido de teste.
async function cancelarTeste(id: string) {
  const [ped] = /^\d{1,15}$/.test(id) ? await sql`select payment_id from radar.pedidos where id=${id} and gateway='asaas' and ambiente='teste' and estado='pendente' and payment_id like 'pay_%'` : [];
  if (!ped) return recusa("pedido_nao_encontrado", "Não há pedido de teste pendente com este número.", 404);
  const r = await asaas("DELETE", `/payments/${encodeURIComponent(ped.payment_id)}`);
  if (r.deleted !== true) return recusa("nao_cancelado", "O Asaas não confirmou o cancelamento.", 502);
  await sql`update radar.pedidos set estado='expirado', status_pagamento='cancelled', atualizado=now() where id=${id} and estado='pendente'`;
  return await consultar(id);
}

async function rota(req: Request, url: URL) {
  const acao = url.searchParams.get("acao") ?? "", chaveAdm = req.headers.get("x-radar-admin") ?? "";
  const admin = chaveAdm.length >= 32 && (await sha(chaveAdm)) === (await cfg("admin_sha")); // só o hash fica no banco
  if (acao === "criar_pix" && req.method === "POST") return await criarPix(req, admin);
  if (acao === "webhook" && req.method === "POST") return await webhook(req);
  if (acao === "status") return await status(url);
  if (acao === "entrar_pix" && req.method === "POST") return await entrarPix(req);
  if (admin && (!BASE || !CHAVE)) return recusa("nao_configurado", "Faltam ASAAS_BASE_URL e ASAAS_API_KEY.", 503);
  if (acao === "reconciliar" && admin) return await reconciliar();
  if (acao === "consultar" && admin) return await consultar(url.searchParams.get("pedido_id") ?? "");
  if (acao === "cancelar_teste" && admin && req.method === "POST") return await cancelarTeste(url.searchParams.get("pedido_id") ?? "");
  if (acao === "simular_pagamento" && admin && SANDBOX) { // o Asaas só tem este endpoint no sandbox
    const id = url.searchParams.get("payment_id") ?? "";
    if (!/^pay_\w{4,40}$/.test(id)) return recusa("pagamento_invalido", "payment_id");
    return json({ ok: true, status: (await asaas("POST", `/sandbox/payment/${id}/confirm`, {})).status });
  }
  return recusa("acao_desconhecida", "Ação desconhecida.", 404);
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  const url = new URL(req.url);
  try { return await rota(req, url); }
  catch (e) {
    const entradaRuim = /^22/.test(String((e as any)?.code ?? "")); // Postgres classe 22: texto inválido enviado por quem chamou; não conta para a pausa
    await registrar(entradaRuim ? "entrada_invalida" : "erro", { etapa: `asaas_${(url.searchParams.get("acao") ?? "").slice(0, 30)}`, e: String(e).slice(0, 300) }).catch(() => {});
    if (entradaRuim) return recusa("entrada_invalida", "Dados inválidos.");
    return recusa("erro_interno", "Falha temporária. Nada foi cobrado em dobro; tente de novo em instantes.", 500);
  }
});
