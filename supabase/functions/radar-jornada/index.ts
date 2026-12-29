// Acompanhamento das visitas do site (29/12/2026). Separada da função radar de propósito: um defeito aqui nunca encosta no pagamento.
// POST = o site avisando o que aconteceu numa página (navigator.sendBeacon). GET ?acao=relatorio = relatório, só com a chave de leitura.
// Não grava nome, e-mail, CPF, IP, navegador completo nem o que a pessoa digita. O IP só limita excesso, na memória, e some.
import postgres from "npm:postgres@3.4.5";
const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { max: 2, prepare: false, idle_timeout: 20 });
const SITES = ["https://licitacoesnoradar.com.br", "https://www.licitacoesnoradar.com.br", ...(Deno.env.get("RADAR_JORNADA_ORIGENS") ?? "").split(",").filter(Boolean)];
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type, x-radar-chave", "Access-Control-Allow-Methods": "GET, POST, OPTIONS" };
const json = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });
const vazio = (s = 204) => new Response(null, { status: s, headers: CORS });
const sha = async (t: string) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(t)))].map((b) => b.toString(16).padStart(2, "0")).join("");

// texto curto, sem e-mail e sem número longo (CPF, CNPJ, telefone), mesmo que o site mande por engano
const txt = (x: unknown, n: number) => typeof x === "string" && x.trim() ? x.replace(/[^\s@]+@[^\s@]+/g, "[e-mail]").replace(/\d[\d.\-\/]{9,}\d/g, "[número]").replace(/\s+/g, " ").trim().slice(0, n) : null;
const num = (x: unknown, max: number) => Math.max(0, Math.min(max, Math.round(Number(x) || 0)));
const lista = (x: unknown, n: number): any[] => Array.isArray(x) ? x.slice(0, n) : [];
const ID = /^[a-z0-9]{16,40}$/;
const PASSOS = new Set(["lista", "preco", "campo", "envio", "pagamento", "pago", "recusado", "voltou", "copiou", "mensal", "anual", "mes"]);
const TESTE = new Set(["teste", "verificacao"]);

function aparelho(ua: string) {
  const tablet = /iPad|Tablet|PlayBook|Silk/i.test(ua) || (/Android/i.test(ua) && !/Mobile/i.test(ua));
  const tipo = tablet ? "tablet" : /Mobi|iPhone|iPod|Android/i.test(ua) ? "celular" : "computador";
  const sistema = /iPhone|iPad|iPod/.test(ua) ? "iPhone/iPad" : /Android/.test(ua) ? "Android" : /Windows/.test(ua) ? "Windows" : /Mac OS/.test(ua) ? "Mac" : /Linux/.test(ua) ? "Linux" : "outro";
  const app = /Instagram/.test(ua) ? "dentro do Instagram" : /FBAN|FBAV|FB_IAB/.test(ua) ? "dentro do Facebook" : /WhatsApp/.test(ua) ? "dentro do WhatsApp" : /Edg/.test(ua) ? "Edge" : /OPR|Opera/.test(ua) ? "Opera"
    : /SamsungBrowser/.test(ua) ? "Samsung" : /Firefox|FxiOS/.test(ua) ? "Firefox" : /Chrome|CriOS/.test(ua) ? "Chrome" : /Safari/.test(ua) ? "Safari" : "outro";
  return { tipo, sistema, app };
}
const ROBO = /bot\b|bot[\/;_-]|crawl|spider|slurp|facebookexternalhit|facebookcatalog|meta-external|HeadlessChrome|Lighthouse|PageSpeed|GTmetrix|Pingdom|python|curl|wget|okhttp|axios|node-fetch|Go-http/i;

const vistos = new Map<string, { n: number; ate: number }>();
function demais(ip: string) {
  const t = Date.now(), v = vistos.get(ip);
  if (vistos.size > 5000) vistos.clear();
  if (!v || v.ate < t) { vistos.set(ip, { n: 1, ate: t + 60000 }); return false; }
  return ++v.n > 180;
}

async function gravar(req: Request) {
  if (!SITES.includes(req.headers.get("origin") ?? "")) return vazio(403);
  if (demais((req.headers.get("x-forwarded-for") ?? "").split(",")[0].trim())) return vazio(429);
  const cru = await req.text();
  if (cru.length > 16000) return vazio(413);
  let b: any; try { b = JSON.parse(cru); } catch { return vazio(400); }
  const pagina = txt(b?.p, 120);
  if (!ID.test(b?.pv ?? "") || !ID.test(b?.v ?? "") || !pagina?.startsWith("/")) return vazio(400);
  const ua = req.headers.get("user-agent") ?? "", ap = aparelho(ua), [o, mi, ca, an, po] = lista(b.m, 5).map((x) => txt(x, 80));
  const origem = o ?? "direto", robo = b.w === 1 || !ua || ROBO.test(ua) || TESTE.has(origem);
  const secoes = lista(b.s, 40).map((x) => [txt(x?.[0], 70) ?? "?", num(x?.[1], 3600)]);
  const cliques = lista(b.c, 40).map((c) => ({ t: num(c?.t, 36000), o: txt(c?.o, 70) ?? "?", ...(c?.s ? { s: txt(c.s, 70) } : {}), ...(c?.d ? { d: txt(c.d, 100) } : {}), ...(c?.m ? { m: true } : {}) }));
  const passos = [...new Set(lista(b.x, 12).filter((x) => PASSOS.has(x)))];
  const linha = { pv: b.pv, visita: b.v, n: num(b.n, 999) || 1, seq: num(b.q, 9999), pagina, origem, midia: mi ?? null, campanha: ca ?? null, anuncio: an ?? null, posicao: po ?? null, ref_site: txt(b.r, 80),
    antes: txt(b.a, 120), voltou: b.b === 1, aparelho: ap.tipo, sistema: ap.sistema, app: ap.app, largura: num(b.l, 9999), robo, carregou: b.k === 1, lcp: num(b.lcp, 120000) || null, tempo: num(b.t, 36000), fundo: num(b.f, 100),
    toques: num(b.i, 9999), secao: txt(b.y, 70), secoes: sql.json(secoes as any), cliques: sql.json(cliques as any), passos: sql.json(passos as any), campo: txt(b.g, 80), erro: txt(b.e, 140), erro_js: txt(b.j, 140), saida: txt(b.z, 100) };
  const muda = ["seq", "carregou", "lcp", "tempo", "fundo", "toques", "secao", "secoes", "cliques", "passos", "campo", "erro", "erro_js", "saida"] as const;
  const novo = Object.fromEntries(muda.map((k) => [k, linha[k]]));
  await sql`insert into radar.jornadas ${sql(linha as any)} on conflict (pv) do update set ${sql(novo as any)}, atualizado=now() where radar.jornadas.seq < excluded.seq and radar.jornadas.visita = excluded.visita`;
  if (typeof b.d === "string") await vendaDe(b, linha);
  return vazio();
}

// Só anota número que existe e nasceu há pouco no nosso próprio banco. O primeiro anúncio anotado vale: um segundo aviso não troca.
async function vendaDe(b: any, l: any) {
  if (TESTE.has(l.origem)) return;
  const [tipo, id, token] = b.d.split(":"); let existe: any[] = [];
  if (tipo === "mp" && /^[\w-]{10,64}$/.test(id ?? "")) existe = await sql`select 1 from radar.assinaturas where preapproval_id=${id} and criado > now() - interval '2 days'`;
  if (tipo === "pix" && /^\d{1,15}$/.test(id ?? "") && /^[0-9a-f-]{36}$/.test(token ?? "")) existe = await sql`select 1 from radar.pedidos where id=${id} and token::text=${token} and gateway='asaas' and criado > now() - interval '5 days'`;
  if (!existe.length) return;
  const u = lista(b.u, 5).map((x) => txt(x, 80)), m = u[0] ? u : [l.origem, l.midia, l.campanha, l.anuncio, l.posicao]; // u = último anúncio clicado neste navegador (30 dias)
  await sql`insert into radar.vendas_origem (ref, origem, midia, campanha, anuncio, posicao, aparelho) values (${tipo + ":" + id}, ${m[0] ?? "direto"}, ${m[1] ?? null}, ${m[2] ?? null}, ${m[3] ?? null}, ${m[4] ?? null}, ${l.aparelho}) on conflict (ref) do nothing`;
}

async function relatorio(req: Request, q: URLSearchParams) {
  const k = req.headers.get("x-radar-chave") ?? "";
  const h = k.length >= 32 ? await sha(k) : "";
  const [ok] = h ? await sql`select 1 from radar.config where chave in ('relatorio_sha','painel_sha') and valor #>> '{}' = ${h}` : [];
  if (!ok) return json({ ok: false, mensagem: "Chave inválida. Abra o relatório pelo link completo." }, 403);
  const dia = (n: string) => /^\d{4}-\d\d-\d\d$/.test(q.get(n) ?? "") ? q.get(n)! : new Date(Date.now() - 3 * 3.6e6).toISOString().slice(0, 10);
  const f = (n: string) => q.get(n)?.slice(0, 120) || null, de = dia("de") + "T00:00:00-03:00", ate = dia("ate") + "T00:00:00-03:00";
  const [r] = await sql`select radar.relatorio_jornadas(${de}::timestamptz, ${ate}::timestamptz + interval '1 day', ${f("origem")}, ${f("anuncio")}, ${f("aparelho")}, ${f("pagina")}) r`;
  return json({ ok: true, atualizado: new Date().toISOString(), ...r.r });
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return vazio();
  const q = new URL(req.url).searchParams;
  try {
    if (req.method === "POST") return await gravar(req);
    if (q.get("acao") === "relatorio") return await relatorio(req, q);
    return json({ ok: false }, 404);
  } catch (e) { console.error("radar-jornada", String(e).slice(0, 300)); return req.method === "POST" ? vazio(500) : json({ ok: false, mensagem: "Não foi possível montar o relatório agora." }, 500); }
});
